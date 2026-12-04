"""Inspection report persistence model."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from apps.inspections.models import Inspection


def generate_report_code() -> str:
    return f"RPT-{uuid.uuid4().hex[:8].upper()}"


class InspectionReport(models.Model):
    """Generated PDF or CSV report for single or batch inspections."""

    FORMAT_PDF = "PDF"
    FORMAT_CSV = "CSV"
    FORMAT_CHOICES = [(FORMAT_PDF, "PDF Document"), (FORMAT_CSV, "CSV Spreadsheet")]

    SCOPE_SINGLE = "SINGLE"
    SCOPE_BATCH = "BATCH"
    SCOPE_CHOICES = [(SCOPE_SINGLE, "Single Inspection"), (SCOPE_BATCH, "Batch Summary")]

    report_code = models.CharField(max_length=32, unique=True, default=generate_report_code, db_index=True)
    title = models.CharField(max_length=180)
    report_format = models.CharField(max_length=8, choices=FORMAT_CHOICES, default=FORMAT_PDF)
    scope = models.CharField(max_length=16, choices=SCOPE_CHOICES, default=SCOPE_SINGLE)

    inspection = models.ForeignKey(
        Inspection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="single_reports",
    )
    inspections = models.ManyToManyField(Inspection, blank=True, related_name="batch_reports")

    file_path = models.CharField(max_length=512)
    summary_stats = models.JSONField(default=dict, blank=True)

    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_reports",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "inspection_reports"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.report_code} ({self.report_format})"
