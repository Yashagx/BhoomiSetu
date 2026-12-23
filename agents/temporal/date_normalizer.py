"""Multilingual date intelligence & semantic role classification (EN/TA/KN/MR/TE/BN).

Validates calendar dates & leap years strictly, preserves imprecise intervals [earliest, latest],
never invents missing days/months, and preserves alternative interpretations for ambiguous dates.
"""

from __future__ import annotations

import calendar
import re
from datetime import date

from core.contracts.ocr_output import normalize_ocr_text
from core.contracts.temporal import DateSemanticRole, NormalizedDateResult

_MONTH_MAP: dict[str, int] = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    # Compact native-script cues (minimal, non-exhaustive)
    "जनवरी": 1, "फरवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5, "जून": 6,
    "ஜனவரி": 1, "பிப்ரவரி": 2, "மார்ச்": 3, "ஜூன்": 6,
}


def _valid_date(y: int, m: int, d: int) -> date | None:
    if not (1800 <= y <= 2100 and 1 <= m <= 12):
        return None
    max_d = calendar.monthrange(y, m)[1]
    if not (1 <= d <= max_d):
        return None
    return date(y, m, d)


def normalize_multilingual_date(raw: str | None) -> NormalizedDateResult:
    """Parse raw date string (with Indic digits & NFC) into exact or bounded interval representation."""
    if not raw or not str(raw).strip():
        return NormalizedDateResult(raw_value=raw or "", precision="UNKNOWN", uncertainty_reason="Empty date value.")

    s_raw = str(raw).strip()
    s = normalize_ocr_text(s_raw).strip()
    s_sep = s.replace("/", "-").replace(".", "-")

    # 1. Financial year: [FY ]YYYY-YY or YYYY-YYYY (Indian FY: 1 Apr -> 31 Mar)
    m_fy = re.fullmatch(r"(?:FY\s*)?((?:19|20)\d{2})\s*[-–]\s*(\d{2}|\d{4})", s, re.IGNORECASE)
    if m_fy:
        y1 = int(m_fy.group(1))
        y2_raw = m_fy.group(2)
        y2 = int(y2_raw) if len(y2_raw) == 4 else (y1 // 100) * 100 + int(y2_raw)
        if y2 == y1 + 1:
            return NormalizedDateResult(
                raw_value=s_raw,
                normalized_date=None,
                earliest_date=f"{y1:04d}-04-01",
                latest_date=f"{y2:04d}-03-31",
                precision="FINANCIAL_YEAR",
            )

    # 2. ISO: YYYY-MM-DD
    m_iso = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s_sep)
    if m_iso:
        dt = _valid_date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        if dt is None:
            return NormalizedDateResult(raw_value=s_raw, precision="INVALID", uncertainty_reason="Invalid calendar date (e.g., bad day/month/leap year).")
        iso = dt.isoformat()
        return NormalizedDateResult(raw_value=s_raw, normalized_date=iso, earliest_date=iso, latest_date=iso, precision="EXACT_DAY")

    # 3. Numeric D-M-Y or M-D-Y
    m_dmy = re.fullmatch(r"(\d{1,2})-(\d{1,2})-(\d{4})", s_sep)
    if m_dmy:
        a, b, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        d_dmy = _valid_date(y, b, a)
        d_mdy = _valid_date(y, a, b)
        if d_dmy and not d_mdy:
            iso = d_dmy.isoformat()
            return NormalizedDateResult(raw_value=s_raw, normalized_date=iso, earliest_date=iso, latest_date=iso, precision="EXACT_DAY")
        if d_mdy and not d_dmy:
            iso = d_mdy.isoformat()
            return NormalizedDateResult(raw_value=s_raw, normalized_date=iso, earliest_date=iso, latest_date=iso, precision="EXACT_DAY")
        if d_dmy and d_mdy:
            if d_dmy == d_mdy:
                iso = d_dmy.isoformat()
                return NormalizedDateResult(raw_value=s_raw, normalized_date=iso, earliest_date=iso, latest_date=iso, precision="EXACT_DAY")
            lo = min(d_dmy, d_mdy).isoformat()
            hi = max(d_dmy, d_mdy).isoformat()
            return NormalizedDateResult(
                raw_value=s_raw,
                normalized_date=None,
                earliest_date=lo,
                latest_date=hi,
                precision="AMBIGUOUS",
                alternatives=[d_dmy.isoformat(), d_mdy.isoformat()],
                uncertainty_reason="Ambiguous DD/MM/YYYY vs MM/DD/YYYY interpretation.",
            )
        return NormalizedDateResult(raw_value=s_raw, precision="INVALID", uncertainty_reason="Invalid calendar date.")

    # 4. DD Month YYYY
    m_dmony = re.fullmatch(r"(\d{1,2})\s+([A-Za-z\u0900-\u0d7f]+)\s+(\d{4})", s)
    if m_dmony:
        mo = _MONTH_MAP.get(m_dmony.group(2).lower())
        if mo:
            dt = _valid_date(int(m_dmony.group(3)), mo, int(m_dmony.group(1)))
            if dt:
                iso = dt.isoformat()
                return NormalizedDateResult(raw_value=s_raw, normalized_date=iso, earliest_date=iso, latest_date=iso, precision="EXACT_DAY")
            return NormalizedDateResult(raw_value=s_raw, precision="INVALID", uncertainty_reason="Invalid day for month/year.")

    # 5. Month YYYY (interval bounds without inventing a day!)
    m_mony = re.fullmatch(r"([A-Za-z\u0900-\u0d7f]+)\s+(\d{4})", s)
    if m_mony:
        mo = _MONTH_MAP.get(m_mony.group(1).lower())
        if mo:
            y = int(m_mony.group(2))
            last_d = calendar.monthrange(y, mo)[1]
            return NormalizedDateResult(
                raw_value=s_raw,
                normalized_date=None,
                earliest_date=f"{y:04d}-{mo:02d}-01",
                latest_date=f"{y:04d}-{mo:02d}-{last_d:02d}",
                precision="MONTH",
            )

    # 6. Year-only YYYY (interval bounds without inventing month/day!)
    m_yr = re.fullmatch(r"((?:18|19|20)\d{2})", s)
    if m_yr:
        y = int(m_yr.group(1))
        return NormalizedDateResult(
            raw_value=s_raw,
            normalized_date=None,
            earliest_date=f"{y:04d}-01-01",
            latest_date=f"{y:04d}-12-31",
            precision="YEAR",
        )

    # OCR-corrupted numeric pattern like 1203-2024
    if re.search(r"\d{3,4}-\d{4}", s_sep):
        return NormalizedDateResult(
            raw_value=s_raw,
            precision="INVALID",
            uncertainty_reason="Possible OCR-corrupted date string (missing separator); manual review required.",
        )

    return NormalizedDateResult(raw_value=s_raw, precision="UNKNOWN", uncertainty_reason="Unrecognized date format.")


