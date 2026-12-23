"""Deterministic NetworkX MultiDiGraph builder, statistics, neighbourhood explorer, path finder, and safe exports."""

from __future__ import annotations

import csv
import io
import time
from collections import Counter
from typing import Any

import networkx as nx

from knowledge.graph.contracts import (
    GraphEdge,
    GraphNode,
    GraphStatistics,
    KnowledgeGraphPayload,
    PathResult,
    PathStep,
    compute_graph_cache_key,
    csv_safe,
)

_MAX_CANDIDATE_OVERLAY_EDGES = 60


def _to_multidigraph(
    nodes: list[GraphNode],
    edges: list[GraphEdge],
    *,
    include_candidates: bool = True,
) -> nx.MultiDiGraph:
    G = nx.MultiDiGraph()
    for n in nodes:
        G.add_node(n.node_id, data=n)
    for e in edges:
        if e.is_candidate_overlay and not include_candidates:
            continue
        if e.source_node_id in G and e.target_node_id in G:
            G.add_edge(e.source_node_id, e.target_node_id, key=e.edge_id, data=e)
    return G


def build_knowledge_graph(
    *,
    case_id: str,
    entity_run_id: str | None,
    entities: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    matches: list[dict[str, Any]] | None = None,
    mentions: list[dict[str, Any]] | None = None,
    include_candidates: bool = False,
    node_types: set[str] | None = None,
    relationship_types: set[str] | None = None,
    evidence_statuses: set[str] | None = None,
    document_id: str | None = None,
    search: str | None = None,
    max_nodes: int = 400,
) -> tuple[KnowledgeGraphPayload, float]:
    """Build a deterministic, case-isolated knowledge graph payload using NetworkX."""
    t0 = time.perf_counter()
    warnings: list[str] = []

    if not entity_run_id or not entities:
        empty_rev = compute_graph_cache_key(
            case_id=case_id,
            entity_run_id=entity_run_id or "none",
            match_revisions=[],
            include_candidates=include_candidates,
            filters_key="empty",
        )
        return (
            KnowledgeGraphPayload(
                investigation_case_id=case_id,
                entity_run_id=entity_run_id,
                graph_revision=empty_rev,
                warnings=["No resolved entities found for this investigation."],
            ),
            round((time.perf_counter() - t0) * 1000, 2),
        )

    # Index mentions by mention_key to attach evidence summaries & map candidate match endpoints
    mention_by_key = {str(m.get("mention_key") or m.get("id")): m for m in (mentions or [])}
    mention_to_entity_id: dict[str, str] = {}
    nodes_all: list[GraphNode] = []
    valid_node_ids: set[str] = set()

    for e in entities:
        nid = str(e["id"])
        e_case = str(e.get("investigation_case_id") or case_id)
        if e_case != case_id:
            warnings.append(f"Blocked cross-case entity reference {nid}.")
            continue
        m_ids = list(e.get("mention_ids") or [])
        for mk in m_ids:
            mention_to_entity_id[str(mk)] = nid
        doc_ids = list(e.get("document_ids") or [])
        ev_statuses = [str(mention_by_key[mk].get("evidence_status")) for mk in m_ids if mk in mention_by_key]
        best_ev = (
            "EXACT_MATCH"
            if "EXACT_MATCH" in ev_statuses
            else "NORMALIZED_MATCH"
            if "NORMALIZED_MATCH" in ev_statuses
            else ev_statuses[0]
            if ev_statuses
            else "EXTRACTED"
        )
        node = GraphNode(
            node_id=nid,
            investigation_case_id=case_id,
            node_type=str(e.get("entity_type") or "PERSON"),  # type: ignore[arg-type]
            source_entity_id=nid,
            display_label=str(e.get("display_name") or nid)[:120],
            original_label=str(e.get("display_name") or nid),
            normalized_label=str(e.get("normalized_name") or ""),
            aliases=list(e.get("aliases") or []),
            original_script_names=list(e.get("original_script_names") or []),
            roles=list(e.get("roles") or []),
            evidence_status=best_ev,
            resolution_status=str(e.get("resolution_status") or "SINGLETON_CANDIDATE"),
            review_status="HUMAN_CONFIRMED" if any(mention_by_key.get(mk, {}).get("human_review_status") == "HUMAN_CONFIRMED" for mk in m_ids) else "EXTRACTED",
            mention_count=len(m_ids),
            supporting_document_count=len(doc_ids),
            source_reference_count=sum(len(mention_by_key.get(mk, {}).get("source_word_ids") or []) for mk in m_ids),
            metadata={"document_ids": doc_ids, "jurisdiction": e.get("jurisdiction") or {}},
        )
        nodes_all.append(node)
        valid_node_ids.add(nid)

    # Documentary edges (verified endpoints only, no duplicate identical edges)
    edges_all: list[GraphEdge] = []
    seen_edge_keys: set[tuple[str, str, str, str]] = set()
    skipped_invalid = 0
    for r in relationships:
        src = str(r.get("source_entity_id") or "")
        tgt = str(r.get("target_entity_id") or "")
        if src not in valid_node_ids or tgt not in valid_node_ids:
            skipped_invalid += 1
            continue
        rtype = str(r.get("relationship_type") or "ASSOCIATED_WITH")
        doc_id = str(r.get("source_document_id") or "") or None
        dedupe = (src, tgt, rtype, doc_id or "")
        if dedupe in seen_edge_keys:
            continue
        seen_edge_keys.add(dedupe)
        rev_st = str(r.get("review_status") or "EXTRACTED")
        sup_fields = list(r.get("supporting_field_ids") or [])
        origin = (
            "HUMAN_CONFIRMED"
            if rev_st == "HUMAN_CONFIRMED"
            else "UNCERTAIN_CLAIM"
            if r.get("uncertainty")
            else "DOCUMENTARY_CLAIM"
        )
        edges_all.append(
            GraphEdge(
                edge_id=str(r.get("id") or f"e:{src}:{tgt}:{rtype}"),
                source_node_id=src,
                target_node_id=tgt,
                relationship_type=rtype,
                direction="directed",
                source_document_id=doc_id,
                source_document_version_id=str(r.get("source_document_version_id") or "") or None,
                supporting_field_ids=sup_fields,
                evidence_match_status="EVIDENCE_SUPPORTED" if sup_fields else "MISSING_EVIDENCE",
                relationship_origin=origin,  # type: ignore[arg-type]
                review_status=rev_st,
                uncertainty_reason=r.get("uncertainty"),
                metadata=dict(r.get("evidence_references") or {}),
            )
        )
    if skipped_invalid:
        warnings.append(f"Skipped {skipped_invalid} relationship(s) with missing or invalid endpoints.")

    # Optional candidate identity overlay (default OFF; excludes REJECTED / CONFLICTING identities)
    match_revs: list[str] = []
    candidate_links_available = 0
    candidate_links_displayed = 0
    if matches:
        eligible = sorted(
            (
                m
                for m in matches
                if str(m.get("match_status")) in {"STRONG_CANDIDATE", "POSSIBLE_MATCH", "HUMAN_CONFIRMED_MATCH"}
            ),
            key=lambda x: float(x.get("similarity_score") or 0.0),
            reverse=True,
        )
        candidate_links_available = len(eligible)
        for m in eligible:
            match_revs.append(f"{m.get('id')}:{m.get('revision', 1)}")
        if include_candidates:
            added = 0
            for m in eligible:
                if added >= _MAX_CANDIDATE_OVERLAY_EDGES:
                    warnings.append(f"Candidate overlay capped at {_MAX_CANDIDATE_OVERLAY_EDGES} strongest links.")
                    break
                sa = mention_to_entity_id.get(str(m.get("mention_a_key")))
                tb = mention_to_entity_id.get(str(m.get("mention_b_key")))
                if not sa or not tb or sa == tb:
                    continue
                if sa not in valid_node_ids or tb not in valid_node_ids:
                    continue
                m_status = str(m.get("match_status"))
                edges_all.append(
                    GraphEdge(
                        edge_id=f"match:{m.get('id')}",
                        source_node_id=sa,
                        target_node_id=tb,
                        relationship_type="POSSIBLE_SAME_AS",
                        direction="undirected",
                        evidence_match_status=m_status,
                        relationship_origin="HUMAN_CONFIRMED" if m_status == "HUMAN_CONFIRMED_MATCH" else "PROPOSED_IDENTITY_MATCH",
                        review_status=m_status,
                        uncertainty_reason=str(m.get("explanation") or "Heuristic candidate match — NOT verified identity."),
                        is_candidate_overlay=True,
                        metadata={
                            "match_id": str(m.get("id")),
                            "similarity_score": float(m.get("similarity_score") or 0.0),
                            "matching_features": m.get("matching_features") or [],
                            "conflicting_features": m.get("conflicting_features") or [],
                        },
                    )
                )
                added += 1
            candidate_links_displayed = added

    # Compute available filters BEFORE applying user filters
    avail_filters = {
        "node_types": sorted({n.node_type for n in nodes_all}),
        "relationship_types": sorted({e.relationship_type for e in edges_all}),
        "evidence_statuses": sorted({e.evidence_match_status for e in edges_all}),
        "document_ids": sorted({e.source_document_id for e in edges_all if e.source_document_id}),
    }

    # Apply requested filters
    nodes_f = list(nodes_all)
    if node_types:
        nt_up = {x.upper() for x in node_types}
        nodes_f = [n for n in nodes_f if n.node_type in nt_up]
    if search and search.strip():
        q = search.strip().lower()
        nodes_f = [
            n
            for n in nodes_f
            if q in n.display_label.lower()
            or q in n.normalized_label.lower()
            or any(q in a.lower() for a in n.aliases)
        ]
    if document_id:
        nodes_f = [
            n
            for n in nodes_f
            if document_id in (n.metadata.get("document_ids") or []) or n.source_entity_id == document_id
        ]

    truncated = False
    if len(nodes_f) > max_nodes:
        nodes_f = nodes_f[:max_nodes]
        truncated = True
        warnings.append(f"Graph truncated to {max_nodes} nodes; apply filters or neighbourhood focus.")

    f_node_ids = {n.node_id for n in nodes_f}
    edges_f = [e for e in edges_all if e.source_node_id in f_node_ids and e.target_node_id in f_node_ids]
    if relationship_types:
        rt_up = {x.upper() for x in relationship_types}
        edges_f = [e for e in edges_f if e.relationship_type in rt_up]
    if evidence_statuses:
        es_up = {x.upper() for x in evidence_statuses}
        edges_f = [e for e in edges_f if e.evidence_match_status in es_up]

    # Statistics computed strictly on the documentary MultiDiGraph projection (excluding candidate overlay!)
    G_doc = _to_multidigraph(nodes_f, edges_f, include_candidates=False)
    n_cnt = G_doc.number_of_nodes()
    e_cnt = G_doc.number_of_edges()
    nt_counts = Counter(n.node_type for n in nodes_f)
    rt_counts = Counter(e.relationship_type for e in edges_f if not e.is_candidate_overlay)
    wcc = nx.number_weakly_connected_components(G_doc) if n_cnt else 0
    scc = nx.number_strongly_connected_components(G_doc) if n_cnt else 0
    isolated = nx.number_of_isolates(G_doc) if n_cnt else 0
    avg_deg = round((2 * e_cnt) / n_cnt, 3) if n_cnt else 0.0
    simple_edges = len({(e.source_node_id, e.target_node_id) for e in edges_f if not e.is_candidate_overlay})
    density = round(simple_edges / (n_cnt * (n_cnt - 1)), 4) if n_cnt > 1 else 0.0

    stats = GraphStatistics(
        total_nodes=n_cnt,
        total_relationships=e_cnt,
        unique_node_types=len(nt_counts),
        unique_relationship_types=len(rt_counts),
        node_type_counts=dict(nt_counts),
        relationship_type_counts=dict(rt_counts),
        person_count=nt_counts.get("PERSON", 0),
        parcel_count=nt_counts.get("LAND_PARCEL", 0),
        document_count=nt_counts.get("DOCUMENT", 0),
        organization_count=nt_counts.get("ORGANIZATION", 0) + nt_counts.get("GOVERNMENT_AUTHORITY", 0),
        transaction_count=nt_counts.get("TRANSACTION", 0),
        weakly_connected_components=wcc,
        strongly_connected_components=scc,
        isolated_nodes=isolated,
        average_degree=avg_deg,
        density=density,
        evidence_supported_edges=sum(1 for e in edges_f if not e.is_candidate_overlay and e.supporting_field_ids),
        uncertain_edges=sum(1 for e in edges_f if not e.is_candidate_overlay and e.uncertainty_reason),
        proposed_identity_links=candidate_links_available,
        candidate_links_total=candidate_links_available,
        candidate_links_displayed=candidate_links_displayed,
        candidate_links_omitted=max(0, candidate_links_available - candidate_links_displayed),
        human_confirmed_edges=sum(1 for e in edges_f if e.review_status in {"HUMAN_CONFIRMED", "HUMAN_CONFIRMED_MATCH"}),
    )

    rev = compute_graph_cache_key(
        case_id=case_id,
        entity_run_id=entity_run_id,
        match_revisions=match_revs,
        include_candidates=include_candidates,
        filters_key=f"{sorted(node_types or [])}|{sorted(relationship_types or [])}|{document_id or ''}|{search or ''}",
    )

    return (
        KnowledgeGraphPayload(
            investigation_case_id=case_id,
            entity_run_id=entity_run_id,
            graph_revision=rev,
            nodes=nodes_f,
            edges=edges_f,
            statistics=stats,
            available_filters=avail_filters,
            warnings=warnings,
            truncated=truncated,
        ),
        round((time.perf_counter() - t0) * 1000, 2),
    )


