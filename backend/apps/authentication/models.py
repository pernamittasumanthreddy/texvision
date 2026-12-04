"""Authentication and Role-Based Access Control models."""

from __future__ import annotations

from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.Model):
    """Normalized role definitions for TexVision AI."""

    ADMIN = "ADMIN"
    QUALITY_INSPECTOR = "QUALITY_INSPECTOR"
    PRODUCTION_MANAGER = "PRODUCTION_MANAGER"

    ROLE_CHOICES = [
        (ADMIN, "Administrator"),
        (QUALITY_INSPECTOR, "Quality Inspector"),
        (PRODUCTION_MANAGER, "Production Manager"),
    ]

    code = models.CharField(max_length=32, unique=True, choices=ROLE_CHOICES)
    name = models.CharField(max_length=64)
    description = models.TextField(blank=True)
    permissions = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "user_roles"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class User(AbstractUser):
    """Custom user model with role, department, and audit timestamps."""

    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=150, blank=True)
    role = models.ForeignKey(
        UserRole,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    department = models.CharField(max_length=100, default="Quality Assurance", blank=True)
    employee_id = models.CharField(max_length=40, blank=True, db_index=True)
    phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["role", "is_active"]),
        ]

    @property
    def role_code(self) -> str:
        if self.is_superuser:
            return UserRole.ADMIN
        return self.role.code if self.role else UserRole.QUALITY_INSPECTOR

    def has_role(self, *roles: str) -> bool:
        return self.role_code in roles

    def save(self, *args, **kwargs):
        if not self.full_name and (self.first_name or self.last_name):
            self.full_name = f"{self.first_name} {self.last_name}".strip()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.username} <{self.email}>"
