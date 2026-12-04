"""Configurable severity assessment and PASS/WARNING/FAIL decision engine."""

from __future__ import annotations

from dataclasses import dataclass

from ml_engine.detection.localizer import LocalizedDefect


@dataclass
class SeverityRules:
    low_max_area_pct: float = 1.5
    medium_max_area_pct: float = 5.0
    low_max_defects: int = 1
    medium_max_defects: int = 3
    pass_max_severity_score: float = 0.15
    warning_max_severity_score: float = 0.45
    min_confidence_threshold: float = 0.45


@dataclass
class SeverityAssessmentResult:
    severity_level: str  # NONE, LOW, MEDIUM, HIGH
    severity_score: float
    quality_status: str  # PASS, WARNING, FAIL
    explanation: str


class SeverityAssessmentEngine:
    """Computes explainable severity and fabric quality decisions using configurable thresholds."""

    def __init__(self, rules: SeverityRules | None = None) -> None:
        self.rules = rules or SeverityRules()

    def assess(
        self,
        predicted_category: str,
        is_defect_free: bool,
        confidence: float,
        detections: list[LocalizedDefect],
        total_area_pct: float,
        category_severity_weight: float = 1.0,
    ) -> SeverityAssessmentResult:
        if is_defect_free and not detections:
            return SeverityAssessmentResult(
                severity_level="NONE",
                severity_score=0.0,
                quality_status="PASS",
                explanation=(
                    f"Quality status PASS: Model classified the fabric as '{predicted_category}' "
                    f"with {confidence * 100:.1f}% confidence and 0 localized defect regions."
                ),
            )

        if is_defect_free and confidence >= 0.70 and total_area_pct < 0.25:
            return SeverityAssessmentResult(
                severity_level="NONE",
                severity_score=0.05,
                quality_status="PASS",
                explanation=(
                    f"Quality status PASS: Fabric classified as '{predicted_category}' ({confidence * 100:.1f}% confidence) "
                    f"with negligible surface variance ({total_area_pct:.2f}% area)."
                ),
            )

        defect_count = len(detections)
        max_region_area_pct = max((d.area_percentage for d in detections), default=total_area_pct)
        avg_det_conf = (
            sum(d.confidence for d in detections) / defect_count if defect_count > 0 else confidence
        )

        # Measurable normalized factors
        area_factor = min(1.0, total_area_pct / max(self.rules.medium_max_area_pct * 1.5, 0.1))
        count_factor = min(1.0, defect_count / max(self.rules.medium_max_defects + 1, 1))
        conf_factor = max(0.0, min(1.0, avg_det_conf))
        weight_factor = max(0.5, min(1.6, category_severity_weight))

        raw_score = (0.50 * area_factor + 0.25 * count_factor + 0.25 * conf_factor) * weight_factor
        severity_score = round(float(min(1.0, raw_score)), 4)

        # Determine LOW / MEDIUM / HIGH severity level
        if is_defect_free and defect_count == 0:
            severity_level = "NONE"
        elif (
            total_area_pct <= self.rules.low_max_area_pct
            and defect_count <= self.rules.low_max_defects
            and severity_score < self.rules.warning_max_severity_score
        ):
            severity_level = "LOW"
        elif (
            total_area_pct <= self.rules.medium_max_area_pct
            and defect_count <= self.rules.medium_max_defects
            and severity_score <= 0.75
        ):
            severity_level = "MEDIUM"
        else:
            severity_level = "HIGH"

        # Assign PASS / WARNING / FAIL quality outcome
        if confidence < self.rules.min_confidence_threshold and defect_count == 0:
            quality_status = "WARNING"
            reason = (
                f"Model confidence ({confidence * 100:.1f}%) is below configured threshold "
                f"({self.rules.min_confidence_threshold * 100:.0f}%), requiring manual verification."
            )
        elif severity_level == "HIGH" or severity_score > self.rules.warning_max_severity_score:
            quality_status = "FAIL"
            reason = (
                f"Detected '{predicted_category}' ({confidence * 100:.1f}% confidence) with {defect_count} "
                f"defect region(s) covering {total_area_pct:.2f}% of fabric area "
                f"(largest region {max_region_area_pct:.2f}%). Severity score {severity_score:.2f} exceeds "
                f"WARNING limit ({self.rules.warning_max_severity_score:.2f})."
            )
        elif severity_level in {"LOW", "MEDIUM"} or severity_score > self.rules.pass_max_severity_score:
            quality_status = "WARNING"
            reason = (
                f"Detected '{predicted_category}' ({confidence * 100:.1f}% confidence) across {defect_count} "
                f"region(s) ({total_area_pct:.2f}% affected area). Severity rated {severity_level} "
                f"(score {severity_score:.2f}), flagged for secondary inspector review."
            )
        else:
            quality_status = "PASS"
            reason = (
                f"Severity score ({severity_score:.2f}) and affected area ({total_area_pct:.2f}%) "
                f"remain within configured PASS threshold ({self.rules.pass_max_severity_score:.2f})."
            )

        return SeverityAssessmentResult(
            severity_level=severity_level,
            severity_score=severity_score,
            quality_status=quality_status,
            explanation=f"Quality status {quality_status}: {reason}",
        )
