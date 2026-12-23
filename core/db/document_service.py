"""Phase 2A Validated Local Document Ingestion & Versioning Service."""

from __future__ import annotations

import hashlib
import io
import re
import uuid
from pathlib import Path
from threading import Lock
from typing import Any

import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adapters.domains.land_acquisition.preparation import ALLOWED_DOCUMENT_TYPES
from adapters.providers.storage.base import StorageProvider
from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError, get_case_or_404, record_audit_event, transition_case_status
from core.db.evidence_storage import store_evidence
from core.db.models.investigation import Document, DocumentVersion

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
}

# PDFium is process-global and not thread-safe. Never enable JS or forms.
_pdf_lock = Lock()


def render_page(data: bytes, page: int) -> bytes:
    with _pdf_lock:
        try:
            with pdfium.PdfDocument(data) as pdf:
                if not 1 <= page <= len(pdf):
                    raise CaseServiceError("Page unavailable.", 404)
                sheet = pdf[page - 1]
                scale = min(2, 1600 / max(sheet.get_size()))
                bitmap = sheet.render(scale=scale)
                out = io.BytesIO()
                bitmap.to_pil().save(out, format="PNG")
                return out.getvalue()
        except CaseServiceError:
            raise
        except Exception as exc:
            raise CaseServiceError("Cannot render this PDF.", 422) from exc


