"""Phase 3B.2 deterministic land-record extraction, strict source-span verification, reconciliation, and token-aware chunking.

Traceability and candidate discovery ONLY. Never invents legal conclusions, bounding boxes, or missing units.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from core.contracts.ocr_output import normalize_ocr_text

StrictEvidenceStatus = Literal[
    "EXACT_MATCH",
    "NORMALIZED_MATCH",
    "AMBIGUOUS_MATCH",
    "PARTIAL_MATCH",
    "UNSUPPORTED",
    "REQUIRES_REVIEW",
]

ExtractionOrigin = Literal["DETERMINISTIC", "LOCAL_LLM", "HYBRID", "HUMAN_CORRECTED"]

_WS_RE = re.compile(r"\s+")
_PUNCT_EDGE_RE = re.compile(r"^[\s:;,.\-–—()\[\]{}'\"`]+|[\s:;,.\-–—()\[\]{}'\"`]+$")
_NON_ALNUM_SEP_RE = re.compile(r"[\s:;,()\[\]{}'\"`]+")


def norm_text(text: str) -> str:
    """Unicode NFC + Indic digit + collapsed whitespace lowercase normalization."""
    base = normalize_ocr_text(text or "")
    return _WS_RE.sub(" ", base).strip().lower()


def norm_compact(text: str) -> str:
    """Compact comparison key preserving slash/hyphen separators for identifiers."""
    base = norm_text(text)
    base = re.sub(r"\s*([/\-])\s*", r"\1", base)
    return _PUNCT_EDGE_RE.sub("", base)


def norm_identifier(raw: str) -> str:
    """Normalize survey/reference identifier while preserving leading zeros and subdivision separators."""
    s = normalize_ocr_text(raw or "").strip()
    s = re.sub(r"\s*([/\-])\s*", r"\1", s)
    s = re.sub(r"\s+", " ", s)
    return _PUNCT_EDGE_RE.sub("", s)


def _page_words_list(page: dict[str, Any]) -> list[dict[str, Any]]:
    words = page.get("words") or []
    out: list[dict[str, Any]] = []
    for idx, w in enumerate(words):
        txt = str(w.get("text") or "")
        wid = str(w.get("word_identifier") or f"p{int(page.get('page_number', 1))}-w{idx + 1}")
        out.append({**w, "word_identifier": wid, "text": txt, "_idx": idx})
    return out


def _reconstruct_span_text(words: list[dict[str, Any]]) -> str:
    return " ".join(w["text"] for w in words if w.get("text"))


def _span_confidences(words: list[dict[str, Any]]) -> list[float]:
    return [float(w["confidence"]) for w in words if w.get("confidence") is not None]


def _find_matching_spans(
    words: list[dict[str, Any]],
    target: str,
    *,
    max_span_len: int = 8,
) -> list[dict[str, Any]]:
    """Find contiguous OCR word spans matching target text (exact or normalized)."""
    t_raw = (target or "").strip()
    t_norm = norm_compact(t_raw)
    if not t_norm or not words:
        return []

    t_squished = re.sub(r"[^0-9a-z\u0900-\u0d7f/\-]", "", t_norm)
    exact_hits: list[dict[str, Any]] = []
    norm_hits: list[dict[str, Any]] = []

    n = len(words)
    # Build normalized token cache
    toks_raw = [w["text"].strip() for w in words]
    toks_norm = [norm_compact(t) for t in toks_raw]

    for i in range(n):
        if not toks_norm[i]:
            continue
        # Fast filter: first non-empty token must share prefix or appear inside target
        first_clean = re.sub(r"[^0-9a-z\u0900-\u0d7f/\-]", "", toks_norm[i])
        if first_clean and first_clean not in t_squished and t_squished not in first_clean:
            continue
        acc_raw_parts: list[str] = []
        acc_norm_parts: list[str] = []
        for j in range(i, min(n, i + max_span_len)):
            acc_raw_parts.append(toks_raw[j])
            if toks_norm[j]:
                acc_norm_parts.append(toks_norm[j])
            span_raw = " ".join(acc_raw_parts).strip()
            span_norm = norm_compact(span_raw)
            span_squished = re.sub(r"[^0-9a-z\u0900-\u0d7f/\-]", "", span_norm)
            if span_raw == t_raw:
                slice_w = words[i : j + 1]
                exact_hits.append(
                    {
                        "word_ids": [w["word_identifier"] for w in slice_w],
                        "text": span_raw,
                        "start_idx": i,
                        "end_idx": j,
                        "match_kind": "EXACT_MATCH",
                        "confidences": _span_confidences(slice_w),
                    }
                )
                break
            if span_norm == t_norm or (len(t_squished) >= 2 and span_squished == t_squished):
                slice_w = words[i : j + 1]
                norm_hits.append(
                    {
                        "word_ids": [w["word_identifier"] for w in slice_w],
                        "text": span_raw,
                        "start_idx": i,
                        "end_idx": j,
                        "match_kind": "NORMALIZED_MATCH",
                        "confidences": _span_confidences(slice_w),
                    }
                )
                break
            if len(span_squished) > len(t_squished) + 4:
                break

    # Deduplicate overlapping hits preferring shorter/exact matches
    hits = exact_hits if exact_hits else norm_hits
    deduped: list[dict[str, Any]] = []
    seen_ids: set[tuple[str, ...]] = set()
    for h in hits:
        key = tuple(h["word_ids"])
        if key not in seen_ids:
            seen_ids.add(key)
            deduped.append(h)
    return deduped


def _context_window_text(words: list[dict[str, Any]], start_idx: int, end_idx: int, radius: int = 5) -> str:
    lo = max(0, start_idx - radius)
    hi = min(len(words), end_idx + radius + 1)
    return norm_text(" ".join(w["text"] for w in words[lo:hi]))


_ISSUING_AUTHORITY_CUES = (
    "tahsildar",
    "collector",
    "registrar",
    "officer",
    "signed",
    "signature",
    "government",
    "dept",
    "department",
    "revenue",
    "office of",
    "issued by",
    "district",
    "taluk",
    "authority",
)

_SURVEY_LABEL_CUES = (
    "survey",
    "sy",
    "s.no",
    "sno",
    "sf",
    "s.f",
    "gut",
    "gat",
    "cts",
    "सर्वे",
    "स.नं",
    "गट",
    "புல",
    "சர்வே",
    "ಸರ್ವೆ",
    "సర్వే",
    "দাগ",
)

_REG_LABEL_CUES = ("reg", "registration", "doc", "document", "deed", "दस्तऐवज", "பதிவு", "ನೋಂದಣಿ", "నమోదు", "দলিল")

_PATTA_LABEL_CUES = ("patta", "பட்டா", "पट्टा", "ಪಟ್ಟಾ", "పట్టా")
_KHATIAN_LABEL_CUES = ("khatian", "khata", "khatha", "খতিয়ান", "खाता", "ಖಾತಾ", "ఖాతా")
_DAG_LABEL_CUES = ("dag", "daag", "দাগ")
_PLOT_LABEL_CUES = ("plot", "प्लॉट", "மனை", "ಪ್ಲಾಟ್", "ప్లాట్", "প্লট")
_DATE_ISSUE_CUES = ("issue", "issued", "dated", "date of issue", "printed", "generated", "दिनांक", "தேதி")
_DATE_REG_CUES = ("reg", "registration", "registered", "deed date", "executed")
_DATE_TX_CUES = ("sale", "transaction", "transfer", "conveyance", "purchase", "mutation")
_PIN_CUES = ("pin", "pincode", "postal", "zip", "पिन")


def _detect_date_role(ctx: str) -> str:
    if any(c in ctx for c in _DATE_REG_CUES):
        return "registration_date"
    if any(c in ctx for c in _DATE_TX_CUES):
        return "transaction_date"
    if any(c in ctx for c in _DATE_ISSUE_CUES):
        return "issue_date"
    return "unspecified_date"


def _validate_field_context(field_name: str, raw_value: str, ctx: str) -> tuple[bool, list[str]]:
    notes: list[str] = []
    fn = field_name.lower()
    if (
        fn == "person_name"
        and any(cue in ctx for cue in _ISSUING_AUTHORITY_CUES)
        and not any(k in ctx for k in ("owner", "pattadar", "holder", "seller", "buyer", "purchaser", "vendor", "name"))
    ):
        notes.append("Nearby context suggests issuing authority rather than landowner.")
        return False, notes
    if fn == "survey_number":
        # Avoid classifying registration numbers as survey numbers when reg cue dominates
        if any(c in ctx for c in _REG_LABEL_CUES) and not any(c in ctx for c in _SURVEY_LABEL_CUES):
            notes.append("Nearby context indicates registration/document reference, not survey number.")
            return False, notes
        # Reject pure dates
        if re.fullmatch(r"\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}", raw_value.strip()):
            notes.append("Value resembles a date, not a survey identifier.")
            return False, notes
    return True, notes


def verify_and_resolve_candidate(
    *,
    field_name: str,
    raw_value: str,
    page_number: int,
    source_word_ids: list[str] | None,
    evidence_quote: str = "",
    pages_by_num: dict[int, dict[str, Any]],
    extraction_method: ExtractionOrigin = "LOCAL_LLM",
    document_id: str | None = None,
    document_version_id: str | None = None,
    ocr_run_id: str | None = None,
    investigation_case_id: str | None = None,
    semantic_role: str | None = None,
    normalized_value: str | None = None,
    unit: str | None = None,
) -> dict[str, Any]:
    """Strictly verify cited OCR word IDs by reconstructing actual text. Never marks wrong citation as matched."""
    cited_ids = [str(x) for x in (source_word_ids or []) if x]
    val_clean = (raw_value or "").strip()
    val_norm = norm_compact(val_clean)
    quote_clean = (evidence_quote or "").strip()

    base: dict[str, Any] = {
        "field_name": field_name,
        "raw_value": val_clean,
        "normalized_value": normalized_value or (norm_identifier(val_clean) if val_clean else None),
        "unit": unit,
        "semantic_role": semantic_role,
        "page_number": page_number,
        "extraction_method": extraction_method,
        "extraction_methods": [extraction_method],
        "original_model_citation": list(cited_ids),
        "resolved_source_citation": [],
        "source_word_ids": list(cited_ids),
        "verified_word_ids": [],
        "invalid_word_ids": [],
        "evidence_quote": quote_clean,
        "supporting_text": "",
        "resolution_method": "unresolved",
        "evidence_status": "UNSUPPORTED",
        "verification_notes": "",
        "ocr_word_confidences": [],
        "candidate_spans": [],
        "review_required": True,
        "document_id": document_id,
        "document_version_id": document_version_id,
        "ocr_run_id": ocr_run_id,
        "investigation_case_id": investigation_case_id,
    }

    if not val_clean:
        base["evidence_status"] = "REQUIRES_REVIEW"
        base["verification_notes"] = "Empty candidate value."
        return base

    page = pages_by_num.get(page_number)
    if page is None:
        base["invalid_word_ids"] = list(cited_ids)
        base["verification_notes"] = f"Cited page {page_number} does not exist in OCR run."
        return base

    words = _page_words_list(page)
    word_map = {w["word_identifier"]: w for w in words}
    idx_map = {w["word_identifier"]: int(w["_idx"]) for w in words}

    valid_cited = [wid for wid in cited_ids if wid in word_map]
    invalid_cited = [wid for wid in cited_ids if wid not in word_map]

    # Step 1: If word IDs were cited and valid, reconstruct the ACTUAL cited text and compare strictly.
    if valid_cited and not invalid_cited:
        cited_words = [word_map[wid] for wid in valid_cited]
        cited_text = _reconstruct_span_text(cited_words)
        cited_norm = norm_compact(cited_text)
        lo = min(idx_map[wid] for wid in valid_cited)
        hi = max(idx_map[wid] for wid in valid_cited)
        ctx = _context_window_text(words, lo, hi)
        ctx_ok, ctx_notes = _validate_field_context(field_name, val_clean, ctx)

        if not ctx_ok:
            base.update(
                {
                    "resolved_source_citation": valid_cited,
                    "verified_word_ids": valid_cited,
                    "supporting_text": cited_text,
                    "resolution_method": "model_cited_context_flagged",
                    "evidence_status": "REQUIRES_REVIEW",
                    "verification_notes": " ".join(ctx_notes) or "Contextual validation requires human review.",
                    "ocr_word_confidences": _span_confidences(cited_words),
                    "review_required": True,
                }
            )
            return base
        if cited_text.strip() == val_clean:
            base.update(
                {
                    "resolved_source_citation": valid_cited,
                    "verified_word_ids": valid_cited,
                    "supporting_text": cited_text,
                    "resolution_method": "model_cited_verified" if extraction_method == "LOCAL_LLM" else "deterministic_exact_span",
                    "evidence_status": "EXACT_MATCH",
                    "verification_notes": "Reconstructed cited OCR span matches value verbatim.",
                    "ocr_word_confidences": _span_confidences(cited_words),
                    "review_required": False,
                }
            )
            return base
        if (
            cited_norm
            and val_norm
            and (cited_norm == val_norm or val_norm in cited_norm)
            and len(cited_norm) <= max(len(val_norm) * 4, 80)
        ):
                base.update(
                    {
                        "resolved_source_citation": valid_cited,
                        "verified_word_ids": valid_cited,
                        "supporting_text": cited_text,
                        "resolution_method": "model_cited_verified" if extraction_method == "LOCAL_LLM" else "deterministic_exact_span",
                        "evidence_status": "NORMALIZED_MATCH",
                        "verification_notes": "Reconstructed cited OCR span matches value after normalization.",
                        "ocr_word_confidences": _span_confidences(cited_words),
                        "review_required": False,
                    }
                )
                return base
        if cited_norm and val_norm and (cited_norm in val_norm and len(cited_norm) >= 2):
            base.update(
                {
                    "resolved_source_citation": valid_cited,
                    "verified_word_ids": valid_cited,
                    "supporting_text": cited_text,
                    "resolution_method": "partial_cited_overlap",
                    "evidence_status": "PARTIAL_MATCH",
                    "verification_notes": "Cited OCR span only partially matches candidate value; review recommended.",
                    "ocr_word_confidences": _span_confidences(cited_words),
                    "review_required": True,
                }
            )
            return base
        # Cited words do NOT contain the value (e.g., model cited p1-w1='SYNTHETIC' for survey_number='57/2AA').
        # Fall through to deterministic span resolution on the same page; NEVER mark wrong citation as matched.
        wrong_cite_note = f"Original citation {cited_ids} resolved to '{cited_text}' which does not match '{val_clean}'."
        if not ctx_ok:
            wrong_cite_note += " " + " ".join(ctx_notes)
    else:
        wrong_cite_note = ""
        if invalid_cited:
            wrong_cite_note = f"Original citation contains nonexistent word ID(s): {', '.join(invalid_cited)}."

    # Step 2: Independently search the cited page for exact/normalized contiguous OCR spans.
    # Avoid falsely treating a word-id string itself (e.g. "p1-w1") as a document value.
    if re.fullmatch(r"p\d+-w\d+", val_clean.lower()):
        base["invalid_word_ids"] = invalid_cited
        base["evidence_status"] = "UNSUPPORTED"
        base["verification_notes"] = "Candidate value appears to be a word identifier, not document text."
        return base

    hits = _find_matching_spans(words, val_clean)
    if len(hits) == 1:
        hit = hits[0]
        ctx = _context_window_text(words, hit["start_idx"], hit["end_idx"])
        ctx_ok, ctx_notes = _validate_field_context(field_name, val_clean, ctx)
        note = "Independently resolved unambiguous source span."
        if wrong_cite_note:
            note = f"{wrong_cite_note} Corrected to unambiguous span {hit['word_ids']} ('{hit['text']}')."
        if not ctx_ok:
            note += " " + " ".join(ctx_notes)
        status: StrictEvidenceStatus = hit["match_kind"] if ctx_ok else "REQUIRES_REVIEW"
        base.update(
            {
                "resolved_source_citation": hit["word_ids"],
                "verified_word_ids": hit["word_ids"],
                "invalid_word_ids": invalid_cited,
                "supporting_text": hit["text"],
                "resolution_method": "deterministic_resolved_unambiguous" if cited_ids else "deterministic_exact_span",
                "evidence_status": status,
                "verification_notes": note,
                "ocr_word_confidences": hit["confidences"],
                "review_required": bool(wrong_cite_note) or not ctx_ok,
            }
        )
        return base

    if len(hits) > 1:
        # Preserve ambiguity — never pick an arbitrary occurrence!
        spans = [
            {
                "page_number": page_number,
                "word_ids": h["word_ids"],
                "text": h["text"],
                "confidences": h["confidences"],
            }
            for h in hits[:10]
        ]
        note = f"Multiple ({len(hits)}) matching source spans found on page {page_number}; human selection required."
        if wrong_cite_note:
            note = f"{wrong_cite_note} {note}"
        base.update(
            {
                "resolved_source_citation": [],
                "verified_word_ids": [],
                "invalid_word_ids": invalid_cited,
                "supporting_text": "",
                "resolution_method": "ambiguous_multiple_spans",
                "evidence_status": "AMBIGUOUS_MATCH",
                "verification_notes": note,
                "candidate_spans": spans,
                "review_required": True,
            }
        )
        return base

    # Step 3: Check quote fallback ONLY if quote matches uniquely on page AND contains candidate value
    if quote_clean and quote_clean != val_clean:
        q_hits = _find_matching_spans(words, quote_clean, max_span_len=12)
        if len(q_hits) == 1 and val_norm and val_norm in norm_compact(q_hits[0]["text"]):
            hit = q_hits[0]
            base.update(
                {
                    "resolved_source_citation": hit["word_ids"],
                    "verified_word_ids": hit["word_ids"],
                    "invalid_word_ids": invalid_cited,
                    "supporting_text": hit["text"],
                    "resolution_method": "quote_span_partial_match",
                    "evidence_status": "PARTIAL_MATCH",
                    "verification_notes": "Matched via evidence quote span; manual verification recommended.",
                    "ocr_word_confidences": hit["confidences"],
                    "review_required": True,
                }
            )
            return base

    base["invalid_word_ids"] = invalid_cited
    base["evidence_status"] = "UNSUPPORTED"
    base["verification_notes"] = (
        wrong_cite_note or f"Candidate value '{val_clean}' not found in OCR text on page {page_number}."
    )
    return base


# ---------------------------------------------------------------------------
# Deterministic Land-Record Candidate Extraction (Full Document Coverage)
# ---------------------------------------------------------------------------

_UNIT_WORDS = (
    r"acres?|acre|ac\.?|cents?|hectares?|hectare|ha\.?|gunthas?|guntas?|guntha|gunta|"
    r"bighas?|bigha|kathas?|katha|decimals?|decimal|ares?|are|"
    r"sq\.?\s*(?:ft|feet|m|mtrs?|meters?|yards?|yds?|km)|square\s*(?:feet|meters?|yards?)"
)

_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "survey_number",
        re.compile(
            r"(?:survey|sy\.?|s\.?\s*f\.?|s\.?\s*no\.?|gat|gut|cts|सर्वे|स\.नं\.?|गट|சர்வே|புல\s*எண்|ಸರ್ವೆ|సర్వే)"
            r"\s*(?:no\.?|number|num\.?|नं\.?|எண்)?\s*[:#\-]?\s*"
            r"([0-9]{1,6}(?:\s*[/\-]\s*[0-9A-Za-z]{1,6}){0,3}(?:\s*[A-Za-z]{1,3})?)",
            re.IGNORECASE,
        ),
        "contextual_survey_label",
    ),
    (
        "subdivision_number",
        re.compile(
            r"(?:sub[\s\-]?div(?:ision)?|hissa|sub\.?\s*no\.?)\s*(?:no\.?|number)?\s*[:#\-]?\s*"
            r"([0-9A-Za-z]{1,6}(?:\s*[/\-]\s*[0-9A-Za-z]{1,4}){0,2})",
            re.IGNORECASE,
        ),
        "contextual_subdivision_label",
    ),
    (
        "registration_number",
        re.compile(
            r"(?:reg(?:istration)?\.?|doc(?:ument)?\.?|deed)\s*(?:no\.?|number|#)\s*[:#\-]?\s*"
            r"([0-9]{1,7}(?:\s*[/\-]\s*[0-9A-Za-z]{1,6}){0,3})",
            re.IGNORECASE,
        ),
        "contextual_registration_label",
    ),
    (
        "patta_number",
        re.compile(
            r"(?:patta|பட்டா|पट्टा|ಪಟ್ಟಾ|పట్టా)\s*(?:no\.?|number|எண்)?\s*[:#\-]?\s*"
            r"([0-9]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,5}){0,2})",
            re.IGNORECASE,
        ),
        "contextual_patta_label",
    ),
    (
        "khatian_number",
        re.compile(
            r"(?:khatian|khata|khatha|খতিয়ান|खाता|ಖಾತಾ|ఖాతా)\s*(?:no\.?|number)?\s*[:#\-]?\s*"
            r"([0-9]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,5}){0,2})",
            re.IGNORECASE,
        ),
        "contextual_khatian_label",
    ),
    (
        "dag_number",
        re.compile(
            r"(?:dag|daag|দাগ)\s*(?:no\.?|number|নং)?\s*[:#\-]?\s*"
            r"([0-9]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,5}){0,2})",
            re.IGNORECASE,
        ),
        "contextual_dag_label",
    ),
    (
        "plot_number",
        re.compile(
            r"(?:plot|प्लॉट|மனை|ಪ್ಲಾಟ್|ప్లాట్|প্লট)\s*(?:no\.?|number)?\s*[:#\-]?\s*"
            r"([0-9A-Za-z]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,5}){0,2})",
            re.IGNORECASE,
        ),
        "contextual_plot_label",
    ),
    (
        "land_extent",
        re.compile(
            rf"(?<![0-9/])([0-9]{{1,6}}(?:\.[0-9]{{1,4}})?)\s*({_UNIT_WORDS})\b",
            re.IGNORECASE,
        ),
        "value_with_unit",
    ),
    (
        "document_date",
        re.compile(r"\b(\d{4}[/\-]\d{1,2}[/\-]\d{1,2}|\d{1,2}[/\-]\d{1,2}[/\-]\d{4})\b"),
        "unambiguous_numeric_date",
    ),
    (
        "pin_code",
        re.compile(
            r"(?:pin(?:\s*code)?|postal(?:\s*code)?|पिन)\s*[:#\-]?\s*([1-9][0-9]{5})\b",
            re.IGNORECASE,
        ),
        "contextual_pin_label",
    ),
]


def _normalize_date_if_unambiguous(raw: str) -> str | None:
    s = raw.strip().replace("/", "-")
    m_iso = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m_iso:
        y, mo, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        if 1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
        return None
    m_dmy = re.fullmatch(r"(\d{1,2})-(\d{1,2})-(\d{4})", s)
    if m_dmy:
        a, b, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if not (1900 <= y <= 2100):
            return None
        # Only normalize when unambiguous (day > 12 or month == day)
        if a > 12 and 1 <= b <= 12 and a <= 31:
            return f"{y:04d}-{b:02d}-{a:02d}"
        if b > 12 and 1 <= a <= 12 and b <= 31:
            return f"{y:04d}-{a:02d}-{b:02d}"
        if a == b and 1 <= a <= 12:
            return f"{y:04d}-{a:02d}-{b:02d}"
    return None


def _normalize_decimal(num_str: str) -> str | None:
    try:
        return format(Decimal(num_str.strip()).normalize(), "f")
    except (InvalidOperation, ValueError):
        return None


def extract_deterministic_candidates(
    pages: list[dict[str, Any]],
    *,
    document_id: str | None = None,
    document_version_id: str | None = None,
    ocr_run_id: str | None = None,
    investigation_case_id: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run complete-document deterministic candidate discovery over all eligible OCR pages/words."""
    candidates: list[dict[str, Any]] = []
    total_words = 0
    words_inspected = 0
    pages_by_num: dict[int, dict[str, Any]] = {}

    for p in pages:
        p_num = int(p.get("page_number", 1))
        pages_by_num[p_num] = p
        words = _page_words_list(p)
        total_words += len(words)
        words_inspected += len(words)

        raw_text = (p.get("raw_text") or p.get("text") or "")
        if not raw_text and words:
            raw_text = " ".join(w["text"] for w in words)
        if not raw_text.strip():
            continue
        # Normalize Indic digits + NFC for regex discovery while keeping exact word-span resolution
        norm_page_text = normalize_ocr_text(raw_text)

        seen_page_keys: set[tuple[str, str]] = set()
        for field_name, pat, _rule in _PATTERNS:
            for m in pat.finditer(norm_page_text):
                if field_name == "land_extent":
                    num_raw = m.group(1)
                    unit_raw = m.group(2).strip()
                    val_str = f"{num_raw} {unit_raw}"
                    num_norm = _normalize_decimal(num_raw)
                    norm_val = f"{num_norm} {unit_raw.lower()}" if num_norm else val_str.lower()
                    role = None
                    unit_val: str | None = unit_raw
                elif field_name == "document_date":
                    val_str = m.group(1).strip()
                    norm_val = _normalize_date_if_unambiguous(val_str) or val_str
                    start = max(0, m.start() - 40)
                    end = min(len(norm_page_text), m.end() + 40)
                    role = _detect_date_role(norm_page_text[start:end].lower())
                    unit_val = None
                else:
                    val_str = m.group(1).strip()
                    if not val_str:
                        continue
                    # Avoid capturing pure trailing punctuation or 1-char noise
                    if field_name in {"survey_number", "registration_number", "patta_number", "khatian_number", "dag_number", "plot_number"}:
                        if re.fullmatch(r"\d{1,2}[/\-]\d{1,2}[/\-]\d{4}", val_str):
                            continue
                        if field_name == "survey_number" and re.fullmatch(r"\d{1,2}:\d{2}", val_str):
                            continue
                    norm_val = norm_identifier(val_str)
                    role = None
                    unit_val = None

                dedupe_key = (field_name, norm_compact(val_str))
                if dedupe_key in seen_page_keys:
                    continue
                seen_page_keys.add(dedupe_key)

                quote = m.group(0).strip()
                verified = verify_and_resolve_candidate(
                    field_name=field_name,
                    raw_value=val_str,
                    page_number=p_num,
                    source_word_ids=[],
                    evidence_quote=quote,
                    pages_by_num=pages_by_num,
                    extraction_method="DETERMINISTIC",
                    document_id=document_id,
                    document_version_id=document_version_id,
                    ocr_run_id=ocr_run_id,
                    investigation_case_id=investigation_case_id,
                    semantic_role=role,
                    normalized_value=norm_val,
                    unit=unit_val,
                )
                candidates.append(verified)

    coverage = {
        "total_pages": len(pages),
        "total_words": total_words,
        "words_inspected_deterministic": words_inspected,
        "deterministic_coverage_ratio": round(words_inspected / total_words, 4) if total_words else 1.0,
    }
    return candidates, coverage


