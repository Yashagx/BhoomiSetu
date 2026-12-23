"""Phase 3B.2 5-document comparison benchmark (preserves Phase 3B.1 baseline unchanged, zero GT leakage)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pydantic import ValidationError

from adapters.providers.llm.llamacpp import LlamaCppLLMProvider
from core.contracts.evidence_extraction import (
    build_token_aware_chunks,
    extract_deterministic_candidates,
    reconcile_candidates,
    verify_and_resolve_candidate,
)
from core.contracts.llm_inference import (
    COMPACT_LLM_JSON_SCHEMA,
    PROMPT_VERSION_POC,
    SCHEMA_VERSION_POC,
    CompactLLMOutput,
    extract_json_object,
)
from core.contracts.providers import LLMRequest
from core.db.model_execution_service import SYSTEM_INSTRUCTION_POC

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
BASELINE_PATH = REPO_ROOT / "datasets" / "processed" / "llm_phase3b" / "benchmark_5doc.json"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "llm_phase3b2" / "benchmark_5doc_comparison.json"

SAMPLE_DOCS = ("DOC-TN-001", "DOC-KA-001", "DOC-MH-001", "DOC-TG-001", "DOC-WB-001")


def _status_counts(cands: list[dict]) -> dict[str, int]:
    return {
        "total": len(cands),
        "exact_or_normalized": sum(1 for c in cands if c["evidence_status"] in {"EXACT_MATCH", "NORMALIZED_MATCH"}),
        "ambiguous": sum(1 for c in cands if c["evidence_status"] == "AMBIGUOUS_MATCH"),
        "partial": sum(1 for c in cands if c["evidence_status"] == "PARTIAL_MATCH"),
        "unsupported": sum(1 for c in cands if c["evidence_status"] == "UNSUPPORTED"),
        "requires_review": sum(1 for c in cands if c["evidence_status"] == "REQUIRES_REVIEW"),
    }


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    base_by_doc = {r["document_id"]: r for r in baseline.get("results", [])}

    provider = LlamaCppLLMProvider(base_url="http://127.0.0.1:8081", model_id="qwen3-0.6b", timeout_seconds=180)
    st = provider.get_status()
    if not st["available"] or not st["ready"]:
        raise SystemExit(f"llama.cpp server not ready: {st.get('error')}")

    results: list[dict] = []
    for doc_id in SAMPLE_DOCS:
        ocr_data = json.loads((OCR_DIR / f"{doc_id}.json").read_text(encoding="utf-8"))
        raw_text = ocr_data.get("raw_text") or ""
        # Synthetic word list preserving exact order for baseline OCR JSONs
        words = [
            {"word_identifier": f"p1-w{i + 1}", "text": tok, "confidence": None, "block_number": 1, "paragraph_number": 1, "line_number": (i // 8) + 1}
            for i, tok in enumerate(raw_text.split())
        ]
        pages = [{"page_number": 1, "raw_text": raw_text, "text": raw_text, "words": words}]
        pages_by_num = {1: pages[0]}

        # B. Complete-document deterministic extraction
        t_det = time.perf_counter()
        det_cands, det_cov = extract_deterministic_candidates(pages, document_id=doc_id)
        det_ms = round((time.perf_counter() - t_det) * 1000, 1)

        # C. Token-aware compact schema-constrained local Qwen3 extraction
        t_tok = time.perf_counter()
        chunks, model_cov, chunk_warns = build_token_aware_chunks(
            pages,
            context_limit_tokens=1024,
            system_reserve_tokens=160,
            output_reserve_tokens=280,
            overlap_lines=1,
            max_chunks=2,
            token_counter=provider.count_tokens,
        )
        tok_ms = round((time.perf_counter() - t_tok) * 1000, 1)
        active_chunk = chunks[0] if chunks else {"text": "", "token_count": 0}
        prompt = f"<DOC>\n{active_chunk['text']}\n</DOC>"

        raw_valid = False
        final_valid = False
        retries = 0
        finish_reason = None
        in_tok = 0
        out_tok = 0
        llm_err = None
        llm_cands: list[dict] = []

        t_llm = time.perf_counter()
        cur_prompt = prompt
        for attempt in range(2):
            resp = provider.invoke(
                LLMRequest(
                    task_type="document_understanding_poc",
                    prompt=cur_prompt,
                    system_instruction=SYSTEM_INSTRUCTION_POC,
                    max_output_tokens=280,
                    temperature=0.0,
                    json_schema=COMPACT_LLM_JSON_SCHEMA,
                )
            )
            finish_reason = resp.finish_reason
            if resp.token_usage:
                in_tok += resp.token_usage.input_tokens
                out_tok += resp.token_usage.output_tokens
            if resp.error:
                llm_err = resp.error
                break
            try:
                obj = extract_json_object(resp.raw_text)
                compact = CompactLLMOutput.model_validate(obj)
                if attempt == 0:
                    raw_valid = True
                final_valid = True
                llm_cands = [
                    verify_and_resolve_candidate(
                        field_name=f.type,
                        raw_value=f.value,
                        page_number=1,
                        source_word_ids=[],
                        evidence_quote=f.quote,
                        pages_by_num=pages_by_num,
                        extraction_method="LOCAL_LLM",
                        document_id=doc_id,
                    )
                    for f in compact.fields
                ]
                llm_err = None
                break
            except (ValueError, TypeError, ValidationError) as exc:
                llm_err = str(exc)[:240]
                if attempt == 0:
                    retries += 1
                    shrunk = active_chunk["text"][: max(180, int(len(active_chunk["text"]) * 0.6))]
                    cur_prompt = f"<DOC>\n{shrunk}\n</DOC>"
        llm_ms = round((time.perf_counter() - t_llm) * 1000, 1)

        # D. Hybrid reconciled extraction (reusing C outputs, zero redundant inference)
        t_rec = time.perf_counter()
        hybrid_cands, recon = reconcile_candidates(det_cands + llm_cands)
        rec_ms = round((time.perf_counter() - t_rec) * 1000, 1)

        rec = {
            "document_id": doc_id,
            "state": ocr_data.get("state"),
            "languages": ocr_data.get("languages"),
            "ocr_chars": len(raw_text),
            "baseline_3b1": {
                "input_chars": base_by_doc[doc_id]["input_chars"],
                "valid_json": base_by_doc[doc_id]["valid_json"],
                "duration_ms": base_by_doc[doc_id]["duration_ms"],
                "candidate_count": base_by_doc[doc_id]["candidate_count"],
                "supported_count": base_by_doc[doc_id]["supported_count"],
                "error": base_by_doc[doc_id]["error"],
            },
            "deterministic_full_doc": {
                "coverage": det_cov,
                "duration_ms": det_ms,
                "counts": _status_counts(det_cands),
            },
            "improved_local_llm": {
                "model_coverage": model_cov,
                "tokenization_ms": tok_ms,
                "duration_ms": llm_ms,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "finish_reason": finish_reason,
                "raw_valid_json": raw_valid,
                "final_valid_json": final_valid,
                "retry_count": retries,
                "counts": _status_counts(llm_cands),
                "warnings": chunk_warns,
                "error": llm_err,
            },
            "hybrid_reconciled": {
                "reconciliation_ms": rec_ms,
                "reconciliation": recon,
                "counts": _status_counts(hybrid_cands),
                "by_origin": {
                    "DETERMINISTIC": sum(1 for c in hybrid_cands if c["extraction_method"] == "DETERMINISTIC"),
                    "LOCAL_LLM": sum(1 for c in hybrid_cands if c["extraction_method"] == "LOCAL_LLM"),
                    "HYBRID": sum(1 for c in hybrid_cands if c["extraction_method"] == "HYBRID"),
                },
            },
        }
        results.append(rec)
        print(
            f"{doc_id} ({rec['languages']}): "
            f"3B.1_valid={rec['baseline_3b1']['valid_json']} ({rec['baseline_3b1']['duration_ms']}ms) | "
            f"DET={rec['deterministic_full_doc']['counts']['total']} ({det_ms}ms, 100%) | "
            f"LLM_valid={final_valid} (raw={raw_valid}, {llm_ms}ms, fin={finish_reason}, cands={rec['improved_local_llm']['counts']['total']}, ok={rec['improved_local_llm']['counts']['exact_or_normalized']}, unsupp={rec['improved_local_llm']['counts']['unsupported']}) | "
            f"HYBRID={rec['hybrid_reconciled']['counts']['total']} (dup={recon['duplicate_count']}, conf={recon['conflicting_candidate_count']})"
        )

    n = len(results)
    summary = {
        "benchmark_phase": "3B.2",
        "prompt_version": PROMPT_VERSION_POC,
        "schema_version": SCHEMA_VERSION_POC,
        "model_identifier": "qwen3-0.6b",
        "runtime": "llama.cpp b13649 (ctx=1024, threads=4, json_schema strict)",
        "baseline_file_preserved": str(BASELINE_PATH.relative_to(REPO_ROOT)),
        "total_documents": n,
        "baseline_3b1_summary": {
            "json_validity_rate": baseline["json_validity_rate"],
            "avg_inference_ms": baseline["avg_inference_ms"],
        },
        "improved_llm_summary": {
            "raw_json_validity_rate": round(sum(1 for r in results if r["improved_local_llm"]["raw_valid_json"]) / n, 4),
            "final_json_validity_rate": round(sum(1 for r in results if r["improved_local_llm"]["final_valid_json"]) / n, 4),
            "avg_inference_ms": round(sum(r["improved_local_llm"]["duration_ms"] for r in results) / n, 1),
            "total_candidates": sum(r["improved_local_llm"]["counts"]["total"] for r in results),
            "total_exact_or_normalized": sum(r["improved_local_llm"]["counts"]["exact_or_normalized"] for r in results),
            "total_unsupported": sum(r["improved_local_llm"]["counts"]["unsupported"] for r in results),
            "total_ambiguous": sum(r["improved_local_llm"]["counts"]["ambiguous"] for r in results),
        },
        "deterministic_summary": {
            "avg_duration_ms": round(sum(r["deterministic_full_doc"]["duration_ms"] for r in results) / n, 1),
            "total_candidates": sum(r["deterministic_full_doc"]["counts"]["total"] for r in results),
            "total_exact_or_normalized": sum(r["deterministic_full_doc"]["counts"]["exact_or_normalized"] for r in results),
        },
        "hybrid_summary": {
            "total_unique_candidates": sum(r["hybrid_reconciled"]["counts"]["total"] for r in results),
            "total_duplicates_merged": sum(r["hybrid_reconciled"]["reconciliation"]["duplicate_count"] for r in results),
            "total_conflicts_preserved": sum(r["hybrid_reconciled"]["reconciliation"]["conflicting_candidate_count"] for r in results),
        },
        "note": "Diagnostic metrics only. Citation support != legal/factual accuracy; zero ground truth used.",
        "results": results,
    }
    OUT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved Phase 3B.2 comparison to {OUT_PATH}")


if __name__ == "__main__":
    main()
