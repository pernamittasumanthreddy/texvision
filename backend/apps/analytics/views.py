"""REST API views for production quality analytics, defect breakdowns, and trends."""

from __future__ import annotations

from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.inspections.models import Inspection
from apps.inspections.serializers import InspectionListSerializer
from apps.ml_models.models import ModelVersion


def _completed_qs():
    return Inspection.objects.select_related("predicted_category", "model_version", "inspector")


class DashboardAnalyticsView(APIView):
    """GET /api/analytics/dashboard/ - Aggregate KPIs, distributions, trends, and recent inspections."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = _completed_qs()
        total = qs.count()
        defect_free = qs.filter(predicted_category__is_defect_free=True).count()
        pending = qs.filter(processing_status=Inspection.PROC_PENDING).count()
        defective = qs.filter(
            processing_status=Inspection.PROC_COMPLETED,
            predicted_category__is_defect_free=False,
        ).count()

        pass_count = qs.filter(quality_status=Inspection.STATUS_PASS).count()
        warning_count = qs.filter(quality_status=Inspection.STATUS_WARNING).count()
        fail_count = qs.filter(quality_status=Inspection.STATUS_FAIL).count()

        completed_total = defective + defect_free
        detection_rate = round((defective / completed_total) * 100.0, 2) if completed_total > 0 else 0.0
        pass_rate = round((pass_count / completed_total) * 100.0, 2) if completed_total > 0 else 0.0

        agg = qs.filter(processing_status=Inspection.PROC_COMPLETED).aggregate(
            avg_inf=Avg("inference_time_ms"),
            avg_conf=Avg("confidence_score"),
            avg_area=Avg("defect_area_percentage"),
        )

        cat_rows = (
            qs.filter(predicted_category__isnull=False)
            .values("predicted_category__name", "predicted_category__color_hex", "predicted_category__is_defect_free")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
        category_distribution = [
            {
                "name": row["predicted_category__name"],
                "count": row["count"],
                "color": row["predicted_category__color_hex"] or "#EA580C",
                "is_defect_free": row["predicted_category__is_defect_free"],
            }
            for row in cat_rows
        ]

        sev_rows = qs.values("severity_level").annotate(count=Count("id"))
        sev_map = {r["severity_level"]: r["count"] for r in sev_rows}
        severity_distribution = [
            {"severity": level, "count": sev_map.get(level, 0)}
            for level in ["NONE", "LOW", "MEDIUM", "HIGH"]
        ]

        since = timezone.now() - timedelta(days=30)
        trend_rows = (
            qs.filter(created_at__gte=since)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(
                total=Count("id"),
                defective=Count("id", filter=Q(predicted_category__is_defect_free=False)),
                defect_free=Count("id", filter=Q(predicted_category__is_defect_free=True)),
                pass_count=Count("id", filter=Q(quality_status=Inspection.STATUS_PASS)),
                warning_count=Count("id", filter=Q(quality_status=Inspection.STATUS_WARNING)),
                fail_count=Count("id", filter=Q(quality_status=Inspection.STATUS_FAIL)),
            )
            .order_by("day")
        )
        daily_trends = [
            {
                "date": row["day"].isoformat() if row["day"] else "",
                "total": row["total"],
                "defective": row["defective"],
                "defect_free": row["defect_free"],
                "pass_count": row["pass_count"],
                "warning_count": row["warning_count"],
                "fail_count": row["fail_count"],
            }
            for row in trend_rows
        ]

        active_mv = (
            ModelVersion.objects.filter(
                is_active=True,
                status=ModelVersion.STATUS_TRAINED,
                architecture__in=[
                    ModelVersion.ARCH_RESNET50,
                    ModelVersion.ARCH_EFFICIENTNET_B0,
                    ModelVersion.ARCH_CNN,
                ],
            )
            .order_by("-created_at")
            .first()
        )
        active_model_payload = (
            {
                "id": active_mv.id,
                "name": active_mv.name,
                "architecture": active_mv.architecture,
                "version_tag": active_mv.version_tag,
                "accuracy": active_mv.accuracy,
                "f1_score": active_mv.f1_score,
            }
            if active_mv
            else None
        )

        recent = qs[:8]
        return Response(
            {
                "summary": {
                    "total_inspections": total,
                    "defective_images": defective,
                    "defect_free_images": defect_free,
                    "pending_images": pending,
                    "defect_detection_rate_pct": detection_rate,
                    "pass_count": pass_count,
                    "warning_count": warning_count,
                    "fail_count": fail_count,
                    "pass_rate_pct": pass_rate,
                    "avg_inference_ms": round(float(agg["avg_inf"] or 0.0), 2),
                    "avg_confidence_pct": round(float((agg["avg_conf"] or 0.0) * 100.0), 1),
                    "avg_defect_area_pct": round(float(agg["avg_area"] or 0.0), 2),
                },
                "category_distribution": category_distribution,
                "severity_distribution": severity_distribution,
                "daily_trends": daily_trends,
                "recent_inspections": InspectionListSerializer(recent, many=True, context={"request": request}).data,
                "active_model": active_model_payload,
            }
        )


class DefectAnalyticsView(APIView):
    """GET /api/analytics/defects/ - Defect frequency, confidence, and area breakdown by category."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = _completed_qs().filter(predicted_category__isnull=False)
        rows = (
            qs.values(
                "predicted_category__id",
                "predicted_category__name",
                "predicted_category__color_hex",
                "predicted_category__is_defect_free",
            )
            .annotate(
                count=Count("id"),
                avg_confidence=Avg("confidence_score"),
                avg_area_pct=Avg("defect_area_percentage"),
                high_severity_count=Count("id", filter=Q(severity_level=Inspection.SEV_HIGH)),
                fail_count=Count("id", filter=Q(quality_status=Inspection.STATUS_FAIL)),
            )
            .order_by("-count")
        )
        categories = [
            {
                "category_id": r["predicted_category__id"],
                "name": r["predicted_category__name"],
                "color": r["predicted_category__color_hex"] or "#EA580C",
                "is_defect_free": r["predicted_category__is_defect_free"],
                "count": r["count"],
                "avg_confidence_pct": round(float((r["avg_confidence"] or 0.0) * 100.0), 1),
                "avg_area_pct": round(float(r["avg_area_pct"] or 0.0), 2),
                "high_severity_count": r["high_severity_count"],
                "fail_count": r["fail_count"],
            }
            for r in rows
        ]

        sev_rows = (
            qs.values("severity_level")
            .annotate(count=Count("id"), avg_area_pct=Avg("defect_area_percentage"))
            .order_by("severity_level")
        )
        severity_breakdown = [
            {
                "severity": r["severity_level"],
                "count": r["count"],
                "avg_area_pct": round(float(r["avg_area_pct"] or 0.0), 2),
            }
            for r in sev_rows
        ]
        return Response({"categories": categories, "severity_breakdown": severity_breakdown})


