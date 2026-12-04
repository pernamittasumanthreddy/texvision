"""User activity audit log model."""

from __future__ import annotations

from django.conf import settings
from django.db import models


class UserActivity(models.Model):
    """Audit trail for user actions across the TexVision AI platform."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )
    action = models.CharField(max_length=100, db_index=True)
    resource_type = models.CharField(max_length=64, db_index=True)
    resource_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "user_activities"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["resource_type", "action"]),
        ]

    def __str__(self) -> str:
        actor = self.user.username if self.user else "anonymous"
        return f"{actor} -> {self.action} ({self.resource_type})"
