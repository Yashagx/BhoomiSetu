"""Phase 5C InvestigationReportAgent — deterministic 14-section case brief with citation validation & lineage."""

from __future__ import annotations

import re
import uuid
from typing import Any

from core.contracts.investigation_report import (
    CitationValidationSummary,
    ClaimLineageRecord,
    InvestigationReportPayload,
    ReportActionItem,
    ReportCitation,
    ReportSection,
    ReportStatement,
)

_FORBIDDEN_LANGUAGE = re.compile(
    r"\b(fraud\s+detected|illegal\s+owner|ownership\s+proved|forged\s+document\s+confirmed|"
    r"criminal\s+activity\s+established|compensation\s+must\s+be\s+denied)\b",
    re.IGNORECASE,
)


def validate_report_citations(
    payload: InvestigationReportPayload,
    *,
    valid_doc_ids: set[str],
    case_id: str | None = None,
    doc_case_map: dict[str, str] | None = None,
) -> CitationValidationSummary:
    """Deterministic validator checking citation existence, cross-case leakage, and coverage."""
    cit_map = {c.citation_id: c for c in payload.citations}
    broken = 0
    cross_case = 0
    for c in payload.citations:
        if c.document_id:
            if valid_doc_ids and c.document_id not in valid_doc_ids:
                c.is_valid = False
                c.validation_note = "Referenced document not found in case."
                broken += 1
            elif case_id and doc_case_map and c.document_id in doc_case_map and doc_case_map[c.document_id] != case_id:
                c.is_valid = False
                c.validation_note = "Cross-case document reference rejected."
                cross_case += 1

    total_stmts = 0
    req_ev = 0
    valid_ev = 0
    unsupported = 0
    for sec in payload.sections:
        for st in sec.statements:
            total_stmts += 1
            if st.requires_evidence:
                req_ev += 1
                if st.citation_ids and all(cid in cit_map and cit_map[cid].is_valid for cid in st.citation_ids):
                    valid_ev += 1
                else:
                    unsupported += 1

    cov = round(valid_ev / req_ev, 4) if req_ev > 0 else None
    ref_int = round((len(payload.citations) - broken - cross_case) / len(payload.citations), 4) if payload.citations else None
    unsup_rate = round(unsupported / total_stmts, 4) if total_stmts > 0 else None
    return CitationValidationSummary(
        statements_total=total_stmts,
        statements_requiring_evidence=req_ev,
        statements_with_valid_citations=valid_ev,
        broken_citations=broken,
        cross_case_references=cross_case,
        unsupported_substantive_statements=unsupported,
        citation_coverage=cov,
        citation_referential_integrity=ref_int,
        unsupported_statement_rate=unsup_rate,
    )


def _sanitize_text(text: str) -> str:
    return _FORBIDDEN_LANGUAGE.sub("potential inconsistency requiring human review", text)


