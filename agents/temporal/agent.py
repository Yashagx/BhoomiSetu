"""Phase 4D TemporalReasoningAgent — deterministic, interval-aware chronology & As-of Date intelligence.

Never invents missing dates, statutory mutation deadlines, or legal ownership states.
"""

from __future__ import annotations

import time
import uuid
from datetime import date
from typing import Any

from agents.temporal.date_normalizer import classify_date_role, normalize_multilingual_date
from core.contracts.temporal import (
    DateSemanticRole,
    ReconciliationState,
    TemporalEventRecord,
    TemporalEventType,
    TemporalReconciliationRecord,
    TemporalRelationshipRecord,
    TemporalRelationType,
    TemporalRunInput,
    TemporalRunResult,
    compute_event_fingerprint,
)

_ROLE_TO_EVENT_TYPE: dict[DateSemanticRole, TemporalEventType] = {
    "transaction_date": "LAND_TRANSACTION_RECORDED",
    "execution_date": "SALE_DEED_EXECUTED",
    "registration_date": "SALE_DEED_REGISTERED",
    "mutation_application_date": "MUTATION_APPLICATION",
    "mutation_order_date": "MUTATION_ORDER",
    "mutation_completion_date": "MUTATION_RECORDED",
    "revenue_record_reference_date": "REVENUE_RECORD_SNAPSHOT",
    "tax_payment_date": "TAX_PAYMENT",
    "survey_date": "SURVEY_RECORDED",
    "acquisition_notification_date": "ACQUISITION_NOTIFICATION",
    "award_date": "COMPENSATION_REFERENCE",
    "document_issue_date": "DOCUMENT_ISSUED",
    "certification_date": "DOCUMENT_ISSUED",
    "assessment_period": "REVENUE_RECORD_SNAPSHOT",
    "effective_date": "DOCUMENT_UPDATED",
    "historical_reference_date": "OTHER",
    "unknown_date_role": "UNKNOWN",
}


