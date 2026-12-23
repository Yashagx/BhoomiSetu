"""Unit tests for configuration guardrails and provider adapters."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from adapters.providers.llm.mock import MockLLMProvider
from adapters.providers.ocr.mock import MockOCRProvider
from adapters.providers.storage.base import StorageSecurityError
from adapters.providers.storage.local import LocalStorageProvider
from core.configuration.settings import Settings
from core.contracts.providers import LLMRequest, OCRRequest
from core.model_router.router import get_llm_provider


def test_default_settings_safe():
    s = Settings(_env_file=None)
    assert s.AWS_EXECUTION_ENABLED is False
    assert s.AWS_PROJECT_BUDGET_USD == 120.0
    assert s.AWS_PROTECTED_RESERVE_USD == 80.0
    assert s.AWS_OUT_OF_POCKET_ALLOWED is False
    assert s.AWS_PAID_PLAN_ALLOWED is False
    assert s.AWS_EXTERNAL_PAYMENT_ALLOWED is False
    assert s.LLM_PROVIDER == "mock"
    assert s.OCR_PROVIDER == "mock"
    assert s.STORAGE_PROVIDER == "local"


def test_forbid_paid_and_cloud_without_flag():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AWS_OUT_OF_POCKET_ALLOWED=True)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AWS_PAID_PLAN_ALLOWED=True)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, LLM_PROVIDER="bedrock", AWS_EXECUTION_ENABLED=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, OCR_PROVIDER="textract", AWS_EXECUTION_ENABLED=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, STORAGE_PROVIDER="s3", AWS_EXECUTION_ENABLED=False)


def test_budget_and_reserve_bounds():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AWS_PROJECT_BUDGET_USD=150.0)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AWS_PROTECTED_RESERVE_USD=50.0)


def test_bedrock_router_deferred():
    from adapters.providers.llm.bedrock import BedrockDisabledError, BedrockLLMProvider

    s = Settings(_env_file=None, AWS_EXECUTION_ENABLED=True, LLM_PROVIDER="bedrock")
    provider = get_llm_provider(s)
    assert isinstance(provider, BedrockLLMProvider)
    off = BedrockLLMProvider(Settings(_env_file=None, AWS_EXECUTION_ENABLED=False, LLM_PROVIDER="mock"))
    with pytest.raises(BedrockDisabledError):
        off.invoke(LLMRequest(task_type="test", prompt="hello"))


def test_mock_llm_deterministic():
    p = MockLLMProvider()
    req = LLMRequest(task_type="classification", prompt="sample synthetic text")
    r1 = p.invoke(req)
    r2 = p.invoke(req)
    assert r1.is_mock is True
    assert r1.provider_id == "mock"
    assert r1.estimated_cost_usd == 0.0
    assert r1.structured_result == r2.structured_result


def test_mock_ocr_deterministic():
    p = MockOCRProvider()
    req = OCRRequest(document_id="DOC-TEST-1", source_reference="local/sample.png", language_hints=["en"])
    r1 = p.extract(req)
    r2 = p.extract(req)
    assert r1.is_mock is True
    assert r1.pages[0].text == r2.pages[0].text
    assert r1.overall_confidence is None


def test_local_storage_roundtrip_and_traversal_blocked(tmp_path: Path):
    store = LocalStorageProvider(tmp_path / "sandbox")
    meta = store.put_bytes("cases/demo/hello.txt", b"bhoomisetu-test", content_type="text/plain")
    assert meta.size_bytes == 15
    assert store.exists("cases/demo/hello.txt") is True
    assert store.get_bytes("cases/demo/hello.txt") == b"bhoomisetu-test"
    assert store.get_metadata("cases/demo/hello.txt").sha256 == meta.sha256
    assert store.delete("cases/demo/hello.txt") is True
    assert store.exists("cases/demo/hello.txt") is False

    bad_keys = ["../escape.txt", "a/../../escape.txt", "/abs/path.txt", "C:/Windows/win.ini", "a\\b.txt", ""]
    for key in bad_keys:
        with pytest.raises(StorageSecurityError):
            store.put_bytes(key, b"blocked")
