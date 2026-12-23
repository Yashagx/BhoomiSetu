"""Phase 5C research runner: 5-case report faithfulness metrics + controlled report reliability fixtures."""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.critic.agent import VerificationCriticAgent
from agents.document.agent import DocumentIntelligenceAgent
from agents.entity.agent import EntityIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from agents.report.agent import InvestigationReportAgent, validate_report_citations
from agents.temporal.agent import TemporalReasoningAgent
from core.contracts.discrepancy import ReasoningRunInput
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.entity_intelligence import EntityIntelligenceInput
from core.contracts.investigation_report import (
    REPORT_AGENT_VERSION_5C,
    REPORT_ELIGIBILITY_POLICY_VERSION_5C,
    ReportCitation,
    compute_report_content_hash,
)
from core.contracts.temporal import TemporalRunInput
from core.contracts.verification import VerificationRunInput

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "report_phase5c" / "benchmark_5case.json"


def _run_controlled_reliability() -> dict[str, Any]:
    rep_agent = InvestigationReportAgent()
    base = rep_agent.generate(
        case_info={"id": "c1", "case_number": "TEST-1", "title": "Clean Case", "state": "Tamil Nadu", "district": "Chennai"},
        documents=[{"id": "d1", "case_id": "c1", "filename": "a.png", "document_type": "ownership_record", "version_number": 1}],
        fields=[{"id": "f1", "field_name": "extent", "raw_value": "0.82 ha"}],
        entities=[{"entity_type": "PERSON", "display_name": "A. Kumar", "roles": ["pattadar"], "resolution_status": "CANDIDATE"}],
        relationships=[],
        graph_stats={"nodes": 1, "edges": 0},
        temporal_events=[],
        verifications=[{"finding_id": "vf1", "rule_id": "D04", "title": "Fraud detected in deed", "original_severity": "MEDIUM", "verdict": "SUPPORTED", "disposition": "RETAIN_REPORT_READY", "source_document_ids": ["d1"]}],
    )
    # 1. Forbidden language sanitized
    lang_clean = not any("fraud detected" in st.text.lower() for s in rep_agent.generate(
        case_info={"id": "c1", "case_number": "TEST-1", "title": "Clean Case"},
        documents=[{"id": "d1", "case_id": "c1", "filename": "a.png"}],
        fields=[], entities=[], relationships=[], graph_stats={}, temporal_events=[],
        verifications=[{"finding_id": "vf1", "rule_id": "D04", "title": "Fraud detected in deed", "original_severity": "MEDIUM", "verdict": "SUPPORTED", "disposition": "RETAIN_REPORT_READY", "source_document_ids": ["d1"]}],
    ).sections for st in s.statements)

    # 2. Broken / cross-case citation rejected by deterministic validator
    base.citations.append(ReportCitation(citation_id="SRC-999", category="SRC", document_id="doc_other_case", label="Cross case"))
    val = validate_report_citations(base, valid_doc_ids={"d1"}, case_id="c1", doc_case_map={"d1": "c1", "doc_other_case": "c2"})
    cross_caught = (val.broken_citations + val.cross_case_references) >= 1

    # 3. Deterministic content hash reproducibility
    h1 = compute_report_content_hash(base.model_dump())
    h2 = compute_report_content_hash(base.model_dump())
    hash_repro = h1 == h2

    # 4. Zero-findings honest report
    zero_rep = rep_agent.generate(
        case_info={"id": "c0", "case_number": "ZERO-1", "title": "Empty"},
        documents=[], fields=[], entities=[], relationships=[], graph_stats={}, temporal_events=[], verifications=[],
    )
    zero_honest = zero_rep.status == "PARTIAL"

    return {
        "language_guard_sanitized": lang_clean,
        "broken_or_cross_case_citation_caught": cross_caught,
        "content_hash_reproducible": hash_repro,
        "zero_findings_marked_partial": zero_honest,
        "label": "synthetic_report_reliability_only",
    }


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    ent_agent = EntityIntelligenceAgent()
    reason_agent = CrossDocumentReasoningAgent()
    temp_agent = TemporalReasoningAgent()
    critic = VerificationCriticAgent()
    rep_agent = InvestigationReportAgent()

    by_state: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for fpath in sorted(OCR_DIR.glob("DOC-*.json")):
        data = json.loads(fpath.read_text(encoding="utf-8"))
        raw_text = data.get("raw_text") or ""
        state = data.get("state") or "Unknown"
        words = [{"word_identifier": f"p1-w{i + 1}", "text": tok, "confidence": None, "block_number": 1, "paragraph_number": 1, "line_number": (i // 8) + 1} for i, tok in enumerate(raw_text.split())]
        by_state[state].append({"document_id": fpath.stem, "state": state, "pages": [{"page_number": 1, "raw_text": raw_text, "text": raw_text, "words": words}], "languages": str(data.get("languages") or "eng").split("+")})

    case_results = []
    totals = {"cases": 0, "documents": 0, "sections": 0, "citations": 0, "actions": 0, "broken_citations": 0, "supported": 0, "qualified": 0, "unresolved": 0, "withheld": 0, "duration_ms": 0.0}

    for state in sorted(by_state):
        t0 = time.perf_counter()
        docs_meta = []
        docs_payload = []
        docs_by_id = {}
        fields_by_id = {}
        all_fields = []
        for d in by_state[state]:
            dr = doc_agent.run(DocumentIntelligenceInput(document_id=d["document_id"], execution_mode="deterministic_only", hide_manifest_labels=True), pages=d["pages"], ocr_languages=d["languages"])
            loc = dr.canonical_record.location
            fl = [f.model_dump() for f in dr.fields]
            for f in fl:
                if f.get("field_id"):
                    fields_by_id[str(f["field_id"])] = f
            all_fields.extend(fl)
            docs_meta.append({"id": d["document_id"], "case_id": state, "filename": d["document_id"], "document_type": dr.classification.predicted_category, "version_number": 1})
            docs_by_id[d["document_id"]] = {"id": d["document_id"], "case_id": state, "document_version_id": f"v-{d['document_id']}"}
            docs_payload.append({"document_id": d["document_id"], "document_name": d["document_id"], "state": loc.get("state") or state, "district": loc.get("district"), "village": loc.get("village"), "missing_expected_fields": list(dr.completeness.get("missing_fields") or []), "fields": fl})

        er = ent_agent.run(EntityIntelligenceInput(), docs_payload=[{"document_id": d["document_id"], "state": d["state"], "fields": d["fields"]} for d in docs_payload])
        rr = reason_agent.run(ReasoningRunInput(), docs_payload=docs_payload, case_state=state)
        tr = temp_agent.run(TemporalRunInput(), docs_payload=docs_payload, prior_findings=[])
        vr = critic.verify_findings(VerificationRunInput(method="method_c_full_critic"), findings=[f.model_dump() for f in rr.findings], docs_by_id=docs_by_id, fields_by_id=fields_by_id, temporal_events=[e.model_dump() for e in tr.events])

        rep = rep_agent.generate(
            case_info={"id": state, "case_number": f"RES-{state[:2].upper()}", "title": f"{state} Research Case", "state": state, "research_mode": True},
            documents=docs_meta,
            fields=all_fields,
            entities=[e.model_dump() for e in er.entities],
            relationships=[r.model_dump() for r in er.relationships],
            graph_stats={"nodes": len(er.entities), "edges": len(er.relationships)},
            temporal_events=[e.model_dump() for e in tr.events],
            verifications=[v.model_dump() for v in vr.verifications],
        )
        dur = round((time.perf_counter() - t0) * 1000, 2)
        totals["cases"] += 1
        totals["documents"] += len(docs_meta)
        totals["sections"] += len(rep.sections)
        totals["citations"] += len(rep.citations)
        totals["actions"] += len(rep.actions)
        totals["broken_citations"] += rep.citation_validation.broken_citations
        totals["supported"] += int(rep.executive_summary.get("supported_observations", 0))
        totals["qualified"] += int(rep.executive_summary.get("qualified_observations", 0))
        totals["unresolved"] += int(rep.executive_summary.get("missing_or_unresolved", 0))
        totals["withheld"] += int(rep.executive_summary.get("withheld_observations", 0))
        totals["duration_ms"] = round(totals["duration_ms"] + dur, 2)
        case_results.append({"state": state, "status": rep.status, "duration_ms": dur, "executive_summary": rep.executive_summary, "citation_validation": rep.citation_validation.model_dump()})

    out = {
        "phase": "5C",
        "agent_version": REPORT_AGENT_VERSION_5C,
        "eligibility_policy_version": REPORT_ELIGIBILITY_POLICY_VERSION_5C,
        "ground_truth_used": False,
        "aws_cost_usd": "0.000000",
        "totals": totals,
        "cases": case_results,
        "controlled_reliability": _run_controlled_reliability(),
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH}")
    print(json.dumps({"totals": totals, "reliability": out["controlled_reliability"]}, indent=2))


if __name__ == "__main__":
    main()