def _parse_iso(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _compare_intervals(a: TemporalEventRecord, b: TemporalEventRecord) -> tuple[TemporalRelationType, int | None, int | None, bool, str]:
    """Interval-based comparison avoiding fabricated ordering for overlapping/partial dates."""
    a_lo, a_hi = _parse_iso(a.earliest_date), _parse_iso(a.latest_date)
    b_lo, b_hi = _parse_iso(b.earliest_date), _parse_iso(b.latest_date)
    if not a_lo or not a_hi or not b_lo or not b_hi:
        return "ORDER_UNDETERMINED", None, None, False, "Insufficient date bounds to order events."

    if a_lo == a_hi == b_lo == b_hi:
        return "SAME_DAY", 0, 0, True, f"Both events occurred on {a_lo.isoformat()}."
    if a_hi < b_lo:
        d_min = (b_lo - a_hi).days
        d_max = (b_hi - a_lo).days
        return "BEFORE", d_min, d_max, True, f"Event A ended before Event B began ({d_min}–{d_max} days)."
    if b_hi < a_lo:
        d_min = (a_lo - b_hi).days
        d_max = (a_hi - b_lo).days
        return "AFTER", d_min, d_max, True, f"Event A began after Event B ended ({d_min}–{d_max} days)."
    return "OVERLAPS", None, None, False, f"Date intervals overlap ({a_lo}..{a_hi} vs {b_lo}..{b_hi}); ordering undetermined."


class TemporalReasoningAgent:
    """Bounded, deterministic Temporal Reasoning Agent (Phase 4D)."""

    def run(
        self,
        inp: TemporalRunInput,
        *,
        docs_payload: list[dict[str, Any]],
        prior_findings: list[dict[str, Any]] | None = None,
    ) -> TemporalRunResult:
        t0 = time.perf_counter()
        case_id = str(inp.investigation_case_id) if inp.investigation_case_id else None
        events_by_fp: dict[str, TemporalEventRecord] = {}
        observations: list[dict[str, Any]] = []

        valid_dates = 0
        invalid_dates = 0
        ambiguous_dates = 0
        role_identified = 0

        for doc in docs_payload:
            did = str(doc["document_id"])
            dvid = str(doc.get("document_version_id") or "") or None
            irid = str(doc.get("intelligence_run_id") or "") or None
            dname = str(doc.get("document_name") or did)
            fields = doc.get("fields") or []

            parcel_refs = sorted(
                {
                    str(f.get("normalized_value") or f.get("raw_value") or "")
                    for f in fields
                    if str(f.get("field_name") or "") in {"survey_number", "plot_number", "dag_number", "patta_number", "khatian_number"}
                    and (f.get("raw_value") or f.get("normalized_value"))
                }
            )
            persons = sorted(
                {
                    str(f.get("raw_value") or "")
                    for f in fields
                    if f.get("field_group") == "parties" or f.get("field_name") == "party"
                }
            )[:8]
            roles = sorted({str(f.get("semantic_role") or "") for f in fields if f.get("semantic_role")})

            date_fields = [f for f in fields if str(f.get("field_name") or "") in {"document_date", "assessment_year"}]
            doc_issue_iso: str | None = None
            for df in date_fields:
                raw_d = str(df.get("raw_value") or "")
                nd = normalize_multilingual_date(raw_d)
                role = classify_date_role(df.get("semantic_role"), str(df.get("supporting_text") or ""))
                if role in {"document_issue_date", "certification_date"} and nd.normalized_date:
                    doc_issue_iso = nd.normalized_date

            for df in date_fields:
                raw_d = str(df.get("raw_value") or "")
                nd = normalize_multilingual_date(raw_d)
                if nd.precision in {"EXACT_DAY", "MONTH", "YEAR", "FINANCIAL_YEAR", "DATE_RANGE"}:
                    valid_dates += 1
                elif nd.precision == "INVALID":
                    invalid_dates += 1
                elif nd.precision == "AMBIGUOUS":
                    ambiguous_dates += 1

                role = classify_date_role(df.get("semantic_role"), str(df.get("supporting_text") or ""))
                if role != "unknown_date_role":
                    role_identified += 1
                etype = _ROLE_TO_EVENT_TYPE.get(role, "UNKNOWN")
                if etype == "UNKNOWN" and "sale" in dname.lower():
                    etype = "LAND_TRANSACTION_RECORDED"

                fp = compute_event_fingerprint(
                    document_id=did,
                    event_type=etype,
                    date_role=role,
                    raw_date=raw_d,
                    parcel_refs=parcel_refs,
                )
                if fp in events_by_fp:
                    continue
                uncer: list[str] = []
                if nd.uncertainty_reason:
                    uncer.append(nd.uncertainty_reason)
                if not parcel_refs:
                    uncer.append("No parcel anchor extracted on this document.")

                ev = TemporalEventRecord(
                    event_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"bhoomisetu-4d:{fp}")),
                    fingerprint=fp,
                    case_id=case_id,
                    event_type=etype,
                    title=f"{etype.replace('_', ' ').title()} ({dname})",
                    raw_date=raw_d,
                    normalized_date=nd.normalized_date,
                    earliest_date=nd.earliest_date,
                    latest_date=nd.latest_date,
                    date_precision=nd.precision,
                    date_semantic_role=role,
                    source_document_id=did,
                    source_document_version_id=dvid,
                    source_intelligence_run_id=irid,
                    source_field_ids=[str(df.get("field_id") or "")] if df.get("field_id") else [],
                    source_page=int(df.get("page_number") or 1),
                    ocr_word_ids=list(df.get("source_word_ids") or []),
                    evidence_text=str(df.get("supporting_text") or raw_d),
                    related_person_names=persons,
                    related_parcel_refs=parcel_refs,
                    party_roles=roles,
                    extraction_method=str(df.get("extraction_method") or "DETERMINISTIC"),
                    evidence_strength="STRONG" if df.get("evidence_match_status") in {"EXACT_MATCH", "NORMALIZED_MATCH"} else "LIMITED",
                    uncertainty_reasons=uncer,
                    document_issue_date=doc_issue_iso,
                )
                events_by_fp[fp] = ev

        events = list(events_by_fp.values())
        # Sort dated events cleanly by earliest_date; undated events keep separate ordering
        dated = sorted(
            (e for e in events if e.earliest_date),
            key=lambda x: (x.earliest_date or "", x.source_document_id),
        )

        # Build reduced chronological relationships between events sharing at least one parcel OR same doc
        relationships: list[TemporalRelationshipRecord] = []
        definite_count = 0
        uncertain_count = 0
        for i in range(len(dated)):
            for j in range(i + 1, min(len(dated), i + 4)):
                ea, eb = dated[i], dated[j]
                same_doc = ea.source_document_id == eb.source_document_id
                shared_parcel = bool(set(ea.related_parcel_refs) & set(eb.related_parcel_refs))
                if not same_doc and not shared_parcel:
                    continue
                rel_type, dmin, dmax, is_def, expl = _compare_intervals(ea, eb)
                if is_def:
                    definite_count += 1
                else:
                    uncertain_count += 1
                rid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"bhoomisetu-4d-rel:{ea.event_id}:{eb.event_id}:{rel_type}"))
                relationships.append(
                    TemporalRelationshipRecord(
                        relationship_id=rid,
                        source_event_id=ea.event_id,
                        target_event_id=eb.event_id,
                        relationship_type=rel_type,
                        duration_days_min=dmin,
                        duration_days_max=dmax,
                        is_definite=is_def,
                        explanation=expl,
                    )
                )

                # Detect registration before execution (same doc)
                if same_doc and ea.date_semantic_role == "registration_date" and eb.date_semantic_role == "execution_date" and rel_type == "BEFORE":
                    observations.append(
                        {
                            "rule_id": "D12",
                            "observation_type": "REGISTRATION_BEFORE_EXECUTION",
                            "title": "Registration Date Precedes Execution Date",
                            "description": f"In {ea.source_document_id}, registration ({ea.raw_date}) appears before execution ({eb.raw_date}).",
                            "event_ids": [ea.event_id, eb.event_id],
                            "duration_days_min": dmin,
                        }
                    )

                # Detect potential mutation / record update gap (transaction followed by revenue snapshot on shared parcel)
                if shared_parcel and ea.event_type in {"LAND_TRANSACTION_RECORDED", "SALE_DEED_REGISTERED"} and eb.event_type == "REVENUE_RECORD_SNAPSHOT" and rel_type == "BEFORE":
                    observations.append(
                        {
                            "rule_id": "D12",
                            "observation_type": "POSSIBLE_UPDATE_GAP",
                            "title": "Transaction Followed by Revenue Record Snapshot",
                            "description": (
                                f"Recorded transaction ({ea.raw_date}) precedes revenue snapshot ({eb.raw_date}) "
                                f"by {dmin}–{dmax} days on shared parcel {min(set(ea.related_parcel_refs) & set(eb.related_parcel_refs))}. "
                                "Inspect mutation records to confirm whether update was completed."
                            ),
                            "event_ids": [ea.event_id, eb.event_id],
                            "duration_days_min": dmin,
                            "duration_days_max": dmax,
                        }
                    )

        # Temporal reconciliation of Phase 4C findings (NEVER deletes original findings!)
        reconciliations: list[TemporalReconciliationRecord] = []
        tx_events = [e for e in dated if e.event_type in {"LAND_TRANSACTION_RECORDED", "SALE_DEED_REGISTERED", "MUTATION_RECORDED"}]
        for f in (prior_findings or []):
            fid = str(f.get("id") or f.get("finding_id") or "")
            rid = str(f.get("rule_id") or "")
            sev = str(f.get("severity") or "MEDIUM")
            f_docs = {str(d) for d in (f.get("source_document_ids") or [])}
            matching_events = [e for e in dated if e.source_document_id in f_docs]

            if rid == "D05" and tx_events:
                state: ReconciliationState = "POSSIBLY_EXPLAINED"
                expl = "An intervening transaction/mutation event exists in the investigation timeline; verify chronological order before concluding conflict."
                prio = "LOW"
            elif rid == "D12" and len(matching_events) >= 2:
                roles_set = {e.date_semantic_role for e in matching_events}
                if len(roles_set) >= 2:
                    state = "HISTORICAL_DIFFERENCE"
                    expl = f"Multiple dates represent distinct semantic roles ({', '.join(sorted(roles_set))}); not necessarily contradictory."
                    prio = "INFORMATIONAL"
                else:
                    state = "PERSISTS_AFTER_TEMPORAL_REVIEW"
                    expl = "Multiple distinct dates remain under comparable roles; manual verification recommended."
                    prio = "MEDIUM"
            elif rid in {"D04", "D11"}:
                state = "PERSISTS_AFTER_TEMPORAL_REVIEW"
                expl = "Measurement/prefix discrepancy is not resolved by chronology alone."
                prio = sev
            elif not matching_events:
                state = "INSUFFICIENT_TEMPORAL_DATA"
                expl = "No dated events extracted for the involved document(s)."
                prio = sev
            else:
                state = "ADDITIONAL_EVIDENCE_REQUIRED"
                expl = "Additional dated supporting records needed for chronological resolution."
                prio = sev

            reconciliations.append(
                TemporalReconciliationRecord(
                    finding_id=fid,
                    rule_id=rid,
                    reconciliation_state=state,
                    explanation=expl,
                    supporting_event_ids=[e.event_id for e in matching_events[:4]],
                    original_severity=sev,
                    recommended_priority=prio,
                )
            )

        dur_ms = round((time.perf_counter() - t0) * 1000, 2)
        earliest = dated[0].earliest_date if dated else None
        latest = max((e.latest_date for e in dated if e.latest_date), default=None)
        span_days = None
        if earliest and latest:
            e1, e2 = _parse_iso(earliest), _parse_iso(latest)
            if e1 and e2:
                span_days = (e2 - e1).days

        summary = {
            "documents_examined": len(docs_payload),
            "date_candidates_extracted": len(events),
            "valid_normalized_dates": valid_dates,
            "invalid_dates": invalid_dates,
            "ambiguous_dates": ambiguous_dates,
            "dates_with_semantic_role": role_identified,
            "events_reconstructed": len(events),
            "dated_events": len(dated),
            "undated_events": len(events) - len(dated),
            "events_without_parcel_anchor": sum(1 for e in events if not e.related_parcel_refs),
            "temporal_relationships": len(relationships),
            "definite_orderings": definite_count,
            "uncertain_orderings": uncertain_count,
            "temporal_observations": len(observations),
            "earliest_supported_date": earliest,
            "latest_supported_date": latest,
            "time_span_days": span_days,
            "findings_reconciled": len(reconciliations),
            "findings_possibly_explained": sum(1 for r in reconciliations if r.reconciliation_state == "POSSIBLY_EXPLAINED"),
            "findings_persisting": sum(1 for r in reconciliations if r.reconciliation_state == "PERSISTS_AFTER_TEMPORAL_REVIEW"),
            "duration_ms": dur_ms,
        }
        return TemporalRunResult(
            status="COMPLETED",
            events=events,
            relationships=relationships,
            reconciliations=reconciliations,
            temporal_observations=observations,
            summary=summary,
            duration_ms=dur_ms,
        )


