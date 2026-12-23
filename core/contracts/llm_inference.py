"""Phase 3B typed LLM inference contracts, chunking, evidence validation, and capability registry."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

ALLOWED_POC_FIELDS: frozenset[str] = frozenset(
    {"person_name", "survey_number", "document_date", "land_extent", "village_name"}
)

EvidenceSupportStatus = Literal[
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "UNSUPPORTED",
    "AMBIGUOUS",
    "REQUIRES_REVIEW",
    "EXACT_MATCH",
    "NORMALIZED_MATCH",
    "AMBIGUOUS_MATCH",
    "PARTIAL_MATCH",
]

ExecutionMode = Literal["local_real", "cloud_real", "mock", "cached", "failed"]

PROMPT_VERSION_POC = "doc_understanding_hybrid_v2.0"
SCHEMA_VERSION_POC = "doc_understanding_schema_v2.0"


class CompactLLMField(BaseModel):
    type: str = Field(min_length=1, max_length=64)
    value: str = Field(min_length=1, max_length=256)
    quote: str = Field(default="", max_length=256)


class CompactLLMOutput(BaseModel):
    fields: list[CompactLLMField] = Field(default_factory=list, max_length=20)


COMPACT_LLM_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["fields"],
    "properties": {
        "fields": {
            "type": "array",
            "maxItems": 12,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "value", "quote"],
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": [
                            "person_name",
                            "survey_number",
                            "document_date",
                            "land_extent",
                            "village_name",
                            "patta_number",
                            "khatian_number",
                            "dag_number",
                            "plot_number",
                            "registration_number",
                        ],
                    },
                    "value": {"type": "string", "maxLength": 120},
                    "quote": {"type": "string", "maxLength": 140},
                },
            },
        }
    },
}


class FieldCandidate(BaseModel):
    field_name: str = Field(min_length=1, max_length=64)
    raw_value: str = Field(default="", max_length=512)
    page_number: int = Field(default=1, ge=1)
    source_word_ids: list[str] = Field(default_factory=list)
    evidence_quote: str = Field(default="", max_length=512)
    uncertainty: str = Field(default="", max_length=256)


class DocumentUnderstandingOutput(BaseModel):
    document_summary: str = Field(default="", max_length=1500)
    detected_languages: list[str] = Field(default_factory=list)
    field_candidates: list[FieldCandidate] = Field(default_factory=list, max_length=30)
    missing_information: list[str] = Field(default_factory=list, max_length=20)
    warnings: list[str] = Field(default_factory=list, max_length=20)


class ModelInferenceRequest(BaseModel):
    request_id: str
    investigation_case_id: UUID | None = None
    document_id: UUID | None = None
    document_version_id: UUID | None = None
    ocr_run_id: UUID | None = None
    task_type: str = "document_understanding_poc"
    provider_preference: str = "local"
    model_identifier: str | None = None
    input_text: str
    evidence_context: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    maximum_input_tokens: int = Field(default=2048, ge=128, le=16384)
    maximum_output_tokens: int = Field(default=512, ge=64, le=4096)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    timeout_seconds: int = Field(default=120, ge=5, le=300)
    retry_limit: int = Field(default=1, ge=0, le=3)
    prompt_version: str = PROMPT_VERSION_POC


class ModelInferenceResponse(BaseModel):
    execution_id: str
    provider: str
    model_identifier: str
    model_version: str | None = None
    execution_mode: ExecutionMode
    structured_output: dict[str, Any] | None = None
    raw_text: str = ""
    validation_status: str = "SKIPPED"
    evidence_validation_status: str = "REQUIRES_REVIEW"
    input_tokens: int | None = None
    output_tokens: int | None = None
    processing_duration_ms: float = 0.0
    estimated_cost_usd: float | None = None
    actual_recorded_cost_usd: float | None = None
    warnings: list[str] = Field(default_factory=list)
    error_code: str | None = None
    error_message: str | None = None
    cache_hit: bool = False
    timestamp: datetime | None = None


class ModelCapabilityRegistry:
    """Declarative registry of supported provider capabilities (no fabricated pricing)."""

    @staticmethod
    def list_capabilities() -> list[dict[str, Any]]:
        return [
            {
                "provider_id": "ollama",
                "display_name": "Local Ollama Runtime (CPU)",
                "execution_mode": "local_real",
                "supports_structured_json": True,
                "supports_multilingual": True,
                "cloud_cost_usd": 0.0,
                "requires_aws": False,
                "notes": "Runs strictly on localhost (127.0.0.1:11434). Zero cloud cost.",
            },
            {
                "provider_id": "mock",
                "display_name": "Deterministic Mock Provider",
                "execution_mode": "mock",
                "supports_structured_json": True,
                "supports_multilingual": False,
                "cloud_cost_usd": 0.0,
                "requires_aws": False,
                "notes": "Zero-cost testing placeholder. Never performs real document reasoning.",
            },
            {
                "provider_id": "bedrock",
                "display_name": "Amazon Bedrock (Adapter Only)",
                "execution_mode": "cloud_real",
                "supports_structured_json": True,
                "supports_multilingual": True,
                "cloud_cost_usd": None,
                "requires_aws": True,
                "notes": "Adapter implemented — cloud execution disabled (AWS_EXECUTION_ENABLED=false).",
            },
        ]


def compute_model_cache_key(
    *,
    document_version_id: str,
    source_checksum: str,
    ocr_run_id: str,
    text_source: str,
    prompt_version: str,
    schema_version: str,
    provider: str,
    model_identifier: str,
    temperature: float,
    max_output_tokens: int,
) -> str:
    payload = {
        "document_version_id": document_version_id,
        "source_checksum": source_checksum,
        "ocr_run_id": ocr_run_id,
        "text_source": text_source,
        "prompt_version": prompt_version,
        "schema_version": schema_version,
        "provider": provider,
        "model_identifier": model_identifier,
        "temperature": temperature,
        "max_output_tokens": max_output_tokens,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def estimate_tokens(text: str) -> int:
    """Conservative heuristic (~3.5 chars per token for mixed Indic/English text)."""
    return max(1, int(len(text) / 3.5)) if text else 0


def build_ocr_evidence_chunks(
    pages: list[dict[str, Any]],
    *,
    max_input_tokens: int = 1800,
    max_chunks: int = 4,
) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Build page/line-aware bounded chunks preserving word identifiers and page numbers.
    Warns explicitly if content is truncated.
    """
    warnings: list[str] = []
    char_budget = max(400, int(max_input_tokens * 3.0))
    chunks: list[dict[str, Any]] = []
    cur_lines: list[str] = []
    cur_word_ids: list[str] = []
    cur_pages: set[int] = set()
    cur_len = 0

    for p in pages:
        p_num = int(p.get("page_number", 1))
        words = p.get("words") or []
        if words:
            by_line: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
            for w in words:
                key = (int(w.get("block_number", 0)), int(w.get("paragraph_number", 0)), int(w.get("line_number", 0)))
                by_line.setdefault(key, []).append(w)
            for _k, line_words in sorted(by_line.items()):
                tokens = [f"[{w['word_identifier']}]{w['text']}" for w in line_words]
                line_str = f"P{p_num}: " + " ".join(tokens)
                if cur_len + len(line_str) > char_budget and cur_lines:
                    chunks.append(
                        {
                            "chunk_id": f"c{len(chunks) + 1}",
                            "pages": sorted(cur_pages),
                            "word_ids": cur_word_ids,
                            "text": "\n".join(cur_lines),
                        }
                    )
                    if len(chunks) >= max_chunks:
                        warnings.append(f"Input truncated at max_chunks={max_chunks} (remaining lines omitted).")
                        return chunks, warnings
                    cur_lines, cur_word_ids, cur_pages, cur_len = [], [], set(), 0
                cur_lines.append(line_str)
                cur_word_ids.extend(w["word_identifier"] for w in line_words)
                cur_pages.add(p_num)
                cur_len += len(line_str) + 1
        else:
            raw = (p.get("text") or "").strip()
            if not raw:
                continue
            for line in raw.splitlines():
                line_str = f"P{p_num}: {line}"
                if cur_len + len(line_str) > char_budget and cur_lines:
                    chunks.append(
                        {
                            "chunk_id": f"c{len(chunks) + 1}",
                            "pages": sorted(cur_pages),
                            "word_ids": cur_word_ids,
                            "text": "\n".join(cur_lines),
                        }
                    )
                    if len(chunks) >= max_chunks:
                        warnings.append(f"Input truncated at max_chunks={max_chunks}.")
                        return chunks, warnings
                    cur_lines, cur_word_ids, cur_pages, cur_len = [], [], set(), 0
                cur_lines.append(line_str)
                cur_pages.add(p_num)
                cur_len += len(line_str) + 1

    if cur_lines:
        chunks.append(
            {
                "chunk_id": f"c{len(chunks) + 1}",
                "pages": sorted(cur_pages),
                "word_ids": cur_word_ids,
                "text": "\n".join(cur_lines),
            }
        )
    if not chunks:
        warnings.append("OCR input contained zero extractable text lines.")
    return chunks, warnings


