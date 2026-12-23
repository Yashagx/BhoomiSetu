"""Phase 4B unit tests: NetworkX graph builder, provenance, path finder, isolation, candidate overlay, exports."""

from __future__ import annotations

from knowledge.graph.builder import (
    build_graph_export_csv,
    build_graph_export_json,
    build_knowledge_graph,
    extract_neighbourhood,
    find_evidence_path,
)
from knowledge.graph.contracts import csv_safe


def _fixture() -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    entities = [
        {"id": "p1", "investigation_case_id": "c1", "entity_type": "PERSON", "display_name": "Ramesh Kumar", "normalized_name": "ramesh kumar", "mention_ids": ["m1"], "document_ids": ["d1"]},
        {"id": "p2", "investigation_case_id": "c1", "entity_type": "PERSON", "display_name": "R. Kumar", "normalized_name": "r kumar", "mention_ids": ["m2"], "document_ids": ["d2"]},
        {"id": "d1", "investigation_case_id": "c1", "entity_type": "DOCUMENT", "display_name": "Sale Deed", "normalized_name": "d1", "mention_ids": ["md1"], "document_ids": ["d1"]},
        {"id": "d2", "investigation_case_id": "c1", "entity_type": "DOCUMENT", "display_name": "Mutation", "normalized_name": "d2", "mention_ids": ["md2"], "document_ids": ["d2"]},
        {"id": "l1", "investigation_case_id": "c1", "entity_type": "LAND_PARCEL", "display_name": "57/2AA", "normalized_name": "57/2aa", "mention_ids": ["ml1"], "document_ids": ["d1", "d2"]},
        {"id": "iso", "investigation_case_id": "c1", "entity_type": "PERSON", "display_name": "Isolated", "normalized_name": "isolated", "mention_ids": ["mi"], "document_ids": []},
        {"id": "other_case", "investigation_case_id": "c2", "entity_type": "PERSON", "display_name": "Intruder", "normalized_name": "intruder", "mention_ids": ["mx"], "document_ids": ["dx"]},
    ]
    rels = [
        {"id": "r1", "source_entity_id": "p1", "target_entity_id": "d1", "relationship_type": "CLAIMED_OWNER_OF", "source_document_id": "d1", "supporting_field_ids": ["f1"]},
        {"id": "r2", "source_entity_id": "d1", "target_entity_id": "l1", "relationship_type": "REFERENCES_PARCEL", "source_document_id": "d1", "supporting_field_ids": ["f2"]},
        {"id": "r3", "source_entity_id": "d2", "target_entity_id": "l1", "relationship_type": "REFERENCES_PARCEL", "source_document_id": "d2", "supporting_field_ids": ["f3"]},
        {"id": "r4", "source_entity_id": "p2", "target_entity_id": "d2", "relationship_type": "PURCHASER_IN", "source_document_id": "d2", "supporting_field_ids": ["f4"]},
        # Duplicate edge must deduplicate cleanly
        {"id": "r1-dup", "source_entity_id": "p1", "target_entity_id": "d1", "relationship_type": "CLAIMED_OWNER_OF", "source_document_id": "d1", "supporting_field_ids": ["f1"]},
        # Invalid endpoint must be skipped with warning
        {"id": "r-bad", "source_entity_id": "p1", "target_entity_id": "other_case", "relationship_type": "ASSOCIATED_WITH", "source_document_id": "d1"},
    ]
    matches = [
        {"id": "mc1", "mention_a_key": "m1", "mention_b_key": "m2", "similarity_score": 0.72, "match_status": "POSSIBLE_MATCH", "revision": 1},
        {"id": "mc-rej", "mention_a_key": "m1", "mention_b_key": "mi", "similarity_score": 0.1, "match_status": "HUMAN_REJECTED_MATCH", "revision": 1},
    ]
    mentions = [
        {"mention_key": "m1", "evidence_status": "EXACT_MATCH", "source_word_ids": ["p1-w1"]},
        {"mention_key": "m2", "evidence_status": "EXACT_MATCH", "source_word_ids": ["p1-w2"]},
    ]
    return entities, rels, matches, mentions


def test_graph_builder_isolation_dedupe_and_stats() -> None:
    ents, rels, matches, mentions = _fixture()
    payload, _ = build_knowledge_graph(
        case_id="c1",
        entity_run_id="run1",
        entities=ents,
        relationships=rels,
        matches=matches,
        mentions=mentions,
        include_candidates=False,
    )
    node_ids = {n.node_id for n in payload.nodes}
    assert "other_case" not in node_ids
    assert "iso" in node_ids
    assert payload.statistics.total_nodes == 6
    assert payload.statistics.total_relationships == 4  # dup & invalid excluded!
    assert payload.statistics.isolated_nodes == 1
    assert payload.statistics.proposed_identity_links == 1  # rejected match excluded!
    assert all(not e.is_candidate_overlay for e in payload.edges)


def test_neighbourhood_and_path_finder() -> None:
    ents, rels, matches, mentions = _fixture()
    payload, _ = build_knowledge_graph(
        case_id="c1",
        entity_run_id="run1",
        entities=ents,
        relationships=rels,
        matches=matches,
        mentions=mentions,
        include_candidates=True,
    )
    # 1-hop neighbourhood around p1
    ego = extract_neighbourhood(payload, "p1", depth=1, include_candidates=False)
    assert {"p1", "d1"}.issubset({n.node_id for n in ego.nodes})

    # Documentary path p1 -> d1 -> l1 -> d2 -> p2 (4 hops)
    pr = find_evidence_path(payload, "p1", "p2", max_depth=4, include_uncertain=False, directed=False)
    assert pr.found is True
    assert pr.hop_count == 4
    assert pr.uses_candidate_overlay is False

    # Candidate-dependent shortcut warns explicitly
    pr_cand = find_evidence_path(payload, "p1", "p2", max_depth=1, include_uncertain=True, directed=False)
    assert pr_cand.found is True
    assert pr_cand.hop_count == 1
    assert pr_cand.uses_candidate_overlay is True
    assert pr_cand.warning is not None

    # Disconnected node
    pr_no = find_evidence_path(payload, "p1", "iso", max_depth=4)
    assert pr_no.found is False
    assert "No supported connection" in pr_no.explanation

    # Direction-sensitive check: l1 -> d1 has no directed outgoing edge
    pr_dir = find_evidence_path(payload, "l1", "d1", max_depth=4, directed=True)
    assert pr_dir.found is False


def test_empty_graph_and_safe_exports() -> None:
    empty, _ = build_knowledge_graph(case_id="c1", entity_run_id=None, entities=[], relationships=[])
    assert empty.statistics.total_nodes == 0
    assert csv_safe("=SUM(A1)") == "'=SUM(A1)"

    ents, rels, matches, mentions = _fixture()
    payload, _ = build_knowledge_graph(case_id="c1", entity_run_id="r1", entities=ents, relationships=rels, matches=matches, mentions=mentions)
    j = build_graph_export_json(payload)
    assert "disclaimer" in j and len(j["nodes"]) == 6
    c = build_graph_export_csv(payload)
    assert "edge_id,source_node_id" in c
