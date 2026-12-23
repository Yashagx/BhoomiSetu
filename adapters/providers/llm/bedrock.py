"""Amazon Bedrock LLM adapter — offline-implemented, strictly disabled when AWS_EXECUTION_ENABLED=false."""

from __future__ import annotations

import time
from typing import Any

from adapters.providers.llm.base import LLMProvider
from core.configuration.settings import Settings
from core.contracts.providers import LLMRequest, LLMResponse, TokenUsage


class BedrockDisabledError(RuntimeError):
    """Raised before any network call when AWS Bedrock execution is not authorized."""


class BedrockLLMProvider(LLMProvider):
    """
    Provider adapter for Amazon Bedrock Converse API.
    Strictly blocks all network/SDK calls unless AWS_EXECUTION_ENABLED=true,
    pricing is explicitly configured, and a budget guard allows the reservation.
    """

    provider_id = "bedrock"

    def __init__(
        self,
        settings: Settings,
        *,
        client: Any | None = None,
        pricing_usd_per_1k_input: float | None = None,
        pricing_usd_per_1k_output: float | None = None,
    ) -> None:
        self.settings = settings
        self.model_id = settings.BEDROCK_MODEL_ID or "unconfigured"
        self.region = settings.AWS_REGION
        self._client = client
        self.pricing_usd_per_1k_input = pricing_usd_per_1k_input
        self.pricing_usd_per_1k_output = pricing_usd_per_1k_output

    def get_status(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "available": False,
            "ready": False,
            "aws_execution_enabled": self.settings.AWS_EXECUTION_ENABLED,
            "region": self.region,
            "configured_model": self.model_id,
            "status_label": "Adapter implemented — cloud execution disabled",
            "live_verified": False,
        }

    def estimate_max_cost_usd(self, request: LLMRequest) -> float | None:
        if self.pricing_usd_per_1k_input is None or self.pricing_usd_per_1k_output is None:
            return None
        est_in = max(1, len(request.prompt) // 4)
        return round(
            (est_in / 1000.0) * self.pricing_usd_per_1k_input
            + (request.max_output_tokens / 1000.0) * self.pricing_usd_per_1k_output,
            6,
        )

    def _build_converse_payload(self, request: LLMRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "modelId": self.model_id,
            "messages": [{"role": "user", "content": [{"text": request.prompt}]}],
            "inferenceConfig": {
                "maxTokens": request.max_output_tokens,
                "temperature": request.temperature,
            },
        }
        if request.system_instruction:
            payload["system"] = [{"text": request.system_instruction}]
        return payload

    def invoke(self, request: LLMRequest) -> LLMResponse:
        # HARD SAFETY GATE — blocks BEFORE creating any AWS SDK client or touching the network.
        if not self.settings.AWS_EXECUTION_ENABLED:
            raise BedrockDisabledError(
                "Amazon Bedrock adapter is disabled (AWS_EXECUTION_ENABLED=false). No AWS call made."
            )
        if not self.settings.BEDROCK_MODEL_ID:
            raise BedrockDisabledError("BEDROCK_MODEL_ID is not configured.")
        est_cost = self.estimate_max_cost_usd(request)
        if est_cost is None:
            raise BedrockDisabledError("Bedrock pricing is unknown; refusing unpriced cloud invocation.")
        if est_cost > self.settings.MAX_CASE_COST_USD:
            raise BedrockDisabledError(
                f"Estimated cost (${est_cost:.4f}) exceeds MAX_CASE_COST_USD (${self.settings.MAX_CASE_COST_USD:.2f})."
            )

        if self._client is None:
            raise BedrockDisabledError("No authorized Bedrock SDK client injected.")

        t0 = time.perf_counter()
        payload = self._build_converse_payload(request)
        raw_resp = self._client.converse(**payload)
        content = raw_resp.get("output", {}).get("message", {}).get("content", [])
        raw_text = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        usage_raw = raw_resp.get("usage") or {}
        in_tok = int(usage_raw.get("inputTokens", 0))
        out_tok = int(usage_raw.get("outputTokens", 0))
        actual_cost = round(
            (in_tok / 1000.0) * self.pricing_usd_per_1k_input
            + (out_tok / 1000.0) * self.pricing_usd_per_1k_output,
            6,
        )
        return LLMResponse(
            provider_id=self.provider_id,
            model_id=self.model_id,
            is_mock=False,
            raw_text=raw_text,
            token_usage=TokenUsage(input_tokens=in_tok, output_tokens=out_tok, total_tokens=in_tok + out_tok),
            estimated_cost_usd=actual_cost,
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
        )
