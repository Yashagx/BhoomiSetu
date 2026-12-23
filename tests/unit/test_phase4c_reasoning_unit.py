"""Phase 4C unit tests: D01-D12 rules, Decimal area math, comparability abstentions, Phase 4B semantic fix."""

from __future__ import annotations

from agents.entity.agent import EntityIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from core.contracts.discrepancy import ReasoningRunInput, compute_finding_fingerprint
from core.contracts.entity_intelligence import EntityIntelligenceInput
from rules.land_acquisition.registry import evaluate_area_difference, parse_decimal_area


def _doc(did: str, state: str, fields: list[dict], missing: list[str] | None = None) -> dict:
    return {
        "document_id": did,
        "document_name": did,
        "document_version_id": f"{did}-v1",
        "state": state,
        "missing_expected_fields": missing or [],
        "fields": fields,
    }


def test_decimal_area_equivalence_rounding_and_material_difference() -> None:
    s1, _, _ = parse_decimal_area("0.82", "hectares")
    s2, _, _ = parse_decimal_area("0.84", "hectares")
    assert s1 is not None and s2 is not None
    res = evaluate_area_difference(s1, s2, rounding_tolerance_pct=1.0, rounding_tolerance_sqm=10.0)
    assert res["normalized_a_sqm"] == "8200.00"
    assert res["normalized_b_sqm"] == "8400.00"
    assert res["absolute_difference_sqm"] == "200.00"
    assert res["outcome"] == "POTENTIAL_MATERIAL_DIFFERENCE"

    # Exact unit-converted equivalence: 1 ha == 10000 sq.m
    sh, _, _ = parse_decimal_area("1", "hectare")
    sm, _, _ = parse_decimal_area("10000", "sqm")
    assert sh is not None and sm is not None
    assert evaluate_area_difference(sh, sm)["outcome"] == "EXACT_OR_CONVERTED_EQUIVALENCE"

    # Regional unit preserved unconverted
    sb, _, st = parse_decimal_area("2.5", "bigha")
    assert sb is None and st == "UNKNOWN_OR_REGIONAL_UNIT"


def test_d04_material_diff_and_unanchored_abstention() -> None:
    agent = CrossDocumentReasoningAgent()
    d_a = _doc("d1", "Maharashtra", [
        {"field_id": "f1", "field_name": "survey_number", "raw_value": "77/3", "evidence_match_status": "EXACT_MATCH"},
        {"field_id": "f2", "field_name": "land_extent", "raw_value": "0.82 hectares", "evidence_match_status": "EXACT_MATCH"},
    ])
    d_b = _doc("d2", "Maharashtra", [
        {"field_id": "f3", "field_name": "survey_number", "raw_value": "77/3", "evidence_match_status": "EXACT_MATCH"},
        {"field_id": "f4", "field_name": "land_extent", "raw_value": "0.84 hectares", "evidence_match_status": "EXACT_MATCH"},
    ])
    res = agent.run(ReasoningRunInput(), docs_payload=[d_a, d_b], case_state="Maharashtra")
    d04 = [f for f in res.findings if f.rule_id == "D04"]
    assert len(d04) == 1
    assert d04[0].severity == "HIGH"
    assert d04[0].comparison_calculation["absolute_difference_sqm"] == "200.00"

    # Different parcels must abstain from D04
    d_other = _doc("d3", "Maharashtra", [
        {"field_id": "f5", "field_name": "survey_number", "raw_value": "999/1", "evidence_match_status": "EXACT_MATCH"},
        {"field_id": "f6", "field_name": "land_extent", "raw_value": "5.0 hectares", "evidence_match_status": "EXACT_MATCH"},
    ])
    res2 = agent.run(ReasoningRunInput(), docs_payload=[d_a, d_other], case_state="Maharashtra")
    assert not any(f.rule_id == "D04" for f in res2.findings)
    assert any(c.eligibility_status == "DIFFERENT_ENTITY" for c in res2.comparisons)


def test_d08_d11_d05_d12_and_fingerprint_order_independence() -> None:
    agent = CrossDocumentReasoningAgent()
    d_a = _doc("d1", "Maharashtra", [
        {"field_id": "f1", "field_name": "survey_number", "raw_value": "77/3", "evidence_match_status": "EXACT_MATCH"},
        {"field_id": "f2", "field_name": "document_number", "raw_value": "TN-PAT-2026-00184", "evidence_match_status": "EXACT_MATCH"},
        {"field_id": "f3", "field_name": "party", "semantic_role": "claimed_owner", "raw_value": "Ramesh Kumar"},
        {"field_id": "f4", "field_name": "document_date", "raw_value": "2024-01-10"},
    ], missing=["land_extent"])
    d_b = _doc("d2", "Maharashtra", [
        {"field_id": "f5", "field_name": "survey_number", "raw_value": "77/3", "evidence_match_status": "EXACT_MATCH"},
        {"field_id": "f6", "field_name": "party", "semantic_role": "claimed_owner", "raw_value": "Suresh Patil"},
        {"field_id": "f7", "field_name": "document_date", "raw_value": "2026-05-12"},
    ])
    res = agent.run(ReasoningRunInput(), docs_payload=[d_a, d_b], case_state="Maharashtra")
    rules = {f.rule_id for f in res.findings}
    assert {"D05", "D08", "D11", "D12"}.issubset(rules)

    # Order-independent fingerprint
    fp1 = compute_finding_fingerprint(rule_id="D04", document_ids=["d1", "d2"], field_ids=["f1", "f2"], normalized_values=["8200", "8400"])
    fp2 = compute_finding_fingerprint(rule_id="D04", document_ids=["d2", "d1"], field_ids=["f2", "f1"], normalized_values=["8400", "8200"])
    assert fp1 == fp2


def test_phase4b_fix_document_never_claimed_owner_target() -> None:
    """When a doc has a claimed_owner person but NO parcel entity, emit MENTIONED_IN -> DOCUMENT (never CLAIMED_OWNER_OF -> DOCUMENT!)."""
    ent_agent = EntityIntelligenceAgent()
    docs = [
        {
            "document_id": "11111111-1111-1111-1111-111111111111",
            "document_name": "no_parcel.png",
            "state": "Tamil Nadu",
            "fields": [
                {"field_id": "f1", "field_group": "parties", "field_name": "party", "semantic_role": "claimed_owner", "raw_value": "Ramesh Kumar", "page_number": 1, "source_word_ids": ["p1-w1"], "evidence_match_status": "EXACT_MATCH"},
            ],
        }
    ]
    res = ent_agent.run(EntityIntelligenceInput(), docs_payload=docs)
    for r in res.relationships:
        assert r.relationship_type != "CLAIMED_OWNER_OF"
    assert any(r.relationship_type == "MENTIONED_IN" for r in res.relationships)
