"""Phase 5C Investigation Report persistence, idempotency, integrity, comparison, HTML/CSV/JSON exports."""

from __future__ import annotations

import csv
import html
import io
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agents.report.agent import InvestigationReportAgent
from core.contracts.investigation_report import (
    REPORT_ELIGIBILITY_POLICY_VERSION_5C,
    REPORT_SCHEMA_VERSION_5C,
    compute_report_content_hash,
    compute_report_input_fingerprint,
)
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.discrepancy_service import latest_reasoning_run
from core.db.entity_service import latest_entity_run
from core.db.graph_service import load_case_knowledge_graph
from core.db.models.entity_intelligence import ResolvedEntityModel, ResolvedRelationshipModel
from core.db.models.intelligence import DocumentIntelligenceField, DocumentIntelligenceRun
from core.db.models.investigation import Document, DocumentVersion, InvestigationCase
from core.db.models.report import (
    InvestigationReport,
    InvestigationReportAction,
    InvestigationReportReview,
)
from core.db.models.temporal import TemporalEvent
from core.db.models.verification import FindingVerification
from core.db.temporal_service import latest_temporal_run
from core.db.verification_service import latest_verification_run
from knowledge.graph.contracts import csv_safe


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_report(rep: InvestigationReport, *, include_payload: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(rep.id),
        "investigation_case_id": str(rep.investigation_case_id),
        "report_number": rep.report_number,
        "version_number": rep.version_number,
        "schema_version": rep.schema_version,
        "eligibility_policy_version": rep.eligibility_policy_version,
        "input_fingerprint": rep.input_fingerprint,
        "content_hash": rep.content_hash,
        "status": rep.status,
        "is_stale": rep.is_stale,
        "review_status": rep.review_status,
        "revision": rep.revision,
        "source_run_refs": dict(rep.source_run_refs or {}),
        "executive_summary": dict(rep.executive_summary or {}),
        "citation_validation": dict(rep.citation_validation or {}),
        "created_at": rep.created_at.isoformat(),
        "updated_at": rep.updated_at.isoformat(),
    }
    if include_payload:
        out["payload"] = dict(rep.payload or {})
    return out


