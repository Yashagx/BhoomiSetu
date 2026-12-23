"""Generic state-aware multilingual land-record extraction dictionaries (EN, TA, KN, MR, TE, BN).

Uses original-script terminology and Unicode/Indic digit normalization. Never hardcodes document IDs
or expected benchmark answers.
"""

from __future__ import annotations

import re

# Measurement units including Marathi/Hindi/Tamil/Kannada/Telugu/Bengali cues
EXTENT_UNIT_PATTERN = (
    r"acres?|acre|ac\.?|cents?|hectares?|hectare|ha\.?|हे\.?|हेक्टर|ஏக்கர்|ಹೆಕ್ಟೇರ್|ఎకరాల?|"
    r"gunthas?|guntas?|guntha|gunta|गुंठा|ಗುಂಟೆ|bighas?|bigha|বিঘা|kathas?|katha|কাঠা|"
    r"decimals?|decimal|শতক|ares?|are|"
    r"sq\.?\s*(?:ft|feet|m|mtrs?|meters?|yards?|yds?|km)|square\s*(?:feet|meters?|yards?)"
)

UNIT_CANONICAL_MAP: dict[str, str] = {
    "हे": "हे.",
    "हे.": "हे.",
    "हेक्टर": "hectare",
    "ஏக்கர்": "acre",
    "ಹೆಕ್ಟೇರ್": "hectare",
    "ఎకరాల": "acre",
    "ఎకరా": "acre",
    "বিঘা": "bigha",
    "কাঠা": "katha",
    "শতক": "decimal",
    "गुंठा": "guntha",
    "ಗುಂಟೆ": "guntha",
}

