"""Phase 4A unit tests: multilingual normalization, explainable matching, parcel rules, transitive conflict blocking, baselines."""

from __future__ import annotations

from agents.entity.agent import (
    EntityIntelligenceAgent,
    _cluster_mentions_conservative,
    run_baseline_comparison,
)
from agents.entity.matcher import compare_org_mentions, compare_parcel_mentions, compare_person_mentions
from agents.entity.normalizer import detect_script, normalize_person_name
from core.contracts.entity_intelligence import (
    EntityCandidateMatch,
    EntityIntelligenceInput,
    EntityMentionRecord,
)


def _pm(mid: str, raw: str, *, role: str = "claimed_owner", doc: str = "d1", **ctx) -> EntityMentionRecord:
    return EntityMentionRecord(
        mention_id=mid,
        document_id=doc,
        entity_type="PERSON",
        semantic_role=role,
        raw_value=raw,
        normalized_value=normalize_person_name(raw),
        script=detect_script(raw),
        context_attributes=ctx,
    )


def _lm(mid: str, raw: str, ns: str = "survey_number", **ctx) -> EntityMentionRecord:
    return EntityMentionRecord(
        mention_id=mid,
        document_id="d1",
        entity_type="LAND_PARCEL",
        semantic_role=ns,
        raw_value=raw,
        normalized_value=raw.lower().replace(" ", ""),
        context_attributes={"namespace": ns, **ctx},
    )


def test_person_variants_and_conflicts() -> None:
    a = _pm("m1", "Shri Rajesh Kumar", village="Thanjavur", parcel_refs=["57/2aa"])
    b = _pm("m2", "RAJESH KUMAR", village="Thanjavur", parcel_refs=["57/2aa"], doc="d2")
    c = _pm("m3", "Kumar Rajesh", village="Thanjavur", doc="d3")
    d = _pm("m4", "R. Kumar", village="Thanjavur", doc="d4")

    assert compare_person_mentions(a, b).match_status == "STRONG_CANDIDATE"
    assert compare_person_mentions(a, c).match_status in {"STRONG_CANDIDATE", "POSSIBLE_MATCH"}
    assert compare_person_mentions(a, d).match_status in {"STRONG_CANDIDATE", "POSSIBLE_MATCH"}

    # Identical name with conflicting identifier must be CONFLICTING_IDENTITY
    id1 = _pm("i1", "Rajesh Kumar", identifier="PAT-100")
    id2 = _pm("i2", "Rajesh Kumar", identifier="PAT-999")
    assert compare_person_mentions(id1, id2).match_status == "CONFLICTING_IDENTITY"

    # Incompatible contextual roles (father vs owner, witness vs purchaser, officer vs owner)
    f = _pm("f1", "Rajesh Kumar", role="father")
    assert compare_person_mentions(a, f).match_status == "CONFLICTING_IDENTITY"
    w = _pm("w1", "Suresh Rao", role="witness")
    p = _pm("p1", "Suresh Rao", role="purchaser")
    assert compare_person_mentions(w, p).match_status == "CONFLICTING_IDENTITY"
    o = _pm("o1", "A. Verma", role="issuing_officer")
    l_ = _pm("l1", "A. Verma", role="claimed_owner")
    assert compare_person_mentions(o, l_).match_status == "CONFLICTING_IDENTITY"


def test_multilingual_script_preservation_and_cross_script_review() -> None:
    ta = _pm("t1", "திரு ரமேஷ் குமார்")
    en = _pm("e1", "Ramesh Kumar")
    assert ta.script == "tamil"
    assert "ரமேஷ்" in ta.normalized_value
    mc = compare_person_mentions(ta, en)
    assert mc.match_status == "REQUIRES_REVIEW"


def test_parcel_namespace_jurisdiction_and_area_disagreement() -> None:
    # Different states with identical survey number MUST NOT merge
    tn = _lm("p1", "57/2AA", state="Tamil Nadu", village="Thanjavur")
    ka = _lm("p2", "57/2AA", state="Karnataka", village="Thanjavur")
    assert compare_parcel_mentions(tn, ka).parcel_relation == "DISTINCT_PARCEL"

    # Parent survey vs subdivision
    parent = _lm("p3", "57", state="Tamil Nadu", village="Thanjavur")
    sub = _lm("p4", "57/2AA", state="Tamil Nadu", village="Thanjavur")
    assert compare_parcel_mentions(parent, sub).parcel_relation == "POSSIBLE_SUBDIVISION"

    # Different namespaces (khatian vs dag)
    kh = _lm("p5", "123", ns="khatian_number", state="West Bengal", village="Kalyani")
    dg = _lm("p6", "123", ns="dag_number", state="West Bengal", village="Kalyani")
    assert compare_parcel_mentions(kh, dg).match_status != "STRONG_CANDIDATE"

    # Same parcel with area disagreement preserves relationship for review
    a1 = _lm("p7", "57/2AA", state="Tamil Nadu", village="Thanjavur", area_sqm="5000")
    a2 = _lm("p8", "57/2AA", state="Tamil Nadu", village="Thanjavur", area_sqm="4200")
    res = compare_parcel_mentions(a1, a2)
    assert res.parcel_relation == "SAME_PARCEL_CANDIDATE"
    assert any("Area disagreement" in c for c in res.conflicting_features)