class TrendAnalyticsView(APIView):
    """GET /api/analytics/trends/ - Daily and monthly fabric quality & pass/fail trends."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        days = int(request.query_params.get("days", 30))
        since = timezone.now() - timedelta(days=days)
        qs = _completed_qs()

        daily_rows = (
            qs.filter(created_at__gte=since)
            .annotate(period=TruncDate("created_at"))
            .values("period")
            .annotate(
                total=Count("id"),
                defective=Count("id", filter=Q(predicted_category__is_defect_free=False)),
                defect_free=Count("id", filter=Q(predicted_category__is_defect_free=True)),
                pass_count=Count("id", filter=Q(quality_status=Inspection.STATUS_PASS)),
                warning_count=Count("id", filter=Q(quality_status=Inspection.STATUS_WARNING)),
                fail_count=Count("id", filter=Q(quality_status=Inspection.STATUS_FAIL)),
                avg_defect_area_pct=Avg("defect_area_percentage"),
            )
            .order_by("period")
        )
        daily = [
            {
                "date": r["period"].isoformat() if r["period"] else "",
                "total": r["total"],
                "defective": r["defective"],
                "defect_free": r["defect_free"],
                "pass_count": r["pass_count"],
                "warning_count": r["warning_count"],
                "fail_count": r["fail_count"],
                "pass_rate_pct": round((r["pass_count"] / r["total"]) * 100.0, 1) if r["total"] else 0.0,
                "avg_defect_area_pct": round(float(r["avg_defect_area_pct"] or 0.0), 2),
            }
            for r in daily_rows
        ]

        monthly_rows = (
            qs.annotate(period=TruncMonth("created_at"))
            .values("period")
            .annotate(
                total=Count("id"),
                pass_count=Count("id", filter=Q(quality_status=Inspection.STATUS_PASS)),
                warning_count=Count("id", filter=Q(quality_status=Inspection.STATUS_WARNING)),
                fail_count=Count("id", filter=Q(quality_status=Inspection.STATUS_FAIL)),
                defective=Count("id", filter=Q(predicted_category__is_defect_free=False)),
            )
            .order_by("period")
        )
        monthly = [
            {
                "month": r["period"].strftime("%Y-%m") if r["period"] else "",
                "total": r["total"],
                "pass_count": r["pass_count"],
                "warning_count": r["warning_count"],
                "fail_count": r["fail_count"],
                "defective": r["defective"],
            }
            for r in monthly_rows
        ]

        total = qs.count()
        pass_fail_ratio = {
            "pass": qs.filter(quality_status=Inspection.STATUS_PASS).count(),
            "warning": qs.filter(quality_status=Inspection.STATUS_WARNING).count(),
            "fail": qs.filter(quality_status=Inspection.STATUS_FAIL).count(),
            "total": total,
        }
        return Response({"daily": daily, "monthly": monthly, "pass_fail_ratio": pass_fail_ratio})


class LoomFabricAnalyticsView(APIView):
    """GET /api/analytics/looms/ - Quality rates and defect area grouped by loom and fabric type."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = _completed_qs()

        def _aggregate_group(field_name: str, fallback_label: str) -> list[dict]:
            rows = (
                qs.values(field_name)
                .annotate(
                    total=Count("id"),
                    pass_count=Count("id", filter=Q(quality_status=Inspection.STATUS_PASS)),
                    warning_count=Count("id", filter=Q(quality_status=Inspection.STATUS_WARNING)),
                    fail_count=Count("id", filter=Q(quality_status=Inspection.STATUS_FAIL)),
                    avg_defect_area_pct=Avg("defect_area_percentage"),
                )
                .order_by("-total")
            )
            return [
                {
                    "name": row[field_name] or fallback_label,
                    "total": row["total"],
                    "pass_count": row["pass_count"],
                    "warning_count": row["warning_count"],
                    "fail_count": row["fail_count"],
                    "pass_rate_pct": round((row["pass_count"] / row["total"]) * 100.0, 1) if row["total"] else 0.0,
                    "avg_defect_area_pct": round(float(row["avg_defect_area_pct"] or 0.0), 2),
                }
                for row in rows
            ]

        return Response(
            {
                "looms": _aggregate_group("loom_id", "Unassigned Loom"),
                "fabrics": _aggregate_group("fabric_type", "Unspecified Fabric"),
            }
        )