# Generic land-record reference & identifier patterns (reused across all states/scripts)
MULTILINGUAL_FIELD_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "parcel",
        "survey_number",
        re.compile(
            r"(?:survey|sy\.?|s\.?\s*f\.?|s\.?\s*no\.?|gat|gut|cts|सर्वे|स\.नं\.?|गट|गट\s*नं\.?|"
            r"சர்வே|புல\s*எண்|ಸರ್ವೆ|సర్వే)"
            r"\s*(?:no\.?|number|num\.?|नं\.?|எண்|ಸಂಖ್ಯೆ|సంఖ్య)?\s*[:#\-]?\s*"
            r"([0-9]{1,6}(?:\s*[/\-]\s*[0-9A-Za-z]{1,6}){0,3}(?:\s*[A-Za-z]{1,2}\b)?)",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "subdivision_number",
        re.compile(
            r"(?:sub[\s\-]?div(?:ision)?|hissa|sub\.?\s*no\.?|हिस्सा|உட்பிரிவு)"
            r"\s*(?:no\.?|number|எண்)?\s*[:#\-]?\s*"
            r"([0-9A-Za-z]{1,6}(?:\s*[/\-]\s*[0-9A-Za-z]{1,4}){0,2})",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "patta_number",
        re.compile(
            r"(?:patta|pata|pattadar\s*pass\s*book|பட்டா|पट्टा|ಪಟ್ಟಾ|పట్టా|పట్టాధారు\s*పాస్\s*బుక్)"
            r"\s*(?:no\.?|number|எண்|సంఖ్య)?\s*[:#\-]?\s*"
            r"([A-Z]{2}-[A-Z]{2,4}-[0-9]{4}-[0-9]{3,8}|[0-9]{1,10}(?:\s*[/\-]\s*[0-9A-Za-z]{1,6}){0,3})",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "khatian_number",
        re.compile(
            r"(?:khatian|khata|khatha|খতিয়ান|খতিয়ান|खाता|ಖಾತಾ|ఖాతా)"
            r"\s*(?:no\.?|number|নং)?\s*[:#\-]?\s*"
            r"([A-Z]{2}-[A-Z]{2,4}-[0-9]{4}-[0-9]{3,8}|[0-9]{1,10}(?:\s*[/\-]\s*[0-9A-Za-z]{1,6}){0,3})",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "lr_dag_number",
        re.compile(
            r"(?:l\.?\s*r\.?\s*dag|এল\.?\s*আর\.?\s*দাগ)\s*(?:no\.?|number|নং)?\s*[:#\-]?\s*([0-9]{1,8}(?:/[0-9A-Za-z]{1,5})?)",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "rs_dag_number",
        re.compile(
            r"(?:r\.?\s*s\.?\s*dag|আর\.?\s*এস\.?\s*দাগ)\s*(?:no\.?|number|নং)?\s*[:#\-]?\s*([0-9]{1,8}(?:/[0-9A-Za-z]{1,5})?)",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "dag_number",
        re.compile(
            r"(?:dag|daag|দাগ)\s*(?:no\.?|number|নং)?\s*[:#\-]?\s*([0-9]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,5}){0,2})",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "plot_number",
        re.compile(
            r"(?:plot|प्लॉट|மனை|ಪ್ಲಾಟ್|ప్లాట్|প্লট)\s*(?:no\.?|number|নং)?\s*[:#\-]?\s*"
            r"([0-9A-Za-z]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,5}){0,2})",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "account_number",
        re.compile(
            r"(?:account|khata|a/c)\s*(?:no\.?|number|#)?\s*[:#\-]?\s*([0-9]{1,12})",
            re.IGNORECASE,
        ),
    ),
    (
        "parcel",
        "property_identifier",
        re.compile(
            r"(?:parcel\s*id|property\s*id|rtc\s*reference\s*no\.?|ror\s*reference\s*no\.?|cts\s*no\.?)\s*[:#\-]?\s*"
            r"([A-Z]{2}-[A-Z0-9]{2,6}-[0-9]{4}-[0-9A-Z]{3,10})",
            re.IGNORECASE,
        ),
    ),
    (
        "document",
        "document_number",
        re.compile(
            r"(?:doc(?:ument)?\.?|ref(?:erence)?\.?|cert(?:ificate)?\.?|utara|notice|order)\s*(?:no\.?|number|#)\s*[:#\-]?\s*"
            r"([A-Z]{2}-[A-Z0-9]{2,6}-[0-9]{4}-[0-9A-Z]{3,10}|[0-9]{1,8}(?:\s*[/\-]\s*[0-9A-Za-z]{1,6}){1,3})",
            re.IGNORECASE,
        ),
    ),
    (
        "transaction",
        "registration_number",
        re.compile(
            r"(?:reg(?:istration)?\.?|deed)\s*(?:no\.?|number|#)\s*[:#\-]?\s*"
            r"([A-Z0-9]{1,10}(?:\s*[/\-]\s*[0-9A-Za-z]{1,8}){1,3})",
            re.IGNORECASE,
        ),
    ),
    (
        "document",
        "generic_record_code",
        re.compile(r"\b([A-Z]{2}-(?:PAT|RTC|ROR|712|KTR|MUT|DEED|SUR|TAX|DIS|SET|EC|ORD)-[0-9]{4}-[0-9]{3,8})\b"),
    ),
    (
        "measurements",
        "land_extent",
        re.compile(
            rf"(?<![0-9/])([0-9]{{1,6}}(?:\.[0-9]{{1,4}})?)\s*({EXTENT_UNIT_PATTERN})(?![A-Za-z])",
            re.IGNORECASE,
        ),
    ),
    (
        "document",
        "document_date",
        re.compile(r"\b(\d{4}[/\-\.]\d{1,2}[/\-\.]\d{1,2}|\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4})\b"),
    ),
    (
        "revenue",
        "assessment_year",
        re.compile(r"(?:year|period|वर्ष|பருவம்|ವರ್ಷ|సంవత్సరం|বছর)\s*[:#\-]?\s*((?:19|20)\d{2}\s*[-–/]\s*(?:\d{2}|\d{4}))", re.IGNORECASE),
    ),
    (
        "revenue",
        "receipt_number",
        re.compile(r"(?:receipt|challan|रसीद|ரசீது|ರಸೀದಿ|రసీదు|রসিদ)\s*(?:no\.?|number|#)?\s*[:#\-]?\s*([A-Z0-9\-/]{3,20})", re.IGNORECASE),
    ),
    (
        "revenue",
        "tax_amount",
        re.compile(r"(?:rs\.?|inr|₹)\s*([0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)", re.IGNORECASE),
    ),
    (
        "location",
        "district",
        re.compile(
            r"(?:district|dist\.?|जिल्हा|जिला|மாவட்டம்|ಜಿಲ್ಲೆ|జిల్లా|জেলা)\s*[:#\-]?\s*([^\n|:,;()]{2,40})",
            re.IGNORECASE,
        ),
    ),
    (
        "location",
        "taluk",
        re.compile(
            r"(?:taluk|taluka|tehsil|तालुका|तहसील|வட்டம்|ತಾಲೂಕು)\s*[:#\-]?\s*([^\n|:,;()]{2,40})",
            re.IGNORECASE,
        ),
    ),
    (
        "location",
        "mandal",
        re.compile(r"(?:mandal|మండలం)\s*[:#\-]?\s*([^\n|:,;()]{2,40})", re.IGNORECASE),
    ),
    (
        "location",
        "hobli",
        re.compile(r"(?:hobli|ಹೋಬಳಿ)\s*[:#\-]?\s*([^\n|:,;()]{2,40})", re.IGNORECASE),
    ),
    (
        "location",
        "village",
        re.compile(
            r"(?:village|गाव|गांव|கிராமம்|ಗ್ರಾಮ|గ్రామం)\s*[:#\-]?\s*([^\n|:,;()]{2,40})",
            re.IGNORECASE,
        ),
    ),
    (
        "location",
        "mouza",
        re.compile(r"(?:mouza|mauza|মৌজা)\s*[:#\-]?\s*([^\n|:,;()]{2,40})", re.IGNORECASE),
    ),
    (
        "location",
        "pin_code",
        re.compile(r"(?:pin(?:\s*code)?|postal(?:\s*code)?|पिन)\s*[:#\-]?\s*([1-9][0-9]{5})\b", re.IGNORECASE),
    ),
]

# State detection keywords (from text content only, never from filename/ID)
STATE_TEXT_CUES: dict[str, tuple[str, ...]] = {
    "Tamil Nadu": ("tamil nadu", "தமிழ்நாடு", "பட்டா", "சிட்டா", "chengalpattu", "tambaram", "thanjavur"),
    "Karnataka": ("karnataka", "ಕರ್ನಾಟಕ", "ಪಹಣಿ", "rtc - record of rights", "hobli", "ಹೋಬಳಿ"),
    "Maharashtra": ("maharashtra", "महाराष्ट्र", "7/12", "utara", "खातेदाराचे", "गांवाचा", "हवेली", "पुणे", "8a"),
    "Telangana": ("telangana", "తెలంగాణ", "ror 1-b", "pattadar passbook", "పట్టాధారు", "మండలం"),
    "West Bengal": ("west bengal", "পশ্চিমবঙ্গ", "ভূমি ও ভূমি সংস্কার", "khatian", "porcha", "খতিয়ান", "মৌজা"),
}
