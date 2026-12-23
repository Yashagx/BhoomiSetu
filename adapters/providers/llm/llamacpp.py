"""Portable llama.cpp CPU server LLM provider (localhost-only, zero cloud cost, structured JSON output)."""

from __future__ import annotations

import ipaddress
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from adapters.providers.llm.base import LLMProvider
from adapters.providers.llm.ollama import LocalLLMError
from core.contracts.providers import LLMRequest, LLMResponse, TokenUsage


def _validate_localhost_url(base_url: str) -> str:
    parsed = urlparse(base_url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise LocalLLMError("llama.cpp endpoint must use http or https.")
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"}:
        return base_url.rstrip("/")
    try:
        if ipaddress.ip_address(host).is_loopback:
            return base_url.rstrip("/")
    except ValueError:
        pass
    raise LocalLLMError(
        f"Refusing non-loopback llama.cpp endpoint '{host}'. Local inference must stay bound to localhost."
    )


class LlamaCppLLMProvider(LLMProvider):
    provider_id = "llamacpp"

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:8081",
        model_id: str = "qwen3-0.6b",
        timeout_seconds: int = 120,
    ) -> None:
        self.base_url = _validate_localhost_url(base_url)
        self.model_id = model_id
        self.timeout_seconds = timeout_seconds

    def get_status(self) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=3.0) as client:
                health = client.get(f"{self.base_url}/health")
                health_ok = health.status_code == 200
                models_list: list[dict[str, Any]] = []
                try:
                    m_resp = client.get(f"{self.base_url}/v1/models")
                    if m_resp.status_code == 200:
                        for m in m_resp.json().get("data") or []:
                            models_list.append({"id": m.get("id"), "owned_by": m.get("owned_by", "llamacpp")})
                except (httpx.HTTPError, ValueError):
                    pass
                return {
                    "provider_id": self.provider_id,
                    "available": True,
                    "ready": health_ok,
                    "endpoint": self.base_url,
                    "configured_model": self.model_id,
                    "loaded_models": models_list,
                    "error": None if health_ok else f"llama.cpp server returned HTTP {health.status_code} on /health.",
                }
        except httpx.HTTPError as exc:
            return {
                "provider_id": self.provider_id,
                "available": False,
                "ready": False,
                "endpoint": self.base_url,
                "configured_model": self.model_id,
                "loaded_models": [],
                "error": f"Local llama.cpp server unreachable at {self.base_url} ({exc.__class__.__name__}).",
            }

    def count_tokens(self, text: str) -> int | None:
        """Query llama.cpp /tokenize for exact multilingual token counts; return None on error."""
        if not text:
            return 0
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(f"{self.base_url}/tokenize", json={"content": text})
                if resp.status_code == 200:
                    tokens = resp.json().get("tokens")
                    if isinstance(tokens, list):
                        return len(tokens)
        except (httpx.HTTPError, ValueError):
            pass
        return None

    def invoke(self, request: LLMRequest) -> LLMResponse:
        t0 = time.perf_counter()
        messages: list[dict[str, str]] = []
        if request.system_instruction:
            messages.append({"role": "system", "content": request.system_instruction})
        user_content = request.prompt
        if "qwen3" in self.model_id.lower() and "/no_think" not in user_content:
            user_content = f"{user_content}\n/no_think"
        messages.append({"role": "user", "content": user_content})

        if request.json_schema:
            response_format: dict[str, Any] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "land_record_fields",
                    "strict": True,
                    "schema": request.json_schema,
                },
            }
        else:
            response_format = {"type": "json_object"}

        payload: dict[str, Any] = {
            "model": self.model_id,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
            "response_format": response_format,
            "stream": False,
        }
        try:
            with httpx.Client(timeout=float(self.timeout_seconds)) as client:
                resp = client.post(f"{self.base_url}/v1/chat/completions", json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            return LLMResponse(
                provider_id=self.provider_id,
                model_id=self.model_id,
                is_mock=False,
                raw_text="",
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                error=f"Local llama.cpp request failed: {exc}",
            )

        choices = data.get("choices") or []
        raw_text = str(choices[0].get("message", {}).get("content") or "") if choices else ""
        finish_reason = str(choices[0].get("finish_reason") or "") or None if choices else None
        warnings: list[str] = []
        if finish_reason == "length":
            warnings.append(f"Output truncated at max_tokens={request.max_output_tokens} (finish_reason=length).")
        usage_raw = data.get("usage") or {}
        in_tok = usage_raw.get("prompt_tokens")
        out_tok = usage_raw.get("completion_tokens")
        usage = None
        if in_tok is not None or out_tok is not None:
            it = int(in_tok or 0)
            ot = int(out_tok or 0)
            usage = TokenUsage(input_tokens=it, output_tokens=ot, total_tokens=it + ot)

        return LLMResponse(
            provider_id=self.provider_id,
            model_id=self.model_id,
            is_mock=False,
            raw_text=raw_text,
            token_usage=usage,
            estimated_cost_usd=0.0,
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            finish_reason=finish_reason,
            warnings=warnings,
        )
