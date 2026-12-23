"""Phase 2A FastAPI routes for Investigation Cases, Documents, Readiness & Research Sandbox."""

from __future__ import annotations

import hashlib
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from app.configuration.dependencies import get_configured_storage_provider, get_settings
from app.schemas.cases import (
    ActivityEventOut,
    CaseArchiveIn,
    CaseCreateIn,
    CaseListOut,
    CaseNoteIn,
    CaseNoteOut,
    CaseOut,
    CaseReadinessOut,
    CaseRestoreIn,
    CaseStatisticsOut,
    CaseSummaryOut,
    CaseTransitionIn,
    CaseUpdateIn,
    DocumentOut,
    DocumentVersionOut,
    ParcelReferenceIn,
    ParcelReferenceOut,
    SandboxReplayIn,
    SandboxReplayOut,
)
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from core.configuration.settings import Settings
from core.db.case_service import (
    CaseServiceError,
    add_case_note,
    add_parcel_reference,
    archive_case,
    compute_case_readiness,
    create_case,
    create_research_sandbox_case,
    get_case_or_404,
    get_operational_statistics,
    list_case_activity,
    list_case_notes,
    list_case_parcels,
    list_cases,
    open_requests,
    record_audit_event,
    restore_case,
    transition_case_status,
    update_case,
)
from core.db.document_service import (
    get_case_document_detail,
    get_document_preview_bytes,
    list_case_documents,
    render_page,
    upload_case_document,
    upload_new_document_version,
)
from core.db.evidence_storage import LOCK, settle
from core.db.models.investigation import (
    CaseNote,
    CaseParcelReference,
    Document,
    DocumentVersion,
    InvestigationCase,
)
from core.db.session import session_scope

cases_router = APIRouter(prefix="/api/v1/cases", tags=["cases"])
sandbox_router = APIRouter(prefix="/api/v1/research/sandbox", tags=["research"])


def _require_db_url(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured.",
        )
    return settings.DATABASE_URL


def _require_research_mode(settings: Settings) -> None:
    if not settings.RESEARCH_MODE_ENABLED or settings.APP_ENV == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Research sandbox mode is disabled in this environment.",
        )


def _to_case_out(c: InvestigationCase, *, doc_count: int = 0, parcel_count: int = 0) -> CaseOut:
    return CaseOut(
        id=c.id,
        case_number=c.case_number,
        title=c.title,
        description=c.description,
        investigation_type=c.investigation_type,
        domain=c.domain,
        country=c.country,
        state=c.state,
        district=c.district,
        taluk_or_tehsil=c.taluk_or_tehsil,
        village=c.village,
        administrative_code=c.administrative_code,
        pin_code=c.pin_code,
        jurisdiction=c.jurisdiction,
        status=c.status,
        previous_status=c.previous_status,
        archive_reason=c.archive_reason,
        priority=c.priority,
        is_synthetic_sandbox=c.is_synthetic_sandbox,
        source_dataset_case_id=c.source_dataset_case_id,
        source_dataset_version=c.source_dataset_version,
        version=c.version,
        created_at=c.created_at,
        updated_at=c.updated_at,
        archived_at=c.archived_at,
        document_count=doc_count,
        parcel_count=parcel_count,
    )


def _to_parcel_out(p: CaseParcelReference) -> ParcelReferenceOut:
    return ParcelReferenceOut(
        id=p.id,
        investigation_case_id=p.investigation_case_id,
        country=p.country,
        state=p.state,
        district=p.district,
        taluk_or_tehsil=p.taluk_or_tehsil,
        village=p.village,
        survey_number=p.survey_number,
        subdivision_number=p.subdivision_number,
        parcel_reference=p.parcel_reference,
        patta_khatian_reference=p.patta_khatian_reference,
        original_area=float(p.original_area) if p.original_area is not None else None,
        original_unit=p.original_unit,
        reference_notes=p.reference_notes,
        is_user_entered=p.is_user_entered,
        created_at=p.created_at,
    )