def validate_document_bytes(
    *,
    filename: str,
    raw_bytes: bytes,
    declared_content_type: str | None,
    settings: Settings,
) -> dict[str, Any]:
    """Validate file size, extension, magic-byte signature, image dimensions, or PDF structure."""
    if (
        not filename
        or len(filename) > 200
        or filename.strip() != filename
        or filename.startswith(".")
        or re.search(r'[<>:"|?*\x00-\x1f\x7f\u202a-\u202e]', filename)
        or re.match(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])\.", filename)
    ):
        raise CaseServiceError("Unsafe filename rejected.", status_code=422, error_code="UNSAFE_FILENAME")
    if "/" in filename or "\\" in filename or ".." in filename:
        raise CaseServiceError(
            "Directory traversal or path separator in filename rejected.",
            status_code=422,
            error_code="UNSAFE_FILENAME",
        )

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise CaseServiceError(
            f"Unsupported file extension '{ext or '(none)'}'. Allowed: .png, .jpg, .jpeg, .pdf.",
            status_code=422,
            error_code="UNSUPPORTED_FILE_TYPE",
        )

    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise CaseServiceError(
            "Empty files (0 bytes) are not permitted.", status_code=422, error_code="EMPTY_FILE"
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if size_bytes > max_bytes:
        raise CaseServiceError(
            f"File size ({size_bytes} bytes) exceeds configured limit of {settings.MAX_UPLOAD_SIZE_MB} MB.",
            status_code=422,
            error_code="FILE_TOO_LARGE",
        )

    expected_mime = ALLOWED_EXTENSIONS[ext]
    # Verify actual content signature (never trust client MIME alone)
    if expected_mime == "image/png" and not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise CaseServiceError(
            "File content does not match PNG signature.", status_code=422, error_code="SIGNATURE_MISMATCH"
        )
    elif expected_mime == "image/jpeg" and not raw_bytes.startswith(b"\xff\xd8\xff"):
        raise CaseServiceError(
            "File content does not match JPEG signature.", status_code=422, error_code="SIGNATURE_MISMATCH"
        )
    elif expected_mime == "application/pdf" and not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise CaseServiceError(
            "File content does not match PDF signature.", status_code=422, error_code="SIGNATURE_MISMATCH"
        )

    if not declared_content_type:
        raise CaseServiceError("File MIME type required.", 422)
    if declared_content_type:
        norm_decl = declared_content_type.split(";")[0].strip().lower()
        if norm_decl != expected_mime and not (expected_mime == "image/jpeg" and norm_decl == "image/jpg"):
            raise CaseServiceError(
                f"Declared MIME type '{norm_decl}' mismatches file format '{expected_mime}'.",
                status_code=422,
                error_code="MIME_MISMATCH",
            )

    width: int | None = None
    height: int | None = None
    page_count = 1

    if expected_mime in {"image/png", "image/jpeg"}:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                if (
                    max(img.size) > settings.MAX_IMAGE_DIMENSION_PX
                    or img.width * img.height > settings.MAX_IMAGE_PIXELS
                    or getattr(img, "is_animated", False)
                ):
                    raise CaseServiceError("Image too large or animated.", 422)
                img.verify()
            with Image.open(io.BytesIO(raw_bytes)) as img2:
                img2.load()
                width, height = img2.size
        except (
            Image.DecompressionBombError,
            UnidentifiedImageError,
            OSError,
            SyntaxError,
            ValueError,
            OverflowError,
        ) as exc:
            raise CaseServiceError(
                "Corrupted or unreadable image file.", status_code=422, error_code="CORRUPTED_IMAGE"
            ) from exc

        max_px = settings.MAX_IMAGE_DIMENSION_PX
        if width <= 0 or height <= 0 or width > max_px or height > max_px:
            raise CaseServiceError(
                f"Image dimensions ({width}x{height}) exceed allowed limit ({max_px}px).",
                status_code=422,
                error_code="IMAGE_DIMENSIONS_EXCEEDED",
            )
    else:
        try:
            reader = PdfReader(io.BytesIO(raw_bytes), strict=True)
            if reader.is_encrypted:
                raise CaseServiceError(
                    "Password-protected or encrypted PDFs are not supported in this phase.",
                    status_code=422,
                    error_code="ENCRYPTED_PDF",
                )
            page_count = len(reader.pages)
            if page_count < 1 or page_count > settings.MAX_PDF_PAGES:
                raise CaseServiceError(
                    f"PDF page count ({page_count}) must be between 1 and {settings.MAX_PDF_PAGES}.",
                    status_code=422,
                    error_code="PDF_PAGE_LIMIT",
                )
            for page in reader.pages:
                if min(page.mediabox.width, page.mediabox.height) <= 0:
                    raise ValueError
            render_page(raw_bytes, 1)
        except CaseServiceError:
            raise
        except Exception as exc:
            raise CaseServiceError(
                "Corrupted or unreadable PDF file.", status_code=422, error_code="INVALID_PDF"
            ) from exc

    return {
        "safe_filename": filename,
        "extension": ext,
        "mime_type": expected_mime,
        "file_size_bytes": size_bytes,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "image_width": width,
        "image_height": height,
        "page_count": page_count,
    }


def upload_case_document(
    session: Session,
    *,
    case_id: uuid.UUID,
    filename: str,
    raw_bytes: bytes,
    declared_content_type: str | None,
    document_type: str,
    primary_language: str | None,
    issuing_authority: str | None,
    notes: str | None,
    settings: Settings,
    storage: StorageProvider,
    request_id: str | None = None,
) -> tuple[Document, DocumentVersion]:
    case = get_case_or_404(session, case_id)
    if case.status == "ARCHIVED":
        raise CaseServiceError(
            "Cannot upload documents to an archived case.", status_code=409, error_code="CASE_ARCHIVED"
        )
    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise CaseServiceError(
            f"Unsupported document_type: {document_type}", status_code=422, error_code="INVALID_DOCUMENT_TYPE"
        )

    meta = validate_document_bytes(
        filename=filename,
        raw_bytes=raw_bytes,
        declared_content_type=declared_content_type,
        settings=settings,
    )

    # Duplicate check strictly scoped to this case (never discloses cross-case existence)
    dup = session.execute(
        select(DocumentVersion.id).where(
            DocumentVersion.investigation_case_id == case.id,
            DocumentVersion.checksum_sha256 == meta["sha256"],
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise CaseServiceError(
            "An identical document (matching SHA-256 checksum) already exists in this investigation.",
            status_code=409,
            error_code="DUPLICATE_DOCUMENT",
        )

    doc_count = session.execute(
        select(func.count(Document.id)).where(
            Document.investigation_case_id == case.id, Document.archived_at.is_(None)
        )
    ).scalar_one()
    if doc_count >= settings.MAX_DOCUMENTS_PER_CASE:
        raise CaseServiceError(
            f"Case document limit ({settings.MAX_DOCUMENTS_PER_CASE}) reached.",
            status_code=409,
            error_code="CASE_DOCUMENT_LIMIT",
        )

    doc_id = uuid.uuid4()
    storage_key = f"cases/{case.id}/docs/{doc_id}/v1/{uuid.uuid4().hex}{meta['extension']}"
    store_evidence(session, storage, storage_key, raw_bytes, meta["mime_type"])

    try:
        doc = Document(
            id=doc_id,
            investigation_case_id=case.id,
            document_type=document_type,
            classification_status="user_supplied",
            original_filename=meta["safe_filename"],
            source_category="user_upload",
            issuing_authority=issuing_authority.strip() if issuing_authority else None,
            primary_language=primary_language.strip() if primary_language else None,
            jurisdiction=case.jurisdiction,
            processing_status="VALIDATED",
            current_version_number=1,
            notes=notes.strip() if notes else None,
        )
        session.add(doc)
        session.flush()

        ver = DocumentVersion(
            document_id=doc.id,
            investigation_case_id=case.id,
            version_number=1,
            storage_provider=storage.provider_id,
            storage_key=storage_key,
            checksum_sha256=meta["sha256"],
            mime_type=meta["mime_type"],
            file_size_bytes=meta["file_size_bytes"],
            page_count=meta["page_count"],
            preprocessing_metadata={
                "filename": filename,
                "image_width": meta["image_width"],
                "image_height": meta["image_height"],
                "validation_status": "VALIDATED",
            },
        )
        session.add(ver)

        if case.status == "DRAFT":
            transition_case_status(
                session,
                case_id=case.id,
                target_status="COLLECTING_DOCUMENTS",
                expected_version=case.version,
                request_id=request_id,
            )
        else:
            case.version += 1

        record_audit_event(
            session,
            case_id=case.id,
            event_type="document_uploaded",
            resource_type="document",
            resource_id=str(doc.id),
            action="upload",
            request_id=request_id,
            metadata={
                "document_type": document_type,
                "mime_type": meta["mime_type"],
                "file_size_bytes": meta["file_size_bytes"],
                "sha256": meta["sha256"],
                "version_number": 1,
            },
        )
        session.flush()
    except IntegrityError as exc:
        raise CaseServiceError(
            "Duplicate or conflicting document upload.", status_code=409, error_code="DUPLICATE_DOCUMENT"
        ) from exc

    return doc, ver


def upload_new_document_version(
    session: Session,
    *,
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    reason: str | None = None,
    filename: str,
    raw_bytes: bytes,
    declared_content_type: str | None,
    settings: Settings,
    storage: StorageProvider,
    request_id: str | None = None,
) -> tuple[Document, DocumentVersion]:
    case = get_case_or_404(session, case_id)
    if case.status == "ARCHIVED":
        raise CaseServiceError(
            "Cannot upload document versions to an archived case.",
            status_code=409,
            error_code="CASE_ARCHIVED",
        )
    doc = session.execute(
        select(Document).where(Document.id == document_id, Document.investigation_case_id == case.id)
    ).scalar_one_or_none()
    if doc is None:
        raise CaseServiceError(
            "Document not found in this investigation case.", status_code=404, error_code="DOCUMENT_NOT_FOUND"
        )

    meta = validate_document_bytes(
        filename=filename,
        raw_bytes=raw_bytes,
        declared_content_type=declared_content_type,
        settings=settings,
    )
    dup = session.execute(
        select(DocumentVersion.id).where(
            DocumentVersion.investigation_case_id == case.id,
            DocumentVersion.checksum_sha256 == meta["sha256"],
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise CaseServiceError(
            "An identical document version (matching SHA-256 checksum) already exists in this investigation.",
            status_code=409,
            error_code="DUPLICATE_DOCUMENT",
        )

    if doc.archived_at:
        raise CaseServiceError("Restore the document before adding a version.", 409)
    next_ver = doc.current_version_number + 1
    doc.revision += 1
    doc.review_status = "PENDING"
    storage_key = f"cases/{case.id}/docs/{doc.id}/v{next_ver}/{uuid.uuid4().hex}{meta['extension']}"
    store_evidence(session, storage, storage_key, raw_bytes, meta["mime_type"])

    try:
        ver = DocumentVersion(
            document_id=doc.id,
            investigation_case_id=case.id,
            version_number=next_ver,
            replacement_reason=reason,
            storage_provider=storage.provider_id,
            storage_key=storage_key,
            checksum_sha256=meta["sha256"],
            mime_type=meta["mime_type"],
            file_size_bytes=meta["file_size_bytes"],
            page_count=meta["page_count"],
            preprocessing_metadata={
                "filename": filename,
                "image_width": meta["image_width"],
                "image_height": meta["image_height"],
                "validation_status": "VALIDATED",
            },
        )
        session.add(ver)
        case.version += 1
        doc.current_version_number = next_ver
        doc.original_filename = meta["safe_filename"]
        doc.processing_status = "VALIDATED"

        record_audit_event(
            session,
            case_id=case.id,
            event_type="document_version_added",
            resource_type="document",
            resource_id=str(doc.id),
            action="add_version",
            request_id=request_id,
            metadata={
                "version_number": next_ver,
                "sha256": meta["sha256"],
                "file_size_bytes": meta["file_size_bytes"],
            },
        )
        session.flush()
    except IntegrityError as exc:
        raise CaseServiceError(
            "Conflicting document version.", status_code=409, error_code="DUPLICATE_DOCUMENT"
        ) from exc

    return doc, ver


def list_case_documents(
    session: Session, case_id: uuid.UUID
) -> list[tuple[Document, DocumentVersion | None]]:
    get_case_or_404(session, case_id)
    docs = list(
        session.execute(
            select(Document)
            .where(Document.investigation_case_id == case_id)
            .order_by(Document.created_at.desc())
        ).scalars()
    )
    results: list[tuple[Document, DocumentVersion | None]] = []
    for d in docs:
        ver = session.execute(
            select(DocumentVersion).where(
                DocumentVersion.document_id == d.id,
                DocumentVersion.version_number == d.current_version_number,
            )
        ).scalar_one_or_none()
        results.append((d, ver))
    return results


def get_case_document_detail(
    session: Session, case_id: uuid.UUID, document_id: uuid.UUID
) -> tuple[Document, list[DocumentVersion]]:
    get_case_or_404(session, case_id)
    doc = session.execute(
        select(Document).where(Document.id == document_id, Document.investigation_case_id == case_id)
    ).scalar_one_or_none()
    if doc is None:
        raise CaseServiceError(
            "Document not found in this investigation case.", status_code=404, error_code="DOCUMENT_NOT_FOUND"
        )
    versions = list(
        session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == doc.id, DocumentVersion.investigation_case_id == case_id)
            .order_by(DocumentVersion.version_number.desc())
        ).scalars()
    )
    return doc, versions


def get_document_preview_bytes(
    session: Session,
    *,
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    storage: StorageProvider,
    version_number: int | None = None,
) -> tuple[bytes, str, str]:
    doc, versions = get_case_document_detail(session, case_id, document_id)
    target_num = version_number or doc.current_version_number
    ver = next((v for v in versions if v.version_number == target_num), None)
    if ver is None:
        raise CaseServiceError("Document version not found.", status_code=404, error_code="VERSION_NOT_FOUND")
    raw = storage.get_bytes(ver.storage_key)
    if hashlib.sha256(raw).hexdigest() != ver.checksum_sha256:
        raise CaseServiceError("Stored checksum differs. Preview blocked.", 409)
    return raw, ver.mime_type, ver.preprocessing_metadata.get("filename", doc.original_filename)
