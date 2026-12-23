"""Bounded, case-scoped evidence collection and investigator review."""

import hashlib
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID

from app.api.v1.cases import _handle_service_exc, _to_doc_out, _to_version_out, _transaction
from app.configuration.dependencies import get_settings
from app.schemas.cases import DocumentOut, Input
from fastapi import APIRouter, Depends, Query, UploadFile
from pydantic import Field, model_validator
from sqlalchemy import func, or_, select, text

from adapters.domains.land_acquisition.preparation import ALLOWED_DOCUMENT_TYPES
from core.configuration.settings import Settings
from core.contracts.ocr_input import OCRInput
from core.db.case_service import CaseServiceError, get_case_or_404, record_audit_event
from core.db.document_service import get_case_document_detail, upload_case_document
from core.db.evidence_storage import inspect_file
from core.db.models import (
    Document,
    DocumentPage,
    DocumentVersion,
    EvidenceReferenceRecord,
    HumanObservation,
    InvestigationCase,
    UploadBatch,
)

router = APIRouter(prefix="/api/v1", tags=["document management"])
Config = Annotated[Settings, Depends(get_settings)]
C = "/cases/{case_id}"
D = C + "/documents/{document_id}"
B = C + "/batches"
Review = Literal["PENDING", "IN_REVIEW", "REVIEWED"]
Terminal = {"COMPLETED", "DUPLICATE", "CANCELLED", "REJECTED", "FAILED"}


def require(condition, reason, status=422):
    if not condition:
        raise CaseServiceError(reason, status)


@contextmanager
def scope(cfg, case_id=None, write=False, files=False):
    try:
        with _transaction(cfg, writing=write, files=files) as (s, store):
            case = get_case_or_404(s, case_id) if case_id else None
            if write and case:
                require(case.status != "ARCHIVED", "Restore the investigation first.", 409)
            yield s, case, store
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


def audit(s, case, event, obj, kind="document", **meta):
    record_audit_event(
        s,
        case_id=case.id,
        event_type=event,
        resource_type=kind,
        resource_id=str(obj.id),
        action=event,
        metadata=meta,
    )


class Item(Input):
    id: UUID
    name: str = Field(min_length=1, max_length=200, pattern=r'^[^/\\<>:"|?*\x00-\x1f\x7f\u202a-\u202e]+$')
    category: str
    size: int = Field(ge=0)
    checksum: str = Field(pattern="^[a-f0-9]{64}$")


class Manifest(Input):
    id: UUID
    items: list[Item] = Field(min_length=1, max_length=200)


def batch_data(b):
    counts = Counter(i["status"] for i in b.items)
    return {
        "id": b.id,
        "items": b.items,
        "counts": dict(counts),
        "finished": set(counts) <= Terminal,
        "created_at": b.created_at,
    }


def batch_row(s, case, batch_id):
    row = s.get(UploadBatch, batch_id)
    require(row and row.investigation_case_id == case.id, "Batch not found.", 404)
    return row


def change(s, case, b, item, state, message="", **extra):
    updated = {**item, "status": state, "reason": message, **extra}
    if item != updated:
        b.items = [updated if i["id"] == item["id"] else i for i in b.items]
        summary = batch_data(b)
        if summary["finished"]:
            audit(s, case, "batch_finished", b, "upload_batch", counts=summary["counts"])
    return updated


@router.get(B)
def batches(case_id: UUID, cfg: Config, limit: int = Query(10, ge=1, le=50)):
    with scope(cfg, case_id) as (s, case, _):
        active = s.scalar(
            select(func.count(Document.id)).where(
                Document.investigation_case_id == case.id, Document.archived_at.is_(None)
            )
        )
        rows = s.scalars(
            select(UploadBatch)
            .where(UploadBatch.investigation_case_id == case.id)
            .order_by(UploadBatch.created_at.desc())
            .limit(limit)
        )
        return {
            "remaining": max(0, cfg.MAX_DOCUMENTS_PER_CASE - active),
            "limit": cfg.MAX_DOCUMENTS_PER_CASE,
            "max_bytes": cfg.MAX_UPLOAD_SIZE_MB * 1024**2,
            "batches": [batch_data(b) for b in rows],
        }


