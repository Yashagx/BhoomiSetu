"""Real local Tesseract OCR provider with multilingual support, PDF handling, and word bounding boxes."""

from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
import pytesseract
from PIL import Image
from pypdf import PdfReader
from pytesseract import Output

from adapters.providers.ocr.base import OCRProvider
from core.contracts.ocr_output import (
    LANGUAGE_LABELS,
    NormalizedBox,
    OCRPageOutput,
    OCRWordResult,
    PixelBox,
    normalize_ocr_text,
    summarize_word_confidences,
)
from core.contracts.providers import OCRPageResult, OCRRequest, OCRResponse
from pipelines.ocr.preprocessing import preprocess_image

REQUIRED_PHASE3A_LANGS: tuple[str, ...] = ("eng", "tam", "kan", "mar", "tel", "ben")


class OCRProviderError(RuntimeError):
    """Raised when the local OCR engine or requested language pack is unavailable or fails."""


def discover_tesseract_binary(explicit_cmd: str | None = None) -> Path | None:
    if explicit_cmd:
        p = Path(explicit_cmd)
        return p if p.is_file() else None
    found = shutil.which("tesseract")
    if found:
        return Path(found)
    candidates = [
        Path(os.environ.get("BHOOMISETU_HOME", r"D:\BhoomiSetu")) / "Runtime" / "Tesseract" / "tesseract.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tesseract.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]
    for c in candidates:
        if c and c.is_file():
            return c
    return None


def discover_tessdata_dir(binary_path: Path | None, explicit_dir: str | None = None) -> Path | None:
    if explicit_dir:
        p = Path(explicit_dir)
        if p.is_dir():
            return p
    env_dir = os.environ.get("TESSDATA_PREFIX")
    if env_dir and Path(env_dir).is_dir():
        return Path(env_dir)
    if binary_path:
        sibling = binary_path.parent / "tessdata"
        if sibling.is_dir():
            return sibling
    return None


class TesseractOCRProvider(OCRProvider):
    provider_id = "tesseract"

    def __init__(
        self,
        *,
        tesseract_cmd: str | None = None,
        tessdata_dir: str | None = None,
        timeout_seconds: int = 60,
        pdf_dpi: int = 200,
        confidence_high: float = 85.0,
        confidence_medium: float = 60.0,
    ) -> None:
        self.binary_path = discover_tesseract_binary(tesseract_cmd)
        self.tessdata_dir = discover_tessdata_dir(self.binary_path, tessdata_dir)
        self.timeout_seconds = timeout_seconds
        self.pdf_dpi = pdf_dpi
        self.confidence_high = confidence_high
        self.confidence_medium = confidence_medium

        if self.binary_path:
            pytesseract.pytesseract.tesseract_cmd = str(self.binary_path)

    def _run_cmd(self, args: list[str], timeout: int = 10) -> subprocess.CompletedProcess[str]:
        if not self.binary_path:
            raise OCRProviderError("Tesseract OCR binary not found on this machine.")
        env = os.environ.copy()
        if self.tessdata_dir:
            env["TESSDATA_PREFIX"] = str(self.tessdata_dir)
        return subprocess.run(
            [str(self.binary_path), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )

    def is_available(self) -> bool:
        return self.binary_path is not None and self.binary_path.is_file()

    def get_version(self) -> str | None:
        if not self.is_available():
            return None
        try:
            proc = self._run_cmd(["--version"], timeout=5)
            first = (proc.stdout or proc.stderr or "").splitlines()
            return first[0].strip() if first else None
        except (OSError, subprocess.SubprocessError):
            return None

    def get_available_languages(self) -> list[str]:
        if not self.is_available():
            return []
        try:
            proc = self._run_cmd(["--list-langs"], timeout=5)
            lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
            langs = [ln for ln in lines if not ln.lower().startswith("list of available languages")]
            return sorted(set(langs))
        except (OSError, subprocess.SubprocessError):
            return []

    def language_data_fingerprint(self, lang_spec: str) -> str | None:
        if not self.tessdata_dir:
            return None
        parts = [p.strip() for p in lang_spec.split("+") if p.strip()]
        h = hashlib.sha256()
        for part in sorted(parts):
            td = self.tessdata_dir / f"{part}.traineddata"
            if td.is_file():
                stat = td.stat()
                h.update(f"{part}:{stat.st_size}:{int(stat.st_mtime)}".encode())
            else:
                h.update(f"{part}:missing".encode())
        return h.hexdigest()[:24]

    def get_status(self) -> dict[str, Any]:
        available = self.is_available()
        version = self.get_version() if available else None
        langs = self.get_available_languages() if available else []
        missing_required = [lang for lang in REQUIRED_PHASE3A_LANGS if lang not in langs]
        return {
            "provider_id": self.provider_id,
            "available": available,
            "is_mock": False,
            "engine_name": "tesseract",
            "engine_version": version,
            "binary_configured": bool(self.binary_path),
            "tessdata_configured": bool(self.tessdata_dir),
            "available_languages": [
                {"code": code, "label": LANGUAGE_LABELS.get(code, code)} for code in langs
            ],
            "available_language_codes": langs,
            "missing_required_languages": missing_required,
            "error": None if available else "Tesseract OCR executable is not installed or not discovered.",
        }

    def validate_languages(self, lang_spec: str) -> list[str]:
        if not self.is_available():
            raise OCRProviderError("Tesseract OCR is not installed or unavailable on this system.")
        requested = [p.strip() for p in lang_spec.split("+") if p.strip()]
        if not requested:
            raise OCRProviderError("At least one OCR language code must be specified.")
        available = set(self.get_available_languages())
        missing = [lang for lang in requested if lang not in available]
        if missing:
            raise OCRProviderError(
                f"Requested OCR language pack(s) not installed: {', '.join(missing)}. "
                f"Available: {', '.join(sorted(available)) or 'none'}."
            )
        return requested

    def extract_page_image(
        self,
        pil_image: Image.Image,
        *,
        page_number: int,
        lang_spec: str,
        preprocessing_profile: str = "standard",
        max_dimension_px: int = 4200,
    ) -> OCRPageOutput:
        requested = self.validate_languages(lang_spec)
        t0 = time.perf_counter()
        prep = preprocess_image(pil_image, profile=preprocessing_profile, max_dimension_px=max_dimension_px)

        old_prefix = os.environ.get("TESSDATA_PREFIX")
        if self.tessdata_dir:
            os.environ["TESSDATA_PREFIX"] = str(self.tessdata_dir)
        try:
            config = "--oem 3 --psm 3"
            data = pytesseract.image_to_data(
                prep.image,
                lang="+".join(requested),
                config=config,
                output_type=Output.DICT,
                timeout=self.timeout_seconds,
            )
        except pytesseract.TesseractError as exc:
            raise OCRProviderError(f"Tesseract failed on page {page_number}: {exc}") from exc
        except RuntimeError as exc:
            raise OCRProviderError(f"Tesseract timed out or failed on page {page_number}: {exc}") from exc
        finally:
            if self.tessdata_dir:
                if old_prefix is None:
                    os.environ.pop("TESSDATA_PREFIX", None)
                else:
                    os.environ["TESSDATA_PREFIX"] = old_prefix

        n_items = len(data.get("text", []))
        words: list[OCRWordResult] = []
        lines_grouped: dict[tuple[int, int, int], list[str]] = {}
        word_idx = 0

        for i in range(n_items):
            txt = (data["text"][i] or "").strip()
            if not txt:
                continue
            try:
                conf_raw = float(data["conf"][i])
            except (ValueError, TypeError):
                conf_raw = -1.0
            conf = round(conf_raw, 2) if conf_raw >= 0 else None

            left = int(data["left"][i])
            top = int(data["top"][i])
            width = int(data["width"][i])
            height = int(data["height"][i])
            blk = int(data["block_num"][i])
            par = int(data["par_num"][i])
            ln = int(data["line_num"][i])

            mapped = prep.map_box_to_original(left, top, width, height)
            norm_box = None
            orig_box = None
            mappable = False
            if mapped is not None and prep.original_width > 0 and prep.original_height > 0:
                ox, oy, ow, oh = mapped
                orig_box = PixelBox(x=ox, y=oy, width=ow, height=oh)
                norm_box = NormalizedBox(
                    x=max(0.0, min(1.0, ox / prep.original_width)),
                    y=max(0.0, min(1.0, oy / prep.original_height)),
                    width=max(0.0, min(1.0, ow / prep.original_width)),
                    height=max(0.0, min(1.0, oh / prep.original_height)),
                )
                mappable = True

            word_idx += 1
            words.append(
                OCRWordResult(
                    word_identifier=f"p{page_number}-w{word_idx}",
                    text=txt,
                    confidence=conf,
                    page_number=page_number,
                    block_number=blk,
                    paragraph_number=par,
                    line_number=ln,
                    normalized_bounding_box=norm_box,
                    original_coordinate_reference=orig_box,
                    coordinate_mappable=mappable,
                )
            )
            lines_grouped.setdefault((blk, par, ln), []).append(txt)

        raw_lines = [" ".join(tokens) for _key, tokens in sorted(lines_grouped.items())]
        raw_text = "\n".join(raw_lines)
        norm_text = normalize_ocr_text(raw_text)
        summary = summarize_word_confidences(
            [w.model_dump() for w in words],
            high_threshold=self.confidence_high,
            medium_threshold=self.confidence_medium,
        )
        warnings: list[str] = []
        if not words:
            warnings.append("Page produced zero recognized words (empty, blank, or unreadable).")
        elif summary["low_confidence_count"] > 0:
            warnings.append(f"{summary['low_confidence_count']} low-confidence word(s) flagged for review.")

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        return OCRPageOutput(
            page_number=page_number,
            original_width=prep.original_width,
            original_height=prep.original_height,
            processed_width=prep.processed_width,
            processed_height=prep.processed_height,
            raw_text=raw_text,
            normalized_text=norm_text,
            extraction_method="tesseract_ocr",
            language_hints=requested,
            confidence_summary=summary,
            word_count=len(words),
            words=words,
            processing_duration_ms=duration_ms,
            transformation_metadata=prep.to_metadata(),
            warnings=warnings,
        )

    def extract_document_bytes(
        self,
        raw_bytes: bytes,
        *,
        mime_type: str,
        lang_spec: str,
        preprocessing_profile: str = "standard",
        max_pages: int = 25,
    ) -> list[OCRPageOutput]:
        """Extract text from PNG, JPEG, or PDF (detecting embedded text per PDF page)."""
        if mime_type in {"image/png", "image/jpeg"}:
            with Image.open(io.BytesIO(raw_bytes)) as im:
                return [
                    self.extract_page_image(
                        im,
                        page_number=1,
                        lang_spec=lang_spec,
                        preprocessing_profile=preprocessing_profile,
                    )
                ]

        if mime_type == "application/pdf":
            reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
            total_pages = min(len(reader.pages), max_pages)
            if total_pages == 0:
                raise OCRProviderError("PDF contains zero pages.")
            pdf_doc = pdfium.PdfDocument(raw_bytes)
            pages_out: list[OCRPageOutput] = []
            try:
                scale = self.pdf_dpi / 72.0
                for idx in range(total_pages):
                    p_num = idx + 1
                    t0 = time.perf_counter()
                    embedded = (reader.pages[idx].extract_text() or "").strip()
                    # Treat page as having usable embedded text if >= 25 non-whitespace chars
                    if len("".join(embedded.split())) >= 25:
                        page_obj = pdf_doc[idx]
                        pw, ph = page_obj.get_size()
                        tokens = embedded.split()
                        words = [
                            OCRWordResult(
                                word_identifier=f"p{p_num}-e{wi + 1}",
                                text=tok,
                                confidence=None,
                                page_number=p_num,
                                block_number=1,
                                paragraph_number=1,
                                line_number=1,
                                normalized_bounding_box=None,
                                original_coordinate_reference=None,
                                coordinate_mappable=False,
                            )
                            for wi, tok in enumerate(tokens)
                        ]
                        pages_out.append(
                            OCRPageOutput(
                                page_number=p_num,
                                original_width=round(pw * scale),
                                original_height=round(ph * scale),
                                processed_width=round(pw * scale),
                                processed_height=round(ph * scale),
                                raw_text=embedded,
                                normalized_text=normalize_ocr_text(embedded),
                                extraction_method="embedded_pdf_text",
                                language_hints=[p.strip() for p in lang_spec.split("+") if p.strip()],
                                confidence_summary={
                                    "average_confidence": None,
                                    "valid_word_count": 0,
                                    "total_word_count": len(words),
                                    "high_confidence_count": 0,
                                    "medium_confidence_count": 0,
                                    "low_confidence_count": 0,
                                    "low_confidence_ratio": 0.0,
                                    "note": "Embedded selectable PDF text extracted directly (not OCR).",
                                },
                                word_count=len(words),
                                words=words,
                                processing_duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                                transformation_metadata={"profile": "embedded_text_direct", "pdf_dpi": self.pdf_dpi},
                                warnings=["Embedded PDF text extracted directly; word bounding boxes unavailable."],
                            )
                        )
                    else:
                        bitmap = pdf_doc[idx].render(scale=scale)
                        pil_img = bitmap.to_pil()
                        pages_out.append(
                            self.extract_page_image(
                                pil_img,
                                page_number=p_num,
                                lang_spec=lang_spec,
                                preprocessing_profile=preprocessing_profile,
                            )
                        )
            finally:
                pdf_doc.close()
            return pages_out

        raise OCRProviderError(f"Unsupported MIME type for OCR: {mime_type}")

    def extract(self, request: OCRRequest) -> OCRResponse:
        t0 = time.perf_counter()
        lang_spec = "+".join(request.language_hints) if request.language_hints else "eng"
        src = Path(request.source_reference)
        if not src.is_file():
            return OCRResponse(
                provider_id=self.provider_id,
                is_mock=False,
                document_id=request.document_id,
                error=f"Source file not found: {src.name}",
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        mime = "application/pdf" if src.suffix.lower() == ".pdf" else "image/jpeg" if src.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
        pages = self.extract_document_bytes(
            src.read_bytes(),
            mime_type=mime,
            lang_spec=lang_spec,
            preprocessing_profile="standard",
            max_pages=request.max_pages,
        )
        all_words = [w.model_dump() for p in pages for w in p.words]
        summary = summarize_word_confidences(all_words, high_threshold=self.confidence_high, medium_threshold=self.confidence_medium)
        avg = summary["average_confidence"]
        return OCRResponse(
            provider_id=self.provider_id,
            is_mock=False,
            document_id=request.document_id,
            pages=[
                OCRPageResult(
                    page_number=p.page_number,
                    text=p.raw_text,
                    language=lang_spec,
                    confidence=(p.confidence_summary.get("average_confidence") / 100.0)
                    if p.confidence_summary.get("average_confidence") is not None
                    else None,
                    bounding_regions=[],
                    warnings=p.warnings,
                )
                for p in pages
            ],
            detected_languages=lang_spec.split("+"),
            overall_confidence=(avg / 100.0) if avg is not None else None,
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            warnings=[w for p in pages for w in p.warnings],
        )
