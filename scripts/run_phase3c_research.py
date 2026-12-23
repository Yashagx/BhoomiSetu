"""Phase 3C complete 25-document research execution (reusing Phase 3A OCR JSONs, zero GT leakage).

Runs full-document deterministic extraction on all 25 documents and bounded sequential local
Qwen3-0.6B contextual inference on 1 representative document per state (5 docs).
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters.providers.llm.llamacpp import LlamaCppLLMProvider
from agents.document.agent import DocumentIntelligenceAgent
from core.contracts.document_intelligence import (
    AGENT_VERSION_3C,
    EXTRACTION_RULE_VERSION_3C,
    INTELLIGENCE_SCHEMA_VERSION_3C,
    DocumentIntelligenceInput,
)

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "intelligence_phase3c" / "benchmark_25doc.json"

HYBRID_SAMPLE = {"DOC-TN-001", "DOC-KA-001", "DOC-MH-001", "DOC-TG-001", "DOC-WB-001"}


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ocr_files = sorted(p for p in OCR_DIR.glob("DOC-*.json"))
    if not ocr_files:
        raise SystemExit(f"No Phase 3A OCR files found in {OCR_DIR}")

    provider = LlamaCppLLMProvider(base_url="http://127.0.0.1:8081", model_id="qwen3-0.6b", timeout_seconds=120)
    llm_ok = bool(provider.get_status().get("ready"))
    print(f"Found {len(ocr_files)} OCR files. Local llama.cpp ready={llm_ok}")

    agent_det = DocumentIntelligenceAgent(llm_provider=None)
    agent_hyb = DocumentIntelligenceAgent(llm_provider=provider if llm_ok else None, max_output_tokens=220, context_limit=1024)

    results: list[dict] = []
    by_state: dict[str, list[dict]] = defaultdict(list)
    cat_dist: Counter[str] = Counter()
    field_dist: Counter[str] = Counter()

    t_all = time.perf_counter()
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

        use_hybrid = doc_id in HYBRID_SAMPLE and llm_ok
        mode = "hybrid_local_llm" if use_hybrid else "deterministic_only"
        agent = agent_hyb if use_hybrid else agent_det

        inp = DocumentIntelligenceInput(
            document_id=doc_id,
            execution_mode=mode,  # type: ignore[arg-type]
            optional_language_hints=langs,
            hide_manifest_labels=True,
        )
        res = agent.run(inp, pages=pages, ocr_languages=langs)
        cat_dist[res.classification.predicted_category] += 1
        for fr in res.fields:
            field_dist[fr.field_name] += 1

        comp = res.completeness
        rec = {
            "document_id": doc_id,
            "state": state,
            "languages": data.get("languages"),
            "execution_mode": mode,
            "predicted_category": res.classification.predicted_category,
            "classification_confidence": res.classification.classification_confidence,
            "classification_ambiguous": res.classification.ambiguous,
            "status": res.status,
            "total_ocr_words": res.coverage.get("total_words", 0),
            "deterministic_coverage": res.coverage.get("deterministic_coverage_ratio", 0.0),
            "model_coverage": res.coverage.get("model_coverage_ratio", 0.0),
            "original_candidate_count": res.reconciliation.get("original_candidate_count", 0),
            "unique_candidate_count": comp.get("total_unique_candidates", 0),
            "supported_count": comp.get("supported_count", 0),
            "ambiguous_count": comp.get("ambiguous_count", 0),
            "unsupported_count": comp.get("unsupported_count", 0),
            "review_required_count": comp.get("review_required_count", 0),
            "expected_field_coverage": comp.get("expected_field_coverage", 0.0),
            "missing_expected_fields": comp.get("missing_fields", []),
            "model_invocations": res.model_invocations,
            "model_valid_json": res.model_valid_json,
            "fallback_used": res.fallback_used,
            "duration_ms": res.stage_timings_ms.get("total_ms", 0.0),
            "error_message": res.error_message,
        }
        results.append(rec)
        by_state[state].append(rec)
        print(
            f"{doc_id} ({mode}, {state}): cat={rec['predicted_category']}({rec['classification_confidence']}) "
            f"st={rec['status']} fields={rec['unique_candidate_count']} supp={rec['supported_count']} "
            f"amb={rec['ambiguous_count']} llm_ok={rec['model_valid_json']} {rec['duration_ms']}ms"
        )

    n = len(results)
    completed = sum(1 for r in results if r["status"] in {"COMPLETED", "PARTIAL"})
    total_unique = sum(r["unique_candidate_count"] for r in results)
    total_supp = sum(r["supported_count"] for r in results)
    total_review = sum(r["review_required_count"] for r in results)
    total_exp = sum(len(r["missing_expected_fields"]) for r in results)
    llm_attempts = sum(r["model_invocations"] for r in results)
    llm_valid = sum(1 for r in results if r["model_valid_json"] is True)
    fallbacks = sum(1 for r in results if r["fallback_used"])

    state_summary = {}
    for st_name, rows in sorted(by_state.items()):
        su = sum(r["unique_candidate_count"] for r in rows)
        ss = sum(r["supported_count"] for r in rows)
        state_summary[st_name] = {
            "documents": len(rows),
            "unique_candidates": su,
            "supported_candidates": ss,
            "evidence_support_rate": round(ss / su, 4) if su else None,
            "avg_duration_ms": round(sum(r["duration_ms"] for r in rows) / len(rows), 1),
            "categories": dict(Counter(r["predicted_category"] for r in rows)),
        }

    summary = {
        "phase": "3C",
        "agent_version": AGENT_VERSION_3C,
        "extraction_rule_version": EXTRACTION_RULE_VERSION_3C,
        "schema_version": INTELLIGENCE_SCHEMA_VERSION_3C,
        "total_wall_seconds": round(time.perf_counter() - t_all, 2),
        "attempted_documents": n,
        "document_execution_success_rate": round(completed / n, 4) if n else None,
        "total_unique_candidates": total_unique,
        "total_supported_candidates": total_supp,
        "evidence_support_rate": round(total_supp / total_unique, 4) if total_unique else None,
        "review_requirement_rate": round(total_review / total_unique, 4) if total_unique else None,
        "total_missing_expected_fields": total_exp,
        "model_invocations": llm_attempts,
        "model_valid_json_count": llm_valid,
        "model_json_validity_rate": round(llm_valid / llm_attempts, 4) if llm_attempts else None,
        "deterministic_fallback_count": fallbacks,
        "avg_document_duration_ms": round(sum(r["duration_ms"] for r in results) / n, 1) if n else None,
        "category_distribution": dict(cat_dist),
        "field_distribution": dict(field_dist),
        "state_wise_diagnostics": state_summary,
        "note": "Diagnostic metrics only. Manifest labels hidden during inference. Support != legal/factual accuracy.",
        "results": results,
    }
    OUT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved Phase 3C 25-document artifact to {OUT_PATH} in {summary['total_wall_seconds']}s")


if __name__ == "__main__":
    main()