def query_as_of_date(events: list[dict[str, Any]], cutoff_iso: str) -> dict[str, Any]:
    """
    As-of Date view strictly separating:
    (A) events occurring by cutoff date,
    (B) records issued/recorded by cutoff date,
    (C) retrospective documents (issued after cutoff describing earlier events),
    (D) uncertain-date events (never silently included!).
    """
    cutoff = _parse_iso(cutoff_iso)
    if cutoff is None:
        return {"error": f"Invalid cutoff date '{cutoff_iso}'."}

    occurred_by: list[dict[str, Any]] = []
    recorded_by: list[dict[str, Any]] = []
    retrospective: list[dict[str, Any]] = []
    uncertain: list[dict[str, Any]] = []
    excluded_future: list[dict[str, Any]] = []

    for e in events:
        lo = _parse_iso(e.get("earliest_date"))
        hi = _parse_iso(e.get("latest_date"))
        iss = _parse_iso(e.get("document_issue_date"))
        if not lo or not hi:
            uncertain.append(e)
            continue
        if hi <= cutoff:
            occurred_by.append(e)
            if iss and iss > cutoff:
                retrospective.append(e)
        elif lo <= cutoff < hi:
            uncertain.append(e)
        else:
            excluded_future.append(e)
        if iss and iss <= cutoff:
            recorded_by.append(e)

    return {
        "as_of_date": cutoff.isoformat(),
        "events_occurred_by_date": occurred_by,
        "records_issued_by_date": recorded_by,
        "retrospective_later_records": retrospective,
        "uncertain_inclusion": uncertain,
        "excluded_after_cutoff_count": len(excluded_future),
        "disclaimer": "Displays recorded claims and available evidence only — NOT a legal historical ownership state.",
    }


