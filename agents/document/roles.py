"""Contextual party-role extraction for land-record documents.

Prevents father/witness/issuing-authority/seller/taxpayer confusion by inspecting
explicit nearby labels and preserving role ambiguity. Does NOT resolve entities across documents.
"""

from __future__ import annotations

import re
from typing import Any

from core.contracts.document_intelligence import PartyRole
from core.contracts.ocr_output import normalize_ocr_text

# Ordered carefully so specific roles (father, witness, issuing_officer) match before generic owner cues.
_ROLE_PATTERNS: list[tuple[PartyRole, re.Pattern[str]]] = [
    (
        "father",
        re.compile(
            r"(?:father(?:'s)?\s*name|s/o|son\s+of|d/o|daughter\s+of|वडीलाचे\s*नाव|वडिलांचे\s*नाव|"
            r"पिता\s*का\s*नाम|தந்தை\s*பெயர்|ತಂದೆಯ\s*ಹೆಸರು|తండ్రి\s*పేరు|পিতার\s*নাম)\s*[:\-]?\s*"
            r"([^\n|:,;()]{2,50})",
            re.IGNORECASE,
        ),
    ),
    (
        "mother",
        re.compile(r"(?:mother(?:'s)?\s*name|मातेचे\s*नाव|माता\s*का\s*नाम|தாய்\s*பெயர்|ತಾಯಿಯ\s*ಹೆಸರು|తల్లి\s*పేరు|মাতার\s*নাম)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "spouse",
        re.compile(r"(?:w/o|wife\s+of|husband(?:'s)?\s*name|spouse)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "witness",
        re.compile(r"(?:witness(?:\s*\d)?|attested\s+by|साक्षीदार|சாட்சி|ಸಾಕ್ಷಿ|సాక్షి|সাক্ষী)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "issuing_officer",
        re.compile(
            r"(?:(?:issued|signed)\s+by\s+)?(?:tahsildar|tehsildar|sub[\s\-]?registrar|village\s+officer|"
            r"revenue\s+inspector|तहसीलदार|तलठी|வட்டாட்சியர்|ತಹಶೀಲ್ದಾರ್|తహశీల్దార్|ভূমি\s*আধিকারিক)\s*[:\-]?\s*"
            r"([^\n|:,;()]{2,50})",
            re.IGNORECASE,
        ),
    ),
    (
        "purchaser",
        re.compile(r"(?:purchaser|buyer|vendee|transferee|खरेदीदार|வாங்குபவர்|ಖರೀದಿದಾರ|కొనుగోలుదారు|ক্রেতা)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "seller",
        re.compile(r"(?:seller|vendor|transferor|विक्रेता|விற்பனையாளர்|ಮಾರಾಟಗಾರ|అమ్మకందారు|বিক্রেতা)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "pattadar",
        re.compile(r"(?:pattadar(?:\s*name)?|khatedar|खातेदाराचे\s*नाव|பட்டாதாரர்|ಪಟ್ಟಾದಾರ|పట్టాధారు\s*పేరు|রায়তের\s*নাম)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "taxpayer",
        re.compile(r"(?:taxpayer|payer(?:\s*name)?|paid\s+by|assessee)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "applicant",
        re.compile(r"(?:applicant(?:\s*name)?|petitioner|अर्जदार|விண்ணப்பதாரர்|ಅರ್ಜಿದಾರ|దరఖాస్తుదారు|আবেদনকারী)\s*[:\-]?\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
    (
        "claimed_owner",
        re.compile(r"\b(?:owner(?:\s*name)?|land\s*holder|holder(?:\s*name)?|मालक|உரிமையாளர்|ಮಾಲೀಕ|యజమాని|মালিক)\s*[:\-]\s*([^\n|:,;()]{2,50})", re.IGNORECASE),
    ),
]

_STOP_WORDS = {
    "name", "address", "village", "district", "taluk", "date", "survey", "no", "number",
    "signature", "seal", "office", "department", "government", "state", "mandal",
    "patta", "khata", "khatian", "extent", "area", "tax", "rs", "inr", "nil", "none",
}


def _clean_party_name(raw: str) -> str | None:
    s = raw.strip(" \t:;,.-–—|/()[]")
    # Reject pure numbers or very short noise
    if len(s) < 3 or s.isdigit():
        return None
    if s.lower() in _STOP_WORDS:
        return None
    # Reject obvious label echoes
    if s.lower().startswith(("no.", "number", "details", "particulars", "type")):
        return None
    return s[:64]


def extract_contextual_parties(
    pages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Extract party-role claims from explicit contextual labels on OCR pages."""
    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int]] = set()

    for p in pages:
        p_num = int(p.get("page_number", 1))
        raw_text = p.get("raw_text") or p.get("text") or ""
        if not raw_text:
            continue
        norm_text = normalize_ocr_text(raw_text)
        for role, pat in _ROLE_PATTERNS:
            for m in pat.finditer(norm_text):
                name = _clean_party_name(m.group(1))
                if not name:
                    continue
                key = (role, name.lower(), p_num)
                if key in seen:
                    continue
                seen.add(key)
                results.append(
                    {
                        "name_raw": name,
                        "role": role,
                        "page_number": p_num,
                        "evidence_quote": m.group(0).strip()[:120],
                        "uncertainty": "Role inferred from nearby label; requires human review for legal attribution."
                        if role in {"claimed_owner", "pattadar", "taxpayer"}
                        else "",
                    }
                )
    return results
