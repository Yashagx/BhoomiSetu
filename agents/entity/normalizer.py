"""Multilingual person, organization, authority, and parcel normalization (EN/TA/KN/MR/TE/BN).

Preserves original-script names without fabricating English transliterations.
"""

from __future__ import annotations

import re
import unicodedata

from core.contracts.ocr_output import normalize_ocr_text

_HONORIFICS = (
    "shri", "sri", "smt", "mr", "mrs", "ms", "dr", "thiru", "thirumathi", "kum",
    "late", "m/s", "prof", "adv", "श्री", "श्रीमती", "திரு", "திருமதி", "ಶ್ರೀ", "ಶ್ರೀಮತಿ",
    "శ్రీ", "శ్రీమతి", "শ্রী", "শ্রীমতী",
)
_RELATION_PREFIXES = ("s/o", "d/o", "w/o", "c/o", "son of", "daughter of", "wife of")
_ORG_ABBR_MAP = {
    "pvt": "private",
    "ltd": "limited",
    "corp": "corporation",
    "dept": "department",
    "govt": "government",
    "co": "company",
    "assoc": "associates",
    "infra": "infrastructure",
}


def detect_script(text: str) -> str:
    """Detect dominant script without guessing transliteration."""
    counts = {
        "devanagari": 0,
        "tamil": 0,
        "kannada": 0,
        "telugu": 0,
        "bengali": 0,
        "latin": 0,
    }
    for ch in text or "":
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:
            counts["devanagari"] += 1
        elif 0x0B80 <= cp <= 0x0BFF:
            counts["tamil"] += 1
        elif 0x0C80 <= cp <= 0x0CFF:
            counts["kannada"] += 1
        elif 0x0C00 <= cp <= 0x0C7F:
            counts["telugu"] += 1
        elif 0x0980 <= cp <= 0x09FF:
            counts["bengali"] += 1
        elif ("a" <= ch.lower() <= "z"):
            counts["latin"] += 1
    best = max(counts, key=lambda k: counts[k])
    return best if counts[best] > 0 else "unknown"


def normalize_person_name(raw: str) -> str:
    """Normalize a person name while preserving native script and stripping honorifics/punctuation."""
    if not raw:
        return ""
    s = unicodedata.normalize("NFC", normalize_ocr_text(raw)).lower()
    for pref in _RELATION_PREFIXES:
        if s.startswith(pref + " "):
            s = s[len(pref) :].strip()
    s = re.sub(r"[.,;:'\"()\[\]{}\-_/]+", " ", s)
    tokens = [t for t in s.split() if t and t not in _HONORIFICS]
    return " ".join(tokens).strip()


def sorted_name_tokens(normalized: str) -> list[str]:
    return sorted(t for t in (normalized or "").split() if t)


def initials_compatible(tokens_a: list[str], tokens_b: list[str]) -> bool:
    """Check if abbreviated initials in one name are compatible with tokens in the other (e.g. 'r kumar' ~ 'rajesh kumar')."""
    if not tokens_a or not tokens_b:
        return False
    short, long_ = (tokens_a, tokens_b) if len(tokens_a) <= len(tokens_b) else (tokens_b, tokens_a)
    if len(short) != len(long_):
        return False
    has_initial = False
    for ta, tb in zip(short, long_, strict=False):
        if ta == tb:
            continue
        if (len(ta) == 1 and tb.startswith(ta)) or (len(tb) == 1 and ta.startswith(tb)):
            has_initial = True
            continue
        return False
    return has_initial


def normalize_organization_name(raw: str) -> str:
    if not raw:
        return ""
    s = unicodedata.normalize("NFC", normalize_ocr_text(raw)).lower()
    s = re.sub(r"[.,;:'\"()\[\]{}]+", " ", s)
    tokens = [_ORG_ABBR_MAP.get(t, t) for t in s.split() if t]
    return " ".join(tokens).strip()


def normalize_parcel_identifier(raw: str) -> str:
    """Preserve leading zeros and subdivision separators (e.g. '0125 / 3 A' -> '0125/3a')."""
    s = unicodedata.normalize("NFC", normalize_ocr_text(raw or "")).lower()
    s = re.sub(r"\s*([/\-])\s*", r"\1", s)
    s = re.sub(r"\s+", "", s)
    return s.strip(".,;:")


def parse_survey_parent(norm_id: str) -> str:
    """Extract parent survey number before subdivision slash (e.g. '57/2aa' -> '57')."""
    return norm_id.split("/")[0].split("-")[0] if norm_id else ""
