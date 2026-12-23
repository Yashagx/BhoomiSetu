"""Phase 3A unit and real Tesseract OCR integration tests."""

from __future__ import annotations

import io
import os
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter

from adapters.providers.ocr.tesseract import OCRProviderError, TesseractOCRProvider
from core.contracts.ocr_output import (
    compute_cer,
    compute_config_fingerprint,
    compute_wer,
    evaluate_ocr_against_reference,
    normalize_ocr_text,
    summarize_word_confidences,
)
from pipelines.ocr.preprocessing import preprocess_image


def _make_text_png(text: str, size: tuple[int, int] = (900, 220)) -> Image.Image:
    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 44)
    except OSError:
        font = ImageFont.load_default()
    draw.text((40, 70), text, fill="black", font=font)
    return img


def _make_provider() -> TesseractOCRProvider:
    tessdata = str(Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tessdata")
    return TesseractOCRProvider(tessdata_dir=tessdata, timeout_seconds=30)


def test_normalize_ocr_text_preserves_identifiers() -> None:
    raw = "  Survey\tNo: 57/2AA\r\nArea:  २.५०\x07  O0 I1 \n"
    norm = normalize_ocr_text(raw)
    assert "57/2AA" in norm
    assert "2.50" in norm
    assert "O0 I1" in norm
    assert "\x07" not in norm
    assert "\r" not in norm


def test_confidence_summary_excludes_sentinels() -> None:
    words = [
        {"text": "A", "confidence": -1},
        {"text": "B", "confidence": 92.0},
        {"text": "C", "confidence": 70.0},
        {"text": "D", "confidence": 40.0},
    ]
    s = summarize_word_confidences(words, high_threshold=85.0, medium_threshold=60.0)
    assert s["valid_word_count"] == 3
    assert s["high_confidence_count"] == 1
    assert s["medium_confidence_count"] == 1
    assert s["low_confidence_count"] == 1
    assert s["average_confidence"] == pytest.approx((92 + 70 + 40) / 3, abs=0.05)


def test_config_fingerprint_sensitivity() -> None:
    a = compute_config_fingerprint(
        source_checksum="abc",
        document_version_id="v1",
        engine_name="tesseract",
        engine_version="5.4",
        language_configuration="eng",
        language_data_fingerprint="fp1",
        preprocessing_profile="standard",
        pdf_dpi=200,
    )
    b = compute_config_fingerprint(
        source_checksum="abc",
        document_version_id="v1",
        engine_name="tesseract",
        engine_version="5.4",
        language_configuration="tam+eng",
        language_data_fingerprint="fp1",
        preprocessing_profile="standard",
        pdf_dpi=200,
    )
    assert a != b


def test_cer_wer_evaluation_metrics() -> None:
    assert compute_cer("hello", "hello") == 0.0
    assert compute_wer("one two three", "one two four") == pytest.approx(1 / 3, abs=0.001)
    assert compute_cer("", "abc") is None
    assert compute_wer("", "abc") is None
    ev = evaluate_ocr_against_reference("Survey 57/2AA", "Survey 57/2AA")
    assert ev["exact_match"] is True
    assert ev["normalized_match"] is True


def test_preprocessing_profiles_and_coordinate_mapping() -> None:
    img = _make_text_png("PLOT 101")
    for prof in ("minimal", "standard", "scanned_enhanced"):
        res = preprocess_image(img, profile=prof)
        assert res.original_width == 900
        assert res.original_height == 220
        assert res.coordinate_mappable is True
        mapped = res.map_box_to_original(10, 10, 100, 40)
        assert mapped is not None
        ox, oy, ow, oh = mapped
        assert 0 <= ox <= 900 and 0 <= oy <= 220 and ow > 0 and oh > 0


def test_missing_binary_reports_unavailable_truthfully() -> None:
    p = TesseractOCRProvider(tesseract_cmd=r"C:\nonexistent\tesseract.exe")
    st = p.get_status()
    assert st["available"] is False
    assert st["is_mock"] is False
    assert st["error"] is not None


def test_real_tesseract_english_ocr_and_missing_language() -> None:
    provider = _make_provider()
    if not provider.is_available():
        pytest.skip("Tesseract not installed on this host")

    img = _make_text_png("BHOOMISETU LAND RECORD 57/2AA")
    page = provider.extract_page_image(img, page_number=1, lang_spec="eng", preprocessing_profile="standard")
    assert page.extraction_method == "tesseract_ocr"
    assert page.word_count >= 3
    assert "BHOOMISETU" in page.raw_text.upper() or "LAND" in page.raw_text.upper()
    assert all(w.normalized_bounding_box is not None for w in page.words if w.coordinate_mappable)

    with pytest.raises(OCRProviderError, match="not installed"):
        provider.validate_languages("zzz_fake_lang")


def test_real_tesseract_indic_languages_available() -> None:
    provider = _make_provider()
    if not provider.is_available():
        pytest.skip("Tesseract not installed on this host")
    langs = set(provider.get_available_languages())
    for required in ("eng", "tam", "kan", "mar", "tel", "ben"):
        assert required in langs, f"Missing required language pack: {required}"


def test_pdf_scanned_page_ocr_via_pypdfium2() -> None:
    provider = _make_provider()
    if not provider.is_available():
        pytest.skip("Tesseract not installed on this host")

    img = _make_text_png("HIGHWAY ACQUISITION NOTICE 2026")
    pdf_buf = io.BytesIO()
    img.save(pdf_buf, format="PDF")
    pages = provider.extract_document_bytes(
        pdf_buf.getvalue(),
        mime_type="application/pdf",
        lang_spec="eng",
        preprocessing_profile="minimal",
        max_pages=5,
    )
    assert len(pages) == 1
    assert pages[0].extraction_method == "tesseract_ocr"
    assert pages[0].word_count >= 2


def test_blank_pdf_returns_empty_warning() -> None:
    provider = _make_provider()
    if not provider.is_available():
        pytest.skip("Tesseract not installed on this host")
    w = PdfWriter()
    w.add_blank_page(width=300, height=200)
    buf = io.BytesIO()
    w.write(buf)
    pages = provider.extract_document_bytes(
        buf.getvalue(), mime_type="application/pdf", lang_spec="eng", preprocessing_profile="minimal"
    )
    assert len(pages) == 1
    assert pages[0].extraction_method == "tesseract_ocr"
    assert pages[0].word_count == 0
    assert any("zero recognized words" in msg.lower() for msg in pages[0].warnings)