def _to_version_out(v: DocumentVersion) -> DocumentVersionOut:
    return DocumentVersionOut(
        integrity_status=v.integrity_status,
        verified_at=v.verified_at,
        replacement_reason=v.replacement_reason,
        id=v.id,
        document_id=v.document_id,
        version_number=v.version_number,
        storage_provider=v.storage_provider,
        checksum_sha256=v.checksum_sha256,
        mime_type=v.mime_type,
        file_size_bytes=v.file_size_bytes,
        page_count=v.page_count,
        preprocessing_metadata=v.preprocessing_metadata,
        created_at=v.created_at,
    )


def _to_doc_out(d: Document, ver: DocumentVersion | None) -> DocumentOut:
    return DocumentOut(
        revision=d.revision,
        group_name=d.group_name,
        review_status=d.review_status,
        archived_at=d.archived_at,
        archive_reason=d.archive_reason,
        id=d.id,
        investigation_case_id=d.investigation_case_id,
        document_type=d.document_type,
        classification_status=d.classification_status,
        original_filename=d.original_filename,
        source_category=d.source_category,
        issuing_authority=d.issuing_authority,
        issue_date=d.issue_date,
        primary_language=d.primary_language,
        jurisdiction=d.jurisdiction,
        processing_status=d.processing_status,
        current_version_number=d.current_version_number,
        notes=d.notes,
        created_at=d.created_at,
        updated_at=d.updated_at,
        latest_version=_to_version_out(ver) if ver else None,
    )


@contextmanager
def _transaction(settings: Settings, *, writing: bool, files: bool):
    keys = []
    storage = get_configured_storage_provider(settings) if files else None
    try:
        with session_scope(_require_db_url(settings)) as session:
            if files and writing:
                session.execute(text("SELECT pg_advisory_xact_lock_shared(:k)"), {"k": LOCK})
            session.info.update(
                writing=writing,
                research=settings.RESEARCH_MODE_ENABLED and settings.APP_ENV != "production",
                stored_keys=keys,
            )
            yield session, storage
    except Exception:
        settle(keys, storage, settings.DATABASE_URL, False)
        raise
    else:
        settle(keys, storage, settings.DATABASE_URL, True)


def _counted(session, case):
    def count(model):
        return session.scalar(select(func.count(model.id)).where(model.investigation_case_id == case.id))

    return _to_case_out(case, doc_count=count(Document), parcel_count=count(CaseParcelReference))


def _handle_service_exc(exc: Exception) -> HTTPException:
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, OSError):
        return HTTPException(status_code=503, detail="Local document storage unavailable.")
    if isinstance(exc, CaseServiceError):
        return HTTPException(status_code=exc.status_code, detail=exc.message)
    if isinstance(exc, (OperationalError, SQLAlchemyError)):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is unavailable.",
        )
    raise exc


# ---------------------------------------------------------------------------
# Static routes MUST precede /{case_id}
# ---------------------------------------------------------------------------


