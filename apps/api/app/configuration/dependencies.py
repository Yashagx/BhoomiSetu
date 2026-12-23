"""Dependency injection helpers for settings and provider adapters."""

from __future__ import annotations

from functools import lru_cache

from adapters.providers.llm.base import LLMProvider
from adapters.providers.ocr.base import OCRProvider
from adapters.providers.ocr.mock import MockOCRProvider
from adapters.providers.storage.base import StorageProvider
from adapters.providers.storage.local import LocalStorageProvider
from core.configuration.settings import Settings
from core.model_router.router import ProviderNotImplementedError, get_llm_provider


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def get_configured_llm_provider(settings: Settings) -> LLMProvider:
    return get_llm_provider(settings)


def get_configured_ocr_provider(settings: Settings) -> OCRProvider:
    if settings.OCR_PROVIDER == "mock":
        return MockOCRProvider()
    if settings.OCR_PROVIDER in {"tesseract", "local"}:
        from core.db.ocr_service import build_tesseract_provider

        return build_tesseract_provider(settings)
    raise ProviderNotImplementedError(
        f"OCR provider '{settings.OCR_PROVIDER}' is disabled (AWS_EXECUTION_ENABLED=false)."
    )


def get_configured_storage_provider(settings: Settings) -> StorageProvider:
    if settings.STORAGE_PROVIDER == "local":
        return LocalStorageProvider(settings.resolved_storage_path())
    raise ProviderNotImplementedError(
        "Amazon S3 storage provider is deferred to Phase 2C and disabled in Phase 1A."
    )
