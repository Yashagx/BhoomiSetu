import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface ResearchAnnotationRecord {
  id: string;
  document_id: string;
  neutral_ref: string;
  case_code: string;
  state: string;
  source_sha256: string;
  priority_tier: number;
  annotation_mode: string;
  status: string;
  assistance_exposed: boolean;
  provenance_origin: string;
  classification_data: Record<string, string>;
  ocr_transcription: string;
  notes: string;
  revision: number;
  updated_at: string;
}

export interface ResearchAnnotationSummary {
  total_documents: number;
  total_cases: number;
  by_status: Record<string, number>;
  by_state: Record<string, { total: number; completed: number }>;
  comparison_pairs_total: number;
  comparison_pairs_annotated: number;
  human_verified_count: number;
  assisted_reviewed_count: number;
  frozen_releases: number;
  dataset_partition: string;
}

export interface ComparisonPair {
  id: string;
  case_code: string;
  state: string;
  doc_a_id: string;
  doc_b_id: string;
  label: string;
  discrepancy_code: string | null;
  rationale: string;
  revision: number;
}

export interface GroundTruthReleaseItem {
  id: string;
  version_tag: string;
  dataset_partition: string;
  included_documents: number;
  independent_count: number;
  assisted_count: number;
  unresolved_count: number;
  checksum_sha256: string;
  is_test_only: boolean;
  created_at: string;
}

export const getResearchAnnotationSummary = () =>
  unwrap<ResearchAnnotationSummary>("/api/v1/research/gt/annotations/summary");

export const listResearchAnnotationDocs = (blind = true) =>
  unwrap<ResearchAnnotationRecord[]>(`/api/v1/research/gt/annotations/documents?blind=${blind}`);

export const saveResearchAnnotationDoc = (docId: string, body: Record<string, unknown>) =>
  unwrap<ResearchAnnotationRecord>(`/api/v1/research/gt/annotations/documents/${docId}/save`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const getAssistedSuggestions = (docId: string) =>
  unwrap<{ available: boolean; origin: string; warning?: string; ocr_preview?: string }>(
    `/api/v1/research/gt/annotations/suggestions?document_id=${encodeURIComponent(docId)}`,
  );

export const runResearchQualityAudit = () =>
  unwrap<{ documents_checked: number; errors: number; warnings: number; informational: number }>(
    "/api/v1/research/gt/annotations/quality",
  );

export const listResearchComparisons = () =>
  unwrap<ComparisonPair[]>("/api/v1/research/gt/annotations/comparisons");

export const listGtVersions = () =>
  unwrap<GroundTruthReleaseItem[]>("/api/v1/research/gt/ground-truth/versions");

export const getGtExportUrl = (versionTag: string) =>
  `${getApiBaseUrl()}/api/v1/research/gt/ground-truth/export?version_tag=${encodeURIComponent(versionTag)}`;
