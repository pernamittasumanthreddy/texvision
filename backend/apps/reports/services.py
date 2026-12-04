"""PDF (ReportLab) and CSV report generation services."""

from __future__ import annotations

import csv
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.inspections.models import Inspection
from apps.reports.models import InspectionReport


def _ensure_reports_dir() -> Path:
    reports_dir = Path(settings.REPORTS_STORAGE_DIR)
    reports_dir.mkdir(parents=True, exist_ok=True)
    return reports_dir


def _build_csv_report(file_path: Path, inspections: list[Inspection]) -> dict:
    headers = [
        "Inspection ID",
        "Inspection Date (UTC)",
        "Batch ID",
        "Fabric Type",
        "Loom ID",
        "Predicted Defect Category",
        "Confidence Score (%)",
        "Defect Count",
        "Defect Area (%)",
        "Severity Level",
        "Severity Score",
        "Quality Status",
        "Model Version",
        "Inference Time (ms)",
        "Status Explanation",
    ]
    with open(file_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for ins in inspections:
            writer.writerow(
                [
                    ins.inspection_code,
                    ins.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    ins.batch_id,
                    ins.fabric_type,
                    ins.loom_id,
                    ins.predicted_category.name if ins.predicted_category else "Pending",
                    round(ins.confidence_score * 100.0, 2),
                    ins.defect_count,
                    round(ins.defect_area_percentage, 3),
                    ins.severity_level,
                    round(ins.severity_score, 4),
                    ins.quality_status,
                    f"{ins.model_version.name} ({ins.model_version.version_tag})" if ins.model_version else "N/A",
                    ins.inference_time_ms,
                    ins.status_explanation,
                ]
            )
    return {
        "total_records": len(inspections),
        "pass_count": sum(1 for i in inspections if i.quality_status == Inspection.STATUS_PASS),
        "warning_count": sum(1 for i in inspections if i.quality_status == Inspection.STATUS_WARNING),
        "fail_count": sum(1 for i in inspections if i.quality_status == Inspection.STATUS_FAIL),
    }


def _safe_rl_image(image_path: str | None, max_w: float = 3.1 * inch, max_h: float = 2.3 * inch):
    if not image_path or not Path(image_path).exists():
        return Paragraph("Image unavailable", getSampleStyleSheet()["Normal"])
    img = RLImage(image_path)
    iw, ih = img.imageWidth, img.imageHeight
    if iw > 0 and ih > 0:
        scale = min(max_w / iw, max_h / ih)
        img.drawWidth = iw * scale
        img.drawHeight = ih * scale
    return img


def _build_pdf_report(file_path: Path, title: str, inspections: list[Inspection]) -> dict:
    doc = SimpleDocTemplate(str(file_path), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TexTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#18181B"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "TexSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#52525B"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "TexH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#EA580C"),
        spaceBefore=12,
        spaceAfter=6,
    )

    elements = [
        Paragraph("TexVision AI — Quality Inspection Report", title_style),
        Paragraph(
            f"<b>{title}</b> | Generated {timezone.now().strftime('%Y-%m-%d %H:%M UTC')} | Records: {len(inspections)}",
            subtitle_style,
        ),
    ]

    pass_c = sum(1 for i in inspections if i.quality_status == Inspection.STATUS_PASS)
    warn_c = sum(1 for i in inspections if i.quality_status == Inspection.STATUS_WARNING)
    fail_c = sum(1 for i in inspections if i.quality_status == Inspection.STATUS_FAIL)

    for ins in inspections[:25]:
        elements.append(Paragraph(f"Inspection {ins.inspection_code} — {ins.quality_status}", h2_style))
        meta_rows = [
            ["Inspection Date", ins.created_at.strftime("%Y-%m-%d %H:%M UTC"), "Quality Status", ins.quality_status],
            [
                "Predicted Category",
                ins.predicted_category.name if ins.predicted_category else "Pending",
                "Confidence Score",
                f"{ins.confidence_score * 100:.1f}%",
            ],
            [
                "Severity Level",
                f"{ins.severity_level} (score {ins.severity_score:.2f})",
                "Defect Area %",
                f"{ins.defect_area_percentage:.2f}% ({ins.defect_count} regions)",
            ],
            [
                "Fabric / Batch",
                f"{ins.fabric_type} / {ins.batch_id or '-'}",
                "Model Version",
                f"{ins.model_version.name} {ins.model_version.version_tag}" if ins.model_version else "N/A",
            ],
        ]
        meta_table = Table(meta_rows, colWidths=[1.35 * inch, 2.2 * inch, 1.35 * inch, 2.2 * inch])
        meta_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F4F4F5")),
                    ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F4F4F5")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#18181B")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E4E4E7")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(meta_table)
        elements.append(Spacer(1, 8))

        if ins.status_explanation:
            elements.append(Paragraph(f"<b>Assessment Rationale:</b> {ins.status_explanation}", styles["Normal"]))
            elements.append(Spacer(1, 8))

        if len(inspections) <= 5:
            orig_path = ins.original_image.path if ins.original_image else None
            ann_path = ins.annotated_image.path if ins.annotated_image else None
            img_table = Table(
                [
                    [Paragraph("<b>Original Textile Image</b>", styles["Normal"]), Paragraph("<b>Annotated Defect Localization</b>", styles["Normal"])],
                    [_safe_rl_image(orig_path), _safe_rl_image(ann_path)],
                ],
                colWidths=[3.55 * inch, 3.55 * inch],
            )
            img_table.setStyle(
                TableStyle(
                    [
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E4E4E7")),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            elements.append(img_table)
            elements.append(Spacer(1, 10))

        dets = list(ins.detections.all())
        if dets:
            det_rows = [["#", "Defect Label", "Confidence", "BBox (x, y, w, h)", "Area (px)", "Area %"]]
            for idx, d in enumerate(dets, start=1):
                det_rows.append(
                    [
                        str(idx),
                        d.label,
                        f"{d.confidence * 100:.1f}%",
                        f"({d.bbox_x}, {d.bbox_y}, {d.bbox_width}, {d.bbox_height})",
                        str(d.area_px),
                        f"{d.area_percentage:.2f}%",
                    ]
                )
            det_table = Table(det_rows, colWidths=[0.4 * inch, 1.8 * inch, 0.9 * inch, 1.8 * inch, 0.9 * inch, 0.8 * inch])
            det_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181B")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E4E4E7")),
                        ("PADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            elements.append(det_table)
            elements.append(Spacer(1, 12))

    doc.build(elements)
    return {
        "total_records": len(inspections),
        "pass_count": pass_c,
        "warning_count": warn_c,
        "fail_count": fail_c,
    }


def generate_inspection_report(
    report_format: str,
    scope: str,
    user,
    title: str = "",
    inspection: Inspection | None = None,
    inspections: list[Inspection] | None = None,
) -> InspectionReport:
    """Create PDF or CSV report file on disk and persist InspectionReport metadata."""
    reports_dir = _ensure_reports_dir()
    items = [inspection] if (scope == InspectionReport.SCOPE_SINGLE and inspection is not None) else (inspections or [])
    if not items:
        raise ValueError("No inspections available to include in report.")

    report = InspectionReport(
        title=title or (f"Inspection {items[0].inspection_code}" if len(items) == 1 else "Batch Quality Inspection Summary"),
        report_format=report_format.upper(),
        scope=scope,
        inspection=items[0] if scope == InspectionReport.SCOPE_SINGLE else None,
        generated_by=user,
    )
    ext = "pdf" if report.report_format == InspectionReport.FORMAT_PDF else "csv"
    file_path = reports_dir / f"{report.report_code}.{ext}"

    if report.report_format == InspectionReport.FORMAT_PDF:
        stats = _build_pdf_report(file_path, report.title, items)
    else:
        stats = _build_csv_report(file_path, items)

    report.file_path = str(file_path)
    report.summary_stats = stats
    report.save()
    if scope == InspectionReport.SCOPE_BATCH:
        report.inspections.set(items)
    return report
