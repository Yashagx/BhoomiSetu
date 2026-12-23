"""Phase 4A FastAPI routes for Entity Intelligence Agent, Entity Explorer, Match Review, and Relationships."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select

from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError
from core.db.entity_service import (
    latest_entity_run,
    resolve_case_entities,
    review_entity_match,
    serialize_entity,
    serialize_match,
    serialize_mention,
    serialize_relationship,
    serialize_run,
)
from core.db.models.entity_intelligence import (
    EntityCandidateMatchModel,
    EntityIntelligenceRun,
    EntityMatchReview,
    EntityMentionModel,
    ResolvedEntityModel,
    ResolvedRelationshipModel,
)
from core.db.models.investigation import InvestigationCase
from core.db.session import session_scope

entities_router = APIRouter(prefix="/api/v1", tags=["entity-intelligence"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured.",
        )
    return settings.DATABASE_URL


class ResolveEntitiesIn(BaseModel):
    selected_document_ids: list[str] = Field(default_factory=list)
    force_reprocess: bool = False


class MatchReviewIn(BaseModel):
    action: str = Field(min_length=1, max_length=24)
    expected_revision: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=1000)
    reviewer: str = Field(default="local_investigator", max_length=128)


@entities_router.post("/cases/{case_id}/entities/resolve", summary="Run Entity Intelligence Agent for a case")
def post_resolve_entities(
    case_id: uuid.UUID,
    payload: ResolveEntitiesIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, hit = resolve_case_entities(
                session,
                case_id=case_id,
                selected_document_ids=payload.selected_document_ids or None,
                force_reprocess=payload.force_reprocess,
                request_id=req_id,
            )
            data = serialize_run(run)
            data["cache_hit"] = hit
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entities/runs", summary="List entity resolution runs for a case")
def get_entity_runs(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rows = list(
                session.execute(
                    select(EntityIntelligenceRun)
                    .where(EntityIntelligenceRun.investigation_case_id == case_id)
                    .order_by(EntityIntelligenceRun.created_at.desc())
                ).scalars()
            )
            return [serialize_run(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entities/summary", summary="Get case-level entity intelligence summary")
def get_entity_summary(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_entity_run(session, case_id)
            if run is None:
                return {"investigation_case_id": str(case_id), "has_run": False, "summary": {}}
            return {"investigation_case_id": str(case_id), "has_run": True, "run": serialize_run(run), "summary": dict(run.summary or {})}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entities", summary="List resolved candidate entities for a case")
def list_case_entities(
    case_id: uuid.UUID,
    settings: Config,
    entity_type: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_entity_run(session, case_id)
            if run is None:
                return {"items": [], "total": 0, "page": page, "page_size": page_size}
            stmt = select(ResolvedEntityModel).where(ResolvedEntityModel.entity_run_id == run.id)
            if entity_type:
                stmt = stmt.where(ResolvedEntityModel.entity_type == entity_type.upper())
            if search and search.strip():
                q = f"%{search.strip().lower()}%"
                stmt = stmt.where(or_(ResolvedEntityModel.normalized_name.ilike(q), ResolvedEntityModel.display_name.ilike(q)))
            rows = list(session.execute(stmt.order_by(ResolvedEntityModel.entity_type.asc(), ResolvedEntityModel.display_name.asc())).scalars())
            total = len(rows)
            sliced = rows[(page - 1) * page_size : page * page_size]
            return {"items": [serialize_entity(e) for e in sliced], "total": total, "page": page, "page_size": page_size}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entities/{entity_id}", summary="Get entity profile details")
def get_entity_detail(case_id: uuid.UUID, entity_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            e = session.get(ResolvedEntityModel, entity_id)
            if e is None or e.investigation_case_id != case_id:
                raise CaseServiceError("Entity not found.", status_code=404, error_code="ENTITY_NOT_FOUND")
            return serialize_entity(e)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entities/{entity_id}/mentions", summary="Get source mentions for an entity")
def get_entity_mentions(case_id: uuid.UUID, entity_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            e = session.get(ResolvedEntityModel, entity_id)
            if e is None or e.investigation_case_id != case_id:
                raise CaseServiceError("Entity not found.", status_code=404, error_code="ENTITY_NOT_FOUND")
            keys = list(e.mention_ids or [])
            if not keys:
                return []
            rows = list(
                session.execute(
                    select(EntityMentionModel).where(
                        EntityMentionModel.entity_run_id == e.entity_run_id,
                        EntityMentionModel.mention_key.in_(keys),
                    )
                ).scalars()
            )
            return [serialize_mention(m) for m in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entities/{entity_id}/relationships", summary="Get relationships for an entity")
def get_entity_relationships(case_id: uuid.UUID, entity_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            e = session.get(ResolvedEntityModel, entity_id)
            if e is None or e.investigation_case_id != case_id:
                raise CaseServiceError("Entity not found.", status_code=404, error_code="ENTITY_NOT_FOUND")
            rows = list(
                session.execute(
                    select(ResolvedRelationshipModel).where(
                        ResolvedRelationshipModel.entity_run_id == e.entity_run_id,
                        or_(
                            ResolvedRelationshipModel.source_entity_id == e.id,
                            ResolvedRelationshipModel.target_entity_id == e.id,
                        ),
                    )
                ).scalars()
            )
            return [serialize_relationship(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entity-matches", summary="List candidate entity matches for a case")
def list_entity_matches(
    case_id: uuid.UUID,
    settings: Config,
    match_status: Annotated[str | None, Query()] = None,
) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_entity_run(session, case_id)
            if run is None:
                return []
            stmt = select(EntityCandidateMatchModel).where(EntityCandidateMatchModel.entity_run_id == run.id)
            if match_status:
                stmt = stmt.where(EntityCandidateMatchModel.match_status == match_status.upper())
            rows = list(session.execute(stmt.order_by(EntityCandidateMatchModel.similarity_score.desc())).scalars())
            return [serialize_match(mc) for mc in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/entity-matches/{match_id}", summary="Get candidate match explanation and review history")
def get_entity_match_detail(case_id: uuid.UUID, match_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            mc = session.get(EntityCandidateMatchModel, match_id)
            if mc is None or mc.investigation_case_id != case_id:
                raise CaseServiceError("Candidate match not found.", status_code=404, error_code="MATCH_NOT_FOUND")
            revs = list(
                session.execute(
                    select(EntityMatchReview)
                    .where(EntityMatchReview.match_id == mc.id)
                    .order_by(EntityMatchReview.created_at.asc())
                ).scalars()
            )
            return {
                "match": serialize_match(mc),
                "review_history": [
                    {
                        "id": str(r.id),
                        "action": r.action,
                        "previous_status": r.previous_status,
                        "new_status": r.new_status,
                        "reason": r.reason,
                        "reviewer": r.reviewer,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in revs
                ],
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.post("/cases/{case_id}/entity-matches/{match_id}/review", summary="Submit human match review decision")
def post_entity_match_review(
    case_id: uuid.UUID,
    match_id: uuid.UUID,
    payload: MatchReviewIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            mc, rev = review_entity_match(
                session,
                case_id=case_id,
                match_id=match_id,
                action=payload.action.upper(),
                expected_revision=payload.expected_revision,
                reason=payload.reason,
                reviewer=payload.reviewer,
                request_id=req_id,
            )
            return {
                "match": serialize_match(mc),
                "review": {
                    "id": str(rev.id),
                    "action": rev.action,
                    "previous_status": rev.previous_status,
                    "new_status": rev.new_status,
                    "reason": rev.reason,
                    "reviewer": rev.reviewer,
                    "created_at": rev.created_at.isoformat(),
                },
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@entities_router.get("/cases/{case_id}/relationships", summary="List all evidence-supported relationships in a case")
def list_case_relationships(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_entity_run(session, case_id)
            if run is None:
                return []
            rows = list(
                session.execute(
                    select(ResolvedRelationshipModel).where(ResolvedRelationshipModel.entity_run_id == run.id)
                ).scalars()
            )
            return [serialize_relationship(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc
