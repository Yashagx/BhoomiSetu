"""Phase 5C unit tests: 14-section report, eligibility policy, citations, lineage, hash & language guard."""

from __future__ import annotations

from agents.report.agent import InvestigationReportAgent, validate_report_citations
from core.contracts.investigation_report import ReportCitation, compute_report_content_hash


def test_14_section_report_and_content_hash_reproducibility():
    agent = InvestigationReportAgent()
    rep = agent.generate(
        case_info={"id": "c1", "case_number": "BS-1", "title": "Test Brief", "state": "Tamil Nadu", "district": "Chennai"},
        documents=[{"id": "d1", "case_id": "c1", "filename": "deed.png", "document_type": "sale_deed", "version_number": 1}],
        fields=[{"id": "f1", "field_name": "survey_number", "raw_value": "125/3"}],
        entities=[{"entity_type": "PERSON", "display_name": "R. Kumar", "roles": ["seller"], "resolution_status": "CANDIDATE"}],
        relationships=[],
        graph_stats={"nodes": 1, "edges": 0},
        temporal_events=[{"title": "Deed", "raw_date": "15/03/2024", "normalized_date": "2024-03-15", "date_precision": "EXACT_DAY", "date_semantic_role": "execution_date"}],
        verifications=[
            {"finding_id": "vf1", "rule_id": "D04", "title": "Area differs", "original_severity": "MEDIUM", "verdict": "SUPPORTED", "disposition": "RETAIN_REPORT_READY", "source_document_ids": ["d1"]},
            {"finding_id": "vf2", "rule_id": "D08", "title": "Missing ref", "original_severity": "LOW", "verdict": "INSUFFICIENT_EVIDENCE", "disposition": "ESCALATE_HUMAN_REVIEW", "source_document_ids": ["d1"]},
        ],
    )
    assert len(rep.sections) == 14
    assert rep.executive_summary["supported_observations"] == 1
    assert rep.executive_summary["missing_or_unresolved"] == 1
    assert rep.citation_validation.broken_citations == 0
    assert compute_report_content_hash(rep.model_dump()) == compute_report_content_hash(rep.model_dump())


def test_cross_case_citation_rejected_and_language_sanitized():
    agent = InvestigationReportAgent()
    rep = agent.generate(
        case_info={"id": "c1", "case_number": "BS-1", "title": "Guard Test"},
        documents=[{"id": "d1", "case_id": "c1", "filename": "a.png"}],
        fields=[],
        entities=[],
        relationships=[],
        graph_stats={},
        temporal_events=[],
        verifications=[{"finding_id": "vf1", "rule_id": "D04", "title": "Fraud detected in record", "original_severity": "HIGH", "verdict": "SUPPORTED", "disposition": "RETAIN_REPORT_READY", "source_document_ids": ["d1"]}],
    )
    s08 = next(s for s in rep.sections if s.section_key == "supported_observations")
    assert "fraud detected" not in s08.statements[0].text.lower()

    rep.citations.append(ReportCitation(citation_id="SRC-BAD", category="SRC", document_id="d_other", label="Leak"))
    val = validate_report_citations(rep, valid_doc_ids={"d1"}, case_id="c1", doc_case_map={"d1": "c1", "d_other": "c2"})
    assert val.broken_citations >= 1 or val.cross_case_references >= 1


def test_zero_docs_returns_honest_partial_status():
    agent = InvestigationReportAgent()
    rep = agent.generate(
        case_info={"id": "c0", "case_number": "BS-0", "title": "Empty"},
        documents=[],
        fields=[],
        entities=[],
        relationships=[],
        graph_stats={},
        temporal_events=[],
        verifications=[],
    )
    assert rep.status == "PARTIAL"
