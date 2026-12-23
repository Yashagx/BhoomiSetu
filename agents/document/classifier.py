"""Genuine content-based multilingual hybrid document classifier for Indian land records.

Never uses filenames, document IDs, manifest labels, or ground truth.
Supports all 14 dataset categories + encumbrance_certificate, government_notice, other, unknown.
"""

from __future__ import annotations

from core.contracts.document_intelligence import DocumentCategory, DocumentClassification
from core.contracts.ocr_output import normalize_ocr_text

# Generic multilingual classification signals (content terms only, zero doc IDs/filenames)
_CATEGORY_SIGNALS: dict[DocumentCategory, tuple[tuple[str, int], ...]] = {
    "sale_deed": (
        ("sale deed", 5), ("conveyance", 4), ("vendor", 3), ("purchaser", 3), ("vendee", 3),
        ("consideration", 3), ("executed this deed", 4), ("వிற்பனைப் பத்திரம்", 5), ("विक्रीखत", 5),
        ("क्रय विक्रय", 4), ("ಕ್ರಯ ಪತ್ರ", 5), ("అమ్మకపు దస్తావేజు", 5), ("বিক্রয় দলিল", 5),
    ),
    "mutation_record": (
        ("mutation", 5), ("ferfar", 5), ("phodi", 4), ("name transfer", 3), ("पट्टा மாற்றம்", 4),
        ("फेरफार", 5), ("ಹಕ್ಕು ಬದಲಾವಣೆ", 4), ("మ్యుటేషన్", 5), ("নামজারি", 5), ("মিউটেশন", 5),
    ),
    "pattadar_passbook": (
        ("pattadar passbook", 6), ("pattadar pass book", 6), ("passbook no", 4),
        ("పట్టాధారు పాస్", 6), ("పట్టాధారు", 4), ("title deed cum passbook", 5),
    ),
    "pahani_record": (
        ("pahani", 6), ("rtc - record of rights", 6), ("tenancy and crops", 5),
        ("rtc reference", 4), ("ಪಹಣಿ", 6), ("ಪಹೇಣಿ", 5), ("ಪಹಣಿ ಪತ್ರಿಕೆ", 6),
    ),
    "property_register_extract": (
        ("7/12 utara", 6), ("7/12", 5), ("9/82", 3), ("crop inspection", 4),
        ("अधिकार अभिलेख", 5), ("पीक पाहणी", 5), ("गाव नमुना", 5), ("नमुना - 7", 4),
    ),
    "account_extract": (
        ("8a", 5), ("8-a", 5), ("khata extract", 5), ("account extract", 5),
        ("खाते उतारा", 5), ("एकूण खाते", 4), ("account no", 2),
    ),
    "property_card": (
        ("property card", 6), ("cts no", 4), ("city survey", 4), ("मालमत्ता पत्रक", 6),
        ("नगर भूमापन", 5),
    ),
    "tax_receipt": (
        ("tax receipt", 6), ("revenue receipt", 6), ("receipt no", 4), ("challan", 4),
        ("amount paid", 4), ("paid on", 3), ("రసీదు", 4), ("ரசீது", 4), ("রসিদ", 4), ("रसीद", 4),
    ),
    "tax_assessment_record": (
        ("tax assessment", 6), ("assessment order", 5), ("land revenue assessment", 5),
        ("cess", 3), ("demand notice", 3), ("tax payable", 4),
    ),
    "encumbrance_certificate": (
        ("encumbrance certificate", 6), ("non-encumbrance", 5), ("ec no", 4),
        ("வில்லங்கச் சான்று", 6), ("ঋণমুক্ত সনদ", 5), ("భారరహిత", 5),
    ),
    "dispute_record": (
        ("dispute", 5), ("objection", 4), ("appeal", 4), ("writ", 4), ("case no", 3),
        ("hearing", 3), ("tribunal", 4), ("civil court", 4), ("stay order", 5),
        ("विवाद", 4), ("तकरार", 4), ("வழக்கு", 4), ("వివాదం", 4), ("বিরোধ", 4),
    ),
    "survey_record": (
        ("survey sketch", 6), ("fmb", 5), ("field measurement", 5), ("tippan", 5),
        ("survey report", 5), ("boundary", 3), ("measurement book", 4), ("நில அளவை", 5),
    ),
    "settlement_record": (
        ("settlement", 5), ("khatian / porcha", 6), ("porcha extract", 6), ("khatian", 4),
        ("খতিয়ান", 5), ("পরচা", 5), ("দাগ", 3), ("lr dag", 4), ("rs dag", 4),
    ),
    "certified_land_record": (
        ("certified copy", 6), ("certified land record", 6), ("true copy", 5),
        ("attested extract", 5), ("ror 1-b extract", 5), ("record of rights", 3),
    ),
    "ownership_record": (
        ("patta / chitta", 6), ("chitta", 5), ("patta no", 4), ("pata no", 4),
        ("land ownership", 5), ("நில உரிமை", 6), ("பட்டா", 5), ("சிட்டா", 5),
    ),
    "government_notice": (
        ("government notice", 6), ("public notice", 5), ("acquisition notice", 5),
        ("section 11", 4), ("section 19", 4), ("gazette", 4), ("notification", 4),
    ),
}


def classify_document_content(
    raw_text: str,
    *,
    user_declared_category: str | None = None,
) -> DocumentClassification:
    """Classify a document purely from normalized OCR text content (zero filename/ID/GT use)."""
    norm = normalize_ocr_text(raw_text or "").lower()
    if not norm or len(norm) < 15:
        return DocumentClassification(
            predicted_category="unknown",
            classification_method="content_keyword_scorer",
            classification_confidence="LOW",
            alternatives=[],
            matched_signals=[],
            ambiguous=False,
            user_declared_category=user_declared_category,
        )

    scored: list[tuple[DocumentCategory, int, list[str]]] = []
    for cat, rules in _CATEGORY_SIGNALS.items():
        score = 0
        hits: list[str] = []
        for phrase, weight in rules:
            if phrase in norm:
                score += weight
                hits.append(phrase)
        if score > 0:
            scored.append((cat, score, hits))

    if not scored:
        return DocumentClassification(
            predicted_category="unknown",
            classification_method="content_keyword_scorer",
            classification_confidence="LOW",
            alternatives=[],
            matched_signals=[],
            ambiguous=False,
            user_declared_category=user_declared_category,
        )

    scored.sort(key=lambda x: x[1], reverse=True)
    top_cat, top_score, top_hits = scored[0]
    alts = [
        {"category": c, "score": sc, "matched_signals": h[:5]}
        for c, sc, h in scored[1:4]
    ]
    ambiguous = bool(scored[1:2] and (top_score - scored[1][1]) <= 2)
    if top_score >= 10 and not ambiguous:
        conf = "HIGH"
    elif top_score >= 5:
        conf = "MEDIUM"
    else:
        conf = "LOW"

    return DocumentClassification(
        predicted_category=top_cat,
        classification_method="content_keyword_scorer",
        classification_confidence=conf,
        alternatives=alts,
        matched_signals=top_hits[:8],
        ambiguous=ambiguous,
        user_declared_category=user_declared_category,
    )