@router.post(B)
def register(case_id: UUID, body: Manifest, cfg: Config):
    with scope(cfg, case_id, True) as (s, case, _):
        s.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k,1))"), {"k": str(body.id)})
        row = s.get(UploadBatch, body.id)
        fingerprint = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        if row:
            require(
                row.investigation_case_id == case.id and row.request_digest == fingerprint,
                "Conflicting batch key.",
                409,
            )
            return batch_data(row)
        require(len({i.id for i in body.items}) == len(body.items), "Repeated item key.")
        require(
            all(
                i.category in ALLOWED_DOCUMENT_TYPES and ".." not in i.name and not i.name.startswith(".")
                for i in body.items
            ),
            "Invalid category or filename.",
        )
        row = UploadBatch(
            id=body.id,
            investigation_case_id=case.id,
            request_digest=fingerprint,
            items=[dict(i.model_dump(mode="json"), status="QUEUED", reason="") for i in body.items],
        )
        s.add(row)
        s.flush()
        return batch_data(row)


@router.get(B + "/{batch_id}")
def status(case_id: UUID, batch_id: UUID, cfg: Config):
    with scope(cfg, case_id) as (s, case, _):
        return batch_data(batch_row(s, case, batch_id))


@router.post(B + "/{batch_id}/cancel")
def cancel(case_id: UUID, batch_id: UUID, cfg: Config, item_id: UUID | None = None):
    with scope(cfg, case_id, True) as (s, case, _):
        b = batch_row(s, case, batch_id)
        for item in b.items:
            if item["status"] == "QUEUED" and (not item_id or str(item_id) == item["id"]):
                change(s, case, b, item, "CANCELLED")
        return batch_data(b)


@router.post(B + "/{batch_id}/items/{item_id}", summary="Upload or retry one item with the same bytes")
def submit(case_id: UUID, batch_id: UUID, item_id: UUID, file: UploadFile, cfg: Config):
    with scope(cfg, case_id, True, True) as (s, case, store):
        b = batch_row(s, case, batch_id)
        i = next((v for v in b.items if v["id"] == str(item_id)), None)
        require(i, "Unknown batch item.", 404)
        if i["status"] not in ("QUEUED", "FAILED"):
            return i
        raw = file.file.read(cfg.MAX_UPLOAD_SIZE_MB * 1024**2 + 1)
        if len(raw) > cfg.MAX_UPLOAD_SIZE_MB * 1024**2:
            return change(s, case, b, i, "REJECTED", "File exceeds the size limit.")
        require(
            file.filename == i["name"]
            and len(raw) == i["size"]
            and hashlib.sha256(raw).hexdigest() == i["checksum"],
            "Reselect the original file for this item.",
            409,
        )
        published = s.info["stored_keys"]
        before = len(published)
        try:
            with s.begin_nested():
                doc, ver = upload_case_document(
                    s,
                    case_id=case_id,
                    filename=file.filename,
                    raw_bytes=raw,
                    declared_content_type=file.content_type,
                    document_type=i["category"],
                    primary_language=None,
                    issuing_authority=None,
                    notes=None,
                    settings=cfg,
                    storage=store,
                )
        except CaseServiceError as exc:
            if len(published) != before:
                raise  # outer rollback must settle any published bytes
            state = (
                "DUPLICATE"
                if exc.error_code == "DUPLICATE_DOCUMENT"
                else "FAILED"
                if exc.status_code == 409
                else "REJECTED"
            )
            return change(s, case, b, i, state, exc.message)
        except OSError:
            if len(published) != before:
                raise
            return change(s, case, b, i, "FAILED", "Storage unavailable. Retry after recovery.")
        return change(s, case, b, i, "COMPLETED", document_id=str(doc.id), version_id=str(ver.id))


class LibraryRow(DocumentOut):
    case_number: str
    state: str | None
    synthetic: bool
    case_archived: bool


