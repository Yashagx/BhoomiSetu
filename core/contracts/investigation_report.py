"""Phase 5C typed Pydantic contracts for Evidence-Grounded Investigation Reports & Report Intelligence.

Strictly decision support. Never declares legal ownership, fraud, forgery, or criminal liability.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, Field

REPORT_AGENT_VERSION_5C = "investigation_report_agent_v1.0.0"
REPORT_SCHEMA_VERSION_5C = "investigation_report_schema_v1.0.0"
REPORT_ELIGIBILITY_POLICY_VERSION_5C = "report_eligibility_v1.0.0"

CitationCategory = Literal["SRC", "FLD", "ENT", "REL", "EVT", "FND", "VER", "HUM", "CAL", "RUN"]

ReportStatus = Literal["DRAFT", "PARTIAL", "VERIFIED_BRIEF", "STALE", "SUPERSEDED"]

ActionPriority = Literal[
    "HIGH PRIORITY REVIEW",
    "STANDARD REVIEW",
    "INFORMATION REQUIRED",
    "DATA QUALITY REVIEW",
    "INFORMATIONAL",
]


class ReportCitation(BaseModel):
    citation_id: str
    category: CitationCategory
    document_id: str | None = None
    document_version_id: str | None = None
    page_number: int | None = None
    field_id: str | None = None
    finding_id: str | None = None
    label: str
    excerpt: str = ""
    source_link: str | None = None
    is_valid: bool = True
    validation_note: str | None = None


class ReportStatement(BaseModel):
    statement_id: str
    text: str
    requires_evidence: bool = True
    citation_ids: list[str] = Field(default_factory=list)
    epistemic_label: Literal[
        "RECORDED_FACT",
        "SYSTEM_INFERENCE",
        "QUALIFIED_OBSERVATION",
        "MISSING_INFORMATION",
        "LIMITATION",
    ] = "RECORDED_FACT"


class ReportSection(BaseModel):
    section_key: str
    section_number: int
    title: str
    summary: str
    statements: list[ReportStatement] = Field(default_factory=list)
    items: list[dict[str, Any]] = Field(default_factory=list)


class ReportActionItem(BaseModel):
    action_id: str
    priority: ActionPriority
    title: str
    rationale: str
    linked_finding_ids: list[str] = Field(default_factory=list)
    linked_document_ids: list[str] = Field(default_factory=list)
    source_link: str = "/discrepancies"
    status: str = "OPEN"


class ClaimLineageRecord(BaseModel):
    claim_id: str
    statement: str
    stages: list[dict[str, str]] = Field(default_factory=list)


class CitationValidationSummary(BaseModel):
    statements_total: int = 0
    statements_requiring_evidence: int = 0
    statements_with_valid_citations: int = 0
    broken_citations: int = 0
    cross_case_references: int = 0
    unsupported_substantive_statements: int = 0
    citation_coverage: float | None = None
    citation_referential_integrity: float | None = None
    unsupported_statement_rate: float | None = None


class InvestigationReportPayload(BaseModel):
    schema_version: str = REPORT_SCHEMA_VERSION_5C
    eligibility_policy_version: str = REPORT_ELIGIBILITY_POLICY_VERSION_5C
    agent_version: str = REPORT_AGENT_VERSION_5C
    status: ReportStatus = "VERIFIED_BRIEF"
    case_number: str = ""
    case_title: str = ""
    state: str = ""
    district: str = ""
    research_mode: bool = False
    executive_summary: dict[str, Any] = Field(default_factory=dict)
    sections: list[ReportSection] = Field(default_factory=list)
    citations: list[ReportCitation] = Field(default_factory=list)
    lineage: list[ClaimLineageRecord] = Field(default_factory=list)
    actions: list[ReportActionItem] = Field(default_factory=list)
    citation_validation: CitationValidationSummary = Field(default_factory=CitationValidationSummary)
    technical_audit: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = (
        "Decision-support brief generated strictly from available records. "
        "Does not establish legal ownership, title validity, fraud, forgery, or compensation entitlement."
    )


def compute_report_content_hash(payload: dict[str, Any]) -> str:
    """Canonical SHA-256 hash over semantic report content (excludes volatile timestamps)."""
    canonical = {
        k: v
        for k, v in payload.items()
        if k not in {"generated_at", "created_at", "updated_at", "report_id", "content_hash"}
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_report_input_fingerprint(
    *,
    case_id: str,
    doc_version_ids: list[str],
    intel_run_ids: list[str],
    entity_run_id: str | None,
    reasoning_run_id: str | None,
    temporal_run_id: str | None,
    verification_run_id: str | None,
    policy_version: str = REPORT_ELIGIBILITY_POLICY_VERSION_5C,
) -> str:
    raw = json.dumps(
        {
            "case_id": case_id,
            "docs": sorted(doc_version_ids),
            "intel": sorted(intel_run_ids),
            "entity": entity_run_id or "",
            "reasoning": reasoning_run_id or "",
            "temporal": temporal_run_id or "",
            "verification": verification_run_id or "",
            "policy": policy_version,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
