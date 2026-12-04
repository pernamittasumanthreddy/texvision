"""Serializers for user management, roles, and activity logs."""

from __future__ import annotations

from rest_framework import serializers

from apps.authentication.models import User, UserRole
from apps.users.models import UserActivity


class AdminUserManageSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(write_only=True, required=False)
    role_display = serializers.CharField(source="role_code", read_only=True)
    role_name = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "full_name",
            "role",
            "role_code",
            "role_display",
            "role_name",
            "department",
            "employee_id",
            "phone",
            "is_active",
            "last_login",
            "created_at",
            "password",
        ]
        read_only_fields = ["id", "last_login", "created_at", "role_display", "role_name"]

    def get_role_name(self, obj: User) -> str:
        if obj.is_superuser and not obj.role:
            return "Administrator"
        return obj.role.name if obj.role else "Quality Inspector"

    def create(self, validated_data: dict) -> User:
        role_code = validated_data.pop("role_code", UserRole.QUALITY_INSPECTOR)
        password = validated_data.pop("password", None)
        if not validated_data.get("role"):
            role_obj, _ = UserRole.objects.get_or_create(
                code=role_code,
                defaults={"name": dict(UserRole.ROLE_CHOICES).get(role_code, role_code)},
            )
            validated_data["role"] = role_obj
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        return user

    def update(self, instance: User, validated_data: dict) -> User:
        role_code = validated_data.pop("role_code", None)
        password = validated_data.pop("password", None)
        if role_code:
            role_obj, _ = UserRole.objects.get_or_create(
                code=role_code,
                defaults={"name": dict(UserRole.ROLE_CHOICES).get(role_code, role_code)},
            )
            instance.role = role_obj
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class UserActivitySerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default="system")
    user_full_name = serializers.CharField(source="user.full_name", read_only=True, default="")

    class Meta:
        model = UserActivity
        fields = [
            "id",
            "user",
            "username",
            "user_full_name",
            "action",
            "resource_type",
            "resource_id",
            "details",
            "ip_address",
            "created_at",
        ]