@router.get("/documents")
def library(
    cfg: Config,
    case_id: UUID | None = None,
    search: str = "",
    case_number: str = "",
    state: str = "",
    category: str = "",
    group: str = "",
    mime: str = "",
    uploaded: date | None = None,
    review: str = "",
    integrity: str = "",
    archived: bool = False,
    sort: Literal["newest", "oldest", "filename"] = "newest",
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=200),
):
    with scope(cfg, case_id) as (s, case, _):
        doc, ver, inv = Document, DocumentVersion, InvestigationCase
        stmt = (
            select(doc, ver, inv)
            .join_from(
                doc, ver, (ver.document_id == doc.id) & (ver.version_number == doc.current_version_number)
            )
            .join_from(doc, inv, inv.id == doc.investigation_case_id)
        )
        stmt = stmt.where(inv.id == case.id if case else inv.is_synthetic_sandbox.is_(False))
        if not archived:
            stmt = stmt.where(doc.archived_at.is_(None), inv.status != "ARCHIVED" if not case else True)
        if search:
            stmt = stmt.where(
                or_(
                    doc.original_filename.icontains(search, autoescape=True),
                    inv.title.icontains(search, autoescape=True),
                )
            )
        for value, column in [(case_number, inv.case_number), (state, inv.state), (group, doc.group_name)]:
            if value:
                stmt = stmt.where(column.icontains(value, autoescape=True))
        for value, column in [
            (category, doc.document_type),
            (mime, ver.mime_type),
            (review, doc.review_status),
            (integrity, ver.integrity_status),
        ]:
            if value:
                stmt = stmt.where(column == value)
        if uploaded:
            stmt = stmt.where(func.date(func.timezone("Asia/Kolkata", ver.created_at)) == uploaded)
        total = s.scalar(select(func.count()).select_from(stmt.subquery()))
        order = {
            "newest": ver.created_at.desc(),
            "oldest": ver.created_at,
            "filename": func.lower(doc.original_filename),
        }[sort]
        rows = s.execute(stmt.order_by(order, doc.id).limit(page_size).offset((page - 1) * page_size))
        return {
            "total": total,
            "items": [
                LibraryRow(
                    **_to_doc_out(d, v).model_dump(),
                    case_number=c.case_number,
                    state=c.state,
                    synthetic=c.is_synthetic_sandbox,
                    case_archived=c.status == "ARCHIVED",
                )
                for d, v, c in rows
            ],
        }


class Edit(Input):
    revision: int = Field(ge=1)
    action: Literal["archive", "restore", "edit"]
    reason: str | None = Field(None, min_length=3, max_length=500)
    group_name: str | None = Field(None, max_length=96)
    review_status: Review | None = None
    document_type: str | None = None
    language_hint: str | None = Field(None, max_length=16)


@router.patch(D)
def manage(case_id: UUID, document_id: UUID, body: Edit, cfg: Config) -> DocumentOut:
    with scope(cfg, case_id, True) as (s, case, _):
        d, versions = get_case_document_detail(s, case.id, document_id)
        require(body.revision == d.revision, "Version conflict. Reload the document.", 409)
        require(bool(d.archived_at) == (body.action == "restore"), "Unexpected archive state.", 409)
        if body.action == "restore":
            active = s.scalar(
                select(func.count(Document.id)).where(
                    Document.investigation_case_id == case.id, Document.archived_at.is_(None)
                )
            )
            require(active < cfg.MAX_DOCUMENTS_PER_CASE, "Active document limit reached.", 409)
            d.archived_at = d.archive_reason = None
        elif body.action == "archive":
            require(body.reason, "Supply an archive reason.")
            d.archived_at = datetime.now(UTC)
            d.archive_reason = body.reason
        else:
            if body.document_type and body.document_type != d.document_type:
                require(body.document_type in ALLOWED_DOCUMENT_TYPES, "Unknown document category.")
                d.document_type = body.document_type
                d.classification_status = "user_supplied"
            if body.review_status:
                d.review_status = body.review_status
            if "group_name" in body.model_fields_set:
                d.group_name = body.group_name or None
            if "language_hint" in body.model_fields_set:
                d.primary_language = body.language_hint or None
        case.version += 1
        d.revision += 1
        audit(
            s,
            case,
            {"archive": "document_archived", "restore": "document_restored", "edit": "document_updated"}[
                body.action
            ],
            d,
            reason=body.reason,
            revision=d.revision,
        )
        s.flush()
        if body.action == "archive" and case.status == "READY_FOR_ANALYSIS":
            case.status = "COLLECTING_DOCUMENTS"
            audit(s, case, "status_changed", case, "investigation_case", new_status=case.status)
        return _to_doc_out(d, versions[0])


@router.get(C + "/integrity")
def summary(case_id: UUID, cfg: Config):
    with scope(cfg, case_id) as (s, case, _):
        return dict(
            s.execute(
                select(DocumentVersion.integrity_status, func.count())
                .where(DocumentVersion.investigation_case_id == case.id)
                .group_by(DocumentVersion.integrity_status)
            ).all()
        )


def verify(s, case, d, v, store):
    result = inspect_file(store._safe_path(v.storage_key), v.checksum_sha256)
    v.integrity_status = result
    v.verified_at = datetime.now(UTC)
    audit(s, case, "integrity_checked", v, "document_version", result=result, version_number=v.version_number)
    if (
        result != "VERIFIED"
        and v.version_number == d.current_version_number
        and not d.archived_at
        and case.status == "READY_FOR_ANALYSIS"
    ):
        case.status = "COLLECTING_DOCUMENTS"
        case.version += 1
        audit(s, case, "status_changed", case, "investigation_case", new_status=case.status)


def version(s, case, document_id, version_id):
    d, versions = get_case_document_detail(s, case.id, document_id)
    v = next((v for v in versions if v.id == version_id), None)
    require(v, "Version not found in this document.", 404)
    return d, v


@router.post(D + "/versions/{version_id}/verify")
def check(case_id: UUID, document_id: UUID, version_id: UUID, cfg: Config):
    with scope(cfg, case_id, True, True) as (s, case, store):
        d, v = version(s, case, document_id, version_id)
        verify(s, case, d, v, store)
        return _to_version_out(v)


@router.get(D + "/versions/{version_id}/eligibility")
def eligibility(
    case_id: UUID, document_id: UUID, version_id: UUID, cfg: Config, page: int = Query(1, ge=1)
) -> OCRInput:
    with scope(cfg, case_id, False, True) as (s, case, store):
        d, v = version(s, case, document_id, version_id)
        require(page <= v.page_count, "Page outside this version.")
        state = v.integrity_status
        if state == "VERIFIED":
            state = inspect_file(store._safe_path(v.storage_key), v.checksum_sha256)
        reason = (
            "Archived"
            if d.archived_at or case.status == "ARCHIVED"
            else "Historical version"
            if d.current_version_number != v.version_number
            else state
            if state != "VERIFIED"
            else "Validation required"
            if d.processing_status != "VALIDATED"
            else "Ready for OCR"
        )
        meta = v.preprocessing_metadata
        return OCRInput(
            investigation_id=case.id,
            document_id=d.id,
            version_id=v.id,
            source_reference=f"version:{v.id}",
            page=page,
            mime_type=v.mime_type,
            width=meta.get("image_width"),
            height=meta.get("image_height"),
            checksum=v.checksum_sha256,
            integrity_status=state,
            eligible=reason == "Ready for OCR",
            reason=reason,
            language_hint=d.primary_language if d.source_category == "user_upload" else None,
        )


class Region(Input):
    x: float = Field(ge=0, lt=1)
    y: float = Field(ge=0, lt=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def inside(self):
        if self.x + self.width > 1.00000001 or self.y + self.height > 1.00000001:
            raise ValueError("Region outside page.")
        return self


class Source(Input):
    document_id: UUID
    version_id: UUID
    page: int = Field(ge=1)
    region: Region | None = None


class Observation(Input):
    id: UUID
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=4000)
    category: Literal[
        "name_difference",
        "survey_reference_difference",
        "measurement_difference",
        "date_difference",
        "missing_information",
        "document_reference_mismatch",
        "other_observation",
    ]
    review_status: Review = "PENDING"
    left: Source
    right: Source


