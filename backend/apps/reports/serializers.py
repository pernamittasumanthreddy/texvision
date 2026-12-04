"""Report serializers."""

from __future__ import annotations

from rest_framework import serializers

from apps.reports.models import InspectionReport


class InspectionReportSerializer(serializers.ModelSerializer):
    generated_by_username = serializers.CharField(source="generated_by.username", read_only=True, default="system")
    inspection_code = serializers.CharField(source="inspection.inspection_code", read_only=True, default="")
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = InspectionReport
        fields = [
            "id",
            "report_code",
            "title",
            "report_format",
            "scope",
            "inspection",
            "inspection_code",
            "file_path",
            "download_url",
            "summary_stats",
            "generated_by_username",
            "created_at",
        ]

    def get_download_url(self, obj: InspectionReport) -> str:
        request = self.context.get("request")
        rel = f"/api/reports/{obj.id}/download/"
        return request.build_absolute_uri(rel) if request else rel


class GenerateReportRequestSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=180, required=False, allow_blank=True)
    report_format = serializers.ChoiceField(choices=["PDF", "CSV"], default="PDF")
    scope = serializers.ChoiceField(choices=["SINGLE", "BATCH"], default="SINGLE")
    inspection_id = serializers.IntegerField(required=False, allow_null=True)
    quality_status = serializers.CharField(required=False, allow_blank=True)
    limit = serializers.IntegerField(min_value=1, max_value=500, default=50)
