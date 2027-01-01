"""Adaptive preprocessing, script-aware OCR routing, layout blocks, table/KV extraction, regional dictionaries, and Investigator Insights.

Strictly local, deterministic, zero cloud calls, never modifies original evidence images,
never fabricates accuracy or legal conclusions.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

PreprocessingProfile = Literal["ORIGINAL", "MINIMAL", "STANDARD", "SCAN_ENHANCED", "LOW_CONTRAST", "TABLE_FOCUSED"]
LayoutBlockType = Literal[
    "HEADER",
    "TITLE",
    "ISSUING_OFFICE",
    "REFERENCE_NUMBER",
    "PARTY_INFO",
    "PARCEL_DETAILS",
    "TABLE",
    "BOUNDARY",
    "TRANSACTION",
    "REVENUE",
    "SIGNATURE_REGION",
    "STAMP_REGION",
    "FOOTER",
]

REGIONAL_LAND_DICTIONARY: dict[str, dict[str, list[str]]] = {
    "Tamil Nadu": {
        "records": ["patta", "chitta", "adangal", "fmb", "field measurement book", "mutation"],
        "identifiers": ["survey no", "survey number", "subdivision", "sub-division", "patta no"],
        "admin": ["taluk", "firka", "village", "district", "tahsildar", "vao"],
    },
    "Karnataka": {
        "records": ["rtc", "pahani", "mutation register", "mr", "akarband"],
        "identifiers": ["survey no", "hissa", "subdivision", "khata"],
        "admin": ["hobli", "taluk", "village", "district", "tahsildar"],
    },
    "Maharashtra": {
        "records": ["7/12", "satbara", "utara", "form 8a", "8a", "ferfar"],
        "identifiers": ["gat no", "gat number", "survey no", "hissa"],
        "admin": ["taluka", "village", "district", "talathi", "tehsildar"],
    },
    "Telangana": {
        "records": ["pattadar", "passbook", "pahani", "mutation", "dharani"],
        "identifiers": ["survey no", "subdivision", "khata", "passbook no"],
        "admin": ["mandal", "village", "district", "tahsildar", "mro"],
    },
    "West Bengal": {
        "records": ["khatian", "porcha", "rs", "lr", "mutation"],
        "identifiers": ["dag no", "dag number", "lr dag", "rs dag", "j.l. no", "jl no", "plot no"],
        "admin": ["mouza", "block", "district", "bllro"],
    },
}


class PreprocessingDecision(BaseModel):
    profile: PreprocessingProfile
    reason: str
    quality_score: float = Field(ge=0.0, le=1.0)
    contrast_std: float
    mean_brightness: float
    width: int
    height: int
    coordinate_transform: dict[str, Any] = Field(default_factory=lambda: {"scale_x": 1.0, "scale_y": 1.0, "offset_x": 0, "offset_y": 0, "reversible": True})


class LayoutBlock(BaseModel):
    block_id: str
    block_type: LayoutBlockType
    reading_order: int
    text: str
    bbox_norm: list[float] = Field(description="[x1, y1, x2, y2] normalized 0..1")
    uncertainty: str | None = None


class TableCell(BaseModel):
    row: int
    col: int
    text: str
    word_ids: list[str] = Field(default_factory=list)
    uncertain: bool = False


class TableExtraction(BaseModel):
    table_id: str
    headers: list[str] = Field(default_factory=list)
    rows: list[list[TableCell]] = Field(default_factory=list)
    row_count: int = 0
    col_count: int = 0


class InvestigatorInsight(BaseModel):
    insight_id: str
    category: str
    title: str
    explanation: str
    supporting_documents: list[str] = Field(default_factory=list)
    evidence_citations: list[str] = Field(default_factory=list)
    alternative_explanation: str
    limitations: str
    suggested_action: str
    severity: Literal["info", "review", "high"] = "review"


def select_preprocessing_profile(
    *,
    width: int,
    height: int,
    mean_brightness: float,
    contrast_std: float,
    has_table_lines: bool = False,
    deskew_angle_deg: float = 0.0,
) -> PreprocessingDecision:
    """Choose cheapest adequate preprocessing profile without degrading clean images."""
    score = 0.5
    if 120 <= mean_brightness <= 245:
        score += 0.2
    if contrast_std >= 40:
        score += 0.2
    if min(width, height) >= 900:
        score += 0.1
    score = round(min(1.0, max(0.0, score)), 3)

    if abs(deskew_angle_deg) >= 1.5:
        profile: PreprocessingProfile = "SCAN_ENHANCED"
        reason = f"Detected skew ({deskew_angle_deg:.1f} deg); deskew & normalization recommended."
    elif has_table_lines:
        profile = "TABLE_FOCUSED"
        reason = "Tabular grid lines detected; preserving grid geometry for cell alignment."
    elif contrast_std < 28 or mean_brightness < 110:
        profile = "LOW_CONTRAST"
        reason = f"Low contrast (std={contrast_std:.1f}) or dark scan (mean={mean_brightness:.1f})."
    elif score >= 0.9:
        profile = "ORIGINAL"
        reason = "High-clarity image; skipping expensive transformations."
    elif score >= 0.7:
        profile = "MINIMAL"
        reason = "Good clarity; minimal grayscale/normalization sufficient."
    else:
        profile = "STANDARD"
        reason = "Moderate scan quality; standard adaptive preprocessing selected."

    return PreprocessingDecision(
        profile=profile,
        reason=reason,
        quality_score=score,
        contrast_std=round(contrast_std, 2),
        mean_brightness=round(mean_brightness, 2),
        width=width,
        height=height,
    )


def choose_ocr_languages(state: str | None = None, detected_script_hint: str | None = None) -> list[str]:
    """Script-aware minimal Tesseract language pack selection (avoids running all 7 packs per doc)."""
    hint = (detected_script_hint or "").lower()
    st = (state or "").lower()
    mapping = {
        "tamil": "tam",
        "tamil nadu": "tam",
        "kannada": "kan",
        "karnataka": "kan",
        "marathi": "mar",
        "maharashtra": "mar",
        "telugu": "tel",
        "telangana": "tel",
        "bengali": "ben",
        "west bengal": "ben",
    }
    for key, pack in mapping.items():
        if key in hint or key in st:
            return ["eng", pack]
    return ["eng"]


_BLOCK_RULES: list[tuple[LayoutBlockType, re.Pattern[str]]] = [
    ("STAMP_REGION", re.compile(r"\b(official seal|stamp|seal affixed|emblem)\b", re.IGNORECASE)),
    ("SIGNATURE_REGION", re.compile(r"\b(signature|signed by|thumb impression|tahsildar sign)\b", re.IGNORECASE)),
    ("BOUNDARY", re.compile(r"\b(north|south|east|west|boundar(?:y|ies))\b", re.IGNORECASE)),
    ("TRANSACTION", re.compile(r"\b(sale deed|consideration|rs\.?|inr|mutation|transfer|registered)\b", re.IGNORECASE)),
    ("REVENUE", re.compile(r"\b(revenue|tax|assessment|cess|kist|patta|chitta|khatian|rtc|pahani|7/12)\b", re.IGNORECASE)),
    ("PARCEL_DETAILS", re.compile(r"\b(survey|subdivision|sub-division|gat|dag|plot|extent|hectare|acre|sq\.?m|sq\.?ft)\b", re.IGNORECASE)),
    ("PARTY_INFO", re.compile(r"\b(owner|pattadar|seller|purchaser|buyer|applicant|s/o|w/o|d/o|holder)\b", re.IGNORECASE)),
    ("ISSUING_OFFICE", re.compile(r"\b(office of|department|government of|district|taluk|taluka|mandal|mouza)\b", re.IGNORECASE)),
    ("REFERENCE_NUMBER", re.compile(r"\b(ref(?:erence)?\s*no|doc(?:ument)?\s*no|reg(?:istration)?\s*no|proceeding)\b", re.IGNORECASE)),
]


def analyze_layout_blocks(text: str) -> list[LayoutBlock]:
    """Classify OCR lines into reading-order layout blocks with conservative visual presence notes."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    n = len(lines)
    blocks: list[LayoutBlock] = []
    for idx, line in enumerate(lines):
        y1 = round(idx / n, 4)
        y2 = round((idx + 1) / n, 4)
        btype: LayoutBlockType = "HEADER" if idx == 0 else ("FOOTER" if idx == n - 1 else "PARCEL_DETAILS")
        uncertainty: str | None = None
        if idx > 0 and idx < n - 1:
            for cand_type, pat in _BLOCK_RULES:
                if pat.search(line):
                    btype = cand_type
                    break
        if btype in {"STAMP_REGION", "SIGNATURE_REGION"}:
            uncertainty = "Visual/textual presence only; authenticity NOT verified."
        blocks.append(
            LayoutBlock(
                block_id=f"blk-{idx + 1}",
                block_type=btype,
                reading_order=idx + 1,
                text=line,
                bbox_norm=[0.0, y1, 1.0, y2],
                uncertainty=uncertainty,
            )
        )
    return blocks


