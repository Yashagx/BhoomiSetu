"""Independent V01–V10 verification functions for Phase 5B Critic Agent.

Uses Decimal arithmetic for independent recalculation, strict source/citation checks,
counter-evidence retrieval, independence counting, and unsupported legal-language guards.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from core.contracts.verification import (
    CHECK_DEFINITIONS,
    CounterEvidenceItem,
    VerificationCheckResult,
)

# Authoritative area conversion factors to square metres (matches Phase 4C registry)
_UNIT_TO_SQM: dict[str, Decimal] = {
    "sqm": Decimal(1),
    "sq.m": Decimal(1),
    "sq m": Decimal(1),
    "square metre": Decimal(1),
    "square metres": Decimal(1),
    "square meter": Decimal(1),
    "square meters": Decimal(1),
    "m2": Decimal(1),
    "sqft": Decimal("0.09290304"),
    "sq.ft": Decimal("0.09290304"),
    "square feet": Decimal("0.09290304"),
    "square foot": Decimal("0.09290304"),
    "hectare": Decimal(10000),
    "hectares": Decimal(10000),
    "ha": Decimal(10000),
    "acre": Decimal("4046.8564224"),
    "acres": Decimal("4046.8564224"),
    "cent": Decimal("40.468564224"),
    "cents": Decimal("40.468564224"),
}

_FORBIDDEN_CONCLUSION_PATTERNS = re.compile(
    r"\b(fraud\s+detected|illegal\s+owner|ownership\s+proved|forged\s+document\s+confirmed|"
    r"criminal\s+activity\s+established|compensation\s+must\s+be\s+denied)\b",
    re.IGNORECASE,
)

_OCR_SUSPECT_CHARS = re.compile(r"(?:\d[OlI]|[OlI]\d)")


def _check(code: str, status: str, explanation: str, *, critical: bool = False, refs: list[str] | None = None, details: dict[str, Any] | None = None) -> VerificationCheckResult:
    return VerificationCheckResult(
        check_code=code,
        check_name=CHECK_DEFINITIONS[code],
        status=status,  # type: ignore[arg-type]
        explanation=explanation,
        critical=critical,
        evidence_refs=refs or [],
        details=details or {},
    )


def verify_source_existence(finding: dict[str, Any], docs_by_id: dict[str, dict[str, Any]], *, case_id: str | None = None) -> VerificationCheckResult:
    """V01 — Verify case, document, version, and field existence."""
    doc_ids = [str(d) for d in (finding.get("source_document_ids") or [])]
    if not doc_ids:
        return _check("V01", "FAIL", "Finding cites no source documents.", critical=True)

    missing = [d for d in doc_ids if d not in docs_by_id]
    if missing:
        return _check("V01", "FAIL", f"Referenced document(s) missing from case: {', '.join(missing)}.", critical=True, refs=missing)

    cross_case = [d for d in doc_ids if case_id and docs_by_id[d].get("case_id") and str(docs_by_id[d]["case_id"]) != str(case_id)]
    if cross_case:
        return _check("V01", "FAIL", f"Cross-case document reference detected: {', '.join(cross_case)}.", critical=True, refs=cross_case)

    distinct_cases = {str(docs_by_id[d]["case_id"]) for d in doc_ids if docs_by_id[d].get("case_id")}
    if len(distinct_cases) > 1:
        return _check("V01", "FAIL", f"Finding mixes documents from multiple cases: {', '.join(sorted(distinct_cases))}.", critical=True, refs=doc_ids)

    cited_vers = [str(v) for v in (finding.get("source_document_version_ids") or [])]
    stale = []
    for d in doc_ids:
        active_ver = str(docs_by_id[d].get("document_version_id") or "")
        if active_ver and cited_vers and active_ver not in cited_vers:
            stale.append(d)
    if stale:
        return _check("V01", "WARNING", f"Document version may be outdated for: {', '.join(stale)}.", refs=stale, details={"stale_docs": stale})

    return _check("V01", "PASS", f"All {len(doc_ids)} source document(s) exist and belong to this case.", refs=doc_ids)


def verify_citation_provenance(finding: dict[str, Any], fields_by_id: dict[str, dict[str, Any]]) -> VerificationCheckResult:
    """V02 — Reconstruct cited OCR text and compare against finding's claimed values."""
    fids = [str(f) for f in (finding.get("field_ids") or [])]
    orig_vals = [str(v).strip() for v in (finding.get("original_values") or []) if str(v).strip()]
    if not fids:
        if finding.get("rule_id") == "D08":
            return _check("V02", "NOT_APPLICABLE", "Missing-evidence finding (D08) has no cited field span.")
        return _check("V02", "WARNING", "No field_ids attached to verify citation span.")

    missing_fields = [fid for fid in fids if fid not in fields_by_id]
    if missing_fields:
        return _check("V02", "FAIL", f"Referenced field(s) not found: {', '.join(missing_fields)}.", critical=True, refs=missing_fields)

    mismatches: list[str] = []
    for fid in fids:
        fd = fields_by_id[fid]
        support = str(fd.get("supporting_text") or fd.get("raw_value") or "").strip().lower()
        val = str(fd.get("raw_value") or "").strip().lower()
        if not support:
            mismatches.append(fid)
            continue
        if val and val not in support and orig_vals and not any(ov.lower() in support for ov in orig_vals):
            mismatches.append(fid)

    if mismatches:
        return _check(
            "V02",
            "FAIL",
            f"Citation text does not support claimed value for field(s): {', '.join(mismatches)}.",
            critical=True,
            refs=mismatches,
        )
    return _check("V02", "PASS", f"Reconstructed citation text agrees across {len(fids)} field(s).", refs=fids)


