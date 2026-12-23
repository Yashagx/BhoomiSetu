"""Phase 4A Entity Intelligence persistence, caching, human match review, and relationship service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.entity.agent import EntityIntelligenceAgent
from core.contracts.entity_intelligence import (
    ENTITY_AGENT_VERSION_4A,
    MATCH_CONFIG_VERSION_4A,
    NORMALIZATION_RULE_VERSION_4A,
    EntityIntelligenceInput,
    compute_entity_cache_key,
)
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.models.entity_intelligence import (
    EntityCandidateMatchModel,
    EntityIntelligenceRun,
    EntityMatchReview,
    EntityMentionModel,
    ResolvedEntityModel,
    ResolvedRelationshipModel,
)
from core.db.models.intelligence import DocumentIntelligenceField, DocumentIntelligenceRun
from core.db.models.investigation import Document, InvestigationCase


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_entity(e: ResolvedEntityModel) -> dict[str, Any]:
    return {
        "id": str(e.id),
        "entity_run_id": str(e.entity_run_id),
        "investigation_case_id": str(e.investigation_case_id),
        "entity_type": e.entity_type,
        "display_name": e.display_name,
        "normalized_name": e.normalized_name,
        "original_script_names": list(e.original_script_names or []),
        "aliases": list(e.aliases or []),
        "roles": list(e.roles or []),
        "jurisdiction": dict(e.jurisdiction or {}),
        "mention_ids": list(e.mention_ids or []),
        "mention_count": len(e.mention_ids or []),
        "document_ids": list(e.document_ids or []),
        "document_count": len(e.document_ids or []),
        "resolution_status": e.resolution_status,
        "attributes": dict(e.attributes or {}),
        "created_at": e.created_at.isoformat(),
    }


def serialize_mention(m: EntityMentionModel) -> dict[str, Any]:
    return {
        "id": str(m.id),
        "mention_key": m.mention_key,
        "document_id": str(m.document_id),
        "document_version_id": str(m.document_version_id) if m.document_version_id else None,
        "intelligence_run_id": str(m.intelligence_run_id) if m.intelligence_run_id else None,
        "field_id": str(m.field_id) if m.field_id else None,
        "entity_type": m.entity_type,
        "semantic_role": m.semantic_role,
        "raw_value": m.raw_value,
        "normalized_value": m.normalized_value,
        "script": m.script,
        "source_page": m.source_page,
        "source_word_ids": list(m.source_word_ids or []),
        "supporting_text": m.supporting_text,
        "evidence_references": dict(m.evidence_references or {}),
        "extraction_method": m.extraction_method,
        "evidence_status": m.evidence_status,
        "human_review_status": m.human_review_status,
    }


def serialize_match(mc: EntityCandidateMatchModel) -> dict[str, Any]:
    return {
        "id": str(mc.id),
        "entity_run_id": str(mc.entity_run_id),
        "investigation_case_id": str(mc.investigation_case_id),
        "entity_type": mc.entity_type,
        "mention_a_key": mc.mention_a_key,
        "mention_b_key": mc.mention_b_key,
        "raw_value_a": mc.raw_value_a,
        "raw_value_b": mc.raw_value_b,
        "normalized_a": mc.normalized_a,
        "normalized_b": mc.normalized_b,
        "similarity_score": float(mc.similarity_score),
        "match_status": mc.match_status,
        "parcel_relation": mc.parcel_relation,
        "matching_features": list(mc.matching_features or []),
        "conflicting_features": list(mc.conflicting_features or []),
        "missing_attributes": list(mc.missing_attributes or []),
        "feature_contributions": dict(mc.feature_contributions or {}),
        "supporting_evidence": list(mc.supporting_evidence or []),
        "review_required": mc.review_required,
        "revision": mc.revision,
        "explanation": mc.explanation,
        "created_at": mc.created_at.isoformat(),
        "updated_at": mc.updated_at.isoformat(),
    }


def serialize_relationship(r: ResolvedRelationshipModel) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "source_entity_id": str(r.source_entity_id),
        "target_entity_id": str(r.target_entity_id),
        "relationship_type": r.relationship_type,
        "source_document_id": str(r.source_document_id),
        "source_document_version_id": str(r.source_document_version_id) if r.source_document_version_id else None,
        "supporting_field_ids": list(r.supporting_field_ids or []),
        "evidence_references": dict(r.evidence_references or {}),
        "extraction_method": r.extraction_method,
        "review_status": r.review_status,
        "uncertainty": r.uncertainty,
    }


def serialize_run(run: EntityIntelligenceRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "investigation_case_id": str(run.investigation_case_id),
        "agent_version": run.agent_version,
        "normalization_rule_version": run.normalization_rule_version,
        "matching_config_version": run.matching_config_version,
        "cache_key": run.cache_key,
        "cache_hit": run.cache_hit,
        "status": run.status,
        "summary": dict(run.summary or {}),
        "duration_ms": float(run.duration_ms) if run.duration_ms is not None else None,
        "warnings": list(run.warnings or []),
        "created_at": run.created_at.isoformat(),
    }


def _collect_prior_decisions(session: Session, case_id: uuid.UUID) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    confirmed: set[tuple[str, str]] = set()
    rejected: set[tuple[str, str]] = set()
    rows = list(
        session.execute(
            select(EntityCandidateMatchModel).where(
                EntityCandidateMatchModel.investigation_case_id == case_id,
                EntityCandidateMatchModel.match_status.in_(("HUMAN_CONFIRMED_MATCH", "HUMAN_REJECTED_MATCH")),
            )
        ).scalars()
    )
    for r in rows:
        pair = (min(r.mention_a_key, r.mention_b_key), max(r.mention_a_key, r.mention_b_key))
        if r.match_status == "HUMAN_CONFIRMED_MATCH":
            confirmed.add(pair)
        else:
            rejected.add(pair)
    return confirmed, rejected


def resolve_case_entities(
    session: Session,
    *,
    case_id: uuid.UUID,
    selected_document_ids: list[str] | None = None,
    force_reprocess: bool = False,
    request_id: str | None = None,
) -> tuple[EntityIntelligenceRun, bool]:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")

    doc_stmt = select(Document).where(Document.investigation_case_id == case_id, Document.archived_at.is_(None))
    if selected_document_ids:
        sel_uuids = [uuid.UUID(d) for d in selected_document_ids]
        doc_stmt = doc_stmt.where(Document.id.in_(sel_uuids))
    docs = list(session.execute(doc_stmt).scalars())
    if not docs:
        raise CaseServiceError("No eligible documents found in case.", status_code=409, error_code="NO_DOCUMENTS")

    docs_payload: list[dict[str, Any]] = []
    doc_ver_ids: list[str] = []
    intel_run_ids: list[str] = []
    field_revs: list[str] = []

    for d in docs:
        latest_run = session.execute(
            select(DocumentIntelligenceRun)
            .where(
                DocumentIntelligenceRun.document_id == d.id,
                DocumentIntelligenceRun.investigation_case_id == case_id,
                DocumentIntelligenceRun.status.in_(("COMPLETED", "PARTIAL")),
            )
            .order_by(DocumentIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest_run is None:
            continue
        fields = list(
            session.execute(
                select(DocumentIntelligenceField).where(DocumentIntelligenceField.intelligence_run_id == latest_run.id)
            ).scalars()
        )
        doc_ver_ids.append(str(latest_run.document_version_id))
        intel_run_ids.append(str(latest_run.id))
        for f in fields:
            field_revs.append(f"{f.id}:{f.revision}")

        canon = dict(latest_run.canonical_record or {})
        loc = dict(canon.get("location") or {})
        meas = list(canon.get("measurements") or [])
        area_sqm = meas[0].get("normalized_area_sqm") if meas else None
        docs_payload.append(
            {
                "document_id": str(d.id),
                "document_name": d.original_filename,
                "document_version_id": str(latest_run.document_version_id),
                "intelligence_run_id": str(latest_run.id),
                "state": loc.get("state") or case.state,
                "district": loc.get("district") or case.district,
                "village": loc.get("village"),
                "area_sqm": area_sqm,
                "fields": [
                    {
                        "field_id": str(f.id),
                        "field_group": f.field_group,
                        "field_name": f.field_name,
                        "semantic_role": f.semantic_role,
                        "raw_value": f.raw_value,
                        "normalized_value": f.normalized_value,
                        "human_value": f.human_value,
                        "page_number": f.page_number,
                        "source_word_ids": list(f.source_word_ids or []),
                        "supporting_text": f.supporting_text,
                        "extraction_method": f.extraction_method,
                        "evidence_match_status": f.evidence_match_status,
                        "review_status": f.review_status,
                    }
                    for f in fields
                ],
            }
        )

    if not docs_payload:
        raise CaseServiceError(
            "Run Document Intelligence on at least one document before discovering entities.",
            status_code=409,
            error_code="INTELLIGENCE_RUN_REQUIRED",
        )

    cache_key = compute_entity_cache_key(
        case_id=str(case_id),
        document_version_ids=doc_ver_ids,
        intelligence_run_ids=intel_run_ids,
        field_review_revisions=field_revs,
    )
    if not force_reprocess:
        cached = session.execute(
            select(EntityIntelligenceRun)
            .where(
                EntityIntelligenceRun.investigation_case_id == case_id,
                EntityIntelligenceRun.cache_key == cache_key,
                EntityIntelligenceRun.status == "COMPLETED",
            )
            .order_by(EntityIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if cached is not None:
            return cached, True

    confirmed_pairs, rejected_pairs = _collect_prior_decisions(session, case_id)
    agent = EntityIntelligenceAgent()
    result = agent.run(
        EntityIntelligenceInput(investigation_case_id=case_id),
        docs_payload=docs_payload,
        confirmed_pairs=confirmed_pairs,
        rejected_pairs=rejected_pairs,
    )

    run = EntityIntelligenceRun(
        investigation_case_id=case_id,
        agent_version=ENTITY_AGENT_VERSION_4A,
        normalization_rule_version=NORMALIZATION_RULE_VERSION_4A,
        matching_config_version=MATCH_CONFIG_VERSION_4A,
        cache_key=cache_key,
        cache_hit=False,
        status="COMPLETED",
        summary=result.summary,
        duration_ms=Decimal(str(result.duration_ms)),
        warnings=result.warnings,
    )
    session.add(run)
    session.flush()

    for m in result.mentions:
        session.add(
            EntityMentionModel(
                entity_run_id=run.id,
                investigation_case_id=case_id,
                mention_key=m.mention_id,
                document_id=uuid.UUID(m.document_id),
                document_version_id=uuid.UUID(m.document_version_id) if m.document_version_id else None,
                intelligence_run_id=uuid.UUID(m.intelligence_run_id) if m.intelligence_run_id else None,
                field_id=uuid.UUID(m.field_id) if m.field_id else None,
                entity_type=m.entity_type,
                semantic_role=m.semantic_role,
                raw_value=m.raw_value,
                normalized_value=m.normalized_value,
                script=m.script,
                source_page=m.source_page,
                source_word_ids=m.source_word_ids,
                supporting_text=m.supporting_text,
                evidence_references=m.evidence_references,
                extraction_method=m.extraction_method,
                evidence_status=m.evidence_status,
                human_review_status=m.human_review_status,
                context_attributes=m.context_attributes,
            )
        )

    entity_id_map: dict[str, uuid.UUID] = {}
    for e in result.entities:
        db_id = uuid.uuid4()
        entity_id_map[e.entity_id] = db_id
        session.add(
            ResolvedEntityModel(
                id=db_id,
                entity_run_id=run.id,
                investigation_case_id=case_id,
                entity_type=e.entity_type,
                display_name=e.display_name,
                normalized_name=e.normalized_name,
                original_script_names=e.original_script_names,
                aliases=e.aliases,
                roles=e.roles,
                jurisdiction=e.jurisdiction,
                mention_ids=e.mention_ids,
                document_ids=e.document_ids,
                resolution_status=e.resolution_status,
                attributes=e.attributes,
            )
        )

    for mc in result.matches:
        session.add(
            EntityCandidateMatchModel(
                entity_run_id=run.id,
                investigation_case_id=case_id,
                entity_type=mc.entity_type,
                mention_a_key=mc.mention_a_id,
                mention_b_key=mc.mention_b_id,
                raw_value_a=mc.raw_value_a,
                raw_value_b=mc.raw_value_b,
                normalized_a=mc.normalized_a,
                normalized_b=mc.normalized_b,
                similarity_score=Decimal(str(mc.similarity_score)),
                match_status=mc.match_status,
                parcel_relation=mc.parcel_relation,
                matching_features=mc.matching_features,
                conflicting_features=mc.conflicting_features,
                missing_attributes=mc.missing_attributes,
                feature_contributions=mc.feature_contributions,
                supporting_evidence=mc.supporting_evidence,
                review_required=mc.review_required,
                revision=1,
                explanation=mc.explanation,
            )
        )

    for r in result.relationships:
        src_db = entity_id_map.get(r.source_entity_id)
        tgt_db = entity_id_map.get(r.target_entity_id)
        if not src_db or not tgt_db:
            continue
        session.add(
            ResolvedRelationshipModel(
                entity_run_id=run.id,
                investigation_case_id=case_id,
                source_entity_id=src_db,
                target_entity_id=tgt_db,
                relationship_type=r.relationship_type,
                source_document_id=uuid.UUID(r.source_document_id),
                source_document_version_id=uuid.UUID(r.source_document_version_id) if r.source_document_version_id else None,
                supporting_field_ids=r.supporting_field_ids,
                evidence_references=r.evidence_references,
                extraction_method=r.extraction_method,
                review_status=r.review_status,
                uncertainty=r.uncertainty,
            )
        )

    record_audit_event(
        session,
        case_id=case_id,
        event_type="entity_intelligence_completed",
        resource_type="entity_intelligence_run",
        resource_id=str(run.id),
        action="resolve_entities",
        request_id=request_id,
        metadata={"entities": len(result.entities), "matches": len(result.matches), "relationships": len(result.relationships)},
    )
    session.flush()
    return run, False


def latest_entity_run(session: Session, case_id: uuid.UUID) -> EntityIntelligenceRun | None:
    return session.execute(
        select(EntityIntelligenceRun)
        .where(EntityIntelligenceRun.investigation_case_id == case_id)
        .order_by(EntityIntelligenceRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def review_entity_match(
    session: Session,
    *,
    case_id: uuid.UUID,
    match_id: uuid.UUID,
    action: str,
    expected_revision: int,
    reason: str | None = None,
    reviewer: str = "local_investigator",
    request_id: str | None = None,
) -> tuple[EntityCandidateMatchModel, EntityMatchReview]:
    if action not in {"CONFIRM_MATCH", "REJECT_MATCH", "KEEP_SEPARATE", "FLAG_UNCERTAIN", "REOPEN"}:
        raise CaseServiceError("Invalid match review action.", status_code=422, error_code="INVALID_ACTION")

    mc = session.get(EntityCandidateMatchModel, match_id)
    if mc is None or mc.investigation_case_id != case_id:
        raise CaseServiceError("Candidate match not found.", status_code=404, error_code="MATCH_NOT_FOUND")
    if mc.revision != expected_revision:
        raise CaseServiceError(
            f"Revision conflict: expected {expected_revision}, current is {mc.revision}.",
            status_code=409,
            error_code="REVISION_CONFLICT",
        )

    prev_status = mc.match_status
    new_status = {
        "CONFIRM_MATCH": "HUMAN_CONFIRMED_MATCH",
        "REJECT_MATCH": "HUMAN_REJECTED_MATCH",
        "KEEP_SEPARATE": "DISTINCT",
        "FLAG_UNCERTAIN": "REQUIRES_REVIEW",
        "REOPEN": "POSSIBLE_MATCH",
    }[action]

    mc.match_status = new_status
    mc.review_required = action in {"FLAG_UNCERTAIN", "REOPEN"}
    mc.revision += 1
    mc.updated_at = _utcnow()

    rev = EntityMatchReview(
        match_id=mc.id,
        investigation_case_id=case_id,
        action=action,
        previous_status=prev_status,
        new_status=new_status,
        reason=reason.strip() if reason else None,
        reviewer=reviewer[:128],
    )
    session.add(rev)
    record_audit_event(
        session,
        case_id=case_id,
        event_type="entity_match_reviewed",
        resource_type="entity_candidate_match",
        resource_id=str(mc.id),
        action=action.lower(),
        request_id=request_id,
        metadata={"new_status": new_status, "revision": mc.revision},
    )
    session.flush()
    return mc, rev
