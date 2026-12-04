"""Helper service for recording user audit activity."""

from __future__ import annotations

from typing import Any

from apps.users.models import UserActivity


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_user_activity(
    user,
    action: str,
    resource_type: str,
    resource_id: str | int = "",
    details: dict[str, Any] | None = None,
    request=None,
) -> UserActivity:
    """Persist a user activity audit entry."""
    return UserActivity.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id != "" else "",
        details=details or {},
        ip_address=get_client_ip(request),
    )