def verify_extraction_reliability(finding: dict[str, Any], fields_by_id: dict[str, dict[str, Any]]) -> VerificationCheckResult:
    """V03 — Detect potential OCR substitution characters (0/O, 1/I/l) or low-confidence extraction."""
    fids = [str(f) for f in (finding.get("field_ids") or []) if str(f) in fields_by_id]
    suspects: list[str] = []
    low_match: list[str] = []
    for fid in fids:
        fd = fields_by_id[fid]
        raw = str(fd.get("raw_value") or "")
        if _OCR_SUSPECT_CHARS.search(raw):
            suspects.append(f"{fid}:{raw}")
        ev_status = str(fd.get("evidence_match_status") or "")
        if ev_status in {"UNSUPPORTED", "REQUIRES_REVIEW", "AMBIGUOUS_MATCH"}:
            low_match.append(f"{fid}:{ev_status}")
    if suspects or low_match:
        parts = []
        if suspects:
            parts.append(f"potential OCR confusion ({', '.join(suspects[:3])})")
        if low_match:
            parts.append(f"uncertain span match ({', '.join(low_match[:3])})")
        return _check("V03", "WARNING", "Extraction reliability concern: " + "; ".join(parts) + ".", details={"suspects": suspects, "low_match": low_match})
    return _check("V03", "PASS", "No obvious OCR substitution or uncertain match flags detected.")


def verify_entity_identity(finding: dict[str, Any]) -> VerificationCheckResult:
    """V04 — Verify parcel/person identity basis without trusting weak links or missing metadata."""
    rule_id = str(finding.get("rule_id") or "")
    if rule_id in {"D08", "D11"}:
        return _check("V04", "NOT_APPLICABLE", f"Rule {rule_id} does not depend on cross-document entity identity matching.")
    elig = str(finding.get("eligibility_status") or "")
    raw_ident = finding.get("identity_certainty")
    if elig in {"DIFFERENT_ENTITY", "DIFFERENT_JURISDICTION"}:
        return _check("V04", "FAIL", f"Records concern incompatible entities/jurisdictions ({elig}).", critical=True)
    if not raw_ident:
        return _check("V04", "UNKNOWN", "Identity certainty metadata absent; cannot automatically verify anchor compatibility.")
    ident = str(raw_ident).upper()
    if ident in {"LOW", "UNCERTAIN", "UNRESOLVED"}:
        return _check("V04", "WARNING", f"Entity identity certainty is {ident}; manual anchor confirmation recommended.")
    return _check("V04", "PASS", f"Identity basis acceptable for review ({ident}).")