def test_org_branch_distinction_and_transitive_conflict_blocking() -> None:
    b1 = EntityMentionRecord(mention_id="o1", document_id="d1", entity_type="ORGANIZATION", raw_value="State Bank", normalized_value="state bank", context_attributes={"state": "Tamil Nadu", "branch": "Chennai"})
    b2 = EntityMentionRecord(mention_id="o2", document_id="d2", entity_type="ORGANIZATION", raw_value="State Bank", normalized_value="state bank", context_attributes={"state": "Tamil Nadu", "branch": "Madurai"})
    assert compare_org_mentions(b1, b2).match_status == "CONFLICTING_IDENTITY"

    # Transitive conflict: A~B (strong), B~C (strong), A conflicts with C -> must NOT put A and C in same cluster!
    ma = _pm("A", "Rajesh K")
    mb = _pm("B", "Rajesh Kumar")
    mc = _pm("C", "Rajesh K.")
    matches = [
        EntityCandidateMatch(match_id="1", entity_type="PERSON", mention_a_id="A", mention_b_id="B", raw_value_a="A", raw_value_b="B", normalized_a="a", normalized_b="b", similarity_score=0.9, match_status="STRONG_CANDIDATE"),
        EntityCandidateMatch(match_id="2", entity_type="PERSON", mention_a_id="B", mention_b_id="C", raw_value_a="B", raw_value_b="C", normalized_a="b", normalized_b="c", similarity_score=0.88, match_status="STRONG_CANDIDATE"),
        EntityCandidateMatch(match_id="3", entity_type="PERSON", mention_a_id="A", mention_b_id="C", raw_value_a="A", raw_value_b="C", normalized_a="a", normalized_b="c", similarity_score=0.2, match_status="CONFLICTING_IDENTITY"),
    ]
    entities = _cluster_mentions_conservative([ma, mb, mc], matches)
    for ent in entities:
        assert not ({"A", "C"}.issubset(set(ent.mention_ids)))


def test_agent_run_and_baseline_comparison() -> None:
    agent = EntityIntelligenceAgent()
    docs = [
        {
            "document_id": "11111111-1111-1111-1111-111111111111",
            "document_name": "doc1",
            "state": "Tamil Nadu",
            "village": "Thanjavur",
            "fields": [
                {"field_id": "f1", "field_group": "parties", "field_name": "party", "semantic_role": "claimed_owner", "raw_value": "Ramesh Kumar", "page_number": 1, "source_word_ids": ["p1-w1"], "evidence_match_status": "EXACT_MATCH"},
                {"field_id": "f2", "field_group": "parcel", "field_name": "survey_number", "raw_value": "57/2AA", "page_number": 1, "source_word_ids": ["p1-w2"], "evidence_match_status": "EXACT_MATCH"},
            ],
        },
        {
            "document_id": "22222222-2222-2222-2222-222222222222",
            "document_name": "doc2",
            "state": "Tamil Nadu",
            "village": "Thanjavur",
            "fields": [
                {"field_id": "f3", "field_group": "parties", "field_name": "party", "semantic_role": "claimed_owner", "raw_value": "Ramesh Kumar", "page_number": 1, "source_word_ids": ["p1-w1"], "evidence_match_status": "EXACT_MATCH"},
                {"field_id": "f4", "field_group": "parcel", "field_name": "survey_number", "raw_value": "57/2AA", "page_number": 1, "source_word_ids": ["p1-w2"], "evidence_match_status": "EXACT_MATCH"},
            ],
        },
    ]
    res = agent.run(EntityIntelligenceInput(), docs_payload=docs)
    assert res.summary["candidate_matches"] >= 2
    assert res.summary["relationships"] >= 2
    comp = run_baseline_comparison(res.mentions)
    assert comp["total_pairs"] == 1
    assert comp["method_a_exact_normalized"]["proposed_matches"] == 1
