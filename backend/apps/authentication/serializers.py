"""Serializers for authentication, registration, password updates, and user profiles."""

from __future__ import annotations

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.authentication.models import User, UserRole


class UserRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRole
        fields = ["id", "code", "name", "description", "permissions", "created_at"]


class UserProfileSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(read_only=True)
    role_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "full_name",
            "first_name",
            "last_name",
            "role",
            "role_code",
            "role_name",
            "department",
            "employee_id",
            "phone",
            "is_active",
            "date_joined",
            "last_login",
            "created_at",
        ]
        read_only_fields = ["id", "date_joined", "last_login", "created_at", "role_code"]

    def get_role_name(self, obj: User) -> str:
        if obj.is_superuser and not obj.role:
            return "Administrator"
        return obj.role.name if obj.role else "Quality Inspector"


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, required=False)
    role_code = serializers.ChoiceField(
        choices=[UserRole.QUALITY_INSPECTOR, UserRole.PRODUCTION_MANAGER],
        required=False,
        default=UserRole.QUALITY_INSPECTOR,
        write_only=True,
    )

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "full_name",
            "department",
            "employee_id",
            "phone",
            "password",
            "confirm_password",
            "role_code",
        ]

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def validate(self, attrs: dict) -> dict:
        confirm = attrs.pop("confirm_password", None)
        if confirm is not None and confirm != attrs["password"]:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        return attrs

    def create(self, validated_data: dict) -> User:
        role_code = validated_data.pop("role_code", UserRole.QUALITY_INSPECTOR)
        role_obj, _ = UserRole.objects.get_or_create(
            code=role_code,
            defaults={
                "name": dict(UserRole.ROLE_CHOICES).get(role_code, role_code.title()),
                "description": f"Default {role_code} role",
            },
        )
        password = validated_data.pop("password")
        user = User(**validated_data, role=role_obj)
        user.set_password(password)
        user.save()
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs: dict) -> dict:
        identifier = attrs.get("username", "").strip()
        password = attrs.get("password", "")

        user = authenticate(username=identifier, password=password)
        if user is None and "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                user = authenticate(username=matched.username, password=password)

        if user is None:
            raise serializers.ValidationError("Invalid username/email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This user account has been deactivated.")

        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_new_password(self, value: str) -> str:
        validate_password(value)
        return value
