"""Deterministic mock LLM provider (zero AWS cost, no fabricated findings)."""

from __future__ import annotations

import hashlib
import time

from adapters.providers.llm.base import LLMProvider
from core.contracts.providers import LLMRequest, LLMResponse, TokenUsage


class MockLLMProvider(LLMProvider):
    provider_id = "mock"
    model_id = "mock-deterministic-v1"

    def invoke(self, request: LLMRequest) -> LLMResponse:
        start = time.perf_counter()
        prompt_hash = hashlib.sha256(request.prompt.encode("utf-8")).hexdigest()[:12]
        approx_in = max(1, len(request.prompt) // 4)
        duration_ms = round((time.perf_counter() - start) * 1000, 3)
        return LLMResponse(
            provider_id=self.provider_id,
            model_id=self.model_id,
            is_mock=True,
            structured_result={
                "status": "mock_response",
                "task_type": request.task_type,
                "prompt_sha256_prefix": prompt_hash,
                "note": "Deterministic mock output only. No real LLM analysis performed.",
            },
            raw_text=(
                f"[MOCK:{self.model_id}] task={request.task_type} "
                f"sha256={prompt_hash} — no foundation model invoked."
            ),
            token_usage=TokenUsage(input_tokens=approx_in, output_tokens=0, total_tokens=approx_in),
            estimated_cost_usd=0.0,
            duration_ms=duration_ms,
            warnings=["Mock LLM provider active; output is a placeholder with no legal or factual analysis."],
        )
