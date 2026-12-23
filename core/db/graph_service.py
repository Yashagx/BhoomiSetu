"""Phase 4B PostgreSQL-backed Knowledge Graph query service (strict case isolation, zero N+1)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.case_service import CaseServiceError
from core.db.entity_service import (
    latest_entity_run,
    serialize_entity,
    serialize_match,
    serialize_mention,
    serialize_relationship,
)
from core.db.models.entity_intelligence import (
    EntityCandidateMatchModel,
    EntityIntelligenceRun,
    EntityMentionModel,
    ResolvedEntityModel,
    ResolvedRelationshipModel,
)
from core.db.models.investigation import InvestigationCase
from knowledge.graph.builder import build_knowledge_graph
from knowledge.graph.contracts import KnowledgeGraphPayload


def load_case_knowledge_graph(
    session: Session,
    *,
    case_id: uuid.UUID,
    entity_run_id: uuid.UUID | None = None,
    include_candidates: bool = False,
    node_types: set[str] | None = None,
    relationship_types: set[str] | None = None,
    evidence_statuses: set[str] | None = None,
    document_id: str | None = None,
    search: str | None = None,
) -> tuple[KnowledgeGraphPayload, float]:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")

    if entity_run_id is not None:
        run = session.get(EntityIntelligenceRun, entity_run_id)
        if run is None or run.investigation_case_id != case_id:
            raise CaseServiceError("Entity intelligence run not found.", status_code=404, error_code="RUN_NOT_FOUND")
    else:
        run = latest_entity_run(session, case_id)

    if run is None:
        return build_knowledge_graph(
            case_id=str(case_id),
            entity_run_id=None,
            entities=[],
            relationships=[],
            include_candidates=include_candidates,
        )

    # Single bulk query per table (zero N+1)
    entities = [
        serialize_entity(e)
        for e in session.execute(
            select(ResolvedEntityModel).where(ResolvedEntityModel.entity_run_id == run.id)
        ).scalars()
    ]
    relationships = [
        serialize_relationship(r)
        for r in session.execute(
            select(ResolvedRelationshipModel).where(ResolvedRelationshipModel.entity_run_id == run.id)
        ).scalars()
    ]
    mentions = [
        serialize_mention(m)
        for m in session.execute(
            select(EntityMentionModel).where(EntityMentionModel.entity_run_id == run.id)
        ).scalars()
    ]
    matches = [
        serialize_match(mc)
        for mc in session.execute(
            select(EntityCandidateMatchModel).where(EntityCandidateMatchModel.entity_run_id == run.id)
        ).scalars()
    ]

    return build_knowledge_graph(
        case_id=str(case_id),
        entity_run_id=str(run.id),
        entities=entities,
        relationships=relationships,
        matches=matches,
        mentions=mentions,
        include_candidates=include_candidates,
        node_types=node_types,
        relationship_types=relationship_types,
        evidence_statuses=evidence_statuses,
        document_id=document_id,
        search=search,
    )


def get_edge_evidence_detail(
    session: Session,
    *,
    case_id: uuid.UUID,
    edge_id: str,
) -> dict[str, Any]:
    payload, _ = load_case_knowledge_graph(session, case_id=case_id, include_candidates=True)
    edge = next((e for e in payload.edges if e.edge_id == edge_id), None)
    if edge is None:
        raise CaseServiceError("Graph edge not found in this case.", status_code=404, error_code="EDGE_NOT_FOUND")
    node_map = {n.node_id: n for n in payload.nodes}
    return {
        "edge": edge.model_dump(),
        "source_node": node_map[edge.source_node_id].model_dump() if edge.source_node_id in node_map else None,
        "target_node": node_map[edge.target_node_id].model_dump() if edge.target_node_id in node_map else None,
        "source_document_id": edge.source_document_id,
        "source_document_version_id": edge.source_document_version_id,
        "supporting_field_ids": edge.supporting_field_ids,
        "disclaimer": "Graph relationships reflect extracted documentary claims — NOT legally verified ownership.",
    }