def _norm_compare(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def verify_output_evidence(
    parsed: DocumentUnderstandingOutput,
    pages_by_num: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """
    Strict deterministic evidence verification reconstructing actual cited OCR word spans.
    NEVER marks a candidate supported merely because its value appears elsewhere on the page.
    Traceability ONLY — does NOT establish legal validity or factual truth.
    """
    from core.contracts.evidence_extraction import verify_and_resolve_candidate

    verified_candidates: list[dict[str, Any]] = []
    supported = 0
    partial = 0
    ambiguous = 0
    unsupported = 0

    for cand in parsed.field_candidates:
        v = verify_and_resolve_candidate(
            field_name=cand.field_name,
            raw_value=cand.raw_value,
            page_number=cand.page_number,
            source_word_ids=cand.source_word_ids,
            evidence_quote=cand.evidence_quote,
            pages_by_num=pages_by_num,
            extraction_method="LOCAL_LLM",
        )
        # Map strict status into summary buckets + preserve exact strict evidence_status
        st_val = v["evidence_status"]
        if st_val in {"EXACT_MATCH", "NORMALIZED_MATCH"}:
            supported += 1
        elif st_val == "AMBIGUOUS_MATCH":
            ambiguous += 1
        elif st_val == "PARTIAL_MATCH":
            partial += 1
        else:
            unsupported += 1
        verified_candidates.append(v)

    total = len(verified_candidates)
    if total == 0:
        overall: EvidenceSupportStatus = "REQUIRES_REVIEW"
    elif supported == total:
        overall = "SUPPORTED"
    elif supported > 0 or partial > 0 or ambiguous > 0:
        overall = "PARTIALLY_SUPPORTED"
    else:
        overall = "UNSUPPORTED"

    return {
        "overall_status": overall,
        "total_candidates": total,
        "supported_count": supported,
        "partially_supported_count": partial,
        "ambiguous_count": ambiguous,
        "unsupported_count": unsupported,
        "support_rate": round(supported / total, 4) if total else 0.0,
        "candidates": verified_candidates,
        "disclaimer": (
            "OCR evidence support confirms lexical/word-ID span traceability only. "
            "It does NOT establish legal validity, ownership truth, or factual accuracy."
        ),
    }


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract a JSON object cleanly from model output (tolerating markdown code fences)."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Empty model response.")
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not m:
            raise
        parsed = json.loads(m.group(0))
    if not isinstance(parsed, dict):
        raise TypeError("Expected top-level JSON object.")
    return parsed