def run_temporal_baseline_comparison(docs_payload: list[dict[str, Any]], prior_findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare Method A (no temporal), Method B (naive date sort), Method C (semantic-role-aware interval agent)."""
    t0 = time.perf_counter()
    a_alerts = len(prior_findings)
    a_ms = round((time.perf_counter() - t0) * 1000, 2)

    t1 = time.perf_counter()
    raw_dates = [
        str(f.get("raw_value") or "")
        for d in docs_payload
        for f in (d.get("fields") or [])
        if str(f.get("field_name") or "") in {"document_date", "assessment_year"}
    ]
    b_sorted = sorted(raw_dates)
    b_ms = round((time.perf_counter() - t1) * 1000, 2)

    agent = TemporalReasoningAgent()
    res = agent.run(TemporalRunInput(), docs_payload=docs_payload, prior_findings=prior_findings)
    return {
        "method_a_no_temporal": {"findings_total": a_alerts, "reconciled": 0, "duration_ms": a_ms},
        "method_b_naive_date_sort": {"raw_dates_sorted": len(b_sorted), "semantic_roles": 0, "duration_ms": b_ms},
        "method_c_proposed_temporal": {
            "events_reconstructed": len(res.events),
            "dates_with_semantic_role": res.summary["dates_with_semantic_role"],
            "definite_orderings": res.summary["definite_orderings"],
            "uncertain_orderings": res.summary["uncertain_orderings"],
            "findings_possibly_explained": res.summary["findings_possibly_explained"],
            "findings_persisting": res.summary["findings_persisting"],
            "duration_ms": res.duration_ms,
        },
        "note": "Diagnostic comparison only — no P/R/F1 claimed without independent human-verified labels.",
    }