# ---------------------------------------------------------------------------
# Duplicate Candidate Reconciliation (Preserving Conflicts!)
# ---------------------------------------------------------------------------


def reconcile_candidates(candidates: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Merge exact duplicate candidates while preserving extraction-method history and NEVER merging conflicts.
    """
    merged: dict[tuple[Any, ...], dict[str, Any]] = {}
    original_count = len(candidates)
    duplicate_count = 0

    for c in candidates:
        fn = str(c.get("field_name") or "").lower()
        nv = norm_compact(str(c.get("normalized_value") or c.get("raw_value") or ""))
        pn = int(c.get("page_number") or 1)
        wids = tuple(sorted(str(w) for w in (c.get("verified_word_ids") or [])))
        role = str(c.get("semantic_role") or "")
        key = (fn, nv, pn, wids, role)

        if key not in merged:
            entry = dict(c)
            methods = list(dict.fromkeys(c.get("extraction_methods") or [c.get("extraction_method") or "LOCAL_LLM"]))
            entry["extraction_methods"] = methods
            entry["extraction_method"] = "HYBRID" if len(methods) > 1 else methods[0]
            merged[key] = entry
        else:
            duplicate_count += 1
            existing = merged[key]
            methods = list(
                dict.fromkeys(
                    list(existing.get("extraction_methods") or [])
                    + list(c.get("extraction_methods") or [c.get("extraction_method") or "LOCAL_LLM"])
                )
            )
            existing["extraction_methods"] = methods
            existing["extraction_method"] = "HYBRID" if {"DETERMINISTIC", "LOCAL_LLM"}.issubset(set(methods)) else methods[0]
            # Preserve the stronger verified status when exact duplicates merge
            rank = {
                "EXACT_MATCH": 5,
                "NORMALIZED_MATCH": 4,
                "PARTIAL_MATCH": 3,
                "AMBIGUOUS_MATCH": 2,
                "REQUIRES_REVIEW": 1,
                "UNSUPPORTED": 0,
            }
            if rank.get(str(c.get("evidence_status")), 0) > rank.get(str(existing.get("evidence_status")), 0):
                for fld in ("evidence_status", "verified_word_ids", "resolved_source_citation", "supporting_text", "ocr_word_confidences", "verification_notes", "review_required"):
                    existing[fld] = c.get(fld)

    deduped = list(merged.values())

    # Detect conflicts (same field_name on same page with distinct non-empty normalized values)
    by_field_page: dict[tuple[str, int], set[str]] = {}
    for c in deduped:
        fn = str(c.get("field_name") or "").lower()
        nv = norm_compact(str(c.get("normalized_value") or c.get("raw_value") or ""))
        pn = int(c.get("page_number") or 1)
        if nv and fn in {"survey_number", "patta_number", "khatian_number", "dag_number", "land_extent", "registration_number"}:
            by_field_page.setdefault((fn, pn), set()).add(nv)
    conflicts = [
        {"field_name": fn, "page_number": pn, "distinct_values": sorted(vals)}
        for (fn, pn), vals in by_field_page.items()
        if len(vals) > 1
    ]

    summary = {
        "original_candidate_count": original_count,
        "deduplicated_candidate_count": len(deduped),
        "duplicate_count": duplicate_count,
        "conflicting_candidate_count": len(conflicts),
        "conflicts": conflicts,
    }
    return deduped, summary


# ---------------------------------------------------------------------------
# Token-Aware Bounded Multilingual Chunking
# ---------------------------------------------------------------------------


def estimate_multilingual_tokens(text: str) -> int:
    """Conservative heuristic accounting for denser Indic tokenization (~1.1 tok/Indic char, ~0.32 tok/ASCII char)."""
    if not text:
        return 0
    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    non_ascii = len(text) - ascii_chars
    return max(1, int(ascii_chars * 0.32 + non_ascii * 1.15) + 1)


def build_token_aware_chunks(
    pages: list[dict[str, Any]],
    *,
    context_limit_tokens: int = 1024,
    system_reserve_tokens: int = 180,
    output_reserve_tokens: int = 256,
    overlap_lines: int = 1,
    max_chunks: int = 4,
    token_counter: Callable[[str], int | None] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    """
    Page- and OCR-line-boundary-aware chunker using real runtime tokenizer when available.
    Explicitly reports complete source coverage and skipped regions.
    """
    warnings: list[str] = []
    input_budget = max(120, context_limit_tokens - system_reserve_tokens - output_reserve_tokens)

    def _count(txt: str) -> int:
        if token_counter is not None:
            real = token_counter(txt)
            if isinstance(real, int) and real > 0:
                return real
        return estimate_multilingual_tokens(txt)

    all_lines: list[dict[str, Any]] = []
    total_words = 0
    for p in pages:
        p_num = int(p.get("page_number", 1))
        words = _page_words_list(p)
        total_words += len(words)
        if words:
            by_line: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
            for w in words:
                key = (int(w.get("block_number", 0)), int(w.get("paragraph_number", 0)), int(w.get("line_number", 0)))
                by_line.setdefault(key, []).append(w)
            for _k, lw in sorted(by_line.items()):
                all_lines.append(
                    {
                        "page_number": p_num,
                        "text": " ".join(w["text"] for w in lw),
                        "word_ids": [w["word_identifier"] for w in lw],
                    }
                )
        else:
            raw = (p.get("raw_text") or p.get("text") or "").strip()
            for ln in raw.splitlines():
                ln_clean = ln.strip()
                if ln_clean:
                    all_lines.append({"page_number": p_num, "text": ln_clean, "word_ids": []})

    chunks: list[dict[str, Any]] = []
    skipped_regions: list[str] = []
    idx = 0
    n_lines = len(all_lines)
    submitted_word_ids: list[str] = []

    while idx < n_lines and len(chunks) < max_chunks:
        start_idx = idx
        cur_lines: list[dict[str, Any]] = []
        cur_tokens = 0
        while idx < n_lines:
            ln = all_lines[idx]
            ln_tok = _count(ln["text"])
            if cur_lines and cur_tokens + ln_tok > input_budget:
                break
            if not cur_lines and ln_tok > input_budget:
                # Single line exceeds budget: slice safely by token-safe character estimate
                ratio = max(0.1, (input_budget * 0.85) / max(1, ln_tok))
                cut = max(40, int(len(ln["text"]) * ratio))
                cur_lines.append(
                    {
                        "page_number": ln["page_number"],
                        "text": ln["text"][:cut],
                        "word_ids": ln["word_ids"],
                    }
                )
                cur_tokens = _count(ln["text"][:cut])
                idx += 1
                warnings.append(f"Line on page {ln['page_number']} exceeded token budget ({ln_tok}>{input_budget}); sliced safely.")
                break
            cur_lines.append(ln)
            cur_tokens += ln_tok
            idx += 1

        c_pages = sorted({ln["page_number"] for ln in cur_lines})
        c_wids = [wid for ln in cur_lines for wid in ln["word_ids"]]
        submitted_word_ids.extend(c_wids)
        chunks.append(
            {
                "chunk_id": f"p{c_pages[0]}-c{len(chunks) + 1}",
                "pages": c_pages,
                "word_ids": c_wids,
                "token_count": cur_tokens,
                "text": "\n".join(ln["text"] for ln in cur_lines),
            }
        )
        if idx < n_lines and len(chunks) < max_chunks and overlap_lines > 0:
            idx = max(start_idx + 1, idx - overlap_lines)

    if idx < n_lines:
        rem_pages = sorted({ln["page_number"] for ln in all_lines[idx:]})
        skipped_regions.append(f"Lines {idx + 1}-{n_lines} on page(s) {rem_pages} exceeded max_chunks={max_chunks}.")
        warnings.append(skipped_regions[-1])

    unique_submitted = set(submitted_word_ids)
    coverage = {
        "total_pages": len(pages),
        "total_words": total_words,
        "input_token_budget": input_budget,
        "chunk_count": len(chunks),
        "words_submitted_to_model": len(submitted_word_ids),
        "unique_model_words": len(unique_submitted),
        "model_coverage_ratio": round(len(unique_submitted) / total_words, 4) if total_words else (1.0 if chunks else 0.0),
        "skipped_regions": skipped_regions,
        "failure_reason": None if chunks else "No extractable text lines available.",
    }
    return chunks, coverage, warnings
