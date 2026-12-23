import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface DiscrepancyFinding {
  id: string;
  reasoning_run_id: string;
  investigation_case_id: string;
  fingerprint: string;
  rule_id: string;
  rule_version: string;
  category: string;
  title: string;
  description: string;
  classification: string;
  severity: string;
  evidence_strength: string;
  identity_certainty: string;
  source_document_ids: string[];
  original_values: string[];
  normalized_values: string[];
  units: (string | null)[];
  source_page_numbers: number[];
  comparison_calculation: Record<string, unknown>;
  eligibility_status: string;
  eligibility_reason: string;
  supporting_evidence: Record<string, unknown>[];
  alternative_explanations: string[];
  missing_information: string[];
  recommended_verification_action: string;
  explanation_structured: {
    what_observed?: string;
    records_disagree?: string;
    why_compared?: string;
    how_calculated?: string;
    supporting_evidence_summary?: string;
    alternative_explanations?: string[];
    uncertainties?: string[];
    recommended_next_check?: string;
  };
  review_status: string;
  revision: number;
  created_at: string;
}

export interface FindingReviewEntry {
  id: string;
  action: string;
  previous_status: string;
  new_status: string;
  comment: string | null;
  reviewer: string;
  created_at: string;
}

export const runCaseReasoning = (caseId: string, force_reprocess = false) =>
  unwrap<{ id: string; cache_hit: boolean; summary: Record<string, unknown> }>(
    `/api/v1/cases/${caseId}/reasoning/run`,
    { method: "POST", body: JSON.stringify({ force_reprocess }) },
  );

export const getReasoningSummary = (caseId: string) =>
  unwrap<{ has_run: boolean; run?: { is_stale: boolean; created_at: string }; summary: Record<string, number> }>(
    `/api/v1/cases/${caseId}/reasoning/summary`,
  );

export const listDiscrepancies = (
  caseId: string,
  params: { severity?: string; category?: string; review_status?: string; search?: string } = {},
) => {
  const qs = new URLSearchParams();
  if (params.severity) qs.set("severity", params.severity);
  if (params.category) qs.set("category", params.category);
  if (params.review_status) qs.set("review_status", params.review_status);
  if (params.search?.trim()) qs.set("search", params.search.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return unwrap<{ items: DiscrepancyFinding[]; total: number; is_stale: boolean }>(
    `/api/v1/cases/${caseId}/discrepancies${suffix}`,
  );
};

export const reviewDiscrepancyFinding = (
  caseId: string,
  findingId: string,
  body: { action: string; expected_revision: number; comment?: string },
) =>
  unwrap<{ finding: DiscrepancyFinding; review: FindingReviewEntry }>(
    `/api/v1/cases/${caseId}/discrepancies/${findingId}/review`,
    { method: "POST", body: JSON.stringify(body) },
  );

export const getFindingHistory = (caseId: string, findingId: string) =>
  unwrap<FindingReviewEntry[]>(`/api/v1/cases/${caseId}/discrepancies/${findingId}/history`);

export const getDiscrepanciesExportUrl = (caseId: string, format: "json" | "csv") =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/discrepancies/export?format=${format}`;
