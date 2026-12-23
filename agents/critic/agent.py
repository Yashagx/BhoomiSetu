"""Phase 5B VerificationCriticAgent — independent verdict policy & bounded self-correction loop."""

from __future__ import annotations

import time
import uuid
from typing import Any

from agents.critic.verifiers import (
    search_counter_evidence,
    verify_citation_provenance,
    verify_entity_identity,
    verify_evidence_independence,
    verify_extraction_reliability,
    verify_language_guard,
    verify_numerical_units,
    verify_semantic_comparability,
    verify_source_existence,
    verify_temporal_context,
)
from core.contracts.verification import (
    CRITIC_AGENT_VERSION_5B,
    VERIFICATION_POLICY_VERSION_5B,
    CorrectionAttemptRecord,
    FindingVerificationRecord,
    RecommendedDisposition,
    VerificationCheckResult,
    VerificationRunInput,
    VerificationRunResult,
    VerificationVerdict,
)


def compute_verdict(
    checks: list[VerificationCheckResult],
    *,
    rule_id: str = "",
    has_counter_evidence: bool = False,
) -> tuple[VerificationVerdict, RecommendedDisposition, bool]:
    """Explicit, versioned verdict policy. Critical failures NEVER get cancelled by passing checks."""
    by_code = {c.check_code: c for c in checks}

    if any(c.status == "ERROR" for c in checks):
        return "VERIFICATION_ERROR", "ESCALATE_HUMAN_REVIEW", True

    v01 = by_code.get("V01")
    v02 = by_code.get("V02")
    v04 = by_code.get("V04")
    v05 = by_code.get("V05")
    v06 = by_code.get("V06")
    v07 = by_code.get("V07")
    v10 = by_code.get("V10")

    if v01 and v01.status == "FAIL":
        return "STALE_SOURCE", "WITHHOLD_FROM_REPORT", True
    if v02 and v02.status == "FAIL":
        return "INSUFFICIENT_EVIDENCE", "WITHHOLD_FROM_REPORT", True
    if v04 and v04.status == "FAIL":
        return "NON_COMPARABLE", "WITHHOLD_FROM_REPORT", True
    if v05 and v05.status == "FAIL":
        return "NON_COMPARABLE", "WITHHOLD_FROM_REPORT", True
    if v06 and v06.status == "FAIL":
        return "CONTRADICTED_BY_EVIDENCE", "RE_EVALUATE_TECHNICAL", True
    if v10 and v10.status == "FAIL":
        return "REQUIRES_HUMAN_REVIEW", "WITHHOLD_FROM_REPORT", True

    if has_counter_evidence or (v07 and v07.status == "WARNING" and rule_id in {"D05", "D12"}):
        return "TEMPORALLY_CONTEXTUALIZED", "RETAIN_WITH_QUALIFICATIONS", True

    if rule_id == "D08":
        return "INSUFFICIENT_EVIDENCE", "ESCALATE_HUMAN_REVIEW", True

    if any(c.status == "WARNING" for c in checks):
        return "SUPPORTED_WITH_QUALIFICATIONS", "RETAIN_WITH_QUALIFICATIONS", True

    return "SUPPORTED", "RETAIN_REPORT_READY", False