def verify_semantic_comparability(finding: dict[str, Any]) -> VerificationCheckResult:
    """V05 — Check measurement scopes, party roles, and semantic compatibility."""
    rule_id = str(finding.get("rule_id") or "")
    if rule_id == "D08":
        return _check("V05", "NOT_APPLICABLE", "Missing-evidence finding (D08) does not compare two semantic values.")
    elig = str(finding.get("eligibility_status") or "")
    if elig in {"NON_COMPARABLE", "DIFFERENT_SEMANTIC_ROLE"}:
        return _check("V05", "FAIL", f"Upstream records are semantically non-comparable ({elig}).", critical=True)
    calc = finding.get("comparison_calculation") or {}
    scopes = [str(s).lower() for s in (calc.get("scopes") or []) if s]
    if len(set(scopes)) > 1:
        return _check("V05", "FAIL", f"Incompatible measurement scopes compared: {', '.join(sorted(set(scopes)))}.", critical=True)
    roles = [str(r).lower() for r in (calc.get("roles") or []) if r]
    if "taxpayer" in roles and any(r in roles for r in ("claimed_owner", "owner", "recorded_owner")):
        return _check("V05", "WARNING", "Taxpayer reference compared against claimed owner role; legal ownership cannot be inferred.")
    if rule_id == "D04" and not scopes:
        return _check("V05", "UNKNOWN", "Measurement scope metadata missing for D04 comparison; cannot assume identical scope.")
    return _check("V05", "PASS", "Semantic role and attribute comparability check passed.")


def _parse_area(val: str | None, unit: str | None) -> tuple[Decimal | None, str | None]:
    if not val:
        return None, None
    s = str(val).strip()
    m = re.match(r"([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z.\s²2]+)?", s)
    if not m:
        return None, None
    try:
        num = Decimal(m.group(1))
    except InvalidOperation:
        return None, None
    u = (unit or m.group(2) or "").strip().lower()
    if u in _UNIT_TO_SQM:
        return (num * _UNIT_TO_SQM[u]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), u
    return None, u or None


