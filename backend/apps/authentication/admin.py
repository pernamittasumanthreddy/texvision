from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.authentication.models import User, UserRole


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "created_at")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "full_name", "role", "department", "is_active")
    list_filter = ("role", "is_active", "department")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("TexVision Profile", {"fields": ("full_name", "role", "department", "employee_id", "phone")}),
    )
