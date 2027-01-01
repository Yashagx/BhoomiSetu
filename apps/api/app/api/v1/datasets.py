"""Versioned dataset explorer and research-mode-isolated annotation APIs."""

from __future__ import annotations

from typing import Annotated, Any

from app.configuration.dependencies import get_settings
from app.services.dataset_repo import DatasetRepository
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.configuration.settings import Settings
from core.contracts.dataset.models import AnnotationLifecycle

SettingsDep = Annotated[Settings, Depends(get_settings)]

dataset_router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])
research_router = APIRouter(prefix="/api/v1/research", tags=["research"])


def _repo(settings: Settings) -> DatasetRepository:
    return DatasetRepository(settings)


def _require_research_mode(settings: Settings) -> None:
    if not settings.RESEARCH_MODE_ENABLED:
        raise HTTPException(
            status_code=403,
            detail="Research annotation and ground-truth endpoints are disabled outside local research mode.",
        )


# ---------- Public Dataset Endpoints (NO ground-truth / discrepancy leakage) ----------

def _dataset_unavailable(exc: Exception) -> HTTPException:
    detail = "The reference dataset is currently unavailable. Please retry or contact your administrator."
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=403, detail="Access to this reference dataset path is restricted.")
    return HTTPException(status_code=503, detail=detail)


@dataset_router.get("/summary", summary="Dataset inventory summary")
def dataset_summary(settings: SettingsDep) -> dict[str, Any]:
    try:
        return _repo(settings).get_summary()
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc


@dataset_router.get("/documents", summary="List & filter dataset documents")
def dataset_documents(
    settings: SettingsDep,
    state: str | None = None,
    case_id: str | None = None,
    document_type: str | None = None,
    language: str | None = None,
    search: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    try:
        return _repo(settings).list_documents(
            state=state,
            case_id=case_id,
            document_type=document_type,
            language=language,
            search=search,
            offset=offset,
            limit=limit,
        )
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc


@dataset_router.get("/documents/{document_id}", summary="Get document metadata")
def dataset_document_detail(document_id: str, settings: SettingsDep) -> dict[str, Any]:
    repo = _repo(settings)
    try:
        doc = repo.get_document(document_id)
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")
    return repo.get_public_doc_dict(doc)


@dataset_router.get("/documents/{document_id}/preview", summary="Stream original document preview")
def dataset_document_preview(document_id: str, settings: SettingsDep):
    try:
        found = _repo(settings).get_preview_file(document_id)
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc
    if not found:
        raise HTTPException(status_code=404, detail=f"Preview unavailable for '{document_id}'.")
    path, media_type = found
    return FileResponse(path, media_type=media_type)


@dataset_router.get("/documents/{document_id}/thumbnail", summary="Stream cached document thumbnail")
def dataset_document_thumbnail(document_id: str, settings: SettingsDep):
    try:
        thumb = _repo(settings).get_thumbnail_file(document_id)
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc
    if not thumb:
        raise HTTPException(status_code=404, detail=f"Thumbnail unavailable for '{document_id}'.")
    return FileResponse(thumb, media_type="image/webp")


@dataset_router.get("/cases", summary="List fictional research cases")
def dataset_cases(settings: SettingsDep) -> dict[str, Any]:
    try:
        reg = _repo(settings).load_registry()
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc
    return reg.model_dump(mode="json")


@dataset_router.get("/cases/{case_id}", summary="Get case and its linked documents")
def dataset_case_detail(case_id: str, settings: SettingsDep) -> dict[str, Any]:
    try:
        found = _repo(settings).get_case(case_id)
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc
    if not found:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    case, docs = found
    return {"case": case.model_dump(mode="json"), "documents": docs}


@dataset_router.get("/integrity", summary="Get latest dataset integrity report")
def dataset_integrity(settings: SettingsDep) -> dict[str, Any]:
    try:
        return _repo(settings).load_cached_integrity().model_dump(mode="json")
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc


@dataset_router.post("/integrity/revalidate", summary="Run non-destructive integrity validation")
def dataset_integrity_revalidate(settings: SettingsDep) -> dict[str, Any]:
    try:
        return _repo(settings).run_integrity_check().model_dump(mode="json")
    except (FileNotFoundError, PermissionError) as exc:
        raise _dataset_unavailable(exc) from exc


# ---------- Research-Mode Only Endpoints (Strictly Isolated) ----------

@research_router.get("/annotations/summary", summary="Research annotation coverage summary")
def research_annotations_summary(
    settings: SettingsDep,
    status: str | None = None,
) -> dict[str, Any]:
    _require_research_mode(settings)
    return _repo(settings).get_annotations_summary(status_filter=status)


@research_router.get("/annotations/{document_id}", summary="Get document research annotation")
def research_annotation_detail(document_id: str, settings: SettingsDep) -> dict[str, Any]:
    _require_research_mode(settings)
    ann = _repo(settings).get_annotation(document_id)
    if not ann:
        raise HTTPException(status_code=404, detail=f"Annotation not found for '{document_id}'.")
    return ann.model_dump(mode="json")


class AnnotationUpdateRequest(BaseModel):
    field_id: str = Field(min_length=1)
    normalized_value: str | None = None
    notes: str | None = None
    verification_status: AnnotationLifecycle = "REQUIRES_REVIEW"
    reviewer: str | None = None


@research_router.post("/annotations/{document_id}/review", summary="Save versioned annotation draft")
def research_annotation_update(
    document_id: str,
    body: AnnotationUpdateRequest,
    settings: SettingsDep,
) -> dict[str, Any]:
    _require_research_mode(settings)
    try:
        updated = _repo(settings).save_annotation_draft(
            document_id=document_id,
            field_id=body.field_id,
            normalized_value=body.normalized_value,
            notes=body.notes,
            new_status=body.verification_status,
            reviewer=body.reviewer,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return updated.model_dump(mode="json")


@research_router.get("/discrepancies", summary="List candidate research discrepancy annotations")
def research_discrepancies(
    settings: SettingsDep,
    case_id: str | None = None,
) -> dict[str, Any]:
    _require_research_mode(settings)
    return _repo(settings).get_discrepancies(case_id=case_id)
