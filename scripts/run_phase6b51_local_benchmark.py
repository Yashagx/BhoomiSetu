"""Phase 6B.5.1 Durable Resumable 25-Document Local LLM Benchmark (M2, M3, and M4 Hybrid).

Uses the local llama.cpp server (127.0.0.1:8081) with Qwen3-0.6B-Q4_K_M.gguf.
- Single worker, sequential per-document execution.
- Durable per-document JSON checkpoint saved immediately after every document.
- Safe to interrupt and resume: completed (method, doc_id) entries are skipped.
- Records honest failures (invalid JSON, truncation, timeout) without silent substitution.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.db.experiment_service import load_ocr_docs_by_case
from eval.experiments.adapters import _clip_to_token_budget, check_llamacpp_available

OUT_DIR = REPO_ROOT / "datasets" / "processed" / "benchmark_phase6b51"
CKPT_PATH = OUT_DIR / "checkpoint_25doc.json"
SUMMARY_PATH = OUT_DIR / "summary_25doc.json"
BASE_URL = "http://127.0.0.1:8081"
MODEL_NAME = "Qwen3-0.6B-Q4_K_M.gguf"

STRUCTURED_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string"},
        "survey_number": {"type": ["string", "null"]},
        "owner_name": {"type": ["string", "null"]},
        "extent": {"type": ["string", "null"]},
        "village": {"type": ["string", "null"]},
        "date": {"type": ["string", "null"]},
    },
    "required": ["document_type"],
}


def _fingerprint(text: str, method_id: str) -> str:
    return hashlib.sha256(f"{method_id}:{MODEL_NAME}:{text}".encode("utf-8", errors="ignore")).hexdigest()[:16]


def _load_checkpoint() -> dict[str, Any]:
    if CKPT_PATH.is_file():
        return json.loads(CKPT_PATH.read_text(encoding="utf-8"))
    return {"model": MODEL_NAME, "created_at_utc": datetime.now(UTC).isoformat(), "entries": {}}


def _save_checkpoint(ckpt: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ckpt["updated_at_utc"] = datetime.now(UTC).isoformat()
    tmp = CKPT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(ckpt, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CKPT_PATH)


def _call_llamacpp(prompt: str, *, max_tokens: int, json_schema: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if json_schema is not None:
        payload["response_format"] = {"type": "json_object", "schema": json_schema}
    req = urllib.request.Request(
        f"{BASE_URL}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        choice = (body.get("choices") or [{}])[0]
        msg = (choice.get("message") or {}).get("content") or ""
        finish = choice.get("finish_reason") or ""
        usage = body.get("usage") or {}
        return {
            "ok": True,
            "content": msg,
            "finish_reason": finish,
            "truncated": finish == "length",
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
            "latency_ms": latency_ms,
            "error": None,
        }
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "content": "",
            "finish_reason": "error",
            "truncated": False,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "error": f"{exc.__class__.__name__}: {exc}",
        }


def _extract_json_object(raw: str) -> tuple[dict[str, Any] | None, str | None]:
    txt = raw.strip()
    if not txt:
        return None, "EMPTY_RESPONSE"
    try:
        obj = json.loads(txt)
        return (obj, None) if isinstance(obj, dict) else (None, "NON_OBJECT_JSON")
    except json.JSONDecodeError:
        start = txt.find("{")
        end = txt.rfind("}")
        if start >= 0 and end > start:
            try:
                obj = json.loads(txt[start : end + 1])
                return (obj, None) if isinstance(obj, dict) else (None, "NON_OBJECT_JSON")
            except json.JSONDecodeError as exc:
                return None, f"INVALID_JSON: {exc}"
        return None, "NO_JSON_OBJECT"


def _verify_candidates_against_ocr(parsed: dict[str, Any], raw_text: str) -> dict[str, Any]:
    haystack = " ".join(raw_text.lower().split())
    raw_cands = 0
    supported = 0
    withheld = 0
    for k, v in parsed.items():
        if k == "document_type" or v is None:
            continue
        s = str(v).strip()
        if not s:
            continue
        raw_cands += 1
        needle = " ".join(s.lower().split())
        if needle and needle in haystack:
            supported += 1
        else:
            withheld += 1
    return {
        "raw_model_candidates": raw_cands,
        "supported_candidates": supported,
        "withheld_candidates": withheld,
    }


def _run_doc(method_id: str, doc: dict[str, Any], raw_text: str) -> dict[str, Any]:
    clipped, _, context_cov = _clip_to_token_budget(raw_text, max_input_tokens=720)
    if method_id == "M2":
        prompt = (
            "Extract key land record details as JSON with keys: document_type, survey_number, "
            "owner_name, extent, village, date. Return JSON only.\n\nTEXT:\n"
            + clipped
        )
        res = _call_llamacpp(prompt, max_tokens=220, json_schema=None)
    else:
        prompt = (
            "You are a land record extractor. Return valid JSON matching the schema. "
            "Copy exact strings from TEXT when present; use null if absent. Do not guess.\n\nTEXT:\n"
            + clipped
        )
        res = _call_llamacpp(prompt, max_tokens=280, json_schema=STRUCTURED_SCHEMA)

    parsed, jerr = _extract_json_object(res["content"]) if res["ok"] else (None, res["error"])
    schema_ok = bool(parsed and isinstance(parsed.get("document_type"), str) and parsed["document_type"].strip())
    ver = _verify_candidates_against_ocr(parsed, raw_text) if parsed else {
        "raw_model_candidates": 0,
        "supported_candidates": 0,
        "withheld_candidates": 0,
    }
    return {
        "document_id": doc["document_id"],
        "state": doc["state"],
        "languages": "+".join(doc.get("languages") or ["eng"]),
        "method_id": method_id,
        "fingerprint": _fingerprint(raw_text, method_id),
        "context_coverage": context_cov,
        "ok": res["ok"],
        "valid_json": parsed is not None,
        "schema_compliant": schema_ok,
        "truncated": res["truncated"],
        "prompt_tokens": res["prompt_tokens"],
        "completion_tokens": res["completion_tokens"],
        "latency_ms": res["latency_ms"],
        "error": jerr,
        "verification": ver,
        "recorded_at_utc": datetime.now(UTC).isoformat(),
    }


def _build_summary(ckpt: dict[str, Any]) -> dict[str, Any]:
    by_method: dict[str, list[dict[str, Any]]] = {"M2": [], "M3": []}
    for entry in ckpt.get("entries", {}).values():
        mid = entry.get("method_id")
        if mid in by_method:
            by_method[mid].append(entry)

    methods_out: dict[str, Any] = {}
    for mid, rows in by_method.items():
        if not rows:
            continue
        methods_out[mid] = {
            "documents_attempted": len(rows),
            "successful_calls": sum(1 for r in rows if r["ok"]),
            "valid_json": sum(1 for r in rows if r["valid_json"]),
            "schema_compliant": sum(1 for r in rows if r["schema_compliant"]),
            "truncations": sum(1 for r in rows if r["truncated"]),
            "raw_model_candidates": sum(r["verification"]["raw_model_candidates"] for r in rows),
            "supported_candidates": sum(r["verification"]["supported_candidates"] for r in rows),
            "withheld_candidates": sum(r["verification"]["withheld_candidates"] for r in rows),
            "total_prompt_tokens": sum(r["prompt_tokens"] for r in rows),
            "total_completion_tokens": sum(r["completion_tokens"] for r in rows),
            "total_latency_ms": round(sum(r["latency_ms"] for r in rows), 2),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 2),
        }
    return {
        "model": MODEL_NAME,
        "runtime": "llama.cpp (local CPU, 1 worker, ctx=1536, t=4)",
        "ocr_source": "precomputed_ocr_phase3a",
        "ground_truth_status": "AWAITING_REFERENCE_DATA (0/25 human-verified)",
        "updated_at_utc": datetime.now(UTC).isoformat(),
        "methods": methods_out,
    }


def main() -> None:
    if not check_llamacpp_available():
        print("LLAMACPP_UNAVAILABLE at http://127.0.0.1:8081", file=sys.stderr)
        sys.exit(2)

    docs_by_case, doc_texts = load_ocr_docs_by_case()
    all_docs: list[dict[str, Any]] = []
    for state in sorted(docs_by_case.keys()):
        all_docs.extend(docs_by_case[state])

    ckpt = _load_checkpoint()
    entries = ckpt.setdefault("entries", {})
    total_jobs = len(all_docs) * 2
    skipped = 0
    ran = 0

    for mid in ("M3", "M2"):
        for doc in all_docs:
            key = f"{mid}:{doc['document_id']}"
            raw_text = doc_texts.get(doc["document_id"], "")
            fp = _fingerprint(raw_text, mid)
            if key in entries and entries[key].get("fingerprint") == fp:
                skipped += 1
                continue
            row = _run_doc(mid, doc, raw_text)
            entries[key] = row
            ran += 1
            _save_checkpoint(ckpt)
            print(
                f"[{ran + skipped}/{total_jobs}] {key} ok={row['ok']} json={row['valid_json']} "
                f"schema={row['schema_compliant']} trunc={row['truncated']} ms={row['latency_ms']}",
                flush=True,
            )

    summary = _build_summary(ckpt)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PHASE_6B51_LLM_DONE ran={ran} skipped={skipped} total={len(entries)}")
    print(json.dumps(summary["methods"], indent=2))


if __name__ == "__main__":
    main()
