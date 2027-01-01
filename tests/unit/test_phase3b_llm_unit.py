"""Phase 3B unit tests: model router, Ollama localhost guard, Bedrock offline safety, chunking, evidence checks."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from adapters.providers.llm.bedrock import BedrockDisabledError, BedrockLLMProvider
from adapters.providers.llm.llamacpp import LlamaCppLLMProvider
from adapters.providers.llm.mock import MockLLMProvider
from adapters.providers.llm.ollama import LocalLLMError, OllamaLLMProvider
from core.configuration.settings import Settings
from core.contracts.llm_inference import (
    DocumentUnderstandingOutput,
    FieldCandidate,
    ModelCapabilityRegistry,
    build_ocr_evidence_chunks,
    compute_model_cache_key,
    extract_json_object,
    verify_output_evidence,
)
from core.contracts.providers import LLMRequest
from core.db.migrations_meta import get_authoritative_alembic_head
from core.model_router.router import get_llm_provider


def test_authoritative_alembic_head_resolves() -> None:
    head = get_authoritative_alembic_head()
    assert isinstance(head, str) and len(head) >= 8


def test_model_router_and_mock_provider() -> None:
    cfg = Settings(LLM_PROVIDER="mock", AWS_EXECUTION_ENABLED=False)
    p = get_llm_provider(cfg)
    assert isinstance(p, MockLLMProvider)
    resp = p.invoke(LLMRequest(task_type="doc_poc", prompt="Survey 57/2AA"))
    assert resp.is_mock is True
    assert resp.estimated_cost_usd == 0.0


def test_ollama_rejects_non_loopback_endpoint() -> None:
    with pytest.raises(LocalLLMError, match="non-loopback"):
        OllamaLLMProvider(base_url="http://example.com:11434")
    p = OllamaLLMProvider(base_url="http://127.0.0.1:19999", model_id="qwen3:0.6b")
    st = p.get_status()
    assert st["available"] is False
    assert st["ready"] is False


def test_llamacpp_router_and_localhost_guard() -> None:
    cfg = Settings(LLM_PROVIDER="llamacpp", AWS_EXECUTION_ENABLED=False)
    p = get_llm_provider(cfg)
    assert isinstance(p, LlamaCppLLMProvider)
    with pytest.raises(LocalLLMError, match="non-loopback"):
        LlamaCppLLMProvider(base_url="http://example.com:8081")
    dead = LlamaCppLLMProvider(base_url="http://127.0.0.1:19998", model_id="qwen3-0.6b")
    st = dead.get_status()
    assert st["available"] is False
    assert st["ready"] is False


def test_bedrock_disabled_blocks_before_network() -> None:
    cfg = Settings(AWS_EXECUTION_ENABLED=False, BEDROCK_MODEL_ID="amazon.nova-micro-v1:0")
    mock_client = MagicMock()
    provider = BedrockLLMProvider(
        cfg,
        client=mock_client,
        pricing_usd_per_1k_input=0.0001,
        pricing_usd_per_1k_output=0.0002,
    )
    assert "disabled" in provider.get_status()["status_label"].lower()
    with pytest.raises(BedrockDisabledError, match="AWS_EXECUTION_ENABLED=false"):
        provider.invoke(LLMRequest(task_type="test", prompt="hello"))
    mock_client.converse.assert_not_called()


def test_bedrock_offline_mocked_client_and_cost_gates() -> None:
    # Unpriced invocation rejected
    cfg_unpriced = Settings(AWS_EXECUTION_ENABLED=True, BEDROCK_MODEL_ID="unpriced.test-model-v1:0", MAX_CASE_COST_USD=0.05)
    unpriced = BedrockLLMProvider(cfg_unpriced, client=MagicMock())
    with pytest.raises(BedrockDisabledError, match="not in the approved"):
        unpriced.invoke(LLMRequest(task_type="test", prompt="hello"))

    cfg_on = Settings(AWS_EXECUTION_ENABLED=True, BEDROCK_MODEL_ID="amazon.nova-micro-v1:0", MAX_CASE_COST_USD=0.05)

    # Over-budget invocation rejected
    expensive = BedrockLLMProvider(
        cfg_on,
        client=MagicMock(),
        pricing_usd_per_1k_input=1.0,
        pricing_usd_per_1k_output=1.0,
    )
    with pytest.raises(BedrockDisabledError, match="MAX_CASE_COST_USD"):
        expensive.invoke(LLMRequest(task_type="test", prompt="hello", max_output_tokens=500))

    # Valid offline mocked converse() call
    sdk = MagicMock()
    sdk.converse.return_value = {
        "output": {"message": {"content": [{"text": '{"document_summary": "ok"}'}]}},
        "usage": {"inputTokens": 100, "outputTokens": 50},
    }
    ok_provider = BedrockLLMProvider(
        cfg_on,
        client=sdk,
        pricing_usd_per_1k_input=0.001,
        pricing_usd_per_1k_output=0.002,
    )
    resp = ok_provider.invoke(LLMRequest(task_type="test", prompt="hello", max_output_tokens=100))
    assert resp.is_mock is False
    assert resp.token_usage is not None and resp.token_usage.total_tokens == 150
    assert resp.estimated_cost_usd == pytest.approx(0.0002, abs=1e-6)
    sdk.converse.assert_called_once()


def test_extract_json_and_chunking_warnings() -> None:
    obj = extract_json_object('```json\n{"document_summary": "test"}\n```')
    assert obj["document_summary"] == "test"
    with pytest.raises(ValueError):
        extract_json_object("not json at all")

    pages = [
        {
            "page_number": 1,
            "words": [
                {"word_identifier": f"p1-w{i}", "text": "WORD" * 8, "block_number": 1, "paragraph_number": 1, "line_number": i}
                for i in range(60)
            ],
        }
    ]
    chunks, warns = build_ocr_evidence_chunks(pages, max_input_tokens=200, max_chunks=2)
    assert len(chunks) == 2
    assert any("truncated" in w.lower() for w in warns)


def test_evidence_verification_detects_supported_and_fabricated() -> None:
    pages_by_num = {
        1: {
            "page_number": 1,
            "raw_text": "Survey No 57/2AA Village Thanjavur",
            "words": [
                {"word_identifier": "p1-w1", "text": "Survey", "confidence": 92.0},
                {"word_identifier": "p1-w2", "text": "No", "confidence": 90.0},
                {"word_identifier": "p1-w3", "text": "57/2AA", "confidence": 88.0},
                {"word_identifier": "p1-w4", "text": "Village", "confidence": 95.0},
                {"word_identifier": "p1-w5", "text": "Thanjavur", "confidence": 91.0},
            ],
        }
    }
    parsed = DocumentUnderstandingOutput(
        document_summary="Test land record",
        field_candidates=[
            FieldCandidate(
                field_name="survey_number",
                raw_value="57/2AA",
                page_number=1,
                source_word_ids=["p1-w3"],
                evidence_quote="Survey No 57/2AA",
            ),
            FieldCandidate(
                field_name="person_name",
                raw_value="Ghost Owner",
                page_number=1,
                source_word_ids=["p1-w999"],
                evidence_quote="Ghost Owner",
            ),
            FieldCandidate(
                field_name="village_name",
                raw_value="WrongPage",
                page_number=9,
                source_word_ids=[],
                evidence_quote="",
            ),
        ],
    )
    report = verify_output_evidence(parsed, pages_by_num)
    assert report["total_candidates"] == 3
    assert report["supported_count"] == 1
    assert report["unsupported_count"] == 2
    assert report["overall_status"] == "PARTIALLY_SUPPORTED"
    assert report["candidates"][0]["evidence_status"] in {"EXACT_MATCH", "NORMALIZED_MATCH"}
    assert report["candidates"][1]["invalid_word_ids"] == ["p1-w999"]
    assert report["candidates"][2]["evidence_status"] == "UNSUPPORTED"


def test_cache_key_and_capability_registry() -> None:
    k1 = compute_model_cache_key(
        document_version_id="v1",
        source_checksum="abc",
        ocr_run_id="r1",
        text_source="raw_ocr",
        prompt_version="p1",
        schema_version="s1",
        provider="ollama",
        model_identifier="qwen3:0.6b",
        temperature=0.0,
        max_output_tokens=512,
    )
    k2 = compute_model_cache_key(
        document_version_id="v1",
        source_checksum="abc",
        ocr_run_id="r1",
        text_source="human_corrected",
        prompt_version="p1",
        schema_version="s1",
        provider="ollama",
        model_identifier="qwen3:0.6b",
        temperature=0.0,
        max_output_tokens=512,
    )
    assert k1 != k2
    caps = ModelCapabilityRegistry.list_capabilities()
    assert {c["provider_id"] for c in caps} == {"ollama", "mock", "bedrock"}
