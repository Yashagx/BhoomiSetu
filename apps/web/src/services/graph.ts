import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string): Promise<T> {
  const res = await fetchJson<T>(path);
  return res.data;
}

export interface GraphNode {
  node_id: string;
  investigation_case_id: string;
  node_type: string;
  source_entity_id: string | null;
  display_label: string;
  original_label: string;
  normalized_label: string;
  aliases: string[];
  original_script_names: string[];
  roles: string[];
  evidence_status: string;
  resolution_status: string;
  review_status: string;
  mention_count: number;
  supporting_document_count: number;
  source_reference_count: number;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  edge_id: string;
  source_node_id: string;
  target_node_id: string;
  relationship_type: string;
  direction: string;
  source_document_id: string | null;
  source_document_version_id: string | null;
  supporting_field_ids: string[];
  evidence_match_status: string;
  relationship_origin: string;
  review_status: string;
  uncertainty_reason: string | null;
  is_candidate_overlay: boolean;
  metadata: Record<string, unknown>;
}

export interface GraphStatistics {
  total_nodes: number;
  total_relationships: number;
  unique_node_types: number;
  unique_relationship_types: number;
  person_count: number;
  parcel_count: number;
  document_count: number;
  organization_count: number;
  transaction_count: number;
  weakly_connected_components: number;
  strongly_connected_components: number;
  isolated_nodes: number;
  average_degree: number;
  density: number;
  evidence_supported_edges: number;
  uncertain_edges: number;
  proposed_identity_links: number;
  human_confirmed_edges: number;
}

export interface GraphPayload {
  investigation_case_id: string;
  entity_run_id: string | null;
  graph_revision: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  statistics: GraphStatistics;
  available_filters: {
    node_types: string[];
    relationship_types: string[];
    evidence_statuses: string[];
    document_ids: string[];
  };
  warnings: string[];
  truncated: boolean;
  build_duration_ms?: number;
}

export interface PathResult {
  found: boolean;
  source_node_id: string;
  target_node_id: string;
  directed: boolean;
  uses_candidate_overlay: boolean;
  hop_count: number;
  steps: {
    step_index: number;
    source_node_id: string;
    source_label: string;
    relationship_type: string;
    direction: string;
    target_node_id: string;
    target_label: string;
    edge_id: string;
    source_document_id: string | null;
    evidence_status: string;
    review_status: string;
    is_candidate_overlay: boolean;
  }[];
  explanation: string;
  warning: string | null;
}

export const getCaseGraph = (
  caseId: string,
  params: { include_candidates?: boolean; node_types?: string[]; search?: string; relationship_types?: string[] } = {},
) => {
  const qs = new URLSearchParams();
  if (params.include_candidates) qs.set("include_candidates", "true");
  if (params.node_types?.length) qs.set("node_types", params.node_types.join(","));
  if (params.relationship_types?.length) qs.set("relationship_types", params.relationship_types.join(","));
  if (params.search?.trim()) qs.set("search", params.search.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return unwrap<GraphPayload>(`/api/v1/cases/${caseId}/graph${suffix}`);
};

export const getGraphNeighbourhood = (caseId: string, nodeId: string, depth = 1, includeCandidates = false) =>
  unwrap<GraphPayload>(
    `/api/v1/cases/${caseId}/graph/neighbourhood?node_id=${encodeURIComponent(nodeId)}&depth=${depth}&include_candidates=${includeCandidates}`,
  );

export const findGraphPath = (
  caseId: string,
  sourceNodeId: string,
  targetNodeId: string,
  maxDepth = 4,
  includeUncertain = false,
) =>
  unwrap<PathResult>(
    `/api/v1/cases/${caseId}/graph/path?source_node_id=${encodeURIComponent(sourceNodeId)}&target_node_id=${encodeURIComponent(targetNodeId)}&max_depth=${maxDepth}&include_uncertain=${includeUncertain}`,
  );

export const getGraphExportUrl = (caseId: string, format: "json" | "csv", includeCandidates = false) =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/graph/export?format=${format}&include_candidates=${includeCandidates}`;