@cases_router.get(
    "/statistics", response_model=CaseStatisticsOut, summary="Operational investigation statistics"
)
def cases_statistics(settings: Annotated[Settings, Depends(get_settings)]) -> CaseStatisticsOut:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            stats = get_operational_statistics(session)
            recent_out = [_counted(session, c) for c in stats["recent_investigations"]]
            return CaseStatisticsOut(
                total_investigations=stats["total_investigations"],
                active_investigations=stats["active_investigations"],
                draft_investigations=stats["draft_investigations"],
                collecting_documents_investigations=stats["collecting_documents_investigations"],
                ready_for_analysis_investigations=stats["ready_for_analysis_investigations"],
                archived_investigations=stats["archived_investigations"],
                uploaded_operational_documents=stats["uploaded_operational_documents"],
                synthetic_sandbox_investigations=stats["synthetic_sandbox_investigations"]
                if settings.RESEARCH_MODE_ENABLED
                else 0,
                recent_investigations=recent_out,
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post(
    "", response_model=CaseOut, status_code=status.HTTP_201_CREATED, summary="Create investigation case"
)
def create_investigation_case(
    payload: CaseCreateIn,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            case, created_new = create_case(
                session,
                title=payload.title,
                description=payload.description,
                investigation_type=payload.investigation_type,
                domain=payload.domain,
                priority=payload.priority,
                country=payload.country,
                state=payload.state,
                district=payload.district,
                taluk_or_tehsil=payload.taluk_or_tehsil,
                village=payload.village,
                administrative_code=payload.administrative_code,
                pin_code=payload.pin_code,
                jurisdiction=payload.jurisdiction,
                parcels=[p.model_dump() for p in payload.parcels],
                idempotency_key=payload.idempotency_key,
                request_digest=hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
                if payload.idempotency_key
                else None,
                request_id=req_id,
            )
            if not created_new:
                response.status_code = status.HTTP_200_OK
            p_cnt = session.execute(
                select(func.count(CaseParcelReference.id)).where(
                    CaseParcelReference.investigation_case_id == case.id
                )
            ).scalar_one()
            d_cnt = session.execute(
                select(func.count(Document.id)).where(Document.investigation_case_id == case.id)
            ).scalar_one()
            return _to_case_out(case, doc_count=d_cnt, parcel_count=p_cnt)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "", response_model=CaseListOut, summary="List investigation cases with filtering and pagination"
)
def list_investigation_cases(
    settings: Annotated[Settings, Depends(get_settings)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    search: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = Query(default=None),
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    investigation_type: str | None = Query(default=None),
    date_from: date | None = None,
    date_to: date | None = None,
    include_archived: bool = Query(default=False),
    include_sandbox: bool = Query(default=False),
    sort_by: str = Query(default="updated_at"),
    sort_order: str = Query(default="desc"),
) -> CaseListOut:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            if include_sandbox:
                _require_research_mode(settings)
            items, total = list_cases(
                session,
                page=page,
                page_size=page_size,
                search=search,
                status=status_filter,
                priority=priority,
                state=state,
                district=district,
                investigation_type=investigation_type,
                date_from=date_from,
                date_to=date_to,
                include_archived=include_archived,
                include_sandbox=include_sandbox,
                sort_by=sort_by,
                sort_order=sort_order,
            )
            return CaseListOut(
                items=[
                    _to_case_out(i["case"], doc_count=i["document_count"], parcel_count=i["parcel_count"])
                    for i in items
                ],
                total=total,
                page=page,
                page_size=page_size,
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


# ---------------------------------------------------------------------------
# Dynamic /{case_id} routes
# ---------------------------------------------------------------------------


@cases_router.get("/{case_id}", response_model=CaseOut, summary="Get investigation case details")
def get_investigation_case(
    case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]
) -> CaseOut:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            case = get_case_or_404(session, case_id)
            d_cnt = session.execute(
                select(func.count(Document.id)).where(Document.investigation_case_id == case.id)
            ).scalar_one()
            p_cnt = session.execute(
                select(func.count(CaseParcelReference.id)).where(
                    CaseParcelReference.investigation_case_id == case.id
                )
            ).scalar_one()
            return _to_case_out(case, doc_count=d_cnt, parcel_count=p_cnt)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.patch(
    "/{case_id}", response_model=CaseOut, summary="Update investigation case with optimistic concurrency"
)
def patch_investigation_case(
    case_id: uuid.UUID,
    payload: CaseUpdateIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            updates = payload.model_dump(exclude={"expected_version"}, exclude_unset=True)
            case = update_case(
                session,
                case_id=case_id,
                expected_version=payload.expected_version,
                updates=updates,
                request_id=req_id,
            )
            d_cnt = session.execute(
                select(func.count(Document.id)).where(Document.investigation_case_id == case.id)
            ).scalar_one()
            p_cnt = session.execute(
                select(func.count(CaseParcelReference.id)).where(
                    CaseParcelReference.investigation_case_id == case.id
                )
            ).scalar_one()
            return _to_case_out(case, doc_count=d_cnt, parcel_count=p_cnt)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post(
    "/{case_id}/transition", response_model=CaseOut, summary="Transition investigation case lifecycle status"
)
def transition_investigation_case(
    case_id: uuid.UUID,
    payload: CaseTransitionIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            case = transition_case_status(
                session,
                case_id=case_id,
                target_status=payload.target_status,
                expected_version=payload.expected_version,
                reason=payload.reason,
                request_id=req_id,
            )
            d_cnt = session.execute(
                select(func.count(Document.id)).where(Document.investigation_case_id == case.id)
            ).scalar_one()
            p_cnt = session.execute(
                select(func.count(CaseParcelReference.id)).where(
                    CaseParcelReference.investigation_case_id == case.id
                )
            ).scalar_one()
            return _to_case_out(case, doc_count=d_cnt, parcel_count=p_cnt)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post("/{case_id}/archive", response_model=CaseOut, summary="Archive investigation case")
def archive_investigation_case(
    case_id: uuid.UUID,
    payload: CaseArchiveIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            case = archive_case(
                session,
                case_id=case_id,
                expected_version=payload.expected_version,
                reason=payload.reason,
                request_id=req_id,
            )
            return _counted(session, case)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post(
    "/{case_id}/restore", response_model=CaseOut, summary="Restore archived investigation case"
)
def restore_investigation_case(
    case_id: uuid.UUID,
    payload: CaseRestoreIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            case = restore_case(
                session,
                case_id=case_id,
                expected_version=payload.expected_version,
                reason=payload.reason,
                request_id=req_id,
            )
            return _counted(session, case)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "/{case_id}/activity",
    response_model=list[ActivityEventOut],
    summary="Get investigation activity timeline",
)
def get_investigation_activity(
    case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]
) -> list[ActivityEventOut]:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            events = list_case_activity(session, case_id)
            return [
                ActivityEventOut(
                    id=e.id,
                    event_type=e.event_type,
                    actor_type=e.actor_type,
                    actor_reference=e.actor_reference,
                    resource_type=e.resource_type,
                    resource_id=e.resource_id,
                    action=e.action,
                    request_id=e.request_id,
                    sanitized_metadata=e.sanitized_metadata,
                    timestamp=e.timestamp,
                )
                for e in events
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "/{case_id}/readiness",
    response_model=CaseReadinessOut,
    summary="Compute deterministic readiness checklist",
)
def get_investigation_readiness(
    case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]
) -> CaseReadinessOut:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            case = get_case_or_404(session, case_id)
            return CaseReadinessOut(**compute_case_readiness(session, case))
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "/{case_id}/summary",
    response_model=CaseSummaryOut,
    summary="Get combined case summary, parcels & readiness",
)
def get_investigation_summary(
    case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]
) -> CaseSummaryOut:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            case = get_case_or_404(session, case_id)
            parcels = list_case_parcels(session, case_id)
            readiness = compute_case_readiness(session, case)
            notes_cnt = session.execute(
                select(func.count(CaseNote.id)).where(CaseNote.investigation_case_id == case_id)
            ).scalar_one()
            docs_cnt = session.execute(
                select(func.count(Document.id)).where(Document.investigation_case_id == case_id)
            ).scalar_one()
            return CaseSummaryOut(
                case=_to_case_out(case, doc_count=docs_cnt, parcel_count=len(parcels)),
                parcels=[_to_parcel_out(p) for p in parcels],
                readiness=CaseReadinessOut(**readiness),
                notes_count=notes_cnt,
                documents_count=docs_cnt,
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "/{case_id}/parcels", response_model=list[ParcelReferenceOut], summary="List case parcel references"
)
def get_case_parcels(
    case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]
) -> list[ParcelReferenceOut]:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            return [_to_parcel_out(p) for p in list_case_parcels(session, case_id)]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post(
    "/{case_id}/parcels",
    response_model=ParcelReferenceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add parcel reference to case",
)
def post_case_parcel(
    case_id: uuid.UUID,
    payload: ParcelReferenceIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ParcelReferenceOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            row = add_parcel_reference(
                session, case_id=case_id, payload=payload.model_dump(), request_id=req_id
            )
            return _to_parcel_out(row)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get("/{case_id}/notes", response_model=list[CaseNoteOut], summary="List case notes")
def get_notes(case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]) -> list[CaseNoteOut]:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            return [
                CaseNoteOut(
                    id=n.id,
                    investigation_case_id=n.investigation_case_id,
                    category=n.category,
                    content=n.content,
                    author_actor=n.author_actor,
                    is_edited=n.is_edited,
                    created_at=n.created_at,
                    updated_at=n.updated_at,
                )
                for n in list_case_notes(session, case_id)
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post(
    "/{case_id}/notes",
    response_model=CaseNoteOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add case note",
)
def post_note(
    case_id: uuid.UUID,
    payload: CaseNoteIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseNoteOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            n = add_case_note(
                session,
                case_id=case_id,
                category=payload.category,
                content=payload.content,
                request_id=req_id,
            )
            return CaseNoteOut(
                id=n.id,
                investigation_case_id=n.investigation_case_id,
                category=n.category,
                content=n.content,
                author_actor=n.author_actor,
                is_edited=n.is_edited,
                created_at=n.created_at,
                updated_at=n.updated_at,
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


# ---------------------------------------------------------------------------
# Document Management APIs
# ---------------------------------------------------------------------------


@cases_router.post(
    "/{case_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload validated document to case",
)
def upload_document(
    case_id: uuid.UUID,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File()],
    document_type: str = Form(default="other"),
    primary_language: str | None = Form(default=None, max_length=16),
    issuing_authority: str | None = Form(default=None, max_length=256),
    notes: str | None = Form(default=None),
) -> DocumentOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        raw = file.file.read(settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024 + 1)
        with _transaction(settings, writing=True, files=True) as (session, storage):
            doc, ver = upload_case_document(
                session,
                case_id=case_id,
                filename=file.filename or "document",
                raw_bytes=raw,
                declared_content_type=file.content_type,
                document_type=document_type,
                primary_language=primary_language,
                issuing_authority=issuing_authority,
                notes=notes,
                settings=settings,
                storage=storage,
                request_id=req_id,
            )
            return _to_doc_out(doc, ver)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get("/{case_id}/documents", response_model=list[DocumentOut], summary="List documents in case")
def list_documents(
    case_id: uuid.UUID, settings: Annotated[Settings, Depends(get_settings)]
) -> list[DocumentOut]:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            return [_to_doc_out(d, v) for d, v in list_case_documents(session, case_id)]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "/{case_id}/documents/{document_id}", response_model=DocumentOut, summary="Get document metadata"
)
def get_document(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    settings: Annotated[Settings, Depends(get_settings)],
) -> DocumentOut:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            doc, versions = get_case_document_detail(session, case_id, document_id)
            return _to_doc_out(doc, versions[0] if versions else None)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get("/{case_id}/documents/{document_id}/preview", summary="Safe preview of uploaded document")
def preview_document(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    settings: Annotated[Settings, Depends(get_settings)],
    page: int = Query(1, ge=1),
    version_number: int | None = Query(default=None, ge=1),
    thumbnail: bool = False,
) -> Response:
    try:
        with _transaction(settings, writing=False, files=True) as (session, storage):
            raw, mime_type, safe_name = get_document_preview_bytes(
                session,
                case_id=case_id,
                document_id=document_id,
                storage=storage,
                version_number=version_number,
            )
            if mime_type == "application/pdf":
                raw = render_page(raw, page)
                mime_type = "image/png"
                safe_name += ".png"
            if thumbnail:
                import io

                from PIL import Image

                buf = io.BytesIO()
                with Image.open(io.BytesIO(raw)) as img:
                    img.thumbnail((300, 320))
                    img.convert("RGB").save(buf, "WEBP")
                raw = buf.getvalue()
                mime_type = "image/webp"
                safe_name += ".webp"
            clean_disp_name = quote(safe_name, safe="")
            return Response(
                content=raw,
                media_type=mime_type,
                headers={
                    "X-Content-Type-Options": "nosniff",
                    "Content-Disposition": f"inline; filename*=UTF-8''{clean_disp_name}",
                    "Content-Security-Policy": "default-src 'none'; sandbox",
                    "Cache-Control": "private, max-age=300" if thumbnail and version_number else "no-store",
                },
            )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Stored document object not found.") from exc
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.get(
    "/{case_id}/documents/{document_id}/versions",
    response_model=list[DocumentVersionOut],
    summary="List document version history",
)
def list_document_versions(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[DocumentVersionOut]:
    try:
        with _transaction(settings, writing=False, files=False) as (session, _):
            _doc, versions = get_case_document_detail(session, case_id, document_id)
            return [_to_version_out(v) for v in versions]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post(
    "/{case_id}/documents/{document_id}/versions",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload new version of existing document",
)
def upload_document_version(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File()],
    reason: str | None = Form(default=None, max_length=500),
) -> DocumentOut:
    req_id = getattr(request.state, "request_id", None)
    try:
        raw = file.file.read(settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024 + 1)
        with _transaction(settings, writing=True, files=True) as (session, storage):
            doc, ver = upload_new_document_version(
                session,
                reason=reason,
                case_id=case_id,
                document_id=document_id,
                filename=file.filename or "document",
                raw_bytes=raw,
                declared_content_type=file.content_type,
                settings=settings,
                storage=storage,
                request_id=req_id,
            )
            return _to_doc_out(doc, ver)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


# ---------------------------------------------------------------------------
# Controlled Research Sandbox Replay
# ---------------------------------------------------------------------------


@sandbox_router.post(
    "/cases",
    response_model=SandboxReplayOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create isolated Synthetic Research Case from approved dataset",
)
def create_sandbox_investigation(
    payload: SandboxReplayIn,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SandboxReplayOut:
    _require_research_mode(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with _transaction(settings, writing=True, files=True) as (session, storage):
            case, count = create_research_sandbox_case(
                session,
                dataset_case_id=payload.dataset_case_id,
                settings=settings,
                manifest_path=Path(settings.DATASET_MANIFEST_PATH),
                dataset_root=Path(settings.DATASET_ROOT),
                storage=storage,
                request_id=req_id,
            )
            return SandboxReplayOut(
                case=_to_case_out(case, doc_count=count, parcel_count=0),
                imported_documents=count,
                ground_truth_excluded=True,
                message=f"Created Synthetic Research Case {case.case_number} with {count} approved documents (ground truth excluded).",
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@cases_router.post("/{case_id}/notes/{note_id}/resolve")
def resolve_request(
    case_id: uuid.UUID,
    note_id: uuid.UUID,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CaseReadinessOut:
    try:
        with _transaction(settings, writing=True, files=False) as (session, _):
            case = get_case_or_404(session, case_id)
            if case.status == "ARCHIVED" or str(note_id) not in open_requests(session, case_id):
                raise CaseServiceError("No matching open request on an active case.", 409)
            case.version += 1
            record_audit_event(
                session,
                case_id=case_id,
                event_type="request_resolved",
                resource_type="case_note",
                resource_id=str(note_id),
                action="resolve",
                request_id=request.state.request_id,
            )
            session.flush()
            return CaseReadinessOut(**compute_case_readiness(session, case))
    except Exception as exc:
        raise _handle_service_exc(exc) from exc