def classify_date_role(raw_role: str | None, context_text: str = "") -> DateSemanticRole:
    """Map extracted field role or nearby context text into a canonical DateSemanticRole."""
    rr = (raw_role or "").strip().lower()
    ctx = (context_text or "").strip().lower()
    combined = f"{rr} {ctx}"

    if "mutation" in combined and "order" in combined:
        return "mutation_order_date"
    if "mutation" in combined and ("app" in combined or "request" in combined):
        return "mutation_application_date"
    if "mutation" in combined:
        return "mutation_completion_date"
    if "registration" in combined or "registered" in combined or rr == "registration_date":
        return "registration_date"
    if "execut" in combined:
        return "execution_date"
    if "sale" in combined or "transaction" in combined or "transfer" in combined or rr == "transaction_date":
        return "transaction_date"
    if "payment" in combined or "paid" in combined or "receipt" in combined or rr == "payment_date":
        return "tax_payment_date"
    if "assessment" in combined or "period" in combined or "year" in combined:
        return "assessment_period"
    if "survey" in combined:
        return "survey_date"
    if "acquisition" in combined or "notification" in combined:
        return "acquisition_notification_date"
    if "award" in combined:
        return "award_date"
    if "certif" in combined or "extract" in combined:
        return "certification_date"
    if "issue" in combined or rr == "issue_date":
        return "document_issue_date"
    if "revenue" in combined or "ror" in combined or "pahani" in combined:
        return "revenue_record_reference_date"
    if "effective" in combined:
        return "effective_date"
    return "unknown_date_role"
