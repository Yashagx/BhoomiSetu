import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface VerificationCheck {
  check_code: string;
  check_name: string;
  status: string;
  explanation: string;
  critical: boolean;
  evidence_refs: string[];
}

export interface CounterEvidence {
  source_document_id: string;
  evidence_kind: string;
  summary: string;
  raw_value: string | null;
  event_date: string | null;
  relationship: string;
}

export interface FindingVerification {
  id: string;
  verification_run_id: string;
  finding_id: string;
  rule_id: string;
  title: string;
  original_severity: string;
  verdict: string;
  disposition: string;
  evidence_strength: string;
  source_document_ids: string[];
  original_values: string[];
  reconstructed_values: string[];
  recalculated_measurements: Record<string, string>;
  counter_evidence: CounterEvidence[];
  independent_source_count: number;
  total_source_refs: number;
  checks: VerificationCheck[];
  failed_checks: string[];
  warnings: string[];
  alternative_explanations: string[];
  suggested_correction: string | null;
  correction_attempts: Record<string, unknown>[];
  requires_human_review: boolean;
  review_status: string;
  revision: number;
  review_history?: {
    id: string;
    action: string;
    previous_status: string;
    new_status: string;
    comment: string | null;
    reviewer: string;
    created_at: string;
  }[];
}

export const runCaseVerification = (caseId: string, method = "method_c_full_critic", force_reprocess = false) =>
  unwrap<{ id: string; cache_hit: boolean; summary: Record<string, number> }>(
    `/api/v1/cases/${caseId}/verification/run`,
    { method: "POST", body: JSON.stringify({ method, force_reprocess }) },
  );

export const getVerificationSummary = (caseId: string) =>
  unwrap<{ has_run: boolean; run: { is_stale: boolean } | null; summary: Record<string, number> }>(
    `/api/v1/cases/${caseId}/verification/summary`,
  );

export const listVerificationFindings = (
  caseId: string,
  params: { verdict?: string; search?: string } = {},
) => {
  const qs = new URLSearchParams();
  if (params.verdict) qs.set("verdict", params.verdict);
  if (params.search?.trim()) qs.set("search", params.search.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return unwrap<{ items: FindingVerification[]; total: number; is_stale: boolean }>(
    `/api/v1/cases/${caseId}/verification/findings${suffix}`,
  );
};

export const getVerificationDetail = (caseId: string, verificationId: string) =>
  unwrap<FindingVerification>(`/api/v1/cases/${caseId}/verification/findings/${verificationId}`);

export const reviewVerification = (
  caseId: string,
  verificationId: string,
  body: { action: string; expected_revision: number; comment?: string },
) =>
  unwrap<{ verification: FindingVerification }>(
    `/api/v1/cases/${caseId}/verification/findings/${verificationId}/review`,
    { method: "POST", body: JSON.stringify(body) },
  );

export const getVerificationExportUrl = (caseId: string, format: "json" | "csv") =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/verification/export?format=${format}`;