def extract_neighbourhood(
    payload: KnowledgeGraphPayload,
    node_id: str,
    *,
    depth: int = 1,
    include_candidates: bool = False,
) -> KnowledgeGraphPayload:
    """Bounded 1- or 2-hop ego-graph extraction preserving the selected node."""
    clamped = max(1, min(depth, 2))
    G = _to_multidigraph(payload.nodes, payload.edges, include_candidates=include_candidates)
    if node_id not in G:
        return payload.model_copy(update={"nodes": [], "edges": [], "warnings": [f"Node {node_id} not found in case graph."]})
    U = G.to_undirected()
    ego_nodes = set(nx.ego_graph(U, node_id, radius=clamped).nodes())
    sub_nodes = [n for n in payload.nodes if n.node_id in ego_nodes]
    sub_edges = [
        e
        for e in payload.edges
        if e.source_node_id in ego_nodes and e.target_node_id in ego_nodes and (include_candidates or not e.is_candidate_overlay)
    ]
    return payload.model_copy(update={"nodes": sub_nodes, "edges": sub_edges})


def find_evidence_path(
    payload: KnowledgeGraphPayload,
    source_node_id: str,
    target_node_id: str,
    *,
    max_depth: int = 4,
    include_uncertain: bool = False,
    directed: bool = False,
) -> PathResult:
    """Bounded NetworkX shortest-path finder with deterministic explanation (zero LLM calls)."""
    clamped_depth = max(1, min(max_depth, 8))
    node_map = {n.node_id: n for n in payload.nodes}
    if source_node_id not in node_map or target_node_id not in node_map:
        return PathResult(
            found=False,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            directed=directed,
            explanation="No supported connection found — source or target node not in graph.",
        )

    G = _to_multidigraph(payload.nodes, payload.edges, include_candidates=include_uncertain)
    H: nx.Graph | nx.DiGraph = nx.DiGraph() if directed else nx.Graph()
    for nid in G.nodes():
        H.add_node(nid)
    for u, v, _k, data in G.edges(keys=True, data=True):
        edge: GraphEdge = data["data"]
        if not H.has_edge(u, v):
            H.add_edge(u, v, edge=edge, edge_dir=f"{u}->{v}")

    try:
        node_path = nx.shortest_path(H, source=source_node_id, target=target_node_id)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return PathResult(
            found=False,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            directed=directed,
            explanation="No supported connection found.",
        )

    hops = len(node_path) - 1
    if hops > clamped_depth:
        return PathResult(
            found=False,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            directed=directed,
            explanation=f"No supported connection found within max depth {clamped_depth} (shortest requires {hops} hops).",
        )

    steps: list[PathStep] = []
    uses_cand = False
    for i in range(hops):
        u, v = node_path[i], node_path[i + 1]
        ed: GraphEdge = H[u][v]["edge"]
        if ed.is_candidate_overlay:
            uses_cand = True
        steps.append(
            PathStep(
                step_index=i + 1,
                source_node_id=u,
                source_label=node_map[u].display_label,
                relationship_type=ed.relationship_type,
                direction="forward" if ed.source_node_id == u else "reverse",
                target_node_id=v,
                target_label=node_map[v].display_label,
                edge_id=ed.edge_id,
                source_document_id=ed.source_document_id,
                evidence_status=ed.evidence_match_status,
                review_status=ed.review_status,
                is_candidate_overlay=ed.is_candidate_overlay,
            )
        )

    expl_parts = [f"{s.source_label} —[{s.relationship_type}]→ {s.target_label}" for s in steps]
    warning = (
        "This connection depends on one or more unconfirmed candidate identity matches."
        if uses_cand
        else None
    )
    return PathResult(
        found=True,
        source_node_id=source_node_id,
        target_node_id=target_node_id,
        directed=directed,
        uses_candidate_overlay=uses_cand,
        hop_count=hops,
        steps=steps,
        explanation=" ; ".join(expl_parts),
        warning=warning,
    )


