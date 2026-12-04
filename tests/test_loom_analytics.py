"""Tests for per-loom and per-fabric analytics breakdown endpoint."""

from __future__ import annotations

import pytest
from apps.inspections.models import Inspection
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status


@pytest.mark.django_db
def test_loom_and_fabric_analytics_endpoint(manager_client, inspector_user, sample_image_bytes):
    img1 = SimpleUploadedFile("l1.png", sample_image_bytes.getvalue(), content_type="image/png")
    img2 = SimpleUploadedFile("l2.png", sample_image_bytes.getvalue(), content_type="image/png")

    Inspection.objects.create(
        inspector=inspector_user,
        original_image=img1,
        loom_id="LOOM-A1",
        fabric_type="Denim Twill",
        quality_status=Inspection.STATUS_PASS,
        defect_area_percentage=0.0,
    )
    Inspection.objects.create(
        inspector=inspector_user,
        original_image=img2,
        loom_id="LOOM-B2",
        fabric_type="Linen Plain",
        quality_status=Inspection.STATUS_FAIL,
        defect_area_percentage=4.5,
    )

    res = manager_client.get("/api/analytics/looms/")
    assert res.status_code == status.HTTP_200_OK
    loom_names = {item["name"] for item in res.data["looms"]}
    fabric_names = {item["name"] for item in res.data["fabrics"]}
    assert "LOOM-A1" in loom_names
    assert "LOOM-B2" in loom_names
    assert "Denim Twill" in fabric_names
    assert "Linen Plain" in fabric_names
