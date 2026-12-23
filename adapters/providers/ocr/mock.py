"""Deterministic mock OCR provider (zero cost, no fabricated document text)."""

from __future__ import annotations

import hashlib
import time

from adapters.providers.ocr.base import OCRProvider
from core.contracts.providers import OCRPageResult, OCRRequest, OCRResponse


class MockOCRProvider(OCRProvider):
    provider_id = "mock"

    def extract(self, request: OCRRequest) -> OCRResponse:
        start = time.perf_counter()
        ref_hash = hashlib.sha256(request.source_reference.encode("utf-8")).hexdigest()[:12]
        duration_ms = round((time.perf_counter() - start) * 1000, 3)
        return OCRResponse(
            provider_id=self.provider_id,
            is_mock=True,
            document_id=request.document_id,
            pages=[
                OCRPageResult(
                    page_number=1,
                    text=f"[MOCK OCR] doc={request.document_id} ref_sha256={ref_hash} — no OCR engine executed.",
                    language=request.language_hints[0] if request.language_hints else None,
                    confidence=None,
                    bounding_regions=[],
                    warnings=["Mock OCR provider active; no actual image text extraction performed."],
                )
            ],
            detected_languages=[],
            overall_confidence=None,
            duration_ms=duration_ms,
            warnings=["Mock OCR output is deterministic placeholder data only."],
        )