def build_graph_export_json(payload: KnowledgeGraphPayload) -> dict[str, Any]:
    return {
        "graph_revision": payload.graph_revision,
        "schema_version": payload.schema_version,
        "investigation_case_id": payload.investigation_case_id,
        "entity_run_id": payload.entity_run_id,
        "generated_at": payload.generated_at,
        "statistics": payload.statistics.model_dump(),
        "nodes": [n.model_dump() for n in payload.nodes],
        "edges": [e.model_dump() for e in payload.edges],
        "warnings": payload.warnings,
        "disclaimer": "Evidence-grounded graph projection only — NOT legal ownership, fraud, or title verification.",
    }


def build_graph_export_csv(payload: KnowledgeGraphPayload) -> str:
    node_labels = {n.node_id: n.display_label for n in payload.nodes}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "edge_id",
            "source_node_id",
            "source_label",
            "relationship_type",
            "target_node_id",
            "target_label",
            "source_document_id",
            "evidence_status",
            "review_status",
            "relationship_origin",
            "is_candidate_overlay",
        ]
    )
    for e in payload.edges:
        writer.writerow(
            [
                csv_safe(e.edge_id),
                csv_safe(e.source_node_id),
                csv_safe(node_labels.get(e.source_node_id, e.source_node_id)),
                csv_safe(e.relationship_type),
                csv_safe(e.target_node_id),
                csv_safe(node_labels.get(e.target_node_id, e.target_node_id)),
                csv_safe(e.source_document_id or ""),
                csv_safe(e.evidence_match_status),
                csv_safe(e.review_status),
                csv_safe(e.relationship_origin),
                csv_safe(str(e.is_candidate_overlay)),
            ]
        )
    return buf.getvalue()
