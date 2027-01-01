"""Core typed configuration loader and financial safety guardrails."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application Identity
    APP_NAME: str = "BhoomiSetu AI"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = Field(default=8000, ge=1, le=65535)
    APP_LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    FRONTEND_ORIGIN: str = "http://127.0.0.1:5173"

    # Hosting vs. Intelligence Separation (Revised Phase 6B.2)
    DEPLOYMENT_ENVIRONMENT: Literal["LOCAL", "AWS_HOSTED"] = "LOCAL"
    INTELLIGENCE_MODE: Literal["STANDARD", "LOCAL_HYBRID", "AWS_ASSISTED", "COMPARATIVE"] = "STANDARD"
    CLOUD_MODEL_EXECUTION: Literal["DISABLED", "CONTROLLED_PILOT", "ENABLED_WITH_POLICY"] = "DISABLED"
    AUTH_ENABLED: bool = False
    AUTH_SESSION_SECRET: str | None = None
    AUTH_SESSION_TTL_HOURS: int = Field(default=12, ge=1, le=72)
    ALLOW_PUBLIC_SIGNUP: bool = False

    # Mandatory AWS Financial & Execution Safety Controls
    AWS_EXECUTION_ENABLED: bool = False
    AWS_REGION: str = "ap-south-1"
    AWS_PROJECT_BUDGET_USD: float = Field(default=120.0, ge=0.0, le=120.0)
    AWS_PROTECTED_RESERVE_USD: float = Field(default=80.0, ge=80.0)
    AWS_OUT_OF_POCKET_ALLOWED: bool = False
    AWS_PAID_PLAN_ALLOWED: bool = False
    AWS_EXTERNAL_PAYMENT_ALLOWED: bool = False
    AWS_AUTOMATIC_PURCHASES_ALLOWED: bool = False

    # Provider Selection
    LLM_PROVIDER: Literal["mock", "local", "ollama", "llamacpp", "bedrock"] = "mock"
    LLM_LOCAL_URL: str = "http://127.0.0.1:11434"
    LLM_LLAMACPP_URL: str = "http://127.0.0.1:8081"
    LLM_LOCAL_MODEL: str = "qwen3:0.6b"
    LLM_CONTEXT_LENGTH: int = Field(default=1024, ge=256, le=8192)
    LLM_CLOUD_FALLBACK_ENABLED: bool = False
    LLM_MAX_WORKERS: int = Field(default=1, ge=1, le=2)
    LLM_TEMPERATURE: float = Field(default=0.0, ge=0.0, le=1.0)
    LLM_MAX_RETRIES: int = Field(default=1, ge=0, le=3)
    LLM_TIMEOUT_SECONDS: int = Field(default=120, ge=5, le=300)
    LLM_MAX_INPUT_TOKENS: int = Field(default=1800, ge=256, le=8192)
    LLM_NUM_CTX: int = Field(default=2048, ge=512, le=8192)
    OCR_PROVIDER: Literal["mock", "local", "tesseract", "textract"] = "mock"
    OCR_ENABLED: bool = True
    OCR_DEFAULT_LANGUAGE: str = "eng"
    OCR_MAX_WORKERS: int = Field(default=2, ge=1, le=4)
    OCR_TIMEOUT_SECONDS: int = Field(default=60, ge=5, le=300)
    OCR_MAX_PAGES: int = Field(default=25, ge=1, le=100)
    OCR_PDF_DPI: int = Field(default=200, ge=72, le=400)
    OCR_CONFIDENCE_HIGH: float = Field(default=85.0, ge=0.0, le=100.0)
    OCR_CONFIDENCE_MEDIUM: float = Field(default=60.0, ge=0.0, le=100.0)
    TESSERACT_CMD: str | None = None
    TESSDATA_PREFIX: str | None = None
    STORAGE_PROVIDER: Literal["local", "s3"] = "local"
    LOCAL_STORAGE_PATH: str = "./local_storage"
    RESEARCH_MODE_ENABLED: bool = False
    DATASET_MANIFEST_PATH: str = "datasets/manifests/dataset_manifest_v1.0.0.json"
    DATASET_ROOT: str = "."

    # Operational Limits
    MAX_UPLOAD_SIZE_MB: int = Field(default=15, ge=1, le=100)
    MAX_DOCUMENTS_PER_CASE: int = Field(default=25, ge=1, le=200)
    MAX_PDF_PAGES: int = Field(default=50, ge=1, le=500)
    MAX_IMAGE_PIXELS: int = Field(default=40000000, ge=1, le=85000000)
    MAX_IMAGE_DIMENSION_PX: int = Field(default=12000, ge=100, le=50000)
    REQUEST_TIMEOUT_SECONDS: int = Field(default=30, ge=1, le=300)
    MAX_MODEL_RETRIES: int = Field(default=2, ge=0, le=5)
    MAX_BEDROCK_TOKENS_PER_CASE: int = Field(default=25000, ge=100, le=500000)
    MAX_OUTPUT_TOKENS_PER_CALL: int = Field(default=2048, ge=64, le=8192)
    MAX_TEXTRACT_PAGES_PER_CASE: int = Field(default=10, ge=1, le=100)
    MAX_CASE_COST_USD: float = Field(default=1.0, ge=0.0, le=10.0)

    # Optional external config (never serialized to frontend APIs)
    DATABASE_URL: str | None = None
    DATABASE_MIGRATION_URL: str | None = None
    DATABASE_TEST_URL: str | None = None
    EXPECTED_SCHEMA_REVISION: str | None = None
    AWS_PROFILE: str | None = None
    S3_BUCKET_NAME: str | None = None
    BEDROCK_MODEL_ID: str | None = None

    @field_validator("AWS_OUT_OF_POCKET_ALLOWED", "AWS_PAID_PLAN_ALLOWED", "AWS_EXTERNAL_PAYMENT_ALLOWED", "AWS_AUTOMATIC_PURCHASES_ALLOWED")
    @classmethod
    def forbid_paid_flags(cls, value: bool) -> bool:
        if value:
            raise ValueError("Paid/out-of-pocket/automatic purchase flags are prohibited by project policy.")
        return value

    @field_validator("LLM_PROVIDER")
    @classmethod
    def validate_llm_provider(cls, value: str, info) -> str:
        if value == "bedrock" and not info.data.get("AWS_EXECUTION_ENABLED", False):
            raise ValueError("LLM_PROVIDER='bedrock' requires AWS_EXECUTION_ENABLED=true.")
        return value

    @field_validator("OCR_PROVIDER")
    @classmethod
    def validate_ocr_provider(cls, value: str, info) -> str:
        if value == "textract" and not info.data.get("AWS_EXECUTION_ENABLED", False):
            raise ValueError("OCR_PROVIDER='textract' requires AWS_EXECUTION_ENABLED=true.")
        return value

    @field_validator("STORAGE_PROVIDER")
    @classmethod
    def validate_storage_provider(cls, value: str, info) -> str:
        if value == "s3" and not info.data.get("AWS_EXECUTION_ENABLED", False):
            raise ValueError("STORAGE_PROVIDER='s3' requires AWS_EXECUTION_ENABLED=true.")
        return value

    @field_validator("RESEARCH_MODE_ENABLED")
    @classmethod
    def forbid_research_mode_in_prod(cls, value: bool, info) -> bool:
        if value and info.data.get("APP_ENV") == "production":
            raise ValueError("RESEARCH_MODE_ENABLED cannot be True in production.")
        return value

    def allowed_origins(self) -> list[str]:
        origins = {o.strip() for o in self.FRONTEND_ORIGIN.split(",") if o.strip()}
        origins.update({"http://127.0.0.1:5173", "http://localhost:5173"})
        return sorted(origins)

    def resolved_storage_path(self) -> Path:
        import os

        root = Path(self.LOCAL_STORAGE_PATH).resolve()
        project = Path(__file__).resolve().parents[2]
        for protected in (project / "apps" / "web", project / "BS" / "DATASET"):
            if root.is_relative_to(protected.resolve()) or protected.resolve().is_relative_to(root):
                raise ValueError("Choose a private evidence storage directory.")
        # Keep new evidence out of the OneDrive project tree on Windows.
        if os.getenv("LOCALAPPDATA") and root == Path("local_storage").resolve() and any(
            part.lower().startswith("onedrive") for part in root.parts
        ):
            return Path(os.environ["LOCALAPPDATA"]) / "BhoomiSetu" / "documents"
        return root
