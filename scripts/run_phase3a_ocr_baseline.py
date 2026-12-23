"""Isolated local OCR baseline across all 25 approved synthetic PNGs + 5-doc preprocessing experiment.
Does NOT modify BS/DATASET/ originals or create operational investigation records.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PIL import Image

from adapters.providers.ocr.tesseract import TesseractOCRProvider
from core.contracts.ocr_output import STATE_LANGUAGE_SUGGESTIONS

MANIFEST_PATH = REPO_ROOT / "datasets" / "manifests" / "dataset_manifest_v1.0.0.json"
OUT_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"


def verify_checksums(docs: list[dict]) -> int:
    matched = 0
    for d in docs:
        p = (REPO_ROOT / d["relative_path"]).resolve()
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == d["checksum_sha256"]:
            matched += 1
    return matched


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    docs = manifest["documents"]

    pre_ok = verify_checksums(docs)
    print(f"Pre-run SHA-256 verified: {pre_ok}/{len(docs)}")
    if pre_ok != len(docs):
        raise SystemExit("Checksum mismatch before OCR run!")

    tessdata_d = Path(os.environ.get("BHOOMISETU_HOME", r"D:\BhoomiSetu")) / "Runtime" / "Tesseract" / "tessdata"
    tessdata = str(tessdata_d if tessdata_d.is_dir() else Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tessdata")
    provider = TesseractOCRProvider(tessdata_dir=tessdata, timeout_seconds=90)
    status = provider.get_status()
    print(f"Engine: {status['engine_version']} | Langs: {status['available_language_codes']}")

    results: list[dict] = []
    t_total = time.perf_counter()

    # 1. Process all 25 approved synthetic PNGs with 'standard' profile
    for idx, d in enumerate(docs, start=1):
        doc_id = d["document_id"]
        state = d["state"]
        lang_spec = STATE_LANGUAGE_SUGGESTIONS.get(state, "eng")
        src = (REPO_ROOT / d["relative_path"]).resolve()
        try:
            with Image.open(src) as im:
                page = provider.extract_page_image(
                    im,
                    page_number=1,
                    lang_spec=lang_spec,
                    preprocessing_profile="standard",
                )
            cs = page.confidence_summary
            rec = {
                "document_id": doc_id,
                "state": state,
                "languages": lang_spec,
                "engine_version": status["engine_version"],
                "preprocessing_profile": "standard",
                "status": "COMPLETED",
                "duration_ms": page.processing_duration_ms,
                "word_count": page.word_count,
                "char_count": len(page.raw_text),
                "average_confidence": cs.get("average_confidence"),
                "low_confidence_count": cs.get("low_confidence_count", 0),
                "low_confidence_ratio": cs.get("low_confidence_ratio", 0.0),
                "empty_page_warning": page.word_count == 0,
                "error": None,
            }
            # Persist per-document machine-readable output (no ground truth included)
            out_file = OUT_DIR / f"{doc_id}.json"
            out_file.write_text(
                json.dumps(
                    {
                        **rec,
                        "raw_text": page.raw_text,
                        "normalized_text": page.normalized_text,
                        "transformation_metadata": page.transformation_metadata,
                        "warnings": page.warnings,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(f"[{idx:02d}/25] {doc_id} ({lang_spec}) -> {page.word_count}w, avg_conf={cs.get('average_confidence')}, {page.processing_duration_ms}ms")
        except Exception as exc:
            rec = {
                "document_id": doc_id,
                "state": state,
                "languages": lang_spec,
                "engine_version": status["engine_version"],
                "preprocessing_profile": "standard",
                "status": "FAILED",
                "duration_ms": 0.0,
                "word_count": 0,
                "char_count": 0,
                "average_confidence": None,
                "low_confidence_count": 0,
                "low_confidence_ratio": 0.0,
                "empty_page_warning": False,
                "error": str(exc),
            }
            print(f"[{idx:02d}/25] {doc_id} FAILED: {exc}")
        results.append(rec)

    total_ms = round((time.perf_counter() - t_total) * 1000, 1)

    # 2. Deterministic 5-document preprocessing experiment: first document (sorted by document_id) per state
    seen_states: set[str] = set()
    sample_docs: list[dict] = []
    for d in sorted(docs, key=lambda x: x["document_id"]):
        if d["state"] not in seen_states:
            seen_states.add(d["state"])
            sample_docs.append(d)

    experiment: list[dict] = []
    for d in sample_docs:
        doc_id = d["document_id"]
        state = d["state"]
        lang_spec = STATE_LANGUAGE_SUGGESTIONS.get(state, "eng")
        src = (REPO_ROOT / d["relative_path"]).resolve()
        for profile in ("minimal", "standard"):
            with Image.open(src) as im:
                page = provider.extract_page_image(
                    im,
                    page_number=1,
                    lang_spec=lang_spec,
                    preprocessing_profile=profile,
                )
            cs = page.confidence_summary
            experiment.append(
                {
                    "document_id": doc_id,
                    "state": state,
                    "languages": lang_spec,
                    "profile": profile,
                    "duration_ms": page.processing_duration_ms,
                    "word_count": page.word_count,
                    "char_count": len(page.raw_text),
                    "average_confidence": cs.get("average_confidence"),
                    "low_confidence_ratio": cs.get("low_confidence_ratio", 0.0),
                    "status": "COMPLETED",
                }
            )
            print(f"[EXP] {doc_id} ({profile}) -> {page.word_count}w, avg_conf={cs.get('average_confidence')}, {page.processing_duration_ms}ms")

    post_ok = verify_checksums(docs)
    print(f"Post-run SHA-256 verified: {post_ok}/{len(docs)}")

    summary = {
        "engine_version": status["engine_version"],
        "available_languages": status["available_language_codes"],
        "total_documents": len(docs),
        "completed": sum(1 for r in results if r["status"] == "COMPLETED"),
        "failed": sum(1 for r in results if r["status"] == "FAILED"),
        "total_duration_ms": total_ms,
        "pre_sha256_verified": f"{pre_ok}/{len(docs)}",
        "post_sha256_verified": f"{post_ok}/{len(docs)}",
        "selection_rule_experiment": "First document sorted lexicographically by document_id per state (5 states).",
        "results": results,
        "preprocessing_experiment": experiment,
    }
    (OUT_DIR / "baseline_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved summary to {OUT_DIR / 'baseline_summary.json'}")


if __name__ == "__main__":
    main()
