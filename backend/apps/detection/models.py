"""Defect category taxonomy models."""

from __future__ import annotations

from django.db import models
from django.utils.text import slugify


class DefectCategory(models.Model):
    """Configurable textile defect taxonomy aligned with active datasets and models."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=96, unique=True, db_index=True)
    description = models.TextField(blank=True)
    color_hex = models.CharField(max_length=16, default="#EA580C")
    severity_weight = models.FloatField(
        default=1.0,
        help_text="Multiplier applied when computing overall defect severity.",
    )
    is_defect_free = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "defect_categories"
        ordering = ["is_defect_free", "name"]
        verbose_name_plural = "Defect Categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name
