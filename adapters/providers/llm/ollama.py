"""Local Ollama LLM provider (strictly localhost-only, zero cloud cost, structured JSON output)."""

from __future__ import annotations

import ipaddress
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from adapters.providers.llm.base import LLMProvider
from core.contracts.providers import LLMRequest, LLMResponse, TokenUsage


class LocalLLMError(RuntimeError):
    """Raised when the local Ollama runtime or requested model is unavailable or fails."""


def _validate_localhost_url(base_url: str) -> str:
    parsed = urlparse(base_url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise LocalLLMError("Local LLM endpoint must use http or https.")
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"}:
        return base_url.rstrip("/")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback:
            return base_url.rstrip("/")
    except ValueError:
        pass
    raise LocalLLMError(
        f"Refusing non-loopback local LLM endpoint '{host}'. Local inference must stay bound to localhost."
    )


class OllamaLLMProvider(LLMProvider):
    provider_id = "ollama"

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434",
        model_id: str = "qwen3:0.6b",
        timeout_seconds: int = 120,
        num_ctx: int = 2048,
    ) -> None:
        self.base_url = _validate_localhost_url(base_url)
        self.model_id = model_id
        self.timeout_seconds = timeout_seconds
        self.num_ctx = num_ctx

    def get_installed_models(self) -> list[dict[str, Any]]:
        try:
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = data.get("models") or []
                return [
                    {
                        "name": m.get("name"),
                        "size_bytes": m.get("size"),
                        "digest": (m.get("digest") or "")[:16],
                        "modified_at": m.get("modified_at"),
                    }
                    for m in models
                ]
        except (httpx.HTTPError, ValueError):
            return []

    def get_status(self) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=3.0) as client:
                ver_resp = client.get(f"{self.base_url}/api/version")
                ver_resp.raise_for_status()
                version = ver_resp.json().get("version")
                models = self.get_installed_models()
                installed_names = [m["name"] for m in models if m.get("name")]
                ready = any(
                    name == self.model_id or name.split(":")[0] == self.model_id
                    for name in installed_names
                )
                return {
                    "provider_id": self.provider_id,
                    "available": True,
                    "ready": ready,
                    "runtime_version": version,
                    "configured_model": self.model_id,
                    "installed_models": models,
                    "endpoint": self.base_url,
                    "error": None if ready else f"Configured model '{self.model_id}' is not installed in Ollama.",
                }
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "provider_id": self.provider_id,
                "available": False,
                "ready": False,
                "runtime_version": None,
                "configured_model": self.model_id,
                "installed_models": [],
                "endpoint": self.base_url,
                "error": f"Local Ollama server unreachable at {self.base_url} ({exc.__class__.__name__}).",
            }

    def invoke(self, request: LLMRequest) -> LLMResponse:
        t0 = time.perf_counter()
        payload: dict[str, Any] = {
            "model": self.model_id,
            "prompt": request.prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_output_tokens,
                "num_ctx": self.num_ctx,
            },
        }
        if request.system_instruction:
            payload["system"] = request.system_instruction
        if "qwen3" in self.model_id.lower():
            # Disable verbose chain-of-thought for fast, clean structured JSON on CPU
            payload["think"] = False

        try:
            with httpx.Client(timeout=float(self.timeout_seconds)) as client:
                resp = client.post(f"{self.base_url}/api/generate", json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            return LLMResponse(
                provider_id=self.provider_id,
                model_id=self.model_id,
                is_mock=False,
                raw_text="",
                duration_ms=duration_ms,
                error=f"Local Ollama request failed: {exc}",
            )

        raw = str(data.get("response") or "")
        in_tok = data.get("prompt_eval_count")
        out_tok = data.get("eval_count")
        usage = None
        if in_tok is not None or out_tok is not None:
            it = int(in_tok or 0)
            ot = int(out_tok or 0)
            usage = TokenUsage(input_tokens=it, output_tokens=ot, total_tokens=it + ot)

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        return LLMResponse(
            provider_id=self.provider_id,
            model_id=self.model_id,
            is_mock=False,
            raw_text=raw,
            token_usage=usage,
            estimated_cost_usd=0.0,
            duration_ms=duration_ms,
            warnings=[],
        )