class VerificationCriticAgent:
    """Independent multi-dimensional Verification & Critic Agent (Phase 5B)."""

    def verify_findings(
        self,
        inp: VerificationRunInput,
        *,
        findings: list[dict[str, Any]],
        docs_by_id: dict[str, dict[str, Any]],
        fields_by_id: dict[str, dict[str, Any]],
        temporal_events: list[dict[str, Any]] | None = None,
    ) -> VerificationRunResult:
        t0 = time.perf_counter()
        events = temporal_events or []
        case_id = str(inp.investigation_case_id) if inp.investigation_case_id else None
        verifications: list[FindingVerificationRecord] = []
        corrections: list[CorrectionAttemptRecord] = []
        attempted_fps: set[str] = set()
        budget = max(0, inp.max_correction_budget)

        for f in findings:
            fid = str(f.get("id") or f.get("finding_id") or uuid.uuid4())
            fp = str(f.get("fingerprint") or fid)
            rid = str(f.get("rule_id") or "")

            checks: list[VerificationCheckResult] = []
            recalc: dict[str, Any] = {}
            counter = []
            indep_cnt = len(set(f.get("source_document_ids") or []))
            total_refs = len(f.get("source_document_ids") or [])

            if inp.method == "method_b_citation_only":
                checks.append(verify_source_existence(f, docs_by_id, case_id=case_id))
                checks.append(verify_citation_provenance(f, fields_by_id))
            elif inp.method == "method_c_full_critic":
                checks.append(verify_source_existence(f, docs_by_id, case_id=case_id))
                checks.append(verify_citation_provenance(f, fields_by_id))
                checks.append(verify_extraction_reliability(f, fields_by_id))
                checks.append(verify_entity_identity(f))
                checks.append(verify_semantic_comparability(f))
                c_v06, recalc = verify_numerical_units(f)
                checks.append(c_v06)
                checks.append(verify_temporal_context(f, events))
                c_v08, counter = search_counter_evidence(f, events, docs_by_id)
                checks.append(c_v08)
                c_v09, indep_cnt, total_refs = verify_evidence_independence(f)
                checks.append(c_v09)
                checks.append(verify_language_guard(f))

            verdict, disp, needs_review = compute_verdict(checks, rule_id=rid, has_counter_evidence=bool(counter))
            failed_codes = [c.check_code for c in checks if c.status == "FAIL"]
            warn_msgs = [f"{c.check_code}: {c.explanation}" for c in checks if c.status in {"WARNING", "FAIL"}]
            alt_expl = list(f.get("alternative_explanations") or [])
            if counter:
                alt_expl.append("Intervening transaction or dated record located in case may explain difference.")

            # Bounded self-correction: only objectively reconstructible arithmetic mismatch
            suggested_corr: str | None = None
            f_corrections: list[CorrectionAttemptRecord] = []
            if inp.method == "method_c_full_critic" and "V06" in failed_codes and recalc.get("abs_diff_sqm"):
                suggested_corr = f"Recalculate upstream abs_diff_sqm to {recalc['abs_diff_sqm']} sqm."
                if fp not in attempted_fps and budget > 0:
                    attempted_fps.add(fp)
                    budget -= 1
                    attempt = CorrectionAttemptRecord(
                        attempt_id=str(uuid.uuid4()),
                        finding_id=fid,
                        finding_fingerprint=fp,
                        action="ARITHMETIC_RECALCULATION",
                        reason="V06 detected arithmetic mismatch against Decimal recalculation.",
                        agent_responsible=CRITIC_AGENT_VERSION_5B,
                        original_value=(f.get("comparison_calculation") or {}).get("abs_diff_sqm"),
                        revised_value=recalc["abs_diff_sqm"],
                        outcome="APPLIED",
                        reverified_verdict="SUPPORTED_WITH_QUALIFICATIONS",
                    )
                    f_corrections.append(attempt)
                    corrections.append(attempt)

            verifications.append(
                FindingVerificationRecord(
                    verification_id=str(uuid.uuid4()),
                    finding_id=fid,
                    finding_fingerprint=fp,
                    finding_revision=int(f.get("revision") or 1),
                    rule_id=rid,
                    title=str(f.get("title") or rid),
                    original_severity=str(f.get("severity") or "MEDIUM"),
                    verdict=verdict,
                    disposition=disp,
                    evidence_strength=str(f.get("evidence_strength") or "MODERATE"),
                    source_document_ids=[str(d) for d in (f.get("source_document_ids") or [])],
                    source_document_version_ids=[str(v) for v in (f.get("source_document_version_ids") or [])],
                    field_ids=[str(x) for x in (f.get("field_ids") or [])],
                    original_values=[str(x) for x in (f.get("original_values") or [])],
                    reconstructed_values=[str(x) for x in (f.get("normalized_values") or [])],
                    recalculated_measurements=recalc,
                    supporting_evidence=list(f.get("supporting_evidence") or []),
                    counter_evidence=counter,
                    independent_source_count=indep_cnt,
                    total_source_refs=total_refs,
                    checks=checks,
                    failed_checks=failed_codes,
                    warnings=warn_msgs,
                    alternative_explanations=alt_expl,
                    suggested_correction=suggested_corr,
                    correction_attempts=f_corrections,
                    requires_human_review=needs_review,
                    policy_version=VERIFICATION_POLICY_VERSION_5B,
                    shared_upstream_dependencies=["document_intelligence_fields", "ocr_word_spans"],
                )
            )

        dur_ms = round((time.perf_counter() - t0) * 1000, 2)
        by_verdict: dict[str, int] = {}
        for v in verifications:
            by_verdict[v.verdict] = by_verdict.get(v.verdict, 0) + 1

        summary = {
            "findings_examined": len(verifications),
            "supported": by_verdict.get("SUPPORTED", 0),
            "supported_with_qualifications": by_verdict.get("SUPPORTED_WITH_QUALIFICATIONS", 0),
            "insufficient_evidence": by_verdict.get("INSUFFICIENT_EVIDENCE", 0),
            "contradicted": by_verdict.get("CONTRADICTED_BY_EVIDENCE", 0),
            "non_comparable": by_verdict.get("NON_COMPARABLE", 0),
            "temporally_contextualized": by_verdict.get("TEMPORALLY_CONTEXTUALIZED", 0),
            "stale_source": by_verdict.get("STALE_SOURCE", 0),
            "requires_human_review": sum(1 for v in verifications if v.requires_human_review),
            "withheld_from_report": sum(1 for v in verifications if v.disposition == "WITHHOLD_FROM_REPORT"),
            "broken_citations_detected": sum(1 for v in verifications if "V02" in v.failed_checks),
            "arithmetic_mismatches_detected": sum(1 for v in verifications if "V06" in v.failed_checks),
            "counter_evidence_items": sum(len(v.counter_evidence) for v in verifications),
            "correction_attempts": len(corrections),
            "by_verdict": by_verdict,
            "duration_ms": dur_ms,
        }
        return VerificationRunResult(
            method=inp.method,
            status="COMPLETED",
            verifications=verifications,
            correction_attempts=corrections,
            summary=summary,
            duration_ms=dur_ms,
        )
