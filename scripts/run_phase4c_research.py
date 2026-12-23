"""Phase 4C 5-case Cross-Document Reasoning benchmark + 3-method diagnostic comparison (zero GT leakage)."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.document.agent import DocumentIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent, run_reasoning_baseline_comparison
from core.contracts.discrepancy import (
    REASONING_AGENT_VERSION_4C,
    RULE_REGISTRY_VERSION_4C,
    ReasoningRunInput,
)
from core.contracts.document_intelligence import DocumentIntelligenceInput

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "reasoning_phase4c" / "benchmark_5case.json"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ocr_files = sorted(p for p in OCR_DIR.glob("DOC-*.json"))
    if not ocr_files:
        raise SystemExit("No Phase 3A OCR JSONs found.")

    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    reason_agent = CrossDocumentReasoningAgent()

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
        by_state[state].append(
            {
                "document_id": doc_id,
                "document_name": doc_id,
                "state": loc.get("state") or state,
                "district": loc.get("district"),
                "village": loc.get("village"),
                "missing_expected_fields": list(d_res.completeness.get("missing_fields") or []),
                "fields": [f.model_dump() for f in d_res.fields],
            }
        )

    case_results: list[dict] = []
    baselines: dict[str, dict] = {}
    sample_findings: list[dict] = []
    for state in sorted(by_state.keys()):
        docs_payload = by_state[state]
        res = reason_agent.run(ReasoningRunInput(), docs_payload=docs_payload, case_state=state)
        baselines[state] = run_reasoning_baseline_comparison(docs_payload, case_state=state)
        by_rule: dict[str, int] = {}
        for f in res.findings:
            by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1
            if f.rule_id in {"D04", "D05", "D11"} and len(sample_findings) < 8:
                sample_findings.append(
                    {
                        "state": state,
                        "rule_id": f.rule_id,
                        "title": f.title,
                        "severity": f.severity,
                        "docs": f.source_document_ids,
                        "orig": f.original_values,
                        "norm": f.normalized_values,
                    }
                )
        rec = {
            "state": state,
            "documents_considered": len(docs_payload),
            **res.summary,
            "by_rule": by_rule,
        }
        case_results.append(rec)
        print(
            f"{state}: docs={rec['documents_considered']} comps={rec['total_comparisons']} "
            f"(elig={rec['eligible_comparisons']}, abst={rec['ineligible_or_abstained']}) "
            f"findings={rec['total_findings']} rules={by_rule} ({rec['duration_ms']}ms)"
        )

    out = {
        "phase": "4C",
        "agent_version": REASONING_AGENT_VERSION_4C,
        "rule_registry_version": RULE_REGISTRY_VERSION_4C,
        "cases": case_results,
        "overall": {
            "total_cases": len(case_results),
            "total_documents": sum(c["documents_considered"] for c in case_results),
            "total_comparisons": sum(c["total_comparisons"] for c in case_results),
            "total_eligible_comparisons": sum(c["eligible_comparisons"] for c in case_results),
            "total_abstained": sum(c["ineligible_or_abstained"] for c in case_results),
            "total_findings": sum(c["total_findings"] for c in case_results),
            "total_duplicates_suppressed": sum(c["duplicates_suppressed"] for c in case_results),
        },
        "baseline_comparison_3_methods": baselines,
        "sample_evidence_grounded_findings": sample_findings,
        "note": "Diagnostic metrics only. Zero ground truth read. No P/R/F1 claimed without independent human labels.",
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved Phase 4C 5-case artifact to {OUT_PATH}")


if __name__ == "__main__":
    main()
