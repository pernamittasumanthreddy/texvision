"""Authentication REST API views."""

from __future__ import annotations

from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.authentication.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserProfileSerializer,
)
from apps.users.services import log_user_activity


class RegisterView(APIView):
    """POST /api/auth/register/ - Register a new user account and issue JWT tokens."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        log_user_activity(user, "USER_REGISTERED", "User", user.id, {"role": user.role_code}, request)
        return Response(
            {
                "user": UserProfileSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """POST /api/auth/login/ - Authenticate user and return JWT pair + profile."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])

        refresh = RefreshToken.for_user(user)
        log_user_activity(user, "USER_LOGIN", "User", user.id, {}, request)
        return Response(
            {
                "user": UserProfileSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """POST /api/auth/logout/ - Blacklist refresh token and log logout event."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except TokenError:
                pass
        log_user_activity(request.user, "USER_LOGOUT", "User", request.user.id, {}, request)
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class MeView(APIView):
    """GET/PATCH /api/auth/me/ - View or update current user profile."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)

    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        # Prevent non-admin users from self-escalating role or active flags
        allowed_fields = {"full_name", "first_name", "last_name", "department", "phone", "employee_id"}
        for field, value in serializer.validated_data.items():
            if field in allowed_fields:
                setattr(request.user, field, value)
        request.user.save()
        log_user_activity(request.user, "PROFILE_UPDATED", "User", request.user.id, {}, request)
        return Response(UserProfileSerializer(request.user).data)


class ChangePasswordView(APIView):
    """POST /api/auth/change-password/ - Update authenticated user's password."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            return Response(
                {"detail": "Current password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        log_user_activity(request.user, "PASSWORD_CHANGED", "User", request.user.id, {}, request)
        return Response({"detail": "Password updated successfully."})
