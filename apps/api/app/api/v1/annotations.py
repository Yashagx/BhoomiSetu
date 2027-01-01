"""Phase 6A.2 FastAPI routes for Single-Researcher Ground-Truth & Annotation Workspace."""

from __future__ import annotations

import json
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from core.configuration.settings import Settings
from core.db.annotation_service import (
    ensure_scaffolds_initialized,
    finalize_annotation,
    freeze_ground_truth_release,
    get_annotation_summary,
    get_assisted_suggestions,
    run_quality_audit,
    save_annotation_draft,
    serialize_record,
)
from core.db.case_service import CaseServiceError
from core.db.models.annotation import (
    GroundTruthRelease,
    ResearchAnnotationRecord,
    ResearchReferenceComparison,
)
from core.db.session import session_scope

annotations_router = APIRouter(prefix="/api/v1/research/gt", tags=["research_annotations"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class SaveAnnotationIn(BaseModel):
    expected_revision: int = Field(ge=1)
    annotation_mode: str | None = None
    status: str | None = None
    assistance_exposed: bool = False
    classification_data: dict[str, Any] | None = None
    ocr_transcription: str | None = None
    fields_data: list[dict[str, Any]] | None = None
    parties_data: list[dict[str, Any]] | None = None
    parcels_data: list[dict[str, Any]] | None = None
    measurements_data: list[dict[str, Any]] | None = None
    dates_data: list[dict[str, Any]] | None = None
    regions_data: list[dict[str, Any]] | None = None
    notes: str | None = None


class FinalizeIn(BaseModel):
    expected_revision: int = Field(ge=1)


class SaveComparisonIn(BaseModel):
    case_code: str
    doc_a_id: str
    doc_b_id: str
    label: str
    discrepancy_code: str | None = None
    rationale: str = ""


class FreezeReleaseIn(BaseModel):
    version_tag: str = Field(min_length=2, max_length=64)
    release_notes: str = ""
    is_test_only: bool = False


@annotations_router.get("/annotations/summary", summary="Single-researcher annotation summary")
def get_summary(settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            return get_annotation_summary(s)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.get("/annotations/documents", summary="List all 25 annotation scaffolds")
def list_documents(settings: Config, blind: Annotated[bool, Query()] = True) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            ensure_scaffolds_initialized(s)
            rows = list(s.execute(select(ResearchAnnotationRecord).order_by(ResearchAnnotationRecord.neutral_ref)).scalars())
            return [serialize_record(r, blind=blind) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.get("/annotations/documents/{document_id}", summary="Get one annotation scaffold")
def get_document(document_id: str, settings: Config, blind: Annotated[bool, Query()] = True) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            ensure_scaffolds_initialized(s)
            rec = s.execute(select(ResearchAnnotationRecord).where(ResearchAnnotationRecord.document_id == document_id)).scalar_one_or_none()
            if rec is None:
                raise CaseServiceError("Annotation document not found.", status_code=404, error_code="ANNOTATION_NOT_FOUND")
            return serialize_record(rec, blind=blind)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.post("/annotations/documents/{document_id}/save", summary="Save annotation draft atomically")
def post_save_document(document_id: str, payload: SaveAnnotationIn, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rec = save_annotation_draft(
                s,
                document_id=document_id,
                expected_revision=payload.expected_revision,
                payload=payload.model_dump(exclude={"expected_revision"}),
            )
            return serialize_record(rec)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.post("/annotations/documents/{document_id}/finalize", summary="Finalize an annotation record")
def post_finalize_document(document_id: str, payload: FinalizeIn, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rec = finalize_annotation(s, document_id=document_id, expected_revision=payload.expected_revision)
            return serialize_record(rec)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.get("/annotations/suggestions", summary="Optional Mode B assisted draft suggestions")
def get_suggestions(document_id: Annotated[str, Query()]) -> dict[str, Any]:
    return get_assisted_suggestions(document_id)


@annotations_router.get("/annotations/progress", summary="Annotation progress view")
def get_progress(settings: Config) -> dict[str, Any]:
    return get_summary(settings)


@annotations_router.get("/annotations/quality", summary="Run deterministic annotation quality audit")
def get_quality(settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            return run_quality_audit(s)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.get("/annotations/comparisons", summary="List 50 unordered cross-document comparison pairs")
def list_comparisons(settings: Config, case_code: Annotated[str | None, Query()] = None) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            ensure_scaffolds_initialized(s)
            stmt = select(ResearchReferenceComparison).order_by(ResearchReferenceComparison.case_code, ResearchReferenceComparison.doc_a_id, ResearchReferenceComparison.doc_b_id)
            if case_code:
                stmt = stmt.where(ResearchReferenceComparison.case_code == case_code)
            rows = list(s.execute(stmt).scalars())
            return [
                {
                    "id": str(r.id),
                    "case_code": r.case_code,
                    "state": r.state,
                    "doc_a_id": r.doc_a_id,
                    "doc_b_id": r.doc_b_id,
                    "label": r.label,
                    "discrepancy_code": r.discrepancy_code,
                    "rationale": r.rationale,
                    "revision": r.revision,
                }
                for r in rows
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.post("/annotations/comparisons", summary="Save cross-document comparison reference label")
def post_comparison(payload: SaveComparisonIn, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            a, b = sorted([payload.doc_a_id, payload.doc_b_id])
            row = s.execute(
                select(ResearchReferenceComparison).where(
                    ResearchReferenceComparison.case_code == payload.case_code,
                    ResearchReferenceComparison.doc_a_id == a,
                    ResearchReferenceComparison.doc_b_id == b,
                )
            ).scalar_one_or_none()
            if row is None:
                raise CaseServiceError("Comparison pair not found.", status_code=404, error_code="PAIR_NOT_FOUND")
            row.label = payload.label
            row.discrepancy_code = payload.discrepancy_code
            row.rationale = payload.rationale
            row.revision += 1
            s.flush()
            return {"id": str(row.id), "label": row.label, "revision": row.revision}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.get("/ground-truth/versions", summary="List frozen ground-truth releases")
def list_gt_versions(settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rows = list(s.execute(select(GroundTruthRelease).order_by(GroundTruthRelease.created_at.desc())).scalars())
            return [
                {
                    "id": str(r.id),
                    "version_tag": r.version_tag,
                    "schema_version": r.schema_version,
                    "dataset_partition": r.dataset_partition,
                    "included_documents": r.included_documents,
                    "independent_count": r.independent_count,
                    "assisted_count": r.assisted_count,
                    "unresolved_count": r.unresolved_count,
                    "checksum_sha256": r.checksum_sha256,
                    "is_test_only": r.is_test_only,
                    "release_notes": r.release_notes,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.post("/ground-truth/freeze", summary="Freeze an immutable ground-truth release snapshot")
def post_freeze_gt(payload: FreezeReleaseIn, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rel = freeze_ground_truth_release(s, version_tag=payload.version_tag, release_notes=payload.release_notes, is_test_only=payload.is_test_only)
            return {"id": str(rel.id), "version_tag": rel.version_tag, "checksum_sha256": rel.checksum_sha256, "included_documents": rel.included_documents}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@annotations_router.get("/ground-truth/export", summary="Export frozen ground-truth release JSON")
def export_gt(settings: Config, version_tag: Annotated[str, Query()]) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rel = s.execute(select(GroundTruthRelease).where(GroundTruthRelease.version_tag == version_tag)).scalar_one_or_none()
            if rel is None:
                raise CaseServiceError("Ground-truth version not found.", status_code=404, error_code="VERSION_NOT_FOUND")
            return Response(
                content=json.dumps(rel.snapshot, indent=2, ensure_ascii=False),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{version_tag}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc
