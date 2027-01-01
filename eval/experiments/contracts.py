"""Typed contracts for comparative benchmarking, ablation, contributions, and error taxonomy."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ExperimentStatus = Literal["PENDING", "RUNNING", "COMPLETED", "CANCELLED", "FAILED", "PARTIAL"]
MetricAvailability = Literal["COMPUTED", "AWAITING_REFERENCE_DATA", "INSUFFICIENT_REFERENCE_COVERAGE", "NOT_APPLICABLE"]

ERROR_TAXONOMY: tuple[str, ...] = (
    "OCR_CHARACTER_ERROR",
    "OCR_NUMERIC_ERROR",
    "OCR_SCRIPT_ERROR",
    "DOCUMENT_CLASSIFICATION_ERROR",
    "MISSING_EXTRACTION",
    "SPURIOUS_EXTRACTION",
    "WRONG_SEMANTIC_ROLE",
    "UNIT_NORMALIZATION_ERROR",
    "IDENTITY_FALSE_MERGE",
    "IDENTITY_MISSED_MATCH",
    "PARCEL_ANCHOR_MISSING",
    "UNSUPPORTED_RELATIONSHIP",
    "INVALID_COMPARISON",
    "TEMPORAL_ORDER_ERROR",
    "CITATION_MISMATCH",
    "MODEL_JSON_FAILURE",
    "MODEL_TRUNCATION",
    "MODEL_TIMEOUT",
    "INSUFFICIENT_EVIDENCE",
    "REPORT_QUALIFICATION_MISSING",
    "EXECUTION_FAILURE",
)


class MethodSpec(BaseModel):
    method_id: str
    name: str
    family: Literal["baseline", "progressive", "full_framework"]
    description: str
    requires_llm: bool = False
    enabled_components: list[str] = Field(default_factory=list)
    disabled_components: list[str] = Field(default_factory=list)
    supported_tasks: list[str] = Field(default_factory=list)
    availability_note: str | None = None


class AblationSpec(BaseModel):
    ablation_id: str
    name: str
    reference_method_id: str = "M8"
    removed_component: str
    description: str
    enabled_components: list[str] = Field(default_factory=list)
    disabled_components: list[str] = Field(default_factory=list)
    dependency_impacts: list[str] = Field(default_factory=list)
    valid: bool = True


class ExperimentConfiguration(BaseModel):
    configuration_id: str
    dataset_version: str = "1.0.0"
    dataset_partition: str = "exposed_development_diagnostic"
    eligible_cases: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    document_hashes: dict[str, str] = Field(default_factory=dict)
    ocr_input_fingerprint: str = ""
    method_ids: list[str] = Field(default_factory=list)
    ablation_ids: list[str] = Field(default_factory=list)
    execution_mode: Literal["deterministic_only", "hybrid_with_local_llm", "controlled_fixture"] = "deterministic_only"
    cache_policy: Literal["use_cache", "fresh_no_cache"] = "use_cache"
    reference_release: str | None = None
    model_name: str | None = None
    model_checksum: str | None = None
    prompt_version: str = "v1.0"
    schema_version: str = "v1.0"
    agent_versions: dict[str, str] = Field(default_factory=dict)
    rule_version: str = "phase6a4-v1"
    sampling_settings: dict[str, Any] = Field(default_factory=lambda: {"temperature": 0.0, "seed": 42})
    context_window: int = 1024
    input_token_budget: int = 600
    output_token_budget: int = 384
    retry_limit: int = 1
    timeout_seconds: float = 45.0
    source_revision: str = ""
    working_tree_dirty: bool = False
    config_hash: str = ""


class ErrorRecord(BaseModel):
    category: str
    requires_ground_truth: bool = False
    state: str | None = None
    language: str | None = None
    document_id: str | None = None
    document_type: str | None = None
    agent: str
    method_id: str
    field_name: str | None = None
    severity: Literal["low", "medium", "high"] = "medium"
    detail: str
    root_cause: str | None = None


class AgentContributionRecord(BaseModel):
    source_stage: str
    method_id: str
    case_code: str
    document_id: str | None = None
    category: str
    affected_item: str
    previous_value: str | None = None
    updated_value: str | None = None
    responsible_rule: str
    supporting_evidence: str | None = None
    explanation: str
    overhead_ms: float = 0.0


class ExperimentMethodResult(BaseModel):
    method_id: str
    method_name: str
    is_ablation: bool = False
    removed_component: str | None = None
    status: ExperimentStatus = "COMPLETED"
    input_documents: int = 0
    processed_documents: int = 0
    failed_documents: int = 0
    cases_covered: int = 0
    input_coverage_ratio: float = 0.0
    requires_llm: bool = False
    llm_fallback_used: bool = False
    latency_ms: float = 0.0
    per_doc_latencies_ms: list[float] = Field(default_factory=list)
    token_usage: dict[str, int | None] = Field(default_factory=lambda: {"prompt_tokens": None, "completion_tokens": None, "total_tokens": None})
    metrics: dict[str, Any] = Field(default_factory=dict)
    reference_metrics_status: MetricAvailability = "AWAITING_REFERENCE_DATA"
    reference_metrics: dict[str, Any] = Field(default_factory=dict)
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)
    errors: list[ErrorRecord] = Field(default_factory=list)
    contributions: list[AgentContributionRecord] = Field(default_factory=list)
    raw_outputs_summary: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
