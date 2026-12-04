"""Authentication, JWT, RBAC, and user activity tests."""

from __future__ import annotations

import pytest
from apps.users.models import UserActivity
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_register_login_and_logout_flow():
    client = APIClient()
    reg_res = client.post(
        "/api/auth/register/",
        {
            "username": "new_inspector",
            "email": "new_inspector@texvision.ai",
            "full_name": "New Inspector",
            "password": "StrongPassword99!",
            "confirm_password": "StrongPassword99!",
            "role_code": "QUALITY_INSPECTOR",
        },
        format="json",
    )
    assert reg_res.status_code == status.HTTP_201_CREATED
    assert "access" in reg_res.data
    assert reg_res.data["user"]["role_code"] == "QUALITY_INSPECTOR"

    login_res = client.post(
        "/api/auth/login/",
        {"username": "new_inspector@texvision.ai", "password": "StrongPassword99!"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_200_OK
    access = login_res.data["access"]
    refresh = login_res.data["refresh"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me_res = client.get("/api/auth/me/")
    assert me_res.status_code == status.HTTP_200_OK
    assert me_res.data["username"] == "new_inspector"

    logout_res = client.post("/api/auth/logout/", {"refresh": refresh}, format="json")
    assert logout_res.status_code == status.HTTP_200_OK
    assert UserActivity.objects.filter(action="USER_LOGIN").exists()


@pytest.mark.django_db
def test_rbac_user_management_permissions(admin_client, inspector_client, manager_client, inspector_user):
    # Inspector & manager cannot access admin user management
    assert inspector_client.get("/api/users/").status_code == status.HTTP_403_FORBIDDEN
    assert manager_client.get("/api/users/").status_code == status.HTTP_403_FORBIDDEN

    # Admin can list users and assign roles
    res = admin_client.get("/api/users/")
    assert res.status_code == status.HTTP_200_OK
    assign_res = admin_client.post(
        f"/api/users/{inspector_user.id}/assign-role/",
        {"role_code": "PRODUCTION_MANAGER"},
        format="json",
    )
    assert assign_res.status_code == status.HTTP_200_OK
    assert assign_res.data["role_display"] == "PRODUCTION_MANAGER"
