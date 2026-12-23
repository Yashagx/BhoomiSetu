"""OCR provider base interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from core.contracts.providers import OCRRequest, OCRResponse


class OCRProvider(ABC):
    provider_id: str

    @abstractmethod
    def extract(self, request: OCRRequest) -> OCRResponse:
        """Extract text and metadata from a document reference."""
