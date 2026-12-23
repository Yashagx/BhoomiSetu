"""Phase 5B typed Pydantic contracts for Independent Verification & Critic Agent (V01–V10).

Strictly decision support. Never establishes legal ownership, fraud, forgery, or criminal liability.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

CRITIC_AGENT_VERSION_5B = "verification_critic_agent_v1.0.0"
VERIFICATION_POLICY_VERSION_5B = "verdict_policy_v1.0.0"

CheckStatus = Literal["PASS", "FAIL", "WARNING", "UNKNOWN", "NOT_APPLICABLE", "ERROR"]

VerificationVerdict = Literal[
    "SUPPORTED",
    "SUPPORTED_WITH_QUALIFICATIONS",
    "INSUFFICIENT_EVIDENCE",
    "CONTRADICTED_BY_EVIDENCE",
    "NON_COMPARABLE",
    "TEMPORALLY_CONTEXTUALIZED",
    "EXTRACTION_UNCERTAINTY",
    "STALE_SOURCE",
    "REQUIRES_HUMAN_REVIEW",
    "VERIFICATION_ERROR",
]

RecommendedDisposition = Literal[
    "RETAIN_REPORT_READY",
    "RETAIN_WITH_QUALIFICATIONS",
    "RE_EVALUATE_TECHNICAL",
    "ESCALATE_HUMAN_REVIEW",
    "WITHHOLD_FROM_REPORT",
]

CHECK_DEFINITIONS: dict[str, str] = {
    "V01": "Source Existence Verification",
    "V02": "Citation and Provenance Verification",
    "V03": "Extraction Reliability Verification",
    "V04": "Entity Identity Verification",
    "V05": "Semantic Comparability Verification",
    "V06": "Numerical and Unit Verification",
    "V07": "Temporal Verification",
    "V08": "Counter-Evidence Verification",
    "V09": "Evidence Independence Verification",
    "V10": "Conclusion and Language Verification",
}


class VerificationCheckResult(BaseModel):
    check_code: str
    check_name: str
    status: CheckStatus
    explanation: str
    critical: bool = False
    evidence_refs: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class CounterEvidenceItem(BaseModel):
    source_document_id: str
    evidence_kind: str
    summary: str
    raw_value: str | None = None
    event_date: str | None = None
    relationship: str = "CONTEXTUALIZES"


class CorrectionAttemptRecord(BaseModel):
    attempt_id: str
    finding_id: str
    finding_fingerprint: str
    action: str
    reason: str
    agent_responsible: str
    original_value: Any = None
    revised_value: Any = None
    outcome: Literal["APPLIED", "ESCALATED_HUMAN", "SKIPPED_BUDGET", "FAILED"]
    reverified_verdict: VerificationVerdict | None = None


class FindingVerificationRecord(BaseModel):
    verification_id: str
    finding_id: str
    finding_fingerprint: str
    finding_revision: int = 1
    rule_id: str
    title: str
    original_severity: str
    verdict: VerificationVerdict
    disposition: RecommendedDisposition
    evidence_strength: str = "MODERATE"
    source_document_ids: list[str] = Field(default_factory=list)
    source_document_version_ids: list[str] = Field(default_factory=list)
    field_ids: list[str] = Field(default_factory=list)
    original_values: list[str] = Field(default_factory=list)
    reconstructed_values: list[str] = Field(default_factory=list)
    recalculated_measurements: dict[str, Any] = Field(default_factory=dict)
    supporting_evidence: list[dict[str, Any]] = Field(default_factory=list)
    counter_evidence: list[CounterEvidenceItem] = Field(default_factory=list)
    independent_source_count: int = 0
    total_source_refs: int = 0
    checks: list[VerificationCheckResult] = Field(default_factory=list)
    failed_checks: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    alternative_explanations: list[str] = Field(default_factory=list)
    suggested_correction: str | None = None
    correction_attempts: list[CorrectionAttemptRecord] = Field(default_factory=list)
    requires_human_review: bool = False
    policy_version: str = VERIFICATION_POLICY_VERSION_5B
    shared_upstream_dependencies: list[str] = Field(default_factory=list)


class VerificationRunInput(BaseModel):
    investigation_case_id: UUID | None = None
    policy_version: str = VERIFICATION_POLICY_VERSION_5B
    max_correction_budget: int = 5
    method: Literal["method_a_none", "method_b_citation_only", "method_c_full_critic"] = "method_c_full_critic"


class VerificationRunResult(BaseModel):
    agent_version: str = CRITIC_AGENT_VERSION_5B
    policy_version: str = VERIFICATION_POLICY_VERSION_5B
    method: str = "method_c_full_critic"
    status: Literal["COMPLETED", "PARTIAL", "FAILED"] = "COMPLETED"
    verifications: list[FindingVerificationRecord] = Field(default_factory=list)
    correction_attempts: list[CorrectionAttemptRecord] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


def compute_verification_cache_key(
    *,
    case_id: str,
    finding_revisions: list[str],
    doc_version_ids: list[str],
    temporal_run_id: str | None = None,
    policy_version: str = VERIFICATION_POLICY_VERSION_5B,
    agent_version: str = CRITIC_AGENT_VERSION_5B,
) -> str:
    payload = {
        "case_id": case_id,
        "findings": sorted(finding_revisions),
        "doc_vers": sorted(doc_version_ids),
        "temporal_run_id": temporal_run_id or "",
        "policy": policy_version,
        "agent": agent_version,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