class InvestigationReportAgent:
    """Builds a canonical, 14-section, citation-linked investigation brief from multi-agent outputs."""

    def generate(
        self,
        *,
        case_info: dict[str, Any],
        documents: list[dict[str, Any]],
        fields: list[dict[str, Any]],
        entities: list[dict[str, Any]],
        relationships: list[dict[str, Any]],
        graph_stats: dict[str, Any],
        temporal_events: list[dict[str, Any]],
        verifications: list[dict[str, Any]],
        run_metadata: dict[str, Any] | None = None,
    ) -> InvestigationReportPayload:
        case_id = str(case_info.get("id") or "")
        citations: list[ReportCitation] = []
        lineage: list[ClaimLineageRecord] = []
        actions_by_key: dict[str, ReportActionItem] = {}
        cit_counter = 0

        def _add_cit(
            category: str,
            label: str,
            *,
            doc_id: str | None = None,
            ver_id: str | None = None,
            page: int | None = None,
            field_id: str | None = None,
            finding_id: str | None = None,
            excerpt: str = "",
            link: str | None = None,
        ) -> str:
            nonlocal cit_counter
            cit_counter += 1
            cid = f"{category}-{cit_counter:03d}"
            citations.append(
                ReportCitation(
                    citation_id=cid,
                    category=category,  # type: ignore[arg-type]
                    document_id=doc_id,
                    document_version_id=ver_id,
                    page_number=page,
                    field_id=field_id,
                    finding_id=finding_id,
                    label=label,
                    excerpt=excerpt[:220],
                    source_link=link,
                )
            )
            return cid

        def _add_action(key: str, priority: str, title: str, rationale: str, *, fid: str | None = None, did: str | None = None, link: str = "/discrepancies") -> None:
            if key in actions_by_key:
                act = actions_by_key[key]
                if fid and fid not in act.linked_finding_ids:
                    act.linked_finding_ids.append(fid)
                if did and did not in act.linked_document_ids:
                    act.linked_document_ids.append(did)
                return
            actions_by_key[key] = ReportActionItem(
                action_id=f"ACT-{len(actions_by_key) + 1:03d}",
                priority=priority,  # type: ignore[arg-type]
                title=title,
                rationale=rationale,
                linked_finding_ids=[fid] if fid else [],
                linked_document_ids=[did] if did else [],
                source_link=link,
            )

        # Register document citations
        doc_cits: dict[str, str] = {}
        doc_case_map: dict[str, str] = {}
        for d in documents:
            did = str(d.get("id") or d.get("document_id") or "")
            doc_case_map[did] = str(d.get("case_id") or case_id)
            doc_cits[did] = _add_cit(
                "SRC",
                f"Document: {d.get('filename') or d.get('document_name') or did}",
                doc_id=did,
                ver_id=str(d.get("document_version_id") or "") or None,
                page=1,
                excerpt=f"Type: {d.get('document_type') or 'unknown'} | Version: {d.get('version_number') or 1}",
                link=f"/cases/{case_id}/documents/{did}/ocr" if case_id else None,
            )

        # Eligibility bucketing using Phase 5B verdicts
        supported: list[dict[str, Any]] = []
        qualified: list[dict[str, Any]] = []
        missing_unresolved: list[dict[str, Any]] = []
        withheld: list[dict[str, Any]] = []

        for v in verifications:
            verd = str(v.get("verdict") or "INSUFFICIENT_EVIDENCE")
            if verd == "SUPPORTED":
                supported.append(v)
            elif verd in {"SUPPORTED_WITH_QUALIFICATIONS", "TEMPORALLY_CONTEXTUALIZED"}:
                qualified.append(v)
            elif verd in {"CONTRADICTED_BY_EVIDENCE", "NON_COMPARABLE"}:
                withheld.append(v)
            else:
                missing_unresolved.append(v)

        # Build verification citations & lineage & deduplicated actions
        ver_cits: dict[str, str] = {}
        for v in verifications:
            fid = str(v.get("finding_id") or "")
            s_docs = [str(x) for x in (v.get("source_document_ids") or [])]
            did = s_docs[0] if s_docs else None
            vcid = _add_cit(
                "VER",
                f"{v.get('rule_id')}: {v.get('title')} [{v.get('verdict')}]",
                doc_id=did,
                finding_id=fid,
                excerpt=f"Verdict: {v.get('verdict')} | Disposition: {v.get('disposition')}",
                link="/intelligence/verification",
            )
            ver_cits[fid] = vcid

            lineage.append(
                ClaimLineageRecord(
                    claim_id=fid,
                    statement=_sanitize_text(str(v.get("title") or "")),
                    stages=[
                        {"stage": "1. Source Document(s)", "detail": ", ".join(s_docs) or "None"},
                        {"stage": "2. Reasoning Rule", "detail": f"{v.get('rule_id')} (severity {v.get('original_severity')})"},
                        {"stage": "3. Independent Critic Verification", "detail": f"Verdict: {v.get('verdict')} | Failed checks: {', '.join(v.get('failed_checks') or []) or 'None'}"},
                        {"stage": "4. Human Review Status", "detail": str(v.get("review_status") or "OPEN")},
                    ],
                )
            )

            # Deduplicated prioritized actions
            rid = str(v.get("rule_id") or "")
            verd = str(v.get("verdict") or "")
            if verd == "INSUFFICIENT_EVIDENCE" or rid == "D08":
                _add_action(
                    f"missing:{rid}:{did or 'case'}",
                    "INFORMATION REQUIRED",
                    f"Supply or verify missing information for {rid}",
                    f"Critic flagged {v.get('title')} as {verd}.",
                    fid=fid,
                    did=did,
                    link="/intelligence/verification",
                )
            elif verd in {"SUPPORTED", "SUPPORTED_WITH_QUALIFICATIONS", "TEMPORALLY_CONTEXTUALIZED"}:
                _add_action(
                    f"review:{rid}",
                    "HIGH PRIORITY REVIEW" if v.get("original_severity") == "HIGH" else "STANDARD REVIEW",
                    f"Review {rid} observation against primary records",
                    f"Observation requires human verification ({verd}).",
                    fid=fid,
                    did=did,
                    link="/discrepancies",
                )
            else:
                _add_action(
                    f"data:{rid}:{verd}",
                    "DATA QUALITY REVIEW",
                    f"Inspect withheld/stale {rid} observation ({verd})",
                    "Critic withheld observation from report-ready conclusions pending source correction.",
                    fid=fid,
                    did=did,
                    link="/intelligence/verification",
                )

        # Build concise Executive Summary
        exec_summary = {
            "documents_total": len(documents),
            "fields_extracted": len(fields),
            "entities_resolved": len(entities),
            "relationships_found": len(relationships),
            "temporal_events": len(temporal_events),
            "findings_examined": len(verifications),
            "supported_observations": len(supported),
            "qualified_observations": len(qualified),
            "missing_or_unresolved": len(missing_unresolved),
            "withheld_observations": len(withheld),
            "pending_human_review": sum(1 for v in verifications if v.get("requires_human_review")),
            "actions_count": len(actions_by_key),
        }

        has_critic = run_metadata is None or bool(run_metadata.get("verification_run_id", True))
        if not documents:
            status = "PARTIAL"
        elif not has_critic:
            status = "DRAFT"
        elif any(v.get("verdict") == "STALE_SOURCE" for v in verifications):
            status = "STALE"
        else:
            status = "VERIFIED_BRIEF"

        parties = [e for e in entities if str(e.get("entity_type") or "") == "PERSON"]
        parcels = [e for e in entities if str(e.get("entity_type") or "") == "LAND_PARCEL"]

        sections: list[ReportSection] = [
            ReportSection(
                section_key="overview",
                section_number=1,
                title="Investigation Overview",
                summary=f"Case {case_info.get('case_number') or case_id} — {case_info.get('title') or 'Untitled Investigation'} ({case_info.get('state') or 'India'}).",
                statements=[
                    ReportStatement(
                        statement_id="S01-01",
                        text=f"Report covers {len(documents)} active document(s) in jurisdiction {case_info.get('district') or 'unspecified'}, {case_info.get('state') or 'unspecified'}.",
                        requires_evidence=False,
                        epistemic_label="RECORDED_FACT",
                    )
                ],
            ),
            ReportSection(
                section_key="executive_summary",
                section_number=2,
                title="Executive Summary",
                summary=f"{len(supported)} supported, {len(qualified)} qualified/contextualized, {len(missing_unresolved)} unresolved, and {len(withheld)} withheld observation(s) from {len(verifications)} examined finding(s).",
                statements=[
                    ReportStatement(
                        statement_id="S02-01",
                        text=f"Examined {len(documents)} document(s), extracted {len(fields)} field(s), resolved {len(entities)} entity candidate(s), and reconstructed {len(temporal_events)} temporal event(s).",
                        requires_evidence=bool(documents),
                        citation_ids=list(doc_cits.values())[:5],
                        epistemic_label="RECORDED_FACT",
                    )
                ],
            ),
            ReportSection(
                section_key="document_register",
                section_number=3,
                title="Document Register",
                summary=f"{len(documents)} source document(s) recorded with version and provenance references.",
                items=[
                    {
                        "document_id": str(d.get("id") or d.get("document_id") or ""),
                        "filename": d.get("filename") or d.get("document_name"),
                        "document_type": d.get("document_type") or "unknown",
                        "version": d.get("version_number") or 1,
                        "citation_id": doc_cits.get(str(d.get("id") or d.get("document_id") or "")),
                    }
                    for d in documents
                ],
            ),
            ReportSection(
                section_key="party_intelligence",
                section_number=4,
                title="Party and Entity Intelligence",
                summary=f"{len(parties)} person candidate(s) and {len(entities) - len(parties)} non-person entity candidate(s).",
                items=[{"name": e.get("display_name"), "type": e.get("entity_type"), "roles": e.get("roles", []), "status": e.get("resolution_status")} for e in parties[:25]],
            ),
            ReportSection(
                section_key="parcel_intelligence",
                section_number=5,
                title="Land Parcel Intelligence",
                summary=f"{len(parcels)} land parcel candidate(s) preserving jurisdiction namespaces.",
                items=[{"name": p.get("display_name"), "jurisdiction": p.get("jurisdiction"), "status": p.get("resolution_status")} for p in parcels[:25]],
            ),
            ReportSection(
                section_key="graph_overview",
                section_number=6,
                title="Knowledge Graph Overview",
                summary=f"Graph contains {graph_stats.get('nodes', len(entities))} node(s) and {graph_stats.get('edges', len(relationships))} edge(s).",
                items=[graph_stats] if graph_stats else [],
            ),
            ReportSection(
                section_key="timeline",
                section_number=7,
                title="Transaction and Event Timeline",
                summary=f"{len(temporal_events)} chronological/undated event(s) reconstructed.",
                items=[{"title": e.get("title"), "raw_date": e.get("raw_date"), "normalized_date": e.get("normalized_date"), "precision": e.get("date_precision"), "role": e.get("date_semantic_role")} for e in temporal_events[:30]],
            ),
            ReportSection(
                section_key="supported_observations",
                section_number=8,
                title="Evidence-Supported Observations",
                summary=f"{len(supported)} finding(s) passed independent verification without material qualifications." if supported else "Zero findings passed unqualified independent support; see Qualified and Unresolved sections.",
                statements=[
                    ReportStatement(
                        statement_id=f"S08-{i + 1:02d}",
                        text=_sanitize_text(f"{v.get('rule_id')}: {v.get('title')}."),
                        requires_evidence=True,
                        citation_ids=[ver_cits[str(v.get("finding_id") or "")]] if str(v.get("finding_id") or "") in ver_cits else [],
                        epistemic_label="RECORDED_FACT",
                    )
                    for i, v in enumerate(supported)
                ],
                items=supported,
            ),
            ReportSection(
                section_key="qualified_observations",
                section_number=9,
                title="Qualified and Contextualized Observations",
                summary=f"{len(qualified)} observation(s) retained with temporal context or verification qualifications.",
                statements=[
                    ReportStatement(
                        statement_id=f"S09-{i + 1:02d}",
                        text=_sanitize_text(f"{v.get('rule_id')}: {v.get('title')} (verdict: {v.get('verdict')})."),
                        requires_evidence=True,
                        citation_ids=[ver_cits[str(v.get("finding_id") or "")]] if str(v.get("finding_id") or "") in ver_cits else [],
                        epistemic_label="QUALIFIED_OBSERVATION",
                    )
                    for i, v in enumerate(qualified)
                ],
                items=qualified,
            ),
            ReportSection(
                section_key="missing_unresolved",
                section_number=10,
                title="Missing Evidence and Unresolved Issues",
                summary=f"{len(missing_unresolved)} unresolved/missing-evidence item(s) and {len(withheld)} withheld observation(s).",
                statements=[
                    ReportStatement(
                        statement_id=f"S10-{i + 1:02d}",
                        text=_sanitize_text(f"{v.get('rule_id')}: {v.get('title')} ({v.get('verdict')})."),
                        requires_evidence=False,
                        citation_ids=[ver_cits[str(v.get("finding_id") or "")]] if str(v.get("finding_id") or "") in ver_cits else [],
                        epistemic_label="MISSING_INFORMATION",
                    )
                    for i, v in enumerate(missing_unresolved + withheld)
                ],
                items=missing_unresolved + withheld,
            ),
            ReportSection(
                section_key="critic_assessment",
                section_number=11,
                title="Independent Critic Assessment",
                summary=f"V01–V10 independent audit over {len(verifications)} finding(s).",
                items=[exec_summary],
            ),
            ReportSection(
                section_key="action_checklist",
                section_number=12,
                title="Investigator Action Checklist",
                summary=f"{len(actions_by_key)} deduplicated, prioritized verification action(s).",
                items=[a.model_dump() for a in actions_by_key.values()],
            ),
            ReportSection(
                section_key="evidence_register",
                section_number=13,
                title="Evidence Register",
                summary=f"{len(citations)} traceable citation reference(s).",
                items=[c.model_dump() for c in citations],
            ),
            ReportSection(
                section_key="limitations",
                section_number=14,
                title="Methodology and Limitations",
                summary="Deterministic proof-of-concept pipeline combining OCR, structured extraction, entity resolution, NetworkX graph, D01–D12 rules, temporal intervals, and independent V01–V10 verification.",
                statements=[
                    ReportStatement(
                        statement_id="S14-01",
                        text="All outputs are strictly decision support and require authorized human review. Automated checks do not prove legal ownership, title validity, fraud, or compensation eligibility.",
                        requires_evidence=False,
                        epistemic_label="LIMITATION",
                    )
                ],
            ),
        ]

        payload = InvestigationReportPayload(
            status=status,  # type: ignore[arg-type]
            case_number=str(case_info.get("case_number") or ""),
            case_title=str(case_info.get("title") or ""),
            state=str(case_info.get("state") or ""),
            district=str(case_info.get("district") or ""),
            research_mode=bool(case_info.get("research_mode", False)),
            executive_summary=exec_summary,
            sections=sections,
            citations=citations,
            lineage=lineage,
            actions=list(actions_by_key.values()),
            technical_audit=dict(run_metadata or {"report_id": str(uuid.uuid4())}),
        )
        payload.citation_validation = validate_report_citations(
            payload,
            valid_doc_ids=set(doc_cits.keys()),
            case_id=case_id or None,
            doc_case_map=doc_case_map,
        )
        return payload