_KV_PAT = re.compile(r"^([A-Za-z][A-Za-z0-9 /\-.]{1,40})\s*[:=\-]\s*(.+)$")


def extract_kv_and_tables(text: str) -> tuple[list[dict[str, str]], list[TableExtraction]]:
    """Extract structured key-value pairs and simple delimiter/column tables with cell provenance."""
    kv_pairs: list[dict[str, str]] = []
    table_lines: list[list[str]] = []
    for idx, raw_ln in enumerate(text.splitlines()):
        ln = raw_ln.strip()
        if not ln:
            continue
        if "|" in ln:
            parts = [p.strip() for p in ln.split("|") if p.strip()]
            if len(parts) >= 2:
                table_lines.append(parts)
                continue
        m = _KV_PAT.match(ln)
        if m:
            kv_pairs.append({"key": m.group(1).strip(), "value": m.group(2).strip(), "line": str(idx + 1)})

    tables: list[TableExtraction] = []
    if len(table_lines) >= 2:
        headers = table_lines[0]
        rows: list[list[TableCell]] = []
        for r_idx, cols in enumerate(table_lines[1:], start=1):
            row_cells = [
                TableCell(row=r_idx, col=c_idx, text=val, word_ids=[f"t1-r{r_idx}-c{c_idx}"], uncertain=(val == "?" or len(val) == 0))
                for c_idx, val in enumerate(cols)
            ]
            rows.append(row_cells)
        tables.append(TableExtraction(table_id="tbl-1", headers=headers, rows=rows, row_count=len(rows), col_count=len(headers)))
    return kv_pairs, tables


