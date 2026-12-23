"""Phase 4C Cross-Document Reasoning persistence, caching, stale detection, review, and export service."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agents.reasoning.agent import CrossDocumentReasoningAgent
from core.contracts.discrepancy import (
    REASONING_AGENT_VERSION_4C,
    RULE_REGISTRY_VERSION_4C,
    ReasoningRunInput,
    compute_reasoning_cache_key,
)
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.entity_service import latest_entity_run
from core.db.models.discrepancy import DiscrepancyFinding, FindingReviewHistory, ReasoningRun
from core.db.models.intelligence import DocumentIntelligenceField, DocumentIntelligenceRun
from core.db.models.investigation import Document, InvestigationCase
from knowledge.graph.contracts import csv_safe


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_run(run: ReasoningRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "investigation_case_id": str(run.investigation_case_id),
        "agent_version": run.agent_version,
        "rule_registry_version": run.rule_registry_version,
        "cache_key": run.cache_key,
        "cache_hit": run.cache_hit,
        "is_stale": run.is_stale,
        "status": run.status,
        "summary": dict(run.summary or {}),
        "duration_ms": float(run.duration_ms) if run.duration_ms is not None else None,
        "warnings": list(run.warnings or []),
        "created_at": run.created_at.isoformat(),
    }


def serialize_finding(f: DiscrepancyFinding) -> dict[str, Any]:
    return {
        "id": str(f.id),
        "reasoning_run_id": str(f.reasoning_run_id),
        "investigation_case_id": str(f.investigation_case_id),
        "fingerprint": f.fingerprint,
        "rule_id": f.rule_id,
        "rule_version": f.rule_version,
        "category": f.category,
        "title": f.title,
        "description": f.description,
        "classification": f.classification,
        "severity": f.severity,
        "evidence_strength": f.evidence_strength,
        "identity_certainty": f.identity_certainty,
        "source_document_ids": list(f.source_document_ids or []),
        "source_document_version_ids": list(f.source_document_version_ids or []),
        "field_ids": list(f.field_ids or []),
        "original_values": list(f.original_values or []),
        "normalized_values": list(f.normalized_values or []),
        "units": list(f.units or []),
        "source_page_numbers": list(f.source_page_numbers or []),
        "ocr_word_ids": list(f.ocr_word_ids or []),
        "comparison_calculation": dict(f.comparison_calculation or {}),
        "eligibility_status": f.eligibility_status,
        "eligibility_reason": f.eligibility_reason,
        "supporting_evidence": list(f.supporting_evidence or []),
        "alternative_explanations": list(f.alternative_explanations or []),
        "missing_information": list(f.missing_information or []),
        "recommended_verification_action": f.recommended_verification_action,
        "explanation_structured": dict(f.explanation_structured or {}),
        "review_status": f.review_status,
        "revision": f.revision,
        "created_at": f.created_at.isoformat(),
        "updated_at": f.updated_at.isoformat(),
    }


def latest_reasoning_run(session: Session, case_id: uuid.UUID) -> ReasoningRun | None:
    return session.execute(
        select(ReasoningRun)
        .where(ReasoningRun.investigation_case_id == case_id)
        .order_by(ReasoningRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def _gather_case_docs_payload(
    session: Session,
    case: InvestigationCase,
    selected_document_ids: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[str], list[str], list[str]]:
    stmt = select(Document).where(Document.investigation_case_id == case.id, Document.archived_at.is_(None))
    if selected_document_ids:
        stmt = stmt.where(Document.id.in_([uuid.UUID(d) for d in selected_document_ids]))
    docs = list(session.execute(stmt).scalars())

    payload: list[dict[str, Any]] = []
    ver_ids: list[str] = []
    intel_ids: list[str] = []
    field_revs: list[str] = []
    for d in docs:
        ir = session.execute(
            select(DocumentIntelligenceRun)
            .where(
                DocumentIntelligenceRun.document_id == d.id,
                DocumentIntelligenceRun.investigation_case_id == case.id,
                DocumentIntelligenceRun.status.in_(("COMPLETED", "PARTIAL")),
            )
            .order_by(DocumentIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if ir is None:
            continue
        fields = list(
            session.execute(select(DocumentIntelligenceField).where(DocumentIntelligenceField.intelligence_run_id == ir.id)).scalars()
        )
        ver_ids.append(str(ir.document_version_id))
        intel_ids.append(str(ir.id))
        for f in fields:
            field_revs.append(f"{f.id}:{f.revision}")
        loc = dict((ir.canonical_record or {}).get("location") or {})
        comp = dict(ir.completeness or {})
        payload.append(
            {
                "document_id": str(d.id),
                "document_name": d.original_filename,
                "document_version_id": str(ir.document_version_id),
                "state": loc.get("state") or case.state,
                "district": loc.get("district") or case.district,
                "village": loc.get("village"),
                "missing_expected_fields": list(comp.get("missing_fields") or []),
                "fields": [
                    {
                        "field_id": str(f.id),
                        "field_group": f.field_group,
                        "field_name": f.field_name,
                        "semantic_role": f.semantic_role,
                        "raw_value": f.human_value or f.raw_value,
                        "normalized_value": f.normalized_value,
                        "page_number": f.page_number,
                        "source_word_ids": list(f.source_word_ids or []),
                        "evidence_match_status": f.evidence_match_status,
                        "extra": dict(f.extra or {}),
                    }
                    for f in fields
                ],
            }
        )
    return payload, ver_ids, intel_ids, field_revs


def run_case_reasoning(
    session: Session,
    *,
    case_id: uuid.UUID,
    selected_document_ids: list[str] | None = None,
    rounding_tolerance_pct: float = 1.0,
    force_reprocess: bool = False,
    request_id: str | None = None,
) -> tuple[ReasoningRun, bool]:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")

    docs_payload, ver_ids, intel_ids, field_revs = _gather_case_docs_payload(session, case, selected_document_ids)
    if not docs_payload:
        raise CaseServiceError(
            "Run Document Intelligence on at least one document before cross-document reasoning.",
            status_code=409,
            error_code="INTELLIGENCE_REQUIRED",
        )

    e_run = latest_entity_run(session, case_id)
    cache_key = compute_reasoning_cache_key(
        case_id=str(case_id),
        document_version_ids=ver_ids,
        intelligence_run_ids=intel_ids,
        entity_run_id=str(e_run.id) if e_run else None,
        field_review_revisions=field_revs,
        rounding_tolerance_pct=rounding_tolerance_pct,
    )
    if not force_reprocess:
        cached = session.execute(
            select(ReasoningRun)
            .where(ReasoningRun.investigation_case_id == case_id, ReasoningRun.cache_key == cache_key)
            .order_by(ReasoningRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if cached is not None:
            return cached, True

    agent = CrossDocumentReasoningAgent()
    result = agent.run(
        ReasoningRunInput(
            investigation_case_id=case_id,
            selected_document_ids=selected_document_ids or [],
            rounding_tolerance_pct=rounding_tolerance_pct,
        ),
        docs_payload=docs_payload,
        case_state=case.state,
    )

    # Mark previous runs stale when a new cache key executes
    prev_runs = list(
        session.execute(
            select(ReasoningRun).where(ReasoningRun.investigation_case_id == case_id, ReasoningRun.is_stale.is_(False))
        ).scalars()
    )
    for pr in prev_runs:
        pr.is_stale = True

    run = ReasoningRun(
        investigation_case_id=case_id,
        agent_version=REASONING_AGENT_VERSION_4C,
        rule_registry_version=RULE_REGISTRY_VERSION_4C,
        cache_key=cache_key,
        cache_hit=False,
        is_stale=False,
        status=result.status,
        summary=result.summary,
        comparisons=[c.model_dump() for c in result.comparisons],
        duration_ms=Decimal(str(result.duration_ms)),
        warnings=result.warnings,
    )
    session.add(run)
    session.flush()

    for f in result.findings:
        session.add(
            DiscrepancyFinding(
                reasoning_run_id=run.id,
                investigation_case_id=case_id,
                fingerprint=f.fingerprint,
                rule_id=f.rule_id,
                rule_version=f.rule_version,
                category=f.category,
                title=f.title,
                description=f.description,
                classification=f.classification,
                severity=f.severity,
                evidence_strength=f.evidence_strength,
                identity_certainty=f.identity_certainty,
                source_document_ids=f.source_document_ids,
                source_document_version_ids=f.source_document_version_ids,
                field_ids=f.field_ids,
                original_values=f.original_values,
                normalized_values=f.normalized_values,
                units=f.units,
                source_page_numbers=f.source_page_numbers,
                ocr_word_ids=f.ocr_word_ids,
                comparison_calculation=f.comparison_calculation,
                eligibility_status=f.eligibility_status,
                eligibility_reason=f.eligibility_reason,
                supporting_evidence=f.supporting_evidence,
                alternative_explanations=f.alternative_explanations,
                missing_information=f.missing_information,
                recommended_verification_action=f.recommended_verification_action,
                explanation_structured=f.explanation_structured.model_dump() if f.explanation_structured else {},
                review_status="OPEN",
                revision=1,
            )
        )

    record_audit_event(
        session,
        case_id=case_id,
        event_type="cross_document_reasoning_completed",
        resource_type="reasoning_run",
        resource_id=str(run.id),
        action="reasoning_run",
        request_id=request_id,
        metadata={"findings": len(result.findings), "rules": result.summary.get("rules_executed")},
    )
    session.flush()
    return run, False


def review_finding(
    session: Session,
    *,
    case_id: uuid.UUID,
    finding_id: uuid.UUID,
    action: str,
    expected_revision: int,
    comment: str | None = None,
    reviewer: str = "local_investigator",
    request_id: str | None = None,
) -> tuple[DiscrepancyFinding, FindingReviewHistory]:
    status_map = {
        "CONFIRM_OBSERVATION": "CONFIRMED_OBSERVATION",
        "DISMISS": "DISMISSED",
        "FLAG_UNCERTAIN": "FLAGGED_UNCERTAIN",
        "REQUEST_EVIDENCE": "NEEDS_MORE_EVIDENCE",
        "MARK_EXTRACTION_ERROR": "EXTRACTION_ERROR",
        "REOPEN": "OPEN",
    }
    if action not in status_map:
        raise CaseServiceError("Invalid review action.", status_code=422, error_code="INVALID_ACTION")

    finding = session.get(DiscrepancyFinding, finding_id)
    if finding is None or finding.investigation_case_id != case_id:
        raise CaseServiceError("Finding not found.", status_code=404, error_code="FINDING_NOT_FOUND")
    if finding.revision != expected_revision:
        raise CaseServiceError(
            f"Revision conflict: expected {expected_revision}, current is {finding.revision}.",
            status_code=409,
            error_code="REVISION_CONFLICT",
        )

    prev = finding.review_status
    new_st = status_map[action]
    finding.review_status = new_st
    finding.revision += 1
    finding.updated_at = _utcnow()

    hist = FindingReviewHistory(
        finding_id=finding.id,
        investigation_case_id=case_id,
        action=action,
        previous_status=prev,
        new_status=new_st,
        comment=comment.strip() if comment else None,
        reviewer=reviewer[:128],
    )
    session.add(hist)
    record_audit_event(
        session,
        case_id=case_id,
        event_type="discrepancy_finding_reviewed",
        resource_type="discrepancy_finding",
        resource_id=str(finding.id),
        action=action.lower(),
        request_id=request_id,
        metadata={"new_status": new_st, "revision": finding.revision},
    )
    session.flush()
    return finding, hist


def export_discrepancies_csv(findings: list[DiscrepancyFinding]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "rule_id", "category", "title", "classification", "severity", "evidence_strength", "review_status", "source_document_ids", "original_values", "normalized_values"])
    for f in findings:
        w.writerow([
            csv_safe(f.id),
            csv_safe(f.rule_id),
            csv_safe(f.category),
            csv_safe(f.title),
            csv_safe(f.classification),
            csv_safe(f.severity),
            csv_safe(f.evidence_strength),
            csv_safe(f.review_status),
            csv_safe(";".join(f.source_document_ids or [])),
            csv_safe(" | ".join(f.original_values or [])),
            csv_safe(" | ".join(f.normalized_values or [])),
        ])
    return buf.getvalue()


def filter_findings_stmt(
    run_id: uuid.UUID,
    *,
    category: str | None = None,
    severity: str | None = None,
    review_status: str | None = None,
    rule_id: str | None = None,
    search: str | None = None,
):
    stmt = select(DiscrepancyFinding).where(DiscrepancyFinding.reasoning_run_id == run_id)
    if category:
        stmt = stmt.where(DiscrepancyFinding.category == category.upper())
    if severity:
        stmt = stmt.where(DiscrepancyFinding.severity == severity.upper())
    if review_status:
        stmt = stmt.where(DiscrepancyFinding.review_status == review_status.upper())
    if rule_id:
        stmt = stmt.where(DiscrepancyFinding.rule_id == rule_id.upper())
    if search and search.strip():
        q = f"%{search.strip()}%"
        stmt = stmt.where(or_(DiscrepancyFinding.title.ilike(q), DiscrepancyFinding.description.ilike(q)))
    return stmt
