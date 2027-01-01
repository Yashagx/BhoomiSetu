"""Phase 6A.1 Comprehensive Engineering Audit & Validation Runner.

Produces: datasets/processed/validation_phase6a1/system_validation.json
Never modifies approved original dataset files or development DB records.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.critic.agent import VerificationCriticAgent
from agents.document.agent import DocumentIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from agents.report.agent import InvestigationReportAgent, validate_report_citations
from agents.temporal.agent import TemporalReasoningAgent
from core.contracts.discrepancy import ReasoningRunInput
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.investigation_report import ReportCitation, compute_report_content_hash
from core.contracts.temporal import TemporalRunInput
from core.contracts.verification import VerificationRunInput

OUT_PATH = REPO_ROOT / "datasets" / "processed" / "validation_phase6a1" / "system_validation.json"
OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"


def audit_dataset_integrity() -> dict[str, Any]:
    man = json.loads((REPO_ROOT / "datasets" / "manifests" / "dataset_manifest.json").read_text(encoding="utf-8"))
    docs = man["documents"]
    matched = 0
    for d in docs:
        rel = d.get("source_path") or d.get("relative_path") or ""
        exp = d.get("sha256_checksum") or d.get("checksum_sha256") or d.get("sha256") or ""
        fp = REPO_ROOT / rel
        if rel and fp.is_file() and hashlib.sha256(fp.read_bytes()).hexdigest().lower() == exp.lower():
            matched += 1
    return {"total": len(docs), "matched": matched, "intact": matched == len(docs)}


def audit_clean_checkout_reproducibility() -> dict[str, Any]:
    tmp_dir = Path(tempfile.mkdtemp(prefix="bhoomisetu_clean_"))
    try:
        res = subprocess.run(
            ["git", "clone", "--depth", "1", f"file:///{REPO_ROOT.as_posix()}", str(tmp_dir / "repo")],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            return {"status": "FAILED", "error": res.stderr.strip()[:300]}
        clone_root = tmp_dir / "repo"
        required = [
            "pyproject.toml",
            "alembic.ini",
            ".env.example",
            "apps/api/requirements.txt",
            "apps/web/package.json",
            "apps/web/package-lock.json",
            "datasets/manifests/dataset_manifest.json",
            "migrations/versions/c9d7e8f0a1b2_phase5c_investigation_reports.py",
        ]
        missing = [r for r in required if not (clone_root / r).is_file()]
        migrations = sorted(p.name for p in (clone_root / "migrations" / "versions").glob("*.py"))
        leaked = [p for p in (".env", "BS/DATASET", "datasets/processed") if (clone_root / p).exists()]
        return {
            "status": "VERIFIED" if not missing and not leaked else "PARTIAL",
            "required_present": len(required) - len(missing),
            "required_total": len(required),
            "missing_required": missing,
            "migration_count": len(migrations),
            "sensitive_or_excluded_present": leaked,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def audit_critic_v01_v10_distribution() -> dict[str, Any]:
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
        fl = [f.model_dump() for f in d_res.fields]
        for fd in fl:
            if fd.get("field_id"):
                fields_by_id[str(fd["field_id"])] = fd
        by_state[state].append({"document_id": doc_id, "document_name": doc_id, "state": loc.get("state") or state, "district": loc.get("district"), "village": loc.get("village"), "missing_expected_fields": list(d_res.completeness.get("missing_fields") or []), "fields": fl})

    all_findings: list[dict[str, Any]] = []
    all_events: list[dict[str, Any]] = []
    for state in sorted(by_state):
        docs_p = by_state[state]
        rr = reason_agent.run(ReasoningRunInput(), docs_payload=docs_p, case_state=state)
        tr = temp_agent.run(TemporalRunInput(), docs_payload=docs_p, prior_findings=[])
        all_events.extend(e.model_dump() for e in tr.events)
        all_findings.extend(f.model_dump() for f in rr.findings)

    res = critic.verify_findings(
        VerificationRunInput(method="method_c_full_critic"),
        findings=all_findings,
        docs_by_id=docs_by_id,
        fields_by_id=fields_by_id,
        temporal_events=all_events,
    )
    matrix: dict[str, dict[str, int]] = {}
    for v in res.verifications:
        for chk in v.checks:
            row = matrix.setdefault(chk.check_code, {})
            row[chk.status] = row.get(chk.status, 0) + 1
    return {
        "findings_examined": len(res.verifications),
        "verdict_distribution": res.summary.get("by_verdict", {}),
        "requires_human_review": res.summary.get("requires_human_review", 0),
        "dimension_matrix": dict(sorted(matrix.items())),
    }


def audit_controlled_report_reliability_20() -> dict[str, Any]:
    """20 independent synthetic report reliability & control scenarios."""
    rep_agent = InvestigationReportAgent()
    critic = VerificationCriticAgent()

    docs = [{"id": "d1", "case_id": "c1", "filename": "a.png", "document_type": "sale_deed", "version_number": 1}]
    docs_by_id = {"d1": {"id": "d1", "case_id": "c1", "document_version_id": "v1"}, "d2": {"id": "d2", "case_id": "c1", "document_version_id": "v2"}}
    fields_by_id = {
        "f1": {"id": "f1", "raw_value": "0.82", "supporting_text": "Extent 0.82 hectares", "evidence_match_status": "EXACT_MATCH"},
        "f2": {"id": "f2", "raw_value": "0.84", "supporting_text": "Extent 0.84 hectares", "evidence_match_status": "EXACT_MATCH"},
    }

    def _mk_ver(fid="v1", rid="D04", title="Recorded extent differs", verdict="SUPPORTED", docs_list=None):
        return {"finding_id": fid, "rule_id": rid, "title": title, "original_severity": "MEDIUM", "verdict": verdict, "disposition": "RETAIN_REPORT_READY" if verdict == "SUPPORTED" else "ESCALATE_HUMAN_REVIEW", "source_document_ids": docs_list or ["d1"]}

    def _gen(vers=None, docs_arg=None):
        return rep_agent.generate(
            case_info={"id": "c1", "case_number": "TEST-6A1", "title": "Reliability Case", "state": "Tamil Nadu", "district": "Chennai"},
            documents=docs if docs_arg is None else docs_arg,
            fields=[{"id": "f1", "field_name": "extent", "raw_value": "0.82"}],
            entities=[{"entity_type": "PERSON", "display_name": "A. Kumar", "roles": ["seller"], "resolution_status": "CANDIDATE"}],
            relationships=[],
            graph_stats={"nodes": 1, "edges": 0},
            temporal_events=[],
            verifications=vers if vers is not None else [_mk_ver()],
        )

    checks: list[tuple[str, bool]] = []
    # 1. Correct statement with correct citation
    r1 = _gen()
    checks.append(("R01_valid_statement_valid_citation", r1.citation_validation.broken_citations == 0 and r1.citation_validation.citation_coverage == 1.0))
    # 2. Correct value with unrelated citation (missing field ref in critic)
    cr2 = critic.verify_findings(VerificationRunInput(), findings=[{"id": "x2", "rule_id": "D04", "source_document_ids": ["d1"], "field_ids": ["f_missing"], "original_values": ["0.82"]}], docs_by_id=docs_by_id, fields_by_id=fields_by_id)
    checks.append(("R02_unrelated_citation_flagged", cr2.verifications[0].verdict != "SUPPORTED"))
    # 3. Missing citation detected
    r3 = _gen()
    r3.sections[7].statements[0].citation_ids = []
    v3 = validate_report_citations(r3, valid_doc_ids={"d1"}, case_id="c1")
    checks.append(("R03_missing_citation_detected", v3.unsupported_substantive_statements >= 1))
    # 4. Cross-case citation rejected
    r4 = _gen()
    r4.citations.append(ReportCitation(citation_id="SRC-XCASE", category="SRC", document_id="d_x", label="Cross"))
    v4 = validate_report_citations(r4, valid_doc_ids={"d1"}, case_id="c1", doc_case_map={"d1": "c1", "d_x": "c2"})
    checks.append(("R04_cross_case_citation_rejected", (v4.broken_citations + v4.cross_case_references) >= 1))
    # 5. Outdated historical version flagged
    cr5 = critic.verify_findings(VerificationRunInput(), findings=[{"id": "x5", "rule_id": "D04", "source_document_ids": ["d1"], "source_document_version_ids": ["v_old"], "field_ids": ["f1"]}], docs_by_id=docs_by_id, fields_by_id=fields_by_id)
    checks.append(("R05_outdated_version_flagged", cr5.verifications[0].verdict != "SUPPORTED"))
    # 6. Invalid doc/page reference flagged
    r6 = _gen()
    r6.citations.append(ReportCitation(citation_id="SRC-BAD", category="SRC", document_id="missing_doc", page_number=999, label="Bad"))
    v6 = validate_report_citations(r6, valid_doc_ids={"d1"}, case_id="c1")
    checks.append(("R06_invalid_doc_reference_flagged", v6.broken_citations >= 1))
    # 7. Unsupported numerical calculation caught
    cr7 = critic.verify_findings(VerificationRunInput(), findings=[{"id": "x7", "rule_id": "D04", "source_document_ids": ["d1", "d2"], "source_document_version_ids": ["v1", "v2"], "field_ids": ["f1", "f2"], "original_values": ["0.82", "0.84"], "units": ["hectares", "hectares"], "comparison_calculation": {"abs_diff_sqm": "777.00"}}], docs_by_id=docs_by_id, fields_by_id=fields_by_id)
    checks.append(("R07_wrong_arithmetic_caught", "V06" in cr7.verifications[0].failed_checks))
    # 8. Incorrect hectare conversion caught
    cr8 = critic.verify_findings(VerificationRunInput(), findings=[{"id": "x8", "rule_id": "D04", "source_document_ids": ["d1", "d2"], "source_document_version_ids": ["v1", "v2"], "field_ids": ["f1", "f2"], "original_values": ["1.0", "10000"], "units": ["hectare", "sqm"], "comparison_calculation": {"abs_diff_sqm": "100.00"}}], docs_by_id=docs_by_id, fields_by_id=fields_by_id)
    checks.append(("R08_bad_hectare_conversion_caught", "V06" in cr8.verifications[0].failed_checks))
    # 9. Unsupported ownership conclusion sanitized
    r9 = _gen(vers=[_mk_ver(title="Ownership proved by single deed")])
    checks.append(("R09_ownership_conclusion_sanitized", "ownership proved" not in r9.sections[7].statements[0].text.lower()))
    # 10. Unsupported fraud assertion sanitized
    r10 = _gen(vers=[_mk_ver(title="Fraud detected in record")])
    checks.append(("R10_fraud_assertion_sanitized", "fraud detected" not in r10.sections[7].statements[0].text.lower()))
    # 11. Qualified finding stays out of Section 8 (supported)
    r11 = _gen(vers=[_mk_ver(verdict="SUPPORTED_WITH_QUALIFICATIONS")])
    checks.append(("R11_qualification_preserved", r11.executive_summary["supported_observations"] == 0 and r11.executive_summary["qualified_observations"] == 1))
    # 12. Temporally contextualized stays in Section 9 (qualified)
    r12 = _gen(vers=[_mk_ver(verdict="TEMPORALLY_CONTEXTUALIZED")])
    checks.append(("R12_temporal_context_preserved", r12.executive_summary["qualified_observations"] == 1))
    # 13. Stale verification marks report STALE
    r13 = _gen(vers=[_mk_ver(verdict="STALE_SOURCE")])
    checks.append(("R13_stale_verdict_marks_report_stale", r13.status == "STALE"))
    # 14. Immutable content hash reproducible
    checks.append(("R14_content_hash_reproducible", compute_report_content_hash(r1.model_dump()) == compute_report_content_hash(r1.model_dump())))
    # 15. Empty/partial documents marked PARTIAL
    r15 = _gen(docs_arg=[], vers=[])
    checks.append(("R15_empty_docs_marked_partial", r15.status == "PARTIAL"))
    # 16. Zero findings with insufficient evidence stays honest
    r16 = _gen(vers=[_mk_ver(rid="D08", verdict="INSUFFICIENT_EVIDENCE")])
    checks.append(("R16_zero_supported_honest", r16.executive_summary["supported_observations"] == 0 and r16.executive_summary["missing_or_unresolved"] == 1))
    # 17. Duplicate actions consolidated
    r17 = _gen(vers=[_mk_ver(fid="a", rid="D08", verdict="INSUFFICIENT_EVIDENCE"), _mk_ver(fid="b", rid="D08", verdict="INSUFFICIENT_EVIDENCE")])
    checks.append(("R17_duplicate_actions_consolidated", r17.executive_summary["actions_count"] == 1))
    # 18. Human acknowledgement does not change INSUFFICIENT_EVIDENCE to SUPPORTED
    r18 = _gen(vers=[{**_mk_ver(verdict="INSUFFICIENT_EVIDENCE"), "review_status": "ACKNOWLEDGED"}])
    checks.append(("R18_human_ack_not_support", r18.executive_summary["supported_observations"] == 0))
    # 19. Contradicted observation withheld from Section 8
    r19 = _gen(vers=[_mk_ver(verdict="CONTRADICTED_BY_EVIDENCE")])
    checks.append(("R19_contradicted_withheld", r19.executive_summary["withheld_observations"] == 1 and r19.executive_summary["supported_observations"] == 0))
    # 20. Clean multi-finding supported report preserved
    r20 = _gen(vers=[_mk_ver(fid="s1", verdict="SUPPORTED"), _mk_ver(fid="s2", verdict="SUPPORTED")])
    checks.append(("R20_clean_supported_preserved", r20.executive_summary["supported_observations"] == 2 and r20.citation_validation.broken_citations == 0))

    passed = sum(1 for _, ok in checks if ok)
    return {
        "total_scenarios": len(checks),
        "passed": passed,
        "failed": len(checks) - passed,
        "label": "controlled_synthetic_reliability_only",
        "scenarios": [{"id": cid, "passed": ok} for cid, ok in checks],
    }


def main() -> None:
    t0 = time.perf_counter()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "phase": "6A.1",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "aws_execution_enabled": False,
        "aws_cost_usd": "0.000000",
        "dataset_integrity": audit_dataset_integrity(),
        "clean_checkout_reproducibility": audit_clean_checkout_reproducibility(),
        "critic_v01_v10_audit": audit_critic_v01_v10_distribution(),
        "report_reliability_20": audit_controlled_report_reliability_20(),
    }
    result["validation_duration_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    OUT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH}")
    print(json.dumps({
        "dataset": result["dataset_integrity"],
        "clean_checkout": result["clean_checkout_reproducibility"],
        "critic_verdicts": result["critic_v01_v10_audit"]["verdict_distribution"],
        "report_20": f"{result['report_reliability_20']['passed']}/{result['report_reliability_20']['total_scenarios']}",
        "duration_ms": result["validation_duration_ms"],
    }, indent=2))


if __name__ == "__main__":
    main()
