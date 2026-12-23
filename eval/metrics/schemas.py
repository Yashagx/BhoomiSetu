"""Evaluation metrics framework schemas (no fabricated scores)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BenchmarkMetricSpec(BaseModel):
    metric_id: str
    category: str
    name: str
    range_desc: str
    status: str = "planned_phase_6a"
    measured_value: float | None = None


PHASE_6A_METRIC_SPECS: list[BenchmarkMetricSpec] = [
    BenchmarkMetricSpec(metric_id="ocr_cer", category="OCR", name="Character Error Rate (CER)", range_desc="0.0 (best) – 1.0+"),
    BenchmarkMetricSpec(metric_id="ocr_wer", category="OCR", name="Word Error Rate (WER)", range_desc="0.0 (best) – 1.0+"),
    BenchmarkMetricSpec(metric_id="field_em", category="Extraction", name="Field Exact Match", range_desc="0.0 – 1.0"),
    BenchmarkMetricSpec(metric_id="field_norm_em", category="Extraction", name="Normalized Field Match", range_desc="0.0 – 1.0"),
    BenchmarkMetricSpec(metric_id="entity_f1", category="Entity", name="Entity Matching P/R/F1", range_desc="0.0 – 1.0"),
    BenchmarkMetricSpec(metric_id="disc_f1", category="Discrepancy", name="Discrepancy Detection P/R/F1", range_desc="0.0 – 1.0"),
    BenchmarkMetricSpec(metric_id="cite_correct", category="Evidence", name="Citation Correctness", range_desc="0.0 – 1.0"),
    BenchmarkMetricSpec(metric_id="ev_coverage", category="Evidence", name="Evidence Coverage", range_desc="0.0 – 1.0"),
    BenchmarkMetricSpec(metric_id="unsupported_rate", category="Evidence", name="Unsupported Claim Rate", range_desc="0.0 (best) – 1.0"),
]


class EvaluationReportPlaceholder(BaseModel):
    dataset_version: str = "1.0.0"
    measured: bool = False
    note: str = "No model evaluation executed in Phase 1B. All metrics remain null until Phase 6A."
    metrics: list[BenchmarkMetricSpec] = Field(default_factory=lambda: list(PHASE_6A_METRIC_SPECS))
