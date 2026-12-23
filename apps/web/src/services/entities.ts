import { fetchJson } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface CaseListItem {
  id: string;
  case_number?: string;
  title: string;
  state: string;
  status: string;
}

export interface ResolvedEntity {
  id: string;
  entity_run_id: string;
  investigation_case_id: string;
  entity_type: string;
  display_name: string;
  normalized_name: string;
  original_script_names: string[];
  aliases: string[];
  roles: string[];
  jurisdiction: Record<string, string>;
  mention_ids: string[];
  mention_count: number;
  document_ids: string[];
  document_count: number;
  resolution_status: string;
}

export interface EntityMention {
  id: string;
  mention_key: string;
  document_id: string;
  document_version_id: string | null;
  field_id: string | null;
  entity_type: string;
  semantic_role: string | null;
  raw_value: string;
  normalized_value: string;
  script: string;
  source_page: number;
  source_word_ids: string[];
  supporting_text: string;
  extraction_method: string;
  evidence_status: string;
  human_review_status: string;
}

export interface EntityRelationship {
  id: string;
  source_entity_id: string;
  target_entity_id: string;
  relationship_type: string;
  source_document_id: string;
  supporting_field_ids: string[];
  extraction_method: string;
  review_status: string;
  uncertainty: string | null;
}

export interface EntityMatch {
  id: string;
  entity_type: string;
  mention_a_key: string;
  mention_b_key: string;
  raw_value_a: string;
  raw_value_b: string;
  normalized_a: string;
  normalized_b: string;
  similarity_score: number;
  match_status: string;
  parcel_relation: string | null;
  matching_features: string[];
  conflicting_features: string[];
  missing_attributes: string[];
  feature_contributions: Record<string, number>;
  review_required: boolean;
  revision: number;
  explanation: string;
}

export interface EntityMatchReviewEntry {
  id: string;
  action: string;
  previous_status: string;
  new_status: string;
  reason: string | null;
  reviewer: string;
  created_at: string;
}

export const listCasesForEntities = () =>
  unwrap<{ items: CaseListItem[] }>("/api/v1/cases?page_size=50");

export const resolveCaseEntities = (caseId: string, force_reprocess = false) =>
  unwrap<{ id: string; cache_hit: boolean; summary: Record<string, number> }>(
    `/api/v1/cases/${caseId}/entities/resolve`,
    { method: "POST", body: JSON.stringify({ force_reprocess }) },
  );

export const getCaseEntitySummary = (caseId: string) =>
  unwrap<{ has_run: boolean; summary: Record<string, number> }>(
    `/api/v1/cases/${caseId}/entities/summary`,
  );

export const listCaseEntities = (
  caseId: string,
  params: { entity_type?: string; search?: string; page?: number; page_size?: number },
) => {
  const qs = new URLSearchParams();
  if (params.entity_type) qs.set("entity_type", params.entity_type);
  if (params.search) qs.set("search", params.search);
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.page_size ?? 25));
  return unwrap<{ items: ResolvedEntity[]; total: number; page: number; page_size: number }>(
    `/api/v1/cases/${caseId}/entities?${qs.toString()}`,
  );
};

export const getEntityDetail = (caseId: string, entityId: string) =>
  unwrap<ResolvedEntity>(`/api/v1/cases/${caseId}/entities/${entityId}`);

export const getEntityMentions = (caseId: string, entityId: string) =>
  unwrap<EntityMention[]>(`/api/v1/cases/${caseId}/entities/${entityId}/mentions`);

export const getEntityRelationships = (caseId: string, entityId: string) =>
  unwrap<EntityRelationship[]>(`/api/v1/cases/${caseId}/entities/${entityId}/relationships`);

export const listEntityMatches = (caseId: string) =>
  unwrap<EntityMatch[]>(`/api/v1/cases/${caseId}/entity-matches`);

export const getEntityMatchDetail = (caseId: string, matchId: string) =>
  unwrap<{ match: EntityMatch; review_history: EntityMatchReviewEntry[] }>(
    `/api/v1/cases/${caseId}/entity-matches/${matchId}`,
  );

export const reviewEntityMatch = (
  caseId: string,
  matchId: string,
  body: { action: string; expected_revision: number; reason?: string },
) =>
  unwrap<{ match: EntityMatch; review: EntityMatchReviewEntry }>(
    `/api/v1/cases/${caseId}/entity-matches/${matchId}/review`,
    { method: "POST", body: JSON.stringify(body) },
  );
