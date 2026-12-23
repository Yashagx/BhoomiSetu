"""Phase 5B Verification & Critic persistence, caching, stale detection, review, and export service."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.critic.agent import VerificationCriticAgent
from core.contracts.verification import (
    CRITIC_AGENT_VERSION_5B,
    VERIFICATION_POLICY_VERSION_5B,
    VerificationRunInput,
    compute_verification_cache_key,
)
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.discrepancy_service import latest_reasoning_run
from core.db.models.discrepancy import DiscrepancyFinding
from core.db.models.intelligence import DocumentIntelligenceField, DocumentIntelligenceRun
from core.db.models.investigation import Document, InvestigationCase
from core.db.models.temporal import TemporalEvent
from core.db.models.verification import (
    FindingVerification,
    VerificationReviewHistory,
    VerificationRun,
)
from core.db.temporal_service import latest_temporal_run
from knowledge.graph.contracts import csv_safe


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_verification_run(run: VerificationRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "investigation_case_id": str(run.investigation_case_id),
        "agent_version": run.agent_version,
        "policy_version": run.policy_version,
        "method": run.method,
        "cache_key": run.cache_key,
        "cache_hit": run.cache_hit,
        "is_stale": run.is_stale,
        "status": run.status,
        "summary": dict(run.summary or {}),
        "duration_ms": float(run.duration_ms) if run.duration_ms is not None else None,
        "warnings": list(run.warnings or []),
        "created_at": run.created_at.isoformat(),
    }


def serialize_finding_verification(fv: FindingVerification) -> dict[str, Any]:
    return {
        "id": str(fv.id),
        "verification_run_id": str(fv.verification_run_id),
        "investigation_case_id": str(fv.investigation_case_id),
        "finding_id": fv.finding_id,
        "finding_fingerprint": fv.finding_fingerprint,
        "finding_revision": fv.finding_revision,
        "rule_id": fv.rule_id,
        "title": fv.title,
        "original_severity": fv.original_severity,
        "verdict": fv.verdict,
        "disposition": fv.disposition,
        "evidence_strength": fv.evidence_strength,
        "source_document_ids": list(fv.source_document_ids or []),
        "source_document_version_ids": list(fv.source_document_version_ids or []),
        "field_ids": list(fv.field_ids or []),
        "original_values": list(fv.original_values or []),
        "reconstructed_values": list(fv.reconstructed_values or []),
        "recalculated_measurements": dict(fv.recalculated_measurements or {}),
        "supporting_evidence": list(fv.supporting_evidence or []),
        "counter_evidence": list(fv.counter_evidence or []),
        "independent_source_count": fv.independent_source_count,
        "total_source_refs": fv.total_source_refs,
        "checks": list(fv.checks or []),
        "failed_checks": list(fv.failed_checks or []),
        "warnings": list(fv.warnings or []),
        "alternative_explanations": list(fv.alternative_explanations or []),
        "suggested_correction": fv.suggested_correction,
        "correction_attempts": list(fv.correction_attempts or []),
        "requires_human_review": fv.requires_human_review,
        "review_status": fv.review_status,
        "revision": fv.revision,
        "created_at": fv.created_at.isoformat(),
        "updated_at": fv.updated_at.isoformat(),
    }


def latest_verification_run(session: Session, case_id: uuid.UUID) -> VerificationRun | None:
    return session.execute(
        select(VerificationRun)
        .where(VerificationRun.investigation_case_id == case_id)
        .order_by(VerificationRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def run_case_verification(
    session: Session,
    *,
    case_id: uuid.UUID,
    method: str = "method_c_full_critic",
    force_reprocess: bool = False,
    request_id: str | None = None,
) -> tuple[VerificationRun, bool]:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")
    if method not in {"method_a_none", "method_b_citation_only", "method_c_full_critic"}:
        raise CaseServiceError(f"Unsupported verification method '{method}'.", status_code=422, error_code="INVALID_METHOD")

    # Gather docs, fields, findings, and temporal events
    docs = list(session.execute(select(Document).where(Document.investigation_case_id == case_id, Document.archived_at.is_(None))).scalars())
    docs_by_id: dict[str, dict[str, Any]] = {}
    fields_by_id: dict[str, dict[str, Any]] = {}
    doc_ver_ids: list[str] = []

    for d in docs:
        ir = session.execute(
            select(DocumentIntelligenceRun)
            .where(DocumentIntelligenceRun.document_id == d.id, DocumentIntelligenceRun.investigation_case_id == case_id)
            .order_by(DocumentIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        ver_id = str(ir.document_version_id) if ir else None
        if ver_id:
            doc_ver_ids.append(ver_id)
        docs_by_id[str(d.id)] = {
            "id": str(d.id),
            "case_id": str(d.investigation_case_id),
            "document_version_id": ver_id,
            "filename": d.original_filename,
        }
        if ir is not None:
            for f in session.execute(select(DocumentIntelligenceField).where(DocumentIntelligenceField.intelligence_run_id == ir.id)).scalars():
                fields_by_id[str(f.id)] = {
                    "id": str(f.id),
                    "raw_value": f.human_value or f.raw_value,
                    "supporting_text": f.supporting_text or "",
                    "evidence_match_status": f.evidence_match_status,
                }

    rr = latest_reasoning_run(session, case_id)
    findings_payload: list[dict[str, Any]] = []
    finding_revs: list[str] = []
    if rr is not None:
        for f in session.execute(select(DiscrepancyFinding).where(DiscrepancyFinding.reasoning_run_id == rr.id)).scalars():
            finding_revs.append(f"{f.id}:r{f.revision}")
            findings_payload.append(
                {
                    "id": str(f.id),
                    "fingerprint": f.fingerprint,
                    "revision": f.revision,
                    "rule_id": f.rule_id,
                    "title": f.title,
                    "description": f.description,
                    "severity": f.severity,
                    "evidence_strength": f.evidence_strength,
                    "identity_certainty": f.identity_certainty,
                    "eligibility_status": f.eligibility_status,
                    "source_document_ids": list(f.source_document_ids or []),
                    "source_document_version_ids": list(f.source_document_version_ids or []),
                    "field_ids": list(f.field_ids or []),
                    "original_values": list(f.original_values or []),
                    "normalized_values": list(f.normalized_values or []),
                    "units": list(f.units or []),
                    "comparison_calculation": dict(f.comparison_calculation or {}),
                    "supporting_evidence": list(f.supporting_evidence or []),
                    "alternative_explanations": list(f.alternative_explanations or []),
                }
            )

    tr = latest_temporal_run(session, case_id)
    temp_events: list[dict[str, Any]] = []
    if tr is not None:
        for e in session.execute(select(TemporalEvent).where(TemporalEvent.temporal_run_id == tr.id)).scalars():
            temp_events.append(
                {
                    "event_id": e.event_key,
                    "event_type": e.event_type,
                    "raw_date": e.raw_date,
                    "normalized_date": e.normalized_date,
                    "date_precision": e.date_precision,
                    "source_document_id": e.source_document_id,
                }
            )

    ck = compute_verification_cache_key(
        case_id=str(case_id),
        finding_revisions=finding_revs,
        doc_version_ids=doc_ver_ids,
        temporal_run_id=str(tr.id) if tr else None,
        policy_version=f"{VERIFICATION_POLICY_VERSION_5B}:{method}",
    )

    if not force_reprocess:
        existing = session.execute(
            select(VerificationRun)
            .where(
                VerificationRun.investigation_case_id == case_id,
                VerificationRun.cache_key == ck,
                VerificationRun.is_stale.is_(False),
                VerificationRun.status == "COMPLETED",
            )
            .order_by(VerificationRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if existing is not None:
            return existing, True

    critic = VerificationCriticAgent()
    result = critic.verify_findings(
        VerificationRunInput(investigation_case_id=case_id, method=method),  # type: ignore[arg-type]
        findings=findings_payload,
        docs_by_id=docs_by_id,
        fields_by_id=fields_by_id,
        temporal_events=temp_events,
    )

    for old in session.execute(select(VerificationRun).where(VerificationRun.investigation_case_id == case_id, VerificationRun.is_stale.is_(False))).scalars():
        old.is_stale = True

    vrun = VerificationRun(
        investigation_case_id=case_id,
        agent_version=CRITIC_AGENT_VERSION_5B,
        policy_version=VERIFICATION_POLICY_VERSION_5B,
        method=method,
        cache_key=ck,
        cache_hit=False,
        is_stale=False,
        status=result.status,
        summary=result.summary,
        duration_ms=Decimal(str(round(result.duration_ms, 3))),
        warnings=result.warnings,
    )
    session.add(vrun)
    session.flush()

    for fv in result.verifications:
        session.add(
            FindingVerification(
                verification_run_id=vrun.id,
                investigation_case_id=case_id,
                finding_id=fv.finding_id,
                finding_fingerprint=fv.finding_fingerprint,
                finding_revision=fv.finding_revision,
                rule_id=fv.rule_id,
                title=fv.title[:256],
                original_severity=fv.original_severity,
                verdict=fv.verdict,
                disposition=fv.disposition,
                evidence_strength=fv.evidence_strength,
                source_document_ids=fv.source_document_ids,
                source_document_version_ids=fv.source_document_version_ids,
                field_ids=fv.field_ids,
                original_values=fv.original_values,
                reconstructed_values=fv.reconstructed_values,
                recalculated_measurements=fv.recalculated_measurements,
                supporting_evidence=fv.supporting_evidence,
                counter_evidence=[c.model_dump() for c in fv.counter_evidence],
                independent_source_count=fv.independent_source_count,
                total_source_refs=fv.total_source_refs,
                checks=[c.model_dump() for c in fv.checks],
                failed_checks=fv.failed_checks,
                warnings=fv.warnings,
                alternative_explanations=fv.alternative_explanations,
                suggested_correction=fv.suggested_correction,
                correction_attempts=[ca.model_dump() for ca in fv.correction_attempts],
                requires_human_review=fv.requires_human_review,
            )
        )

    record_audit_event(
        session,
        case_id=case_id,
        event_type="verification_run_completed",
        resource_type="verification_run",
        resource_id=str(vrun.id),
        action="verification_run",
        request_id=request_id,
        metadata={"method": method, "examined": len(result.verifications), "withheld": result.summary.get("withheld_from_report", 0)},
    )
    session.flush()
    return vrun, False


_ACTION_TO_STATUS = {
    "ACKNOWLEDGE": "ACKNOWLEDGED",
    "ACCEPT_QUALIFICATION": "ACCEPTED_WITH_QUALIFICATION",
    "DISAGREE_CRITIC": "DISAGREED_WITH_CRITIC",
    "REQUEST_EVIDENCE": "NEEDS_EVIDENCE",
    "MARK_EXTRACTION_ISSUE": "EXTRACTION_ISSUE",
    "SEND_RE_EVALUATION": "RE_EVALUATION_REQUESTED",
    "REOPEN": "OPEN",
}


def review_finding_verification(
    session: Session,
    *,
    case_id: uuid.UUID,
    verification_id: uuid.UUID,
    action: str,
    expected_revision: int,
    comment: str | None = None,
    reviewer: str = "local_investigator",
    request_id: str | None = None,
) -> tuple[FindingVerification, VerificationReviewHistory]:
    fv = session.execute(
        select(FindingVerification).where(
            FindingVerification.id == verification_id,
            FindingVerification.investigation_case_id == case_id,
        )
    ).scalar_one_or_none()
    if fv is None:
        raise CaseServiceError("Finding verification not found.", status_code=404, error_code="VERIFICATION_NOT_FOUND")
    if action not in _ACTION_TO_STATUS:
        raise CaseServiceError(f"Unsupported review action '{action}'.", status_code=422, error_code="INVALID_ACTION")
    if fv.revision != expected_revision:
        raise CaseServiceError(f"Stale revision: expected {expected_revision}, current is {fv.revision}.", status_code=409, error_code="STALE_REVISION")

    prev = fv.review_status
    new_st = _ACTION_TO_STATUS[action]
    fv.review_status = new_st
    fv.revision += 1
    fv.updated_at = _utcnow()

    hist = VerificationReviewHistory(
        finding_verification_id=fv.id,
        investigation_case_id=case_id,
        action=action,
        previous_status=prev,
        new_status=new_st,
        comment=comment,
        reviewer=reviewer,
    )
    session.add(hist)
    record_audit_event(
        session,
        case_id=case_id,
        event_type="verification_reviewed",
        resource_type="finding_verification",
        resource_id=str(fv.id),
        action=action,
        request_id=request_id,
        metadata={"previous_status": prev, "new_status": new_st, "reviewer": reviewer},
    )
    session.flush()
    return fv, hist


def export_verifications_csv(rows: list[FindingVerification]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["finding_id", "rule_id", "title", "original_severity", "verdict", "disposition", "failed_checks", "counter_evidence_count", "review_status"])
    for r in rows:
        w.writerow(
            [
                csv_safe(r.finding_id),
                csv_safe(r.rule_id),
                csv_safe(r.title),
                csv_safe(r.original_severity),
                csv_safe(r.verdict),
                csv_safe(r.disposition),
                csv_safe(",".join(r.failed_checks or [])),
                len(r.counter_evidence or []),
                csv_safe(r.review_status),
            ]
        )
    return buf.getvalue()
