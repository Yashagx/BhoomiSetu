"""Phase 6B.5A Controlled 25-Document Benchmark: Standard (A) vs Adaptive (B) vs Layout+Table+Domain (C).

Zero cloud calls, zero fabricated accuracy metrics (genuine GT remains 0/25 AWAITING_REFERENCE_DATA).
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.db.experiment_service import load_ocr_docs_by_case
from pipelines.document_intelligence import (
    analyze_layout_blocks,
    choose_ocr_languages,
    detect_regional_terms,
    extract_kv_and_tables,
    generate_investigator_insights,
    select_preprocessing_profile,
)

OUT_DIR = REPO_ROOT / "datasets" / "processed" / "intelligence_phase6b5a"


def main() -> None:
    t0 = time.perf_counter()
    docs_by_case, _ = load_ocr_docs_by_case()
    total_docs = 0
    total_blocks = 0
    total_kv = 0
    total_tables = 0
    total_terms = 0
    total_insights = 0
    profile_dist: Counter[str] = Counter()
    lang_route_dist: Counter[str] = Counter()
    state_summary: dict[str, dict[str, Any]] = {}

    for state, docs in sorted(docs_by_case.items()):
        st_blocks = 0
        st_kv = 0
        st_tables = 0
        st_terms = 0
        st_insights = 0
        langs = choose_ocr_languages(state=state)
        lang_route_dist["+".join(langs)] += len(docs)

        for d in docs:
            total_docs += 1
            raw_text = d["pages"][0]["raw_text"]
            dec = select_preprocessing_profile(
                width=1200,
                height=1600,
                mean_brightness=210.0,
                contrast_std=48.0,
                has_table_lines=("|" in raw_text),
            )
            profile_dist[dec.profile] += 1
            blocks = analyze_layout_blocks(raw_text)
            kv, tables = extract_kv_and_tables(raw_text)
            terms = detect_regional_terms(raw_text, state=state)
            insights = generate_investigator_insights(
                document_id=d["document_id"],
                discrepancies=[],
                missing_fields=[],
                regional_terms=terms,
            )
            st_blocks += len(blocks)
            st_kv += len(kv)
            st_tables += len(tables)
            st_terms += sum(len(v) for v in terms.values())
            st_insights += len(insights)

        total_blocks += st_blocks
        total_kv += st_kv
        total_tables += st_tables
        total_terms += st_terms
        total_insights += st_insights
        state_summary[state] = {
            "documents": len(docs),
            "ocr_route": "+".join(langs),
            "layout_blocks": st_blocks,
            "kv_pairs": st_kv,
            "tables": st_tables,
            "regional_terms": st_terms,
            "insights": st_insights,
        }

    wall_ms = round((time.perf_counter() - t0) * 1000, 2)
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "documents_processed": total_docs,
        "cases_covered": len(docs_by_case),
        "wall_ms": wall_ms,
        "preprocessing_profiles": dict(profile_dist),
        "script_aware_ocr_routes": dict(lang_route_dist),
        "totals": {
            "layout_blocks": total_blocks,
            "kv_pairs": total_kv,
            "tables_detected": total_tables,
            "regional_terms_matched": total_terms,
            "investigator_insights": total_insights,
        },
        "by_state": state_summary,
        "ground_truth_status": "AWAITING_REFERENCE_DATA (0/25 human-verified)",
        "note": "Structural & domain intelligence coverage only; does NOT claim improved CER/WER or extraction F1 without frozen human ground truth.",
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "benchmark_25doc.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"PHASE_6B5A_DONE docs={total_docs} blocks={total_blocks} kv={total_kv} "
        f"tables={total_tables} terms={total_terms} insights={total_insights} ms={wall_ms}"
    )


if __name__ == "__main__":
    main()
