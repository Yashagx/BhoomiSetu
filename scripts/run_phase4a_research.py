"""Phase 4A 5-case research execution + 3-method baseline comparison (zero OCR/LLM reruns, zero GT leakage)."""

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
from core.contracts.entity_intelligence import (
    ENTITY_AGENT_VERSION_4A,
    MATCH_CONFIG_VERSION_4A,
    NORMALIZATION_RULE_VERSION_4A,
    EntityIntelligenceInput,
)

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "entity_phase4a" / "benchmark_5case.json"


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

    t0 = time.perf_counter()
    case_results: list[dict] = []
    all_mentions = []
    for state in sorted(by_state.keys()):
        docs_payload = by_state[state]
        res = ent_agent.run(EntityIntelligenceInput(), docs_payload=docs_payload)
        all_mentions.extend(res.mentions)
        ev_supp_rels = sum(1 for r in res.relationships if r.supporting_field_ids)
        rec = {
            "state": state,
            "source_documents": len(docs_payload),
            **res.summary,
            "evidence_supported_relationships": ev_supp_rels,
        }
        case_results.append(rec)
        print(
            f"{state}: docs={rec['source_documents']} mentions={rec['total_mentions']} "
            f"(P={rec['person_mentions']}, L={rec['parcel_mentions']}, G={rec['government_authority_mentions']}, T={rec['transaction_mentions']}) "
            f"entities={rec['candidate_entities']} matches={rec['candidate_matches']} "
            f"(strong={rec['strong_candidates']}, poss={rec['possible_matches']}, conf={rec['conflicting_identities']}) "
            f"rels={rec['relationships']} ({rec['duration_ms']}ms)"
        )

    # Controlled 3-method baseline comparison on identical PERSON mentions across all 5 cases
    comparison = run_baseline_comparison(all_mentions)
    out = {
        "phase": "4A",
        "agent_version": ENTITY_AGENT_VERSION_4A,
        "normalization_rule_version": NORMALIZATION_RULE_VERSION_4A,
        "matching_config_version": MATCH_CONFIG_VERSION_4A,
        "total_wall_ms": round((time.perf_counter() - t0) * 1000, 2),
        "cases": case_results,
        "overall": {
            "total_cases": len(case_results),
            "total_documents": sum(c["source_documents"] for c in case_results),
            "total_mentions": sum(c["total_mentions"] for c in case_results),
            "total_entities": sum(c["candidate_entities"] for c in case_results),
            "total_matches": sum(c["candidate_matches"] for c in case_results),
            "total_strong_candidates": sum(c["strong_candidates"] for c in case_results),
            "total_conflicting_identities": sum(c["conflicting_identities"] for c in case_results),
            "total_relationships": sum(c["relationships"] for c in case_results),
        },
        "baseline_comparison_3_methods": comparison,
        "note": "Diagnostic metrics only. Zero ground-truth labels used. No accuracy/F1 claimed without independent human labels.",
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved Phase 4A 5-case artifact to {OUT_PATH}")
    print("BASELINE COMPARISON:", json.dumps(comparison, indent=2))


if __name__ == "__main__":
    main()
