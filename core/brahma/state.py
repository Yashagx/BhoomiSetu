"""Lightweight serializable LangGraph shared investigation state (no large blobs or secrets)."""

from __future__ import annotations

from typing import Any, TypedDict


class BrahmaState(TypedDict, total=False):
    investigation_case_id: str
    workflow_run_id: str
    workflow_version: str
    case_revision: int
    execution_mode: str
    research_mode: bool

    selected_document_ids: list[str]
    selected_document_version_ids: list[str]
    eligible_document_ids: list[str]
    skipped_document_reasons: dict[str, str]

    current_node: str
    completed_nodes: list[str]
    reused_nodes: list[str]
    failed_nodes: list[str]
    skipped_nodes: list[str]
    pending_nodes: list[str]

    stage_fingerprints: dict[str, str]
    stage_statuses: dict[str, str]
    stage_outputs: dict[str, dict[str, Any]]
    stage_timings_ms: dict[str, float]
    stage_cache_decisions: dict[str, str]
    stage_methods: dict[str, str]
    retry_counts: dict[str, int]

    ocr_run_ids: dict[str, str]
    intelligence_run_ids: dict[str, str]
    entity_run_id: str | None
    graph_fingerprint: str | None
    reasoning_run_id: str | None
    temporal_run_id: str | None
    verification_run_id: str | None
    report_id: str | None

    warnings: list[str]
    errors: list[dict[str, Any]]
    review_queue_count: int
    has_usable_dates: bool
    has_entity_anchors: bool
    llm_available: bool
    llm_fallback_used: bool

    pause_requested: bool
    cancel_requested: bool
    resume_from_stage: str | None

    started_at: str
    completed_at: str | None
    final_status: str
    blocked_reason: str | None
    result_summary: dict[str, Any]
    aws_cost_usd: str
