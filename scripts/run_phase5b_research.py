"""Phase 5B research runner: 5-case Method A/B/C Critic comparison + 20-case Controlled Fault-Injection Experiment."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.critic.agent import VerificationCriticAgent
from agents.document.agent import DocumentIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from agents.temporal.agent import TemporalReasoningAgent
from core.contracts.discrepancy import ReasoningRunInput
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.temporal import TemporalRunInput
from core.contracts.verification import (
    CRITIC_AGENT_VERSION_5B,
    VERIFICATION_POLICY_VERSION_5B,
    VerificationRunInput,
)

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "critic_phase5b" / "benchmark_5case.json"


def _fault_injection_suite() -> dict[str, Any]:
    """20 synthetic fault-injection & clean-control cases with independently defined expectations."""
    critic = VerificationCriticAgent()
    docs = {
        "d1": {"id": "d1", "case_id": "c1", "document_version_id": "v1"},
        "d2": {"id": "d2", "case_id": "c1", "document_version_id": "v2"},
        "d3": {"id": "d3", "case_id": "c_other", "document_version_id": "v3"},
    }
    fields = {
        "f1": {"id": "f1", "raw_value": "0.82", "supporting_text": "Extent 0.82 hectares", "evidence_match_status": "EXACT_MATCH"},
        "f2": {"id": "f2", "raw_value": "0.84", "supporting_text": "Extent 0.84 hectares", "evidence_match_status": "EXACT_MATCH"},
        "f_bad_cite": {"id": "f_bad_cite", "raw_value": "125/3", "supporting_text": "SYNTHETIC", "evidence_match_status": "UNSUPPORTED"},
        "f_ocr": {"id": "f_ocr", "raw_value": "12O3/4", "supporting_text": "Survey 12O3/4", "evidence_match_status": "REQUIRES_REVIEW"},
    }
    events = [
        {"event_id": "e1", "event_type": "SALE_DEED_REGISTERED", "raw_date": "10/06/2023", "normalized_date": "2023-06-10", "date_precision": "EXACT_DAY", "source_document_id": "d2"},
        {"event_id": "e_amb", "event_type": "DOCUMENT_ISSUED", "raw_date": "05/06/2024", "normalized_date": None, "date_precision": "AMBIGUOUS", "source_document_id": "d1"},
    ]

    def _base(**kw: Any) -> dict[str, Any]:
        return {
            "id": kw.get("id", "fx"),
            "fingerprint": kw.get("id", "fx"),
            "rule_id": kw.get("rule_id", "D04"),
            "title": kw.get("title", "Recorded land extent differs"),
            "description": kw.get("description", "Values differ between records."),
            "severity": "MEDIUM",
            "evidence_strength": "STRONG",
            "identity_certainty": kw.get("identity_certainty", "HIGH"),
            "eligibility_status": kw.get("eligibility_status", "COMPARABLE"),
            "source_document_ids": kw.get("docs", ["d1", "d2"]),
            "source_document_version_ids": kw.get("vers", ["v1", "v2"]),
            "field_ids": kw.get("fids", ["f1", "f2"]),
            "original_values": kw.get("vals", ["0.82", "0.84"]),
            "units": kw.get("units", ["hectares", "hectares"]),
            "comparison_calculation": kw.get("calc", {"abs_diff_sqm": "200.00"}),
        }

    cases = [
        # Fault cases (expect non-SUPPORTED verdict)
        ("F01_missing_doc", _base(id="f01", docs=["d_missing"]), True),
        ("F02_cross_case_doc", _base(id="f02", docs=["d1", "d3"]), True),
        ("F03_stale_version", _base(id="f03", vers=["v_old"]), True),
        ("F04_bad_citation_span", _base(id="f04", fids=["f_bad_cite"], vals=["125/3"]), True),
        ("F05_missing_field_ref", _base(id="f05", fids=["f_nonexistent"]), True),
        ("F06_ocr_confusion", _base(id="f06", fids=["f_ocr"], vals=["12O3/4"]), True),
        ("F07_different_entity", _base(id="f07", eligibility_status="DIFFERENT_ENTITY"), True),
        ("F08_different_jurisdiction", _base(id="f08", eligibility_status="DIFFERENT_JURISDICTION"), True),
        ("F09_low_identity_certainty", _base(id="f09", identity_certainty="LOW"), True),
        ("F10_non_comparable_role", _base(id="f10", eligibility_status="DIFFERENT_SEMANTIC_ROLE"), True),
        ("F11_incompatible_scopes", _base(id="f11", calc={"scopes": ["total_area", "acquired_area"]}), True),
        ("F12_taxpayer_vs_owner", _base(id="f12", calc={"roles": ["taxpayer", "claimed_owner"]}), True),
        ("F13_wrong_arithmetic", _base(id="f13", calc={"abs_diff_sqm": "999.00"}), True),
        ("F14_unknown_regional_unit", _base(id="f14", vals=["2.0", "2.5"], units=["bigha", "bigha"], calc={}), True),
        ("F15_duplicate_sources", _base(id="f15", docs=["d1", "d1"]), True),
        ("F16_unsupported_fraud_language", _base(id="f16", title="Fraud detected in survey record"), True),
        ("F17_d05_intervening_sale", _base(id="f17", rule_id="D05", docs=["d1"], fids=["f1"]), True),
        ("F18_d08_missing_evidence", _base(id="f18", rule_id="D08", fids=[]), True),
        # Clean control cases (expect SUPPORTED or preserved equivalence)
        ("C01_clean_supported_area", _base(id="c01", docs=["d1", "d2"], fids=["f1", "f2"], vals=["0.82", "0.84"], units=["hectares", "hectares"], calc={"abs_diff_sqm": "200.00"}), False),
        ("C02_equivalent_unit_conversion", _base(id="c02", docs=["d1", "d2"], fids=["f1", "f2"], vals=["1.0", "10000"], units=["hectare", "sqm"], calc={"abs_diff_sqm": "0.00"}), False),
    ]

    detected = 0
    missed = 0
    controls_preserved = 0
    controls_challenged = 0
    details = []
    for name, fdict, expect_flagged in cases:
        res = critic.verify_findings(
            VerificationRunInput(investigation_case_id=None, method="method_c_full_critic"),
            findings=[fdict],
            docs_by_id=docs,
            fields_by_id=fields,
            temporal_events=events if name == "F17_d05_intervening_sale" else [],
        )
        v = res.verifications[0]
        is_flagged = v.verdict != "SUPPORTED"
        if expect_flagged:
            if is_flagged:
                detected += 1
            else:
                missed += 1
        else:
            if not is_flagged:
                controls_preserved += 1
            else:
                controls_challenged += 1
        details.append({"case": name, "expect_flagged": expect_flagged, "verdict": v.verdict, "failed_checks": v.failed_checks})

    return {
        "total_cases": len(cases),
        "injected_faults": detected + missed,
        "faults_detected": detected,
        "faults_missed": missed,
        "clean_controls": controls_preserved + controls_challenged,
        "controls_preserved": controls_preserved,
        "controls_challenged": controls_challenged,
        "label": "synthetic_fault_injection_only",
        "details": details,
    }


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    reason_agent = CrossDocumentReasoningAgent()
    temp_agent = TemporalReasoningAgent()
    critic = VerificationCriticAgent()

    by_state: dict[str, list[dict[str, Any]]] = defaultdict(list)
    docs_by_id: dict[str, dict[str, Any]] = {}
    fields_by_id: dict[str, dict[str, Any]] = {}

    for fpath in sorted(OCR_DIR.glob("DOC-*.json")):
        doc_id = fpath.stem
        data = json.loads(fpath.read_text(encoding="utf-8"))
        raw_text = data.get("raw_text") or ""
        state = data.get("state") or "Unknown"
        words = [{"word_identifier": f"p1-w{i + 1}", "text": tok, "confidence": None, "block_number": 1, "paragraph_number": 1, "line_number": (i // 8) + 1} for i, tok in enumerate(raw_text.split())]
        d_res = doc_agent.run(
            DocumentIntelligenceInput(document_id=doc_id, execution_mode="deterministic_only", hide_manifest_labels=True),
            pages=[{"page_number": 1, "raw_text": raw_text, "text": raw_text, "words": words}],
            ocr_languages=str(data.get("languages") or "eng").split("+"),
        )
        loc = d_res.canonical_record.location
        docs_by_id[doc_id] = {"id": doc_id, "case_id": state, "document_version_id": f"v-{doc_id}"}
        f_list = []
        for f in d_res.fields:
            fd = f.model_dump()
            fid = str(fd.get("field_id") or "")
            if fid:
                fields_by_id[fid] = fd
            f_list.append(fd)
        by_state[state].append({"document_id": doc_id, "document_name": doc_id, "state": loc.get("state") or state, "district": loc.get("district"), "village": loc.get("village"), "missing_expected_fields": list(d_res.completeness.get("missing_fields") or []), "fields": f_list})

    all_findings: list[dict[str, Any]] = []
    all_events: list[dict[str, Any]] = []
    for state in sorted(by_state):
        docs_p = by_state[state]
        rr = reason_agent.run(ReasoningRunInput(), docs_payload=docs_p, case_state=state)
        tr = temp_agent.run(TemporalRunInput(), docs_payload=docs_p, prior_findings=[])
        all_events.extend(e.model_dump() for e in tr.events)
        for f in rr.findings:
            all_findings.append(f.model_dump())

    res_b = critic.verify_findings(VerificationRunInput(method="method_b_citation_only"), findings=all_findings, docs_by_id=docs_by_id, fields_by_id=fields_by_id, temporal_events=all_events)
    res_c = critic.verify_findings(VerificationRunInput(method="method_c_full_critic"), findings=all_findings, docs_by_id=docs_by_id, fields_by_id=fields_by_id, temporal_events=all_events)
    fault_res = _fault_injection_suite()

    out = {
        "phase": "5B",
        "agent_version": CRITIC_AGENT_VERSION_5B,
        "policy_version": VERIFICATION_POLICY_VERSION_5B,
        "ground_truth_used": False,
        "aws_cost_usd": "0.000000",
        "method_comparison": {
            "method_a_unverified": {"findings_total": len(all_findings), "withheld_from_report": 0, "checks_executed": 0},
            "method_b_citation_only": res_b.summary,
            "method_c_full_critic": res_c.summary,
        },
        "fault_injection_experiment": fault_res,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH}")
    print(json.dumps({"method_c": res_c.summary, "fault_injection": {k: v for k, v in fault_res.items() if k != "details"}}, indent=2))


if __name__ == "__main__":
    main()
