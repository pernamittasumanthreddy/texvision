"""Role-based permission classes for TexVision AI."""

from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.authentication.models import UserRole


class IsAdminRole(BasePermission):
    """Allow access only to administrators."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_role(UserRole.ADMIN)
        )


class IsInspectorOrAdmin(BasePermission):
    """Allow quality inspectors and administrators."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_role(UserRole.ADMIN, UserRole.QUALITY_INSPECTOR)
        )


class IsAdminOrReadOnly(BasePermission):
    """Allow read access to authenticated users, write access only to admins."""

    def has_permission(self, request, view) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.has_role(UserRole.ADMIN)


class IsInspectorWriteOrAuthenticatedRead(BasePermission):
    """Allow authenticated users to read, inspectors/admins to create/modify."""

    def has_permission(self, request, view) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.has_role(UserRole.ADMIN, UserRole.QUALITY_INSPECTOR)