def generate_case_report(
    session: Session,
    *,
    case_id: uuid.UUID,
    force_new_version: bool = False,
    request_id: str | None = None,
) -> tuple[InvestigationReport, bool]:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")

    docs_rows = list(session.execute(select(Document).where(Document.investigation_case_id == case_id, Document.archived_at.is_(None))).scalars())
    documents: list[dict[str, Any]] = []
    doc_ver_ids: list[str] = []
    intel_run_ids: list[str] = []
    fields_list: list[dict[str, Any]] = []

    for d in docs_rows:
        ver = session.execute(select(DocumentVersion).where(DocumentVersion.document_id == d.id).order_by(DocumentVersion.version_number.desc()).limit(1)).scalar_one_or_none()
        ver_id = str(ver.id) if ver else None
        if ver_id:
            doc_ver_ids.append(ver_id)
        ir = session.execute(select(DocumentIntelligenceRun).where(DocumentIntelligenceRun.document_id == d.id).order_by(DocumentIntelligenceRun.created_at.desc()).limit(1)).scalar_one_or_none()
        if ir is not None:
            intel_run_ids.append(str(ir.id))
            for f in session.execute(select(DocumentIntelligenceField).where(DocumentIntelligenceField.intelligence_run_id == ir.id)).scalars():
                fields_list.append({"id": str(f.id), "field_name": f.field_name, "raw_value": f.human_value or f.raw_value})
        documents.append(
            {
                "id": str(d.id),
                "case_id": str(d.investigation_case_id),
                "filename": d.original_filename,
                "document_type": d.document_type,
                "document_version_id": ver_id,
                "version_number": ver.version_number if ver else 1,
            }
        )

    er = latest_entity_run(session, case_id)
    entities = []
    relationships = []
    if er is not None:
        entities = [
            {"id": str(e.id), "entity_type": e.entity_type, "display_name": e.display_name, "roles": list(e.roles or []), "jurisdiction": dict(e.jurisdiction or {}), "resolution_status": e.resolution_status}
            for e in session.execute(select(ResolvedEntityModel).where(ResolvedEntityModel.entity_run_id == er.id)).scalars()
        ]
        relationships = [
            {"id": str(r.id), "relationship_type": r.relationship_type}
            for r in session.execute(select(ResolvedRelationshipModel).where(ResolvedRelationshipModel.entity_run_id == er.id)).scalars()
        ]

    graph_stats: dict[str, Any] = {}
    if er is not None:
        gp, _ = load_case_knowledge_graph(session, case_id=case_id, entity_run_id=er.id, include_candidates=False)
        graph_stats = {"nodes": len(gp.nodes), "edges": len(gp.edges)}

    rr = latest_reasoning_run(session, case_id)
    tr = latest_temporal_run(session, case_id)
    temporal_events = []
    if tr is not None:
        temporal_events = [
            {"event_id": e.event_key, "title": e.title, "raw_date": e.raw_date, "normalized_date": e.normalized_date, "date_precision": e.date_precision, "date_semantic_role": e.date_semantic_role}
            for e in session.execute(select(TemporalEvent).where(TemporalEvent.temporal_run_id == tr.id)).scalars()
        ]

    vr = latest_verification_run(session, case_id)
    verifications = []
    if vr is not None:
        verifications = [
            {
                "finding_id": fv.finding_id,
                "rule_id": fv.rule_id,
                "title": fv.title,
                "original_severity": fv.original_severity,
                "verdict": fv.verdict,
                "disposition": fv.disposition,
                "source_document_ids": list(fv.source_document_ids or []),
                "failed_checks": list(fv.failed_checks or []),
                "review_status": fv.review_status,
                "requires_human_review": fv.requires_human_review,
                "counter_evidence": list(fv.counter_evidence or []),
                "recalculated_measurements": dict(fv.recalculated_measurements or {}),
            }
            for fv in session.execute(select(FindingVerification).where(FindingVerification.verification_run_id == vr.id)).scalars()
        ]

    input_fp = compute_report_input_fingerprint(
        case_id=str(case_id),
        doc_version_ids=doc_ver_ids,
        intel_run_ids=intel_run_ids,
        entity_run_id=str(er.id) if er else None,
        reasoning_run_id=str(rr.id) if rr else None,
        temporal_run_id=str(tr.id) if tr else None,
        verification_run_id=str(vr.id) if vr else None,
    )

    if not force_new_version:
        existing = session.execute(
            select(InvestigationReport)
            .where(InvestigationReport.investigation_case_id == case_id, InvestigationReport.input_fingerprint == input_fp, InvestigationReport.is_stale.is_(False))
            .order_by(InvestigationReport.version_number.desc())
            .limit(1)
        ).scalar_one_or_none()
        if existing is not None:
            return existing, True

    max_ver = session.execute(select(func.max(InvestigationReport.version_number)).where(InvestigationReport.investigation_case_id == case_id)).scalar_one_or_none()
    next_ver = int(max_ver or 0) + 1

    # Mark older reports stale/superseded
    for old in session.execute(select(InvestigationReport).where(InvestigationReport.investigation_case_id == case_id, InvestigationReport.is_stale.is_(False))).scalars():
        old.is_stale = True
        if old.status == "VERIFIED_BRIEF":
            old.status = "SUPERSEDED"

    agent = InvestigationReportAgent()
    run_meta = {
        "entity_run_id": str(er.id) if er else None,
        "reasoning_run_id": str(rr.id) if rr else None,
        "temporal_run_id": str(tr.id) if tr else None,
        "verification_run_id": str(vr.id) if vr else None,
        "aws_cost_usd": "0.000000",
    }
    payload_obj = agent.generate(
        case_info={"id": str(case.id), "case_number": case.case_number, "title": case.title, "state": case.state, "district": case.district},
        documents=documents,
        fields=fields_list,
        entities=entities,
        relationships=relationships,
        graph_stats=graph_stats,
        temporal_events=temporal_events,
        verifications=verifications,
        run_metadata=run_meta,
    )
    payload_dict = payload_obj.model_dump()
    content_hash = compute_report_content_hash(payload_dict)

    rep = InvestigationReport(
        investigation_case_id=case_id,
        report_number=f"RPT-{case.case_number}-v{next_ver}",
        version_number=next_ver,
        schema_version=REPORT_SCHEMA_VERSION_5C,
        eligibility_policy_version=REPORT_ELIGIBILITY_POLICY_VERSION_5C,
        input_fingerprint=input_fp,
        content_hash=content_hash,
        status=payload_obj.status,
        is_stale=False,
        review_status="UNREVIEWED",
        revision=1,
        source_run_refs=run_meta,
        executive_summary=payload_obj.executive_summary,
        payload=payload_dict,
        citation_validation=payload_obj.citation_validation.model_dump(),
    )
    session.add(rep)
    session.flush()

    for act in payload_obj.actions:
        session.add(
            InvestigationReportAction(
                report_id=rep.id,
                investigation_case_id=case_id,
                action_key=act.action_id,
                priority=act.priority,
                title=act.title[:256],
                rationale=act.rationale,
                linked_finding_ids=act.linked_finding_ids,
                linked_document_ids=act.linked_document_ids,
                source_link=act.source_link,
                status="OPEN",
            )
        )

    record_audit_event(
        session,
        case_id=case_id,
        event_type="investigation_report_generated",
        resource_type="investigation_report",
        resource_id=str(rep.id),
        action="report_generate",
        request_id=request_id,
        metadata={"report_number": rep.report_number, "version": next_ver, "status": rep.status},
    )
    session.flush()
    return rep, False


