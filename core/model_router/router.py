"""Provider-independent ModelRouter factory (mock, local Ollama, disabled-by-default Bedrock)."""

from __future__ import annotations

from adapters.providers.llm.base import LLMProvider
from adapters.providers.llm.bedrock import BedrockLLMProvider
from adapters.providers.llm.llamacpp import LlamaCppLLMProvider
from adapters.providers.llm.mock import MockLLMProvider
from adapters.providers.llm.ollama import OllamaLLMProvider
from core.configuration.settings import Settings


class ProviderNotImplementedError(RuntimeError):
    """Raised when an unsupported or unauthorized provider is requested."""


def get_llm_provider(settings: Settings, override_provider: str | None = None) -> LLMProvider:
    choice = (override_provider or settings.LLM_PROVIDER).strip().lower()
    if choice == "mock":
        return MockLLMProvider()
    if choice in {"local", "ollama"}:
        return OllamaLLMProvider(
            base_url=settings.LLM_LOCAL_URL,
            model_id=settings.LLM_LOCAL_MODEL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
            num_ctx=settings.LLM_NUM_CTX,
        )
    if choice == "llamacpp":
        return LlamaCppLLMProvider(
            base_url=settings.LLM_LLAMACPP_URL,
            model_id=settings.LLM_LOCAL_MODEL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    if choice == "bedrock":
        # Returns adapter object; invoke() strictly blocks before network when AWS_EXECUTION_ENABLED=false
        return BedrockLLMProvider(settings=settings)
    raise ValueError(f"Unsupported LLM_PROVIDER: {choice}")
