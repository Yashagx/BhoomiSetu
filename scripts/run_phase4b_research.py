"""Phase 4B 5-case Knowledge Graph benchmark + case-isolated 3-method baseline comparison (zero OCR/LLM reruns)."""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.document.agent import DocumentIntelligenceAgent
from agents.entity.agent import EntityIntelligenceAgent, run_baseline_comparison
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.entity_intelligence import EntityIntelligenceInput
from knowledge.graph.builder import build_knowledge_graph, find_evidence_path
from knowledge.graph.contracts import GRAPH_SCHEMA_VERSION_4B

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "graph_phase4b" / "benchmark_5case.json"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ocr_files = sorted(p for p in OCR_DIR.glob("DOC-*.json"))
    if not ocr_files:
        raise SystemExit("No Phase 3A OCR JSONs found.")

    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    ent_agent = EntityIntelligenceAgent()

    by_state: dict[str, list[dict]] = defaultdict(list)
    for fpath in ocr_files:
        doc_id = fpath.stem
        data = json.loads(fpath.read_text(encoding="utf-8"))
        raw_text = data.get("raw_text") or ""
        state = data.get("state") or "Unknown"
        langs = str(data.get("languages") or "eng").split("+")
        words = [
            {
                "word_identifier": f"p1-w{i + 1}",
                "text": tok,
                "confidence": None,
                "block_number": 1,
                "paragraph_number": 1,
                "line_number": (i // 8) + 1,
            }
            for i, tok in enumerate(raw_text.split())
        ]
        pages = [{"page_number": 1, "raw_text": raw_text, "text": raw_text, "words": words}]
        d_res = doc_agent.run(
            DocumentIntelligenceInput(document_id=doc_id, execution_mode="deterministic_only", hide_manifest_labels=True),
            pages=pages,
            ocr_languages=langs,
        )
        loc = d_res.canonical_record.location
        meas = d_res.canonical_record.measurements
        by_state[state].append(
            {
                "document_id": doc_id,
                "document_name": doc_id,
                "state": loc.get("state") or state,
                "district": loc.get("district"),
                "village": loc.get("village"),
                "area_sqm": meas[0].get("normalized_area_sqm") if meas else None,
                "fields": [f.model_dump() for f in d_res.fields],
            }
        )

    case_results: list[dict] = []
    case_isolated_baselines: dict[str, dict] = {}
    for state in sorted(by_state.keys()):
        docs_payload = by_state[state]
        e_res = ent_agent.run(EntityIntelligenceInput(), docs_payload=docs_payload)
        case_isolated_baselines[state] = run_baseline_comparison(e_res.mentions)

        # Convert agent output to dicts matching DB service format
        ent_dicts = [
            {
                "id": e.entity_id,
                "investigation_case_id": state,
                "entity_type": e.entity_type,
                "display_name": e.display_name,
                "normalized_name": e.normalized_name,
                "aliases": e.aliases,
                "original_script_names": e.original_script_names,
                "roles": e.roles,
                "jurisdiction": e.jurisdiction,
                "mention_ids": e.mention_ids,
                "document_ids": e.document_ids,
                "resolution_status": e.resolution_status,
            }
            for e in e_res.entities
        ]
        rel_dicts = [
            {
                "id": r.relationship_id,
                "source_entity_id": r.source_entity_id,
                "target_entity_id": r.target_entity_id,
                "relationship_type": r.relationship_type,
                "source_document_id": r.source_document_id,
                "supporting_field_ids": r.supporting_field_ids,
                "evidence_references": r.evidence_references,
                "review_status": r.review_status,
                "uncertainty": r.uncertainty,
            }
            for r in e_res.relationships
        ]
        match_dicts = [
            {
                "id": m.match_id,
                "mention_a_key": m.mention_a_id,
                "mention_b_key": m.mention_b_id,
                "similarity_score": m.similarity_score,
                "match_status": m.match_status,
                "matching_features": m.matching_features,
                "conflicting_features": m.conflicting_features,
                "explanation": m.explanation,
                "revision": 1,
            }
            for m in e_res.matches
        ]
        mention_dicts = [
            {
                "mention_key": m.mention_id,
                "evidence_status": m.evidence_status,
                "human_review_status": m.human_review_status,
                "source_word_ids": m.source_word_ids,
            }
            for m in e_res.mentions
        ]

        payload, build_ms = build_knowledge_graph(
            case_id=state,
            entity_run_id=f"bench-{state}",
            entities=ent_dicts,
            relationships=rel_dicts,
            matches=match_dicts,
            mentions=mention_dicts,
            include_candidates=False,
        )

        # Sample path test (first two nodes & disconnected check)
        t_p = time.perf_counter()
        sample_path = None
        if len(payload.nodes) >= 2:
            persons = [n for n in payload.nodes if n.node_type == "PERSON"]
            docs_n = [n for n in payload.nodes if n.node_type == "DOCUMENT"]
            if persons and docs_n:
                sample_path = find_evidence_path(payload, persons[0].node_id, docs_n[0].node_id, max_depth=4).model_dump()
        path_ms = round((time.perf_counter() - t_p) * 1000, 2)

        st = payload.statistics
        rec = {
            "state": state,
            "source_documents": len(docs_payload),
            "nodes": st.total_nodes,
            "relationships": st.total_relationships,
            "node_type_counts": st.node_type_counts,
            "relationship_type_counts": st.relationship_type_counts,
            "weakly_connected_components": st.weakly_connected_components,
            "strongly_connected_components": st.strongly_connected_components,
            "isolated_nodes": st.isolated_nodes,
            "average_degree": st.average_degree,
            "density": st.density,
            "evidence_supported_edges": st.evidence_supported_edges,
            "uncertain_edges": st.uncertain_edges,
            "proposed_identity_links": st.proposed_identity_links,
            "build_duration_ms": build_ms,
            "path_query_ms": path_ms,
            "sample_path_found": sample_path["found"] if sample_path else None,
            "sample_path_hops": sample_path["hop_count"] if sample_path else None,
        }
        case_results.append(rec)
        print(
            f"{state}: nodes={rec['nodes']} rels={rec['relationships']} wcc={rec['weakly_connected_components']} "
            f"iso={rec['isolated_nodes']} deg={rec['average_degree']} cand={rec['proposed_identity_links']} "
            f"build={build_ms}ms path_found={rec['sample_path_found']} ({path_ms}ms)"
        )

    out = {
        "phase": "4B",
        "graph_schema_version": GRAPH_SCHEMA_VERSION_4B,
        "cases": case_results,
        "overall": {
            "total_cases": len(case_results),
            "total_nodes": sum(c["nodes"] for c in case_results),
            "total_relationships": sum(c["relationships"] for c in case_results),
            "total_evidence_supported_edges": sum(c["evidence_supported_edges"] for c in case_results),
            "total_proposed_identity_links": sum(c["proposed_identity_links"] for c in case_results),
            "avg_build_ms": round(sum(c["build_duration_ms"] for c in case_results) / len(case_results), 2),
        },
        "case_isolated_baseline_comparison": case_isolated_baselines,
        "note": "Case-isolated graph projections & diagnostics. Original Phase 4A global benchmark preserved unchanged.",
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved Phase 4B 5-case graph artifact to {OUT_PATH}")


if __name__ == "__main__":
    main()
