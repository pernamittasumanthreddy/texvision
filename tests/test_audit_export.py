"""Tests for user activity CSV audit export and RBAC scoping."""

from __future__ import annotations

import pytest
from apps.users.services import log_user_activity
from rest_framework import status


@pytest.mark.django_db
def test_audit_csv_export_scoping(admin_client, inspector_client, admin_user, inspector_user):
    log_user_activity(admin_user, "ADMIN_ACTION", "ModelVersion", 1)
    log_user_activity(inspector_user, "INSPECTOR_ACTION", "Inspection", 2)

    # Admin export includes all users
    admin_res = admin_client.get("/api/users/activity/export/")
    assert admin_res.status_code == status.HTTP_200_OK
    admin_csv = admin_res.content.decode("utf-8")
    assert "ADMIN_ACTION" in admin_csv
    assert "INSPECTOR_ACTION" in admin_csv

    # Non-admin export includes only own activity
    insp_res = inspector_client.get("/api/users/activity/export/")
    assert insp_res.status_code == status.HTTP_200_OK
    insp_csv = insp_res.content.decode("utf-8")
    assert "INSPECTOR_ACTION" in insp_csv
    assert "ADMIN_ACTION" not in insp_csv
