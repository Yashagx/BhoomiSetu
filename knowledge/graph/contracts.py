"""Phase 4B typed Pydantic contracts for Evidence-Grounded Knowledge Graph (NetworkX + Cytoscape.js)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

GRAPH_SCHEMA_VERSION_4B = "knowledge_graph_v1.0.0"

NodeTypeLiteral = Literal[
    "PERSON",
    "LAND_PARCEL",
    "DOCUMENT",
    "DOCUMENT_VERSION",
    "ORGANIZATION",
    "GOVERNMENT_AUTHORITY",
    "TRANSACTION",
    "EVENT",
    "INVESTIGATION",
]

EdgeOriginLiteral = Literal[
    "DOCUMENTARY_CLAIM",
    "HUMAN_CONFIRMED",
    "PROPOSED_IDENTITY_MATCH",
    "UNCERTAIN_CLAIM",
]


class GraphNode(BaseModel):
    node_id: str
    investigation_case_id: str
    node_type: NodeTypeLiteral
    source_entity_id: str | None = None
    display_label: str
    original_label: str
    normalized_label: str
    aliases: list[str] = Field(default_factory=list)
    original_script_names: list[str] = Field(default_factory=list)
    roles: list[str] = Field(default_factory=list)
    evidence_status: str = "EXTRACTED"
    resolution_status: str = "SINGLETON_CANDIDATE"
    review_status: str = "EXTRACTED"
    mention_count: int = 0
    supporting_document_count: int = 0
    source_reference_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    edge_id: str
    source_node_id: str
    target_node_id: str
    relationship_type: str
    direction: Literal["directed", "undirected"] = "directed"
    source_document_id: str | None = None
    source_document_version_id: str | None = None
    supporting_field_ids: list[str] = Field(default_factory=list)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    evidence_match_status: str = "EXTRACTED"
    relationship_origin: EdgeOriginLiteral = "DOCUMENTARY_CLAIM"
    review_status: str = "EXTRACTED"
    uncertainty_reason: str | None = None
    applicable_date: str | None = None
    is_candidate_overlay: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphStatistics(BaseModel):
    projection: str = "documentary_multidigraph_excluding_candidate_overlay"
    total_nodes: int = 0
    total_relationships: int = 0
    unique_node_types: int = 0
    unique_relationship_types: int = 0
    node_type_counts: dict[str, int] = Field(default_factory=dict)
    relationship_type_counts: dict[str, int] = Field(default_factory=dict)
    person_count: int = 0
    parcel_count: int = 0
    document_count: int = 0
    organization_count: int = 0
    transaction_count: int = 0
    weakly_connected_components: int = 0
    strongly_connected_components: int = 0
    isolated_nodes: int = 0
    average_degree: float = 0.0
    density: float = 0.0
    density_denominator: str = "N * (N - 1) directed simple pairs"
    evidence_supported_edges: int = 0
    uncertain_edges: int = 0
    proposed_identity_links: int = 0
    candidate_links_total: int = 0
    candidate_links_displayed: int = 0
    candidate_links_omitted: int = 0
    human_confirmed_edges: int = 0


class PathStep(BaseModel):
    step_index: int
    source_node_id: str
    source_label: str
    relationship_type: str
    direction: str
    target_node_id: str
    target_label: str
    edge_id: str
    source_document_id: str | None = None
    evidence_status: str = "EXTRACTED"
    review_status: str = "EXTRACTED"
    is_candidate_overlay: bool = False


class PathResult(BaseModel):
    found: bool
    source_node_id: str
    target_node_id: str
    directed: bool = True
    uses_candidate_overlay: bool = False
    hop_count: int = 0
    steps: list[PathStep] = Field(default_factory=list)
    explanation: str = ""
    warning: str | None = None


class KnowledgeGraphPayload(BaseModel):
    investigation_case_id: str
    entity_run_id: str | None = None
    graph_revision: str
    schema_version: str = GRAPH_SCHEMA_VERSION_4B
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    statistics: GraphStatistics = Field(default_factory=GraphStatistics)
    available_filters: dict[str, list[str]] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    truncated: bool = False
    generated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


def compute_graph_cache_key(
    *,
    case_id: str,
    entity_run_id: str,
    match_revisions: list[str],
    include_candidates: bool,
    filters_key: str,
) -> str:
    payload = {
        "case_id": case_id,
        "entity_run_id": entity_run_id,
        "match_revisions": sorted(match_revisions),
        "include_candidates": include_candidates,
        "filters_key": filters_key,
        "schema_version": GRAPH_SCHEMA_VERSION_4B,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def csv_safe(val: Any) -> str:
    """Protect CSV exports against spreadsheet formula injection (=, +, -, @, tab, CR)."""
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s
