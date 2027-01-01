"""AWS Second Opinion & Independent Hybrid Reconciliation Agent.

- Every model-proposed candidate MUST be verified against actual OCR text;
  a model can NEVER approve its own output.
- Never overwrites human corrections or Standard results.
- Never declares legal ownership, fraud, liability, or entitlement.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ReconciliationCategory = Literal[
    "AGREEMENT",
    "ADDITIONAL_SUPPORTED_INFORMATION",
    "NORMALIZATION_DIFFERENCE",
    "POTENTIAL_CONFLICT",
    "AMBIGUOUS",
    "UNSUPPORTED",
    "MISSING_EVIDENCE",
    "REQUIRES_HUMAN_REVIEW",
]


class ReconciledFieldItem(BaseModel):
    field_type: str
    standard_value: str | None = None
    cloud_value: str | None = None
    supporting_quote: str | None = None
    document_id: str
    page_number: int = 1
    category: ReconciliationCategory
    verification_status: Literal["EXACT_MATCH", "NORMALIZED_MATCH", "AMBIGUOUS_MATCH", "PARTIAL_MATCH", "UNSUPPORTED", "REQUIRES_REVIEW"]
    requires_human_review: bool = True
    explanation: str


class ReconciliationResult(BaseModel):
    document_id: str
    provider: str = "bedrock"
    model_id: str
    items: list[ReconciledFieldItem] = Field(default_factory=list)
    agreements: int = 0
    additional_supported: int = 0
    conflicts: int = 0
    unsupported_withheld: int = 0
    requires_human_review: int = 0


def _norm(val: str | None) -> str:
    return " ".join(str(val or "").strip().lower().split())


def reconcile_standard_and_cloud(
    *,
    document_id: str,
    ocr_text: str,
    standard_fields: list[dict[str, Any]],
    cloud_candidates: list[dict[str, Any]],
    model_id: str,
) -> ReconciliationResult:
    """Independently verify cloud candidates against source OCR text and compare with Standard."""
    ocr_low = _norm(ocr_text)
    std_by_type: dict[str, set[str]] = {}
    std_raw_by_type: dict[str, list[str]] = {}
    for sf in standard_fields:
        ft = str(sf.get("field_name") or sf.get("field_type") or "").strip().lower()
        rv = str(sf.get("raw_value") or sf.get("normalized_value") or "").strip()
        if ft and rv:
            std_by_type.setdefault(ft, set()).add(_norm(rv))
            std_raw_by_type.setdefault(ft, []).append(rv)

    items: list[ReconciledFieldItem] = []
    agreements = 0
    additional_supported = 0
    conflicts = 0
    unsupported_withheld = 0

    for cc in cloud_candidates:
        ft = str(cc.get("field_type") or cc.get("field_name") or "").strip().lower()
        cv = str(cc.get("raw_value") or cc.get("value") or "").strip()
        quote = str(cc.get("supporting_quote") or "").strip()
        page_num = int(cc.get("page_number") or 1)
        if not ft or not cv:
            continue

        cv_norm = _norm(cv)
        quote_norm = _norm(quote)
        in_ocr = bool(cv_norm and (cv_norm in ocr_low or (quote_norm and quote_norm in ocr_low and cv_norm in quote_norm)))

        if not in_ocr:
            unsupported_withheld += 1
            items.append(
                ReconciledFieldItem(
                    field_type=ft,
                    standard_value=(std_raw_by_type.get(ft) or [None])[0],
                    cloud_value=cv,
                    supporting_quote=quote or None,
                    document_id=document_id,
                    page_number=page_num,
                    category="UNSUPPORTED",
                    verification_status="UNSUPPORTED",
                    requires_human_review=True,
                    explanation="Cloud-proposed value/quote could not be verified in source OCR text; withheld.",
                )
            )
            continue

        std_vals = std_by_type.get(ft, set())
        if cv_norm in std_vals:
            agreements += 1
            items.append(
                ReconciledFieldItem(
                    field_type=ft,
                    standard_value=cv,
                    cloud_value=cv,
                    supporting_quote=quote or cv,
                    document_id=document_id,
                    page_number=page_num,
                    category="AGREEMENT",
                    verification_status="EXACT_MATCH",
                    requires_human_review=False,
                    explanation="Standard extraction and Bedrock candidate agree and match source OCR.",
                )
            )
        elif not std_vals:
            additional_supported += 1
            items.append(
                ReconciledFieldItem(
                    field_type=ft,
                    standard_value=None,
                    cloud_value=cv,
                    supporting_quote=quote or cv,
                    document_id=document_id,
                    page_number=page_num,
                    category="ADDITIONAL_SUPPORTED_INFORMATION",
                    verification_status="NORMALIZED_MATCH",
                    requires_human_review=True,
                    explanation="Additional candidate discovered by Bedrock and verified present in source OCR text.",
                )
            )
        else:
            conflicts += 1
            items.append(
                ReconciledFieldItem(
                    field_type=ft,
                    standard_value=std_raw_by_type[ft][0],
                    cloud_value=cv,
                    supporting_quote=quote or cv,
                    document_id=document_id,
                    page_number=page_num,
                    category="POTENTIAL_CONFLICT",
                    verification_status="REQUIRES_REVIEW",
                    requires_human_review=True,
                    explanation="Both Standard and Bedrock values exist; preserved side by side for human review.",
                )
            )

    return ReconciliationResult(
        document_id=document_id,
        model_id=model_id,
        items=items,
        agreements=agreements,
        additional_supported=additional_supported,
        conflicts=conflicts,
        unsupported_withheld=unsupported_withheld,
        requires_human_review=sum(1 for it in items if it.requires_human_review),
    )


class SecondOpinionAgent:
    """Bounded, evidence-linked second-opinion orchestrator (Standard fallback preserved on failure)."""

    def evaluate(
        self,
        *,
        document_id: str,
        ocr_text: str,
        standard_fields: list[dict[str, Any]],
        cloud_candidates: list[dict[str, Any]],
        model_id: str,
    ) -> ReconciliationResult:
        return reconcile_standard_and_cloud(
            document_id=document_id,
            ocr_text=ocr_text,
            standard_fields=standard_fields,
            cloud_candidates=cloud_candidates,
            model_id=model_id,
        )
