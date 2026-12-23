"""Phase 4C CrossDocumentReasoningAgent — deterministic, explainable, evidence-grounded discrepancy detection.

Strictly decision support. Never declares legal ownership, fraud, criminal liability, or title validity.
Zero LLM dependency required. Zero ground-truth leakage.
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Any

from agents.entity.normalizer import normalize_parcel_identifier, normalize_person_name
from core.contracts.discrepancy import (
    RULE_REGISTRY_VERSION_4C,
    ComparisonRecord,
    DiscrepancyExplanation,
    DiscrepancyFindingRecord,
    EligibilityStatus,
    EvidenceStrength,
    FindingClassification,
    FindingSeverity,
    ReasoningRunInput,
    ReasoningRunResult,
    compute_finding_fingerprint,
)
from rules.land_acquisition.registry import (
    PREFIX_STATE_CONVENTION,
    RULE_DEFINITIONS,
    evaluate_area_difference,
    parse_decimal_area,
)

_PREFIX_CODE_RE = re.compile(r"\b([A-Z]{2})-(?:PAT|RTC|ROR|712|KTR|MUT|DEED|SUR|TAX|DIS|SET|EC|ORD)-\d{4}-\d{3,8}\b")
_EXACT_QUALITIES = {"EXACT_MATCH", "NORMALIZED_MATCH", "HUMAN_CONFIRMED"}


def _evidence_strength_for(ev_statuses: list[str]) -> EvidenceStrength:
    if not ev_statuses:
        return "INSUFFICIENT"
    if all(s in _EXACT_QUALITIES for s in ev_statuses):
        return "STRONG"
    if any(s in _EXACT_QUALITIES for s in ev_statuses):
        return "MODERATE"
    return "LIMITED"


def _doc_parcel_keys(doc: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    for f in doc.get("fields") or []:
        fn = str(f.get("field_name") or "").lower()
        if fn in {"survey_number", "plot_number", "dag_number", "patta_number", "khatian_number", "property_identifier"}:
            nv = normalize_parcel_identifier(str(f.get("normalized_value") or f.get("raw_value") or ""))
            if nv:
                keys.add(f"{fn}:{nv}")
    return keys


def _doc_fields_by_name(doc: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [f for f in (doc.get("fields") or []) if str(f.get("field_name") or "").lower() == name]


def _make_finding(
    *,
    case_id: str | None,
    rule_id: str,
    title: str,
    description: str,
    classification: FindingClassification,
    severity: FindingSeverity,
    evidence_strength: EvidenceStrength,
    eligibility_status: EligibilityStatus,
    eligibility_reason: str,
    doc_ids: list[str],
    doc_ver_ids: list[str],
    field_ids: list[str],
    orig_vals: list[str],
    norm_vals: list[str],
    units: list[str | None],
    pages: list[int],
    word_ids: list[str],
    calc: dict[str, Any],
    ev_items: list[dict[str, Any]],
    alts: list[str],
    missing: list[str],
    action: str,
    what_observed: str,
    how_calculated: str,
    identity_certainty: str = "MODERATE",
) -> DiscrepancyFindingRecord:
    fp = compute_finding_fingerprint(
        rule_id=rule_id,
        document_ids=doc_ids,
        field_ids=field_ids,
        normalized_values=norm_vals,
    )
    meta = RULE_DEFINITIONS.get(rule_id, {})
    expl = DiscrepancyExplanation(
        what_observed=what_observed,
        records_disagree=", ".join(doc_ids) if doc_ids else "Single/missing record",
        why_compared=eligibility_reason,
        how_calculated=how_calculated,
        supporting_evidence_summary=f"{len(ev_items)} evidence item(s) linked.",
        alternative_explanations=alts,
        uncertainties=missing,
        recommended_next_check=action,
    )
    return DiscrepancyFindingRecord(
        finding_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"bhoomisetu-4c:{fp}")),
        fingerprint=fp,
        case_id=case_id,
        rule_id=rule_id,
        rule_version=RULE_REGISTRY_VERSION_4C,
        category=meta.get("category", "GENERAL"),
        title=title,
        description=description,
        classification=classification,
        severity=severity,
        evidence_strength=evidence_strength,
        identity_certainty=identity_certainty,
        source_document_ids=doc_ids,
        source_document_version_ids=doc_ver_ids,
        field_ids=field_ids,
        original_values=orig_vals,
        normalized_values=norm_vals,
        units=units,
        source_page_numbers=pages,
        ocr_word_ids=word_ids,
        comparison_calculation=calc,
        eligibility_status=eligibility_status,
        eligibility_reason=eligibility_reason,
        supporting_evidence=ev_items,
        alternative_explanations=alts,
        missing_information=missing,
        recommended_verification_action=action,
        explanation_structured=expl,
    )


class CrossDocumentReasoningAgent:
    """Deterministic, entity-aware, graph-informed Cross-Document Reasoning Agent (Phase 4C)."""

    def run(
        self,
        inp: ReasoningRunInput,
        *,
        docs_payload: list[dict[str, Any]],
        case_state: str | None = None,
    ) -> ReasoningRunResult:
        t0 = time.perf_counter()
        case_id = str(inp.investigation_case_id) if inp.investigation_case_id else None
        findings_by_fp: dict[str, DiscrepancyFindingRecord] = {}
        comparisons: list[ComparisonRecord] = []
        dups_suppressed = 0
        rules_executed: set[str] = set()

        def _add(f: DiscrepancyFindingRecord) -> None:
            nonlocal dups_suppressed
            if f.fingerprint in findings_by_fp:
                dups_suppressed += 1
                return
            findings_by_fp[f.fingerprint] = f

        n_docs = len(docs_payload)
        parcel_keys_by_doc = {str(d["document_id"]): _doc_parcel_keys(d) for d in docs_payload}

        # --- Single-document rules: D08 (missing evidence), D11 (cross-jurisdiction prefix) ---
        for d in docs_payload:
            did = str(d["document_id"])
            dvid = str(d.get("document_version_id") or "")
            d_state = str(d.get("state") or case_state or "").strip()
            missing_exp = list(d.get("missing_expected_fields") or [])

            # D08: Missing expected fields / supporting evidence
            rules_executed.add("D08")
            if missing_exp:
                _add(
                    _make_finding(
                        case_id=case_id,
                        rule_id="D08",
                        title=f"Missing Expected Field(s) in {d.get('document_name', did)}",
                        description=f"Expected research profile fields not extracted: {', '.join(missing_exp[:6])}.",
                        classification="MISSING_EVIDENCE",
                        severity="LOW",
                        evidence_strength="LIMITED",
                        eligibility_status="INSUFFICIENT_EVIDENCE",
                        eligibility_reason="Expected field absent from current document intelligence output (not proof document lacks it).",
                        doc_ids=[did],
                        doc_ver_ids=[dvid] if dvid else [],
                        field_ids=[],
                        orig_vals=[],
                        norm_vals=missing_exp[:6],
                        units=[],
                        pages=[1],
                        word_ids=[],
                        calc={"missing_fields": missing_exp},
                        ev_items=[{"document_id": did, "note": "Field absent in OCR/intelligence extraction."}],
                        alts=["OCR missed field due to image quality or layout.", "Field genuinely absent on this document type."],
                        missing=missing_exp,
                        action="Inspect the original document image to confirm whether fields are present or unreadable.",
                        what_observed=f"{len(missing_exp)} expected field(s) were not extracted from {d.get('document_name', did)}.",
                        how_calculated="Compared extracted field types against expected research document profile.",
                    )
                )

            # D11: Cross-jurisdiction reference prefix anomaly (synthetic research convention)
            rules_executed.add("D11")
            if d_state:
                for f in d.get("fields") or []:
                    raw = str(f.get("raw_value") or "")
                    for m in _PREFIX_CODE_RE.finditer(raw):
                        pref = m.group(1)
                        exp_state = PREFIX_STATE_CONVENTION.get(pref)
                        if exp_state and exp_state.lower() != d_state.lower():
                            fid = str(f.get("field_id") or "")
                            _add(
                                _make_finding(
                                    case_id=case_id,
                                    rule_id="D11",
                                    title=f"Cross-Jurisdiction Reference Prefix ({pref}-*) in {d_state}",
                                    description=(
                                        f"Reference '{raw}' carries prefix '{pref}' (convention: {exp_state}) "
                                        f"inside a document associated with {d_state}. "
                                        "Note: prefix mapping is a synthetic research convention."
                                    ),
                                    classification="REFERENCE_ANOMALY",
                                    severity="MEDIUM",
                                    evidence_strength=_evidence_strength_for([str(f.get("evidence_match_status") or "")]),
                                    eligibility_status="COMPARABLE",
                                    eligibility_reason="Reference prefix compared against document/case state jurisdiction.",
                                    doc_ids=[did],
                                    doc_ver_ids=[dvid] if dvid else [],
                                    field_ids=[fid] if fid else [],
                                    orig_vals=[raw],
                                    norm_vals=[f"{pref}:{d_state}"],
                                    units=[None],
                                    pages=[int(f.get("page_number") or 1)],
                                    word_ids=list(f.get("source_word_ids") or []),
                                    calc={"prefix": pref, "prefix_convention_state": exp_state, "document_state": d_state, "convention": "synthetic_research"},
                                    ev_items=[{"document_id": did, "field_id": fid, "value": raw, "page": int(f.get("page_number") or 1)}],
                                    alts=["Legitimate inter-state reference.", "OCR misread of 2-letter prefix.", "Synthetic generation artifact."],
                                    missing=["Official issuing authority confirmation."],
                                    action="Verify the reference prefix and issuing authority on the original certified record.",
                                    what_observed=f"Prefix '{pref}' differs from case/document state '{d_state}'.",
                                    how_calculated="Exact 2-letter prefix lookup against generic state convention map.",
                                )
                            )

        # --- Pairwise cross-document comparisons ---
        for i in range(n_docs):
            for j in range(i + 1, n_docs):
                da, db = docs_payload[i], docs_payload[j]
                ida, idb = str(da["document_id"]), str(db["document_id"])
                dvida, dvidb = str(da.get("document_version_id") or ""), str(db.get("document_version_id") or "")
                sta = str(da.get("state") or case_state or "").strip().lower()
                stb = str(db.get("state") or case_state or "").strip().lower()

                # Eligibility check: jurisdiction compatibility
                if sta and stb and sta != stb:
                    comparisons.append(
                        ComparisonRecord(
                            rule_id="ELIGIBILITY",
                            doc_a_id=ida,
                            doc_b_id=idb,
                            field_name="*",
                            eligibility_status="DIFFERENT_JURISDICTION",
                            reason=f"Different states ({sta} vs {stb}); automatic cross-state field comparison abstained.",
                        )
                    )
                    continue

                shared_parcels = parcel_keys_by_doc[ida] & parcel_keys_by_doc[idb]
                has_anchor = bool(shared_parcels)

                # D04: Land Extent Inconsistency (Decimal sq.m. precision-safe)
                rules_executed.add("D04")
                ext_a = _doc_fields_by_name(da, "land_extent")
                ext_b = _doc_fields_by_name(db, "land_extent")
                if ext_a and ext_b:
                    if not has_anchor:
                        comparisons.append(
                            ComparisonRecord(
                                rule_id="D04",
                                doc_a_id=ida,
                                doc_b_id=idb,
                                field_name="land_extent",
                                eligibility_status="DIFFERENT_ENTITY",
                                reason="No shared parcel identifier established between documents; abstained from comparing areas.",
                            )
                        )
                    else:
                        fa, fb = ext_a[0], ext_b[0]
                        sqm_a, ua, sa = parse_decimal_area(fa.get("raw_value"), (fa.get("extra") or {}).get("raw_unit"))
                        sqm_b, ub, sb = parse_decimal_area(fb.get("raw_value"), (fb.get("extra") or {}).get("raw_unit"))
                        if sqm_a is not None and sqm_b is not None:
                            calc = evaluate_area_difference(
                                sqm_a,
                                sqm_b,
                                rounding_tolerance_pct=inp.rounding_tolerance_pct,
                                rounding_tolerance_sqm=inp.rounding_tolerance_sqm,
                            )
                            outcome = calc["outcome"]
                            is_diff = outcome in {"PLAUSIBLE_ROUNDING_DIFFERENCE", "POTENTIAL_MATERIAL_DIFFERENCE"}
                            comparisons.append(
                                ComparisonRecord(
                                    rule_id="D04",
                                    doc_a_id=ida,
                                    doc_b_id=idb,
                                    field_name="land_extent",
                                    eligibility_status="COMPARABLE",
                                    reason=f"Shared parcel anchor ({min(shared_parcels)}). Outcome: {outcome}.",
                                    produced_finding=is_diff,
                                )
                            )
                            if is_diff:
                                sev: FindingSeverity = "HIGH" if outcome == "POTENTIAL_MATERIAL_DIFFERENCE" else "LOW"
                                cls: FindingClassification = "VALUE_CONFLICT" if sev == "HIGH" else "POTENTIAL_INCONSISTENCY"
                                ev_st = _evidence_strength_for([str(fa.get("evidence_match_status") or ""), str(fb.get("evidence_match_status") or "")])
                                _add(
                                    _make_finding(
                                        case_id=case_id,
                                        rule_id="D04",
                                        title="Potential Land Extent Difference",
                                        description=(
                                            f"Document {da.get('document_name', ida)} reports '{fa.get('raw_value')}' "
                                            f"({calc['normalized_a_sqm']} sq.m) while {db.get('document_name', idb)} reports "
                                            f"'{fb.get('raw_value')}' ({calc['normalized_b_sqm']} sq.m). "
                                            f"Difference: {calc['absolute_difference_sqm']} sq.m ({calc['percentage_difference']}%)."
                                        ),
                                        classification=cls,
                                        severity=sev,
                                        evidence_strength=ev_st,
                                        eligibility_status="COMPARABLE",
                                        eligibility_reason=f"Both records share parcel reference {min(shared_parcels)} and standard units.",
                                        doc_ids=[ida, idb],
                                        doc_ver_ids=[dvida, dvidb],
                                        field_ids=[str(fa.get("field_id") or ""), str(fb.get("field_id") or "")],
                                        orig_vals=[str(fa.get("raw_value") or ""), str(fb.get("raw_value") or "")],
                                        norm_vals=[f"{calc['normalized_a_sqm']} sqm", f"{calc['normalized_b_sqm']} sqm"],
                                        units=[ua, ub],
                                        pages=[int(fa.get("page_number") or 1), int(fb.get("page_number") or 1)],
                                        word_ids=list(fa.get("source_word_ids") or []) + list(fb.get("source_word_ids") or []),
                                        calc=calc,
                                        ev_items=[
                                            {"document_id": ida, "field_id": str(fa.get("field_id") or ""), "raw_value": fa.get("raw_value"), "page": int(fa.get("page_number") or 1)},
                                            {"document_id": idb, "field_id": str(fb.get("field_id") or ""), "raw_value": fb.get("raw_value"), "page": int(fb.get("page_number") or 1)},
                                        ],
                                        alts=["Rounding difference.", "Partial acquisition vs full parcel extent.", "Updated resurvey.", "OCR digit recognition error."],
                                        missing=["Confirmation of measurement scope (full vs acquired vs share)."],
                                        action="Verify original survey map and measurement scope on both source records.",
                                        what_observed=f"{fa.get('raw_value')} vs {fb.get('raw_value')} on anchored parcel {min(shared_parcels)}.",
                                        how_calculated=f"Decimal conversion to sq.m: |{calc['normalized_a_sqm']} - {calc['normalized_b_sqm']}| = {calc['absolute_difference_sqm']} sq.m ({calc['percentage_difference']}% of max).",
                                    )
                                )
                        else:
                            comparisons.append(
                                ComparisonRecord(
                                    rule_id="D04",
                                    doc_a_id=ida,
                                    doc_b_id=idb,
                                    field_name="land_extent",
                                    eligibility_status="NON_COMPARABLE",
                                    reason=f"Cannot convert units safely ({sa} vs {sb}); regional/unknown units preserved.",
                                )
                            )

                # D05: Differing claimed landholders on anchored parcel
                rules_executed.add("D05")
                if has_anchor:
                    owners_a = [
                        normalize_person_name(str(f.get("raw_value") or ""))
                        for f in _doc_fields_by_name(da, "party")
                        if f.get("semantic_role") in {"claimed_owner", "pattadar", "landholder"}
                    ]
                    owners_b = [
                        normalize_person_name(str(f.get("raw_value") or ""))
                        for f in _doc_fields_by_name(db, "party")
                        if f.get("semantic_role") in {"claimed_owner", "pattadar", "landholder"}
                    ]
                    oa = {o for o in owners_a if o}
                    ob = {o for o in owners_b if o}
                    if oa and ob and oa != ob and not (oa & ob):
                        comparisons.append(
                            ComparisonRecord(
                                rule_id="D05",
                                doc_a_id=ida,
                                doc_b_id=idb,
                                field_name="party:landholder",
                                eligibility_status="CONDITIONALLY_COMPARABLE",
                                reason=f"Shared parcel anchor ({min(shared_parcels)}) with differing recorded holder names.",
                                produced_finding=True,
                            )
                        )
                        _add(
                            _make_finding(
                                case_id=case_id,
                                rule_id="D05",
                                title="Differing Landholder Claims on Anchored Parcel",
                                description=f"Anchored parcel {min(shared_parcels)} lists {sorted(oa)} vs {sorted(ob)} across two records.",
                                classification="POTENTIAL_INCONSISTENCY",
                                severity="MEDIUM",
                                evidence_strength="MODERATE",
                                eligibility_status="CONDITIONALLY_COMPARABLE",
                                eligibility_reason="Shared parcel anchor; chronology/transfer context required before concluding conflict.",
                                doc_ids=[ida, idb],
                                doc_ver_ids=[dvida, dvidb],
                                field_ids=[],
                                orig_vals=[", ".join(sorted(oa)), ", ".join(sorted(ob))],
                                norm_vals=[", ".join(sorted(oa)), ", ".join(sorted(ob))],
                                units=[None, None],
                                pages=[1, 1],
                                word_ids=[],
                                calc={"shared_parcel": min(shared_parcels)},
                                ev_items=[
                                    {"document_id": ida, "holders": sorted(oa)},
                                    {"document_id": idb, "holders": sorted(ob)},
                                ],
                                alts=["Legitimate ownership transfer/mutation between dates.", "Co-owner/joint holder listing.", "Name spelling or OCR variation."],
                                missing=["Supporting sale deed or mutation order linking both dates."],
                                action="Check chronological order and supporting mutation/transfer records. Do NOT treat as title determination.",
                                what_observed=f"Different holder names ({sorted(oa)} vs {sorted(ob)}) on shared parcel.",
                                how_calculated="Normalized name-set comparison across anchored parcel records.",
                            )
                        )

                # D12: Temporal review candidate (mutation/sale/older dates present across anchored docs)
                rules_executed.add("D12")
                dates_a = [str(f.get("normalized_value") or f.get("raw_value") or "") for f in _doc_fields_by_name(da, "document_date")]
                dates_b = [str(f.get("normalized_value") or f.get("raw_value") or "") for f in _doc_fields_by_name(db, "document_date")]
                if has_anchor and dates_a and dates_b and set(dates_a) != set(dates_b):
                    _add(
                        _make_finding(
                            case_id=case_id,
                            rule_id="D12",
                            title="Temporal / Chronological Review Candidate",
                            description=f"Anchored parcel {min(shared_parcels)} has distinct dates across documents ({dates_a[0]} vs {dates_b[0]}). Detailed timeline reasoning deferred to Phase 4D.",
                            classification="TEMPORAL_REVIEW_REQUIRED",
                            severity="INFORMATIONAL",
                            evidence_strength="MODERATE",
                            eligibility_status="CONDITIONALLY_COMPARABLE",
                            eligibility_reason="Distinct dates on documents sharing a parcel reference.",
                            doc_ids=[ida, idb],
                            doc_ver_ids=[dvida, dvidb],
                            field_ids=[],
                            orig_vals=[dates_a[0], dates_b[0]],
                            norm_vals=[dates_a[0], dates_b[0]],
                            units=[None, None],
                            pages=[1, 1],
                            word_ids=[],
                            calc={"dates_a": dates_a[:3], "dates_b": dates_b[:3]},
                            ev_items=[{"document_id": ida, "date": dates_a[0]}, {"document_id": idb, "date": dates_b[0]}],
                            alts=["Normal multi-year record sequence.", "Pending mutation update."],
                            missing=["Phase 4D chronological timeline verification."],
                            action="Queue for Phase 4D timeline verification.",
                            what_observed=f"Multiple distinct dates ({dates_a[0]} vs {dates_b[0]}) for shared parcel.",
                            how_calculated="Exact date-set difference on anchored documents.",
                        )
                    )

        findings = list(findings_by_fp.values())
        dur_ms = round((time.perf_counter() - t0) * 1000, 2)
        summary = {
            "documents_considered": n_docs,
            "total_comparisons": len(comparisons),
            "eligible_comparisons": sum(1 for c in comparisons if c.eligibility_status in {"COMPARABLE", "CONDITIONALLY_COMPARABLE"}),
            "ineligible_or_abstained": sum(1 for c in comparisons if c.eligibility_status not in {"COMPARABLE", "CONDITIONALLY_COMPARABLE"}),
            "rules_executed": sorted(rules_executed),
            "total_findings": len(findings),
            "duplicates_suppressed": dups_suppressed,
            "by_severity": {
                s: sum(1 for f in findings if f.severity == s)
                for s in ("HIGH", "MEDIUM", "LOW", "INFORMATIONAL")
            },
            "by_classification": {
                c: sum(1 for f in findings if f.classification == c)
                for c in sorted({f.classification for f in findings})
            },
            "duration_ms": dur_ms,
        }
        return ReasoningRunResult(
            status="COMPLETED",
            findings=findings,
            comparisons=comparisons,
            summary=summary,
            duration_ms=dur_ms,
        )


def run_reasoning_baseline_comparison(docs_payload: list[dict[str, Any]], *, case_state: str | None = None) -> dict[str, Any]:
    """Compare Method A (direct raw), Method B (normalized), Method C (entity-aware contextual reasoning)."""
    n = len(docs_payload)
    # Method A: Naive direct raw-string comparison of land_extent across ALL doc pairs
    t0 = time.perf_counter()
    a_alerts = 0
    for i in range(n):
        for j in range(i + 1, n):
            ea = [str(f.get("raw_value") or "").strip() for f in _doc_fields_by_name(docs_payload[i], "land_extent")]
            eb = [str(f.get("raw_value") or "").strip() for f in _doc_fields_by_name(docs_payload[j], "land_extent")]
            if ea and eb and ea[0] != eb[0]:
                a_alerts += 1
    a_ms = round((time.perf_counter() - t0) * 1000, 2)

    # Method B: Normalized Decimal comparison across ALL doc pairs (no parcel anchoring!)
    t1 = time.perf_counter()
    b_alerts = 0
    for i in range(n):
        for j in range(i + 1, n):
            ea = _doc_fields_by_name(docs_payload[i], "land_extent")
            eb = _doc_fields_by_name(docs_payload[j], "land_extent")
            if ea and eb:
                sa, _, _ = parse_decimal_area(ea[0].get("raw_value"), None)
                sb, _, _ = parse_decimal_area(eb[0].get("raw_value"), None)
                if sa is not None and sb is not None and sa != sb:
                    b_alerts += 1
    b_ms = round((time.perf_counter() - t1) * 1000, 2)

    # Method C: Proposed entity-aware, comparability-checked reasoning
    agent = CrossDocumentReasoningAgent()
    res = agent.run(ReasoningRunInput(), docs_payload=docs_payload, case_state=case_state)
    c_area = sum(1 for f in res.findings if f.rule_id == "D04")
    return {
        "documents": n,
        "method_a_direct_raw_area_alerts": a_alerts,
        "method_a_ms": a_ms,
        "method_b_normalized_unanchored_area_alerts": b_alerts,
        "method_b_ms": b_ms,
        "method_c_proposed_anchored_area_findings": c_area,
        "method_c_total_findings": len(res.findings),
        "method_c_ineligible_abstentions": res.summary["ineligible_or_abstained"],
        "method_c_ms": res.duration_ms,
        "note": "Diagnostic comparison only — fewer alerts != higher accuracy; independent human labels required for P/R/F1.",
    }