@router.get(C + "/comparison")
def compare(case_id: UUID, left: UUID, right: UUID, cfg: Config):
    with scope(cfg, case_id) as (s, case, _):
        require(left != right, "Select two distinct versions.")
        output = []
        for vid in (left, right):
            v = s.scalar(
                select(DocumentVersion).where(
                    DocumentVersion.id == vid, DocumentVersion.investigation_case_id == case.id
                )
            )
            require(v, "Source unavailable.", 404)
            output.append(_to_doc_out(s.get(Document, v.document_id), v))
        return output


def observation_data(s, o):
    def source(ref):
        e = s.get(EvidenceReferenceRecord, ref)
        v = s.get(DocumentVersion, e.document_version_id)
        return {
            "version_id": v.id,
            "version_number": v.version_number,
            "document_id": v.document_id,
            "page": s.get(DocumentPage, e.document_page_id).page_number,
            "region": e.bounding_box,
            "checksum": e.source_checksum,
        }

    return {
        "id": o.id,
        "title": o.title,
        "description": o.description,
        "category": o.category,
        "review_status": o.review_status,
        "actor": o.actor,
        "created_at": o.created_at,
        "left": source(o.left_id),
        "right": source(o.right_id),
    }


@router.get(C + "/observations")
def observations(case_id: UUID, cfg: Config, page: int = Query(1, ge=1)):
    with scope(cfg, case_id) as (s, case, _):
        rows = s.scalars(
            select(HumanObservation)
            .where(HumanObservation.investigation_case_id == case.id)
            .order_by(HumanObservation.created_at.desc())
            .offset((page - 1) * 25)
            .limit(25)
        )
        return [observation_data(s, o) for o in rows]


@router.post(C + "/observations")
def observe(case_id: UUID, body: Observation, cfg: Config):
    with scope(cfg, case_id, True, True) as (s, case, store):
        require(body.left.version_id != body.right.version_id, "Choose two distinct versions.")
        old = s.get(HumanObservation, body.id)
        if old:
            require(old.investigation_case_id == case.id, "Conflicting observation key.", 409)
            saved = observation_data(s, old)
            for key, expected in body.model_dump().items():
                value = saved[key]
                if key in ("left", "right"):
                    value = {k: value[k] for k in expected}
                require(value == expected, "Conflicting observation key.", 409)
            return observation_data(s, old)
        refs = []
        for src in (body.left, body.right):
            _d, v = version(s, case, src.document_id, src.version_id)
            require(src.page <= v.page_count, "Page outside document.")
            require(
                inspect_file(store._safe_path(v.storage_key), v.checksum_sha256) == "VERIFIED",
                "Source integrity check failed.",
                409,
            )
            page = s.scalar(
                select(DocumentPage).where(
                    DocumentPage.document_version_id == v.id, DocumentPage.page_number == src.page
                )
            )
            if not page:
                page = DocumentPage(
                    document_version_id=v.id,
                    page_number=src.page,
                    image_width=v.preprocessing_metadata.get("image_width"),
                    image_height=v.preprocessing_metadata.get("image_height"),
                )
                s.add(page)
                s.flush()
            ref = EvidenceReferenceRecord(
                investigation_case_id=case.id,
                document_version_id=v.id,
                document_page_id=page.id,
                bounding_box=src.region.model_dump() if src.region else None,
                coordinate_system="normalized_top_left" if src.region else "page",
                source_checksum=v.checksum_sha256,
                extraction_method="manual",
            )
            s.add(ref)
            s.flush()
            refs.append(ref.id)
        o = HumanObservation(
            **body.model_dump(exclude={"left", "right"}),
            investigation_case_id=case.id,
            left_id=refs[0],
            right_id=refs[1],
        )
        s.add(o)
        case.version += 1
        audit(s, case, "human_observation_added", o, "human_observation", category=o.category)
        s.flush()
        return observation_data(s, o)
