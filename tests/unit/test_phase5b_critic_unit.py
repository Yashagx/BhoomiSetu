"""Phase 5B unit tests: V01-V10 checks, verdict non-cancellation, Decimal math, bounded corrections."""

from __future__ import annotations

from agents.critic.agent import VerificationCriticAgent
from core.contracts.verification import VerificationRunInput


def _fixtures():
    docs = {
        "d1": {"id": "d1", "case_id": "c1", "document_version_id": "v1"},
        "d2": {"id": "d2", "case_id": "c1", "document_version_id": "v2"},
    }
    fields = {
        "f1": {"id": "f1", "raw_value": "0.82", "supporting_text": "Extent 0.82 hectares", "evidence_match_status": "EXACT_MATCH"},
        "f2": {"id": "f2", "raw_value": "0.84", "supporting_text": "Extent 0.84 hectares", "evidence_match_status": "EXACT_MATCH"},
    }
    return docs, fields


def test_supported_finding_remains_supported():
    docs, fields = _fixtures()
    critic = VerificationCriticAgent()
    res = critic.verify_findings(
        VerificationRunInput(),
        findings=[
            {
                "id": "f-ok",
                "fingerprint": "fp-ok",
                "rule_id": "D04",
                "title": "Recorded land extent differs",
                "description": "Values differ across records.",
                "severity": "MEDIUM",
                "source_document_ids": ["d1", "d2"],
                "source_document_version_ids": ["v1", "v2"],
                "field_ids": ["f1", "f2"],
                "original_values": ["0.82", "0.84"],
                "units": ["hectares", "hectares"],
                "comparison_calculation": {"abs_diff_sqm": "200.00"},
            }
        ],
        docs_by_id=docs,
        fields_by_id=fields,
    )
    v = res.verifications[0]
    assert v.verdict == "SUPPORTED"
    assert v.disposition == "RETAIN_REPORT_READY"
    assert v.recalculated_measurements["abs_diff_sqm"] == "200.00"


def test_arithmetic_mismatch_triggers_bounded_correction_and_blocks_supported():
    docs, fields = _fixtures()
    critic = VerificationCriticAgent()
    res = critic.verify_findings(
        VerificationRunInput(max_correction_budget=1),
        findings=[
            {
                "id": "f-math",
                "fingerprint": "fp-math",
                "rule_id": "D04",
                "title": "Area mismatch",
                "description": "Wrong upstream calculation.",
                "severity": "HIGH",
                "source_document_ids": ["d1", "d2"],
                "source_document_version_ids": ["v1", "v2"],
                "field_ids": ["f1", "f2"],
                "original_values": ["0.82", "0.84"],
                "units": ["hectares", "hectares"],
                "comparison_calculation": {"abs_diff_sqm": "500.00"},
            }
        ],
        docs_by_id=docs,
        fields_by_id=fields,
    )
    v = res.verifications[0]
    assert v.verdict == "CONTRADICTED_BY_EVIDENCE"
    assert "V06" in v.failed_checks
    assert len(v.correction_attempts) == 1
    assert v.correction_attempts[0].revised_value == "200.00"


def test_forbidden_fraud_language_flagged_v10():
    docs, fields = _fixtures()
    critic = VerificationCriticAgent()
    res = critic.verify_findings(
        VerificationRunInput(),
        findings=[
            {
                "id": "f-lang",
                "fingerprint": "fp-lang",
                "rule_id": "D04",
                "title": "Fraud detected in deed",
                "source_document_ids": ["d1", "d2"],
                "source_document_version_ids": ["v1", "v2"],
                "field_ids": ["f1", "f2"],
                "original_values": ["0.82", "0.84"],
                "units": ["hectares", "hectares"],
                "comparison_calculation": {"abs_diff_sqm": "200.00"},
            }
        ],
        docs_by_id=docs,
        fields_by_id=fields,
    )
    v = res.verifications[0]
    assert v.verdict == "REQUIRES_HUMAN_REVIEW"
    assert "V10" in v.failed_checks
    assert v.disposition == "WITHHOLD_FROM_REPORT"


def test_missing_source_overrides_all_other_checks():
    _, fields = _fixtures()
    critic = VerificationCriticAgent()
    res = critic.verify_findings(
        VerificationRunInput(),
        findings=[
            {
                "id": "f-miss",
                "fingerprint": "fp-miss",
                "rule_id": "D04",
                "title": "Extent differs",
                "source_document_ids": ["missing-doc"],
                "field_ids": ["f1", "f2"],
                "original_values": ["0.82", "0.84"],
                "units": ["hectares", "hectares"],
                "comparison_calculation": {"abs_diff_sqm": "200.00"},
            }
        ],
        docs_by_id={},
        fields_by_id=fields,
    )
    assert res.verifications[0].verdict == "STALE_SOURCE"
    assert res.verifications[0].disposition == "WITHHOLD_FROM_REPORT"


def test_counter_evidence_retrieved_for_d05():
    docs, fields = _fixtures()
    critic = VerificationCriticAgent()
    events = [
        {"event_id": "e1", "event_type": "SALE_DEED_REGISTERED", "raw_date": "10/06/2023", "normalized_date": "2023-06-10", "date_precision": "EXACT_DAY", "source_document_id": "d2"},
    ]
    res = critic.verify_findings(
        VerificationRunInput(),
        findings=[
            {
                "id": "f-d05",
                "fingerprint": "fp-d05",
                "rule_id": "D05",
                "title": "Differing recorded holder",
                "source_document_ids": ["d1"],
                "source_document_version_ids": ["v1"],
                "field_ids": ["f1"],
            }
        ],
        docs_by_id=docs,
        fields_by_id=fields,
        temporal_events=events,
    )
    v = res.verifications[0]
    assert v.verdict == "TEMPORALLY_CONTEXTUALIZED"
    assert len(v.counter_evidence) == 1
