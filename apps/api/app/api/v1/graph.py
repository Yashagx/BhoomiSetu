"""Phase 4B FastAPI endpoints for Evidence-Grounded Knowledge Graph (NetworkX projection + exports)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError
from core.db.graph_service import get_edge_evidence_detail, load_case_knowledge_graph
from core.db.session import session_scope
from knowledge.graph.builder import (
    build_graph_export_csv,
    build_graph_export_json,
    extract_neighbourhood,
    find_evidence_path,
)

graph_router = APIRouter(prefix="/api/v1", tags=["knowledge-graph"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured.",
        )
    return settings.DATABASE_URL


def _split_csv_set(val: str | None) -> set[str] | None:
    if not val or not val.strip():
        return None
    parts = {p.strip().upper() for p in val.split(",") if p.strip()}
    return parts or None


@graph_router.get("/cases/{case_id}/graph", summary="Load case knowledge graph (nodes, edges, statistics, filters)")
def get_case_graph(
    case_id: uuid.UUID,
    settings: Config,
    include_candidates: bool = False,
    node_types: Annotated[str | None, Query()] = None,
    relationship_types: Annotated[str | None, Query()] = None,
    evidence_statuses: Annotated[str | None, Query()] = None,
    document_id: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    entity_run_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, ms = load_case_knowledge_graph(
                session,
                case_id=case_id,
                entity_run_id=entity_run_id,
                include_candidates=include_candidates,
                node_types=_split_csv_set(node_types),
                relationship_types=_split_csv_set(relationship_types),
                evidence_statuses=_split_csv_set(evidence_statuses),
                document_id=document_id,
                search=search,
            )
            data = payload.model_dump()
            data["build_duration_ms"] = ms
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/summary", summary="Get NetworkX graph statistics for a case")
def get_case_graph_summary(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, ms = load_case_knowledge_graph(session, case_id=case_id, include_candidates=False)
            return {
                "investigation_case_id": str(case_id),
                "entity_run_id": payload.entity_run_id,
                "graph_revision": payload.graph_revision,
                "statistics": payload.statistics.model_dump(),
                "build_duration_ms": ms,
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/nodes/{node_id}", summary="Inspect a single graph node and its incident edges")
def get_graph_node(case_id: uuid.UUID, node_id: str, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, _ = load_case_knowledge_graph(session, case_id=case_id, include_candidates=True)
            node = next((n for n in payload.nodes if n.node_id == node_id), None)
            if node is None:
                raise CaseServiceError("Node not found in this case graph.", status_code=404, error_code="NODE_NOT_FOUND")
            incident = [e.model_dump() for e in payload.edges if e.source_node_id == node_id or e.target_node_id == node_id]
            return {"node": node.model_dump(), "edges": incident}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/edges/{edge_id}", summary="Inspect a single graph edge")
def get_graph_edge(case_id: uuid.UUID, edge_id: str, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            return get_edge_evidence_detail(session, case_id=case_id, edge_id=edge_id)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/evidence/{edge_id}", summary="Get supporting evidence for a graph edge")
def get_graph_edge_evidence(case_id: uuid.UUID, edge_id: str, settings: Config) -> dict[str, Any]:
    return get_graph_edge(case_id, edge_id, settings)


@graph_router.get("/cases/{case_id}/graph/neighbourhood", summary="Bounded 1- or 2-hop neighbourhood subgraph")
def get_graph_neighbourhood(
    case_id: uuid.UUID,
    node_id: Annotated[str, Query()],
    settings: Config,
    depth: Annotated[int, Query(ge=1, le=2)] = 1,
    include_candidates: bool = False,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, _ = load_case_knowledge_graph(session, case_id=case_id, include_candidates=include_candidates)
            sub = extract_neighbourhood(payload, node_id, depth=depth, include_candidates=include_candidates)
            return sub.model_dump()
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/path", summary="Find evidence-backed shortest connection path between two entities")
def get_graph_path(
    case_id: uuid.UUID,
    source_node_id: Annotated[str, Query()],
    target_node_id: Annotated[str, Query()],
    settings: Config,
    max_depth: Annotated[int, Query(ge=1, le=8)] = 4,
    include_uncertain: bool = False,
    directed: bool = False,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, _ = load_case_knowledge_graph(session, case_id=case_id, include_candidates=include_uncertain)
            res = find_evidence_path(
                payload,
                source_node_id,
                target_node_id,
                max_depth=max_depth,
                include_uncertain=include_uncertain,
                directed=directed,
            )
            return res.model_dump()
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/search", summary="Search nodes inside a case graph")
def search_graph_nodes(
    case_id: uuid.UUID,
    q: Annotated[str, Query()],
    settings: Config,
) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, _ = load_case_knowledge_graph(session, case_id=case_id, search=q)
            return [n.model_dump() for n in payload.nodes]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@graph_router.get("/cases/{case_id}/graph/export", summary="Export sanitized knowledge graph (JSON or formula-safe CSV)")
def export_case_graph(
    case_id: uuid.UUID,
    settings: Config,
    export_format: Annotated[str, Query(alias="format")] = "json",
    include_candidates: bool = False,
) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            payload, _ = load_case_knowledge_graph(session, case_id=case_id, include_candidates=include_candidates)
            if export_format.lower() == "csv":
                csv_text = build_graph_export_csv(payload)
                return Response(
                    content=csv_text,
                    media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="bhoomisetu-graph-{str(case_id)[:8]}.csv"'},
                )
            import json

            json_text = json.dumps(build_graph_export_json(payload), ensure_ascii=False, indent=2)
            return Response(
                content=json_text,
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="bhoomisetu-graph-{str(case_id)[:8]}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc
