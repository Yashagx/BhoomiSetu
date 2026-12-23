"""Phase 4D 5-case Temporal Reasoning benchmark + 3-method diagnostic comparison (zero GT leakage)."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.document.agent import DocumentIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from agents.temporal.agent import TemporalReasoningAgent, run_temporal_baseline_comparison
from core.contracts.discrepancy import ReasoningRunInput
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.temporal import TEMPORAL_AGENT_VERSION_4D, TEMPORAL_RULE_VERSION_4D, TemporalRunInput

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "temporal_phase4d" / "benchmark_5case.json"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ocr_files = sorted(p for p in OCR_DIR.glob("DOC-*.json"))
    if not ocr_files:
        raise SystemExit("No Phase 3A OCR JSONs found.")

    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    reason_agent = CrossDocumentReasoningAgent()
    temporal_agent = TemporalReasoningAgent()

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
    totals = {
        "documents_examined": 0,
        "events_reconstructed": 0,
        "dated_events": 0,
        "undated_events": 0,
        "temporal_relationships": 0,
        "definite_orderings": 0,
        "uncertain_orderings": 0,
        "temporal_observations": 0,
        "findings_reconciled": 0,
        "findings_possibly_explained": 0,
        "findings_persisting": 0,
        "phase4c_d05_after_regex_fix": 0,
        "duration_ms": 0.0,
    }

    for state in sorted(by_state.keys()):
        docs_payload = by_state[state]
        r_res = reason_agent.run(ReasoningRunInput(), docs_payload=docs_payload, case_state=state)
        prior_findings = [
            {
                "id": f"{state}-{i}",
                "rule_id": f.rule_id,
                "title": f.title,
                "severity": f.severity,
                "source_document_ids": f.source_document_ids,
            }
            for i, f in enumerate(r_res.findings)
        ]
        d05_count = sum(1 for f in r_res.findings if f.rule_id == "D05")
        totals["phase4c_d05_after_regex_fix"] += d05_count

        t_res = temporal_agent.run(TemporalRunInput(), docs_payload=docs_payload, prior_findings=prior_findings)
        baselines[state] = run_temporal_baseline_comparison(docs_payload, prior_findings)
        s = t_res.summary
        for k in (
            "documents_examined",
            "events_reconstructed",
            "dated_events",
            "undated_events",
            "temporal_relationships",
            "definite_orderings",
            "uncertain_orderings",
            "temporal_observations",
            "findings_reconciled",
            "findings_possibly_explained",
            "findings_persisting",
        ):
            totals[k] += int(s.get(k, 0))
        totals["duration_ms"] = round(totals["duration_ms"] + float(t_res.duration_ms), 2)

        case_results.append(
            {
                "state": state,
                "summary": s,
                "phase4c_findings_count": len(r_res.findings),
                "phase4c_d05_after_regex_fix": d05_count,
                "observations": t_res.temporal_observations,
                "reconciliation_breakdown": _count_by(r.reconciliation_state for r in t_res.reconciliations),
            }
        )

    out = {
        "phase": "4D",
        "agent_version": TEMPORAL_AGENT_VERSION_4D,
        "rule_version": TEMPORAL_RULE_VERSION_4D,
        "ground_truth_used": False,
        "ocr_reruns": 0,
        "llm_invocations": 0,
        "totals": totals,
        "cases": case_results,
        "baseline_comparison": baselines,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH}")
    print(json.dumps(totals, indent=2))


def _count_by(items) -> dict[str, int]:
    counts: dict[str, int] = {}
    for x in items:
        counts[x] = counts.get(x, 0) + 1
    return counts


if __name__ == "__main__":
    main()
