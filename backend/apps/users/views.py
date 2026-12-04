"""REST API views for user management, roles, and audit activity."""

from __future__ import annotations

import csv

from django.http import HttpResponse
from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.models import User, UserRole
from apps.authentication.permissions import IsAdminRole
from apps.authentication.serializers import UserRoleSerializer
from apps.users.models import UserActivity
from apps.users.serializers import AdminUserManageSerializer, UserActivitySerializer
from apps.users.services import log_user_activity


class UserManagementViewSet(viewsets.ModelViewSet):
    """CRUD and role management for platform users (Admin only)."""

    queryset = User.objects.select_related("role").all()
    serializer_class = AdminUserManageSerializer
    permission_classes = [IsAdminRole]
    search_fields = ["username", "email", "full_name", "department", "employee_id"]
    filterset_fields = ["is_active", "role__code", "department"]

    def perform_create(self, serializer):
        user = serializer.save()
        log_user_activity(
            self.request.user,
            "USER_CREATED",
            "User",
            user.id,
            {"username": user.username, "role": user.role_code},
            self.request,
        )

    def perform_update(self, serializer):
        user = serializer.save()
        log_user_activity(
            self.request.user,
            "USER_UPDATED",
            "User",
            user.id,
            {"username": user.username, "role": user.role_code, "is_active": user.is_active},
            self.request,
        )

    @action(detail=True, methods=["post"], url_path="assign-role")
    def assign_role(self, request, pk=None):
        user = self.get_object()
        role_code = request.data.get("role_code")
        if role_code not in dict(UserRole.ROLE_CHOICES):
            return Response({"detail": "Invalid role code."}, status=400)
        role_obj, _ = UserRole.objects.get_or_create(
            code=role_code,
            defaults={"name": dict(UserRole.ROLE_CHOICES)[role_code]},
        )
        user.role = role_obj
        user.save(update_fields=["role"])
        log_user_activity(
            request.user,
            "ROLE_ASSIGNED",
            "User",
            user.id,
            {"role_code": role_code},
            request,
        )
        return Response(self.get_serializer(user).data)


class RoleListView(generics.ListAPIView):
    """GET /api/users/roles/ - List available RBAC roles."""

    queryset = UserRole.objects.all()
    serializer_class = UserRoleSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None


class UserActivityListView(generics.ListAPIView):
    """GET /api/users/activity/ - View audit trail (Admin sees all; others see own)."""

    serializer_class = UserActivitySerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["action", "resource_type", "user"]
    search_fields = ["action", "resource_type", "user__username"]

    def get_queryset(self):
        qs = UserActivity.objects.select_related("user").all()
        if self.request.user.has_role(UserRole.ADMIN):
            return qs
        return qs.filter(user=self.request.user)


class UserActivityExportCSVView(APIView):
    """GET /api/users/activity/export/ - Download user activity audit trail as CSV."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = UserActivity.objects.select_related("user").all()
        if not request.user.has_role(UserRole.ADMIN):
            qs = qs.filter(user=request.user)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="texvision_audit_log.csv"'

        writer = csv.writer(response)
        writer.writerow(["Timestamp (UTC)", "Username", "Action", "Resource Type", "Resource ID", "IP Address"])
        for entry in qs[:1000]:
            writer.writerow(
                [
                    entry.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    entry.user.username if entry.user else "system",
                    entry.action,
                    entry.resource_type,
                    entry.resource_id,
                    entry.ip_address or "",
                ]
            )
        return response