def verify_numerical_units(finding: dict[str, Any]) -> tuple[VerificationCheckResult, dict[str, Any]]:
    """V06 — Independently recalculate area/unit differences using Decimal arithmetic."""
    if str(finding.get("rule_id") or "") != "D04":
        return _check("V06", "NOT_APPLICABLE", "Not a numerical measurement comparison rule."), {}

    vals = finding.get("original_values") or []
    units = finding.get("units") or []
    if len(vals) < 2:
        return _check("V06", "UNKNOWN", "Fewer than two measurement values available to recalculate."), {}

    u0 = units[0] if len(units) > 0 else None
    u1 = units[1] if len(units) > 1 else None
    a_sqm, ua = _parse_area(str(vals[0]), str(u0) if u0 else None)
    b_sqm, ub = _parse_area(str(vals[1]), str(u1) if u1 else None)
    if a_sqm is None or b_sqm is None:
        return _check("V06", "WARNING", f"Unsupported or ambiguous unit ({ua or u0}, {ub or u1}); no conversion fabricated."), {"raw_values": vals}

    diff_sqm = abs(a_sqm - b_sqm)
    denom = max(a_sqm, b_sqm)
    pct_diff = ((diff_sqm / denom) * Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if denom > 0 else Decimal(0)
    recalc = {
        "a_sqm": str(a_sqm),
        "b_sqm": str(b_sqm),
        "abs_diff_sqm": str(diff_sqm),
        "pct_diff_max_denom": str(pct_diff),
        "unit_a": ua,
        "unit_b": ub,
    }

    upstream_calc = finding.get("comparison_calculation") or {}
    up_diff = upstream_calc.get("abs_diff_sqm") or upstream_calc.get("difference_sqm")
    if up_diff is not None:
        try:
            if abs(Decimal(str(up_diff)) - diff_sqm) > Decimal("1.00"):
                return (
                    _check(
                        "V06",
                        "FAIL",
                        f"Arithmetic mismatch: upstream difference {up_diff} sqm vs independent {diff_sqm} sqm.",
                        critical=True,
                        details=recalc,
                    ),
                    recalc,
                )
        except InvalidOperation:
            pass
    return _check("V06", "PASS", f"Independently verified: {a_sqm} sqm vs {b_sqm} sqm (diff {diff_sqm} sqm, {pct_diff}%).", details=recalc), recalc


def verify_temporal_context(finding: dict[str, Any], temporal_events: list[dict[str, Any]]) -> VerificationCheckResult:
    """V07 — Determine whether dated events contextualize or explain temporally applicable findings."""
    rule_id = str(finding.get("rule_id") or "")
    if rule_id in {"D08", "D11"}:
        return _check("V07", "NOT_APPLICABLE", f"Rule {rule_id} is non-temporal; chronological ordering is not required.")
    doc_ids = {str(d) for d in (finding.get("source_document_ids") or [])}
    rel_events = [e for e in temporal_events if str(e.get("source_document_id") or "") in doc_ids]
    if not rel_events:
        if rule_id == "D04":
            return _check("V07", "NOT_APPLICABLE", "No temporal events linked; pure numerical comparison remains evaluable independently.")
        return _check("V07", "UNKNOWN", "No temporal events linked to the cited documents.")

    amb = [e for e in rel_events if e.get("date_precision") in {"AMBIGUOUS", "INVALID"}]
    if amb:
        return _check("V07", "WARNING", f"{len(amb)} linked event(s) have ambiguous or invalid date precision.")

    distinct_dates = sorted({str(e["normalized_date"]) for e in rel_events if e.get("normalized_date")})
    if len(distinct_dates) >= 2 and rule_id in {"D05", "D12"}:
        return _check(
            "V07",
            "WARNING",
            f"Multiple dates recorded ({distinct_dates[0]} to {distinct_dates[-1]}); difference may reflect historical change.",
            details={"distinct_dates": distinct_dates},
        )
    return _check("V07", "PASS", f"Temporal context checked across {len(rel_events)} event(s).")


def search_counter_evidence(finding: dict[str, Any], temporal_events: list[dict[str, Any]], docs_by_id: dict[str, dict[str, Any]]) -> tuple[VerificationCheckResult, list[CounterEvidenceItem]]:
    """V08 — Retrieve eligible counter-evidence (e.g., intervening sale deeds or newer records)."""
    doc_ids = {str(d) for d in (finding.get("source_document_ids") or [])}
    counter: list[CounterEvidenceItem] = []

    if finding.get("rule_id") in {"D05", "D04"}:
        for e in temporal_events:
            if e.get("event_type") in {"SALE_DEED_EXECUTED", "SALE_DEED_REGISTERED", "MUTATION_RECORDED"} and str(e.get("source_document_id")) not in doc_ids:
                counter.append(
                    CounterEvidenceItem(
                        source_document_id=str(e.get("source_document_id")),
                        evidence_kind="INTERVENING_TRANSACTION_EVENT",
                        summary=f"Recorded {e.get('event_type')} ({e.get('raw_date') or 'undated'}) may contextualize difference.",
                        raw_value=e.get("raw_date"),
                        event_date=e.get("normalized_date"),
                        relationship="POSSIBLY_EXPLAINS",
                    )
                )

    if counter:
        return _check("V08", "WARNING", f"Found {len(counter)} potential counter-evidence item(s) in case records.", details={"count": len(counter)}), counter
    return _check("V08", "PASS", "No contradicting transaction or intervening record located in case."), counter


def verify_evidence_independence(finding: dict[str, Any]) -> tuple[VerificationCheckResult, int, int]:
    """V09 — Prevent duplicate document IDs/fields from inflating independent corroboration."""
    doc_ids = [str(d) for d in (finding.get("source_document_ids") or [])]
    uniq = set(doc_ids)
    total = len(doc_ids)
    indep = len(uniq)
    if total > indep:
        return _check("V09", "WARNING", f"Duplicate source references collapsed ({total} refs → {indep} unique document(s))."), indep, total
    return _check("V09", "PASS", f"Evidence references represent {indep} distinct document(s)."), indep, total


def verify_language_guard(finding: dict[str, Any]) -> VerificationCheckResult:
    """V10 — Flag unsupported legal/fraud conclusions in generated titles or descriptions."""
    text = f"{finding.get('title') or ''} {finding.get('description') or ''}"
    m = _FORBIDDEN_CONCLUSION_PATTERNS.search(text)
    if m:
        return _check(
            "V10",
            "FAIL",
            f"Overstated legal/fraud conclusion detected: '{m.group(0)}'. Qualify wording to evidence-grounded language.",
            critical=True,
        )
    return _check("V10", "PASS", "Wording remains appropriately evidence-grounded.")