def detect_regional_terms(text: str, state: str | None = None) -> dict[str, list[str]]:
    low = text.lower()
    found: dict[str, list[str]] = {}
    targets = {state: REGIONAL_LAND_DICTIONARY[state]} if (state and state in REGIONAL_LAND_DICTIONARY) else REGIONAL_LAND_DICTIONARY
    for st, groups in targets.items():
        hits: list[str] = []
        for terms in groups.values():
            for t in terms:
                if re.search(rf"\b{re.escape(t)}\b", low):
                    hits.append(t)
        if hits:
            found[st] = sorted(set(hits))
    return found


def generate_investigator_insights(
    *,
    document_id: str,
    discrepancies: list[dict[str, Any]],
    missing_fields: list[str],
    regional_terms: dict[str, list[str]],
) -> list[InvestigatorInsight]:
    """Produce deterministic, evidence-linked investigation insights (zero legal/fraud claims)."""
    insights: list[InvestigatorInsight] = []
    if missing_fields:
        insights.append(
            InvestigatorInsight(
                insight_id=f"ins-miss-{document_id}",
                category="missing_supporting_information",
                title=f"{len(missing_fields)} expected field(s) not extracted",
                explanation=f"Fields requiring manual inspection: {', '.join(missing_fields[:6])}.",
                supporting_documents=[document_id],
                evidence_citations=[document_id],
                alternative_explanation="May reflect document type variation, regional layout, or low-contrast OCR.",
                limitations="Extraction completeness does not confirm absence in the original record.",
                suggested_action="Inspect the original document image and enter verified values if present.",
                severity="review",
            )
        )
    for i, d in enumerate(discrepancies[:5]):
        insights.append(
            InvestigatorInsight(
                insight_id=f"ins-disc-{document_id}-{i + 1}",
                category=str(d.get("rule_id") or "discrepancy"),
                title=str(d.get("title") or "Potential cross-document difference"),
                explanation=str(d.get("description") or "Records show differing extracted values requiring verification."),
                supporting_documents=list(d.get("source_document_ids") or [document_id]),
                evidence_citations=list(d.get("source_document_ids") or [document_id]),
                alternative_explanation="Difference may arise from historical mutation, subdivision, unit convention, or OCR error.",
                limitations="Automated decision support only; never determines ownership, fraud, or entitlement.",
                suggested_action="Review both source spans side by side and verify supporting registry proceedings.",
                severity="high" if str(d.get("severity") or "").lower() == "high" else "review",
            )
        )
    if regional_terms:
        summary = "; ".join(f"{st}: {', '.join(v[:4])}" for st, v in regional_terms.items())
        insights.append(
            InvestigatorInsight(
                insight_id=f"ins-reg-{document_id}",
                category="regional_terminology_context",
                title="State-specific land-record terminology detected",
                explanation=f"Detected domain terms — {summary}.",
                supporting_documents=[document_id],
                evidence_citations=[document_id],
                alternative_explanation="Contextual glossary match only; regional unit factors still require verification.",
                limitations="Terminology detection does not prove legal record class or authenticity.",
                suggested_action="Apply corresponding state revenue verification checklist.",
                severity="info",
            )
        )
    return insights