_REVIEW_MAP = {
    "ACKNOWLEDGE": "ACKNOWLEDGED",
    "APPROVE_INTERNAL_BRIEF": "APPROVED_INTERNAL_BRIEF",
    "REQUEST_REVISIONS": "REVISIONS_REQUESTED",
    "FLAG_STALE": "STALE_FLAGGED",
    "REOPEN": "UNREVIEWED",
}


def review_report(
    session: Session,
    *,
    case_id: uuid.UUID,
    report_id: uuid.UUID,
    action: str,
    expected_revision: int,
    comment: str | None = None,
    reviewer: str = "local_investigator",
    request_id: str | None = None,
) -> tuple[InvestigationReport, InvestigationReportReview]:
    rep = session.execute(select(InvestigationReport).where(InvestigationReport.id == report_id, InvestigationReport.investigation_case_id == case_id)).scalar_one_or_none()
    if rep is None:
        raise CaseServiceError("Report not found.", status_code=404, error_code="REPORT_NOT_FOUND")
    if action not in _REVIEW_MAP:
        raise CaseServiceError(f"Unsupported review action '{action}'.", status_code=422, error_code="INVALID_ACTION")
    if rep.revision != expected_revision:
        raise CaseServiceError(f"Stale revision: expected {expected_revision}, current is {rep.revision}.", status_code=409, error_code="STALE_REVISION")
    prev = rep.review_status
    new_st = _REVIEW_MAP[action]
    rep.review_status = new_st
    rep.revision += 1
    rep.updated_at = _utcnow()
    hist = InvestigationReportReview(
        report_id=rep.id,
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
        event_type="investigation_report_reviewed",
        resource_type="investigation_report",
        resource_id=str(rep.id),
        action=action,
        request_id=request_id,
        metadata={"previous_status": prev, "new_status": new_st, "reviewer": reviewer},
    )
    session.flush()
    return rep, hist


def compare_reports(rep_a: InvestigationReport, rep_b: InvestigationReport) -> dict[str, Any]:
    ea = dict(rep_a.executive_summary or {})
    eb = dict(rep_b.executive_summary or {})
    keys = (
        "documents_total",
        "fields_extracted",
        "entities_resolved",
        "relationships_found",
        "temporal_events",
        "findings_examined",
        "supported_observations",
        "qualified_observations",
        "missing_or_unresolved",
        "withheld_observations",
    )
    return {
        "report_a_id": str(rep_a.id),
        "report_a_version": rep_a.version_number,
        "report_b_id": str(rep_b.id),
        "report_b_version": rep_b.version_number,
        "content_changed": rep_a.content_hash != rep_b.content_hash,
        "deltas": {k: int(eb.get(k, 0)) - int(ea.get(k, 0)) for k in keys},
    }


def export_report_citations_csv(rep: InvestigationReport) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["citation_id", "category", "document_id", "document_version_id", "page_number", "label", "is_valid"])
    for c in (rep.payload or {}).get("citations", []):
        w.writerow([csv_safe(str(c.get("citation_id", ""))), csv_safe(str(c.get("category", ""))), csv_safe(str(c.get("document_id") or "")), csv_safe(str(c.get("document_version_id") or "")), c.get("page_number") or "", csv_safe(str(c.get("label", ""))), c.get("is_valid", True)])
    return buf.getvalue()


def export_report_html(rep: InvestigationReport) -> str:
    """Escaped, A4-printable HTML report view."""
    p = rep.payload or {}
    esc = html.escape
    sections_html = []
    for sec in p.get("sections", []):
        stmts = "".join(f"<p>{esc(str(st.get('text', '')))}</p>" for st in sec.get("statements", []))
        sections_html.append(
            f"<section><h2>{esc(str(sec.get('section_number', '')))}. {esc(str(sec.get('title', '')))}</h2>"
            f"<p><em>{esc(str(sec.get('summary', '')))}</em></p>{stmts}</section>"
        )
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'/>"
        f"<title>{esc(rep.report_number)}</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;color:#102A43;line-height:1.5}"
        "h1{border-bottom:2px solid #166534;padding-bottom:.4rem}section{margin-top:1.4rem;page-break-inside:avoid}"
        ".meta{font-size:.85rem;color:#475569}.warn{background:#fef3c7;border:1px solid #f59e0b;padding:.75rem;margin:1rem 0;font-size:.85rem}"
        "@media print{body{margin:1cm}}</style></head><body>"
        f"<h1>BhoomiSetu AI — {esc(rep.report_number)}</h1>"
        f"<div class='meta'>Version: {rep.version_number} | Status: {esc(rep.status)} | Review: {esc(rep.review_status)} | Content SHA-256: {esc(rep.content_hash[:16])}...</div>"
        f"<div class='warn'>{esc(str(p.get('disclaimer', '')))}</div>"
        + "".join(sections_html)
        + "</body></html>"
    )
