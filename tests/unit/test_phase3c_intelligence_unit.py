"""Phase 3C unit tests for DocumentIntelligenceAgent, classification, roles, normalization, export, and fallback."""

from __future__ import annotations

from unittest.mock import MagicMock

from agents.document.agent import DocumentIntelligenceAgent
from agents.document.classifier import classify_document_content
from agents.document.roles import extract_contextual_parties
from core.contracts.document_intelligence import (
    DocumentIntelligenceInput,
    normalize_area_to_sqm,
    sanitize_intelligence_export,
)
from core.contracts.providers import LLMResponse


def _pages(text: str) -> list[dict]:
    words = [
        {"word_identifier": f"p1-w{i + 1}", "text": t, "confidence": 90.0, "block_number": 1, "paragraph_number": 1, "line_number": 1}
        for i, t in enumerate(text.split())
    ]
    return [{"page_number": 1, "raw_text": text, "text": text, "words": words}]


def test_content_classification_and_unknown() -> None:
    c1 = classify_document_content("7/12 UTARA RECORD OF RIGHTS AND CROP INSPECTION गाव नमुना अधिकार अभिलेख")
    assert c1.predicted_category == "property_register_extract"
    c2 = classify_document_content("SALE DEED executed this deed between vendor and purchaser with consideration")
    assert c2.predicted_category == "sale_deed"
    c3 = classify_document_content("completely unrelated short memo about weather today")
    assert c3.predicted_category == "unknown"


def test_contextual_party_roles_prevent_confusion() -> None:
    txt = (
        "Owner: Ramesh Kumar\n"
        "Father's Name: Mohan Rao\n"
        "Witness: Suresh Nair\n"
        "Purchaser: Kavitha Devi\n"
        "Issued by Tahsildar: A. Verma\n"
    )
    parties = extract_contextual_parties(_pages(txt))
    by_name = {p["name_raw"]: p["role"] for p in parties}
    assert by_name["Ramesh Kumar"] == "claimed_owner"
    assert by_name["Mohan Rao"] == "father"
    assert by_name["Suresh Nair"] == "witness"
    assert by_name["Kavitha Devi"] == "purchaser"
    assert by_name["A. Verma"] == "issuing_officer"


def test_area_normalization_standard_vs_regional() -> None:
    m_ha = normalize_area_to_sqm("0.82", "हे.")
    assert m_ha["normalization_status"] == "NORMALIZED_STANDARD"
    assert m_ha["normalized_area_sqm"] == "8200.00"

    m_ac = normalize_area_to_sqm("1.0", "acres")
    assert m_ac["normalized_area_sqm"] == "4046.86"

    m_bi = normalize_area_to_sqm("2.5", "bigha")
    assert m_bi["normalization_status"] == "REGIONAL_UNIT_PRESERVED"
    assert m_bi["normalized_area_sqm"] is None


def test_agent_deterministic_fallback_and_export_sanitization() -> None:
    bad_llm = MagicMock()
    bad_llm.count_tokens.return_value = 50
    bad_llm.invoke.return_value = LLMResponse(
        provider_id="llamacpp",
        model_id="qwen3-0.6b",
        is_mock=False,
        raw_text='{"fields":[{"type":"survey_number","value":"12',
    )
    agent = DocumentIntelligenceAgent(llm_provider=bad_llm)
    text = "Patta No. TN-PAT-2026-00184 Survey No. 125/3 Extent: 0.82 hectares Village: Chengalpattu"
    inp = DocumentIntelligenceInput(
        document_id="doc-x",
        execution_mode="hybrid_local_llm",
        hide_manifest_labels=True,
    )
    res = agent.run(inp, pages=_pages(text), ocr_languages=["eng"])
    assert res.status == "PARTIAL"
    assert res.fallback_used is True
    assert res.model_valid_json is False
    assert any(f.field_name == "survey_number" and f.raw_value == "125/3" for f in res.fields)
    assert res.summary_text and "survey number" in res.summary_text.lower()

    sanitized = sanitize_intelligence_export(
        {
            "document_id": "doc-x",
            "local_path": "D:\\BhoomiSetu\\secret.txt",
            "aws_secret_access_key": "SHOULD_DROP",
            "nested": {"note": "C:\\private\\file.png"},
        }
    )
    assert "local_path" not in sanitized
    assert "aws_secret_access_key" not in sanitized
    assert sanitized["nested"]["note"] == "[REDACTED_LOCAL_PATH]"
