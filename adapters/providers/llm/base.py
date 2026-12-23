"""LLM provider base interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from core.contracts.providers import LLMRequest, LLMResponse


class LLMProvider(ABC):
    provider_id: str

    @abstractmethod
    def invoke(self, request: LLMRequest) -> LLMResponse:
        """Execute a bounded LLM task and return a structured response."""
