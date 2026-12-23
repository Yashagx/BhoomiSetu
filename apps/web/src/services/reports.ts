import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface ReportCitation {
  citation_id: string;
  category: string;
  document_id: string | null;
  document_version_id: string | null;
  page_number: number | null;
  label: string;
  excerpt: string;
  source_link: string | null;
  is_valid: boolean;
}

export interface ReportSection {
  section_key: string;
  section_number: number;
  title: string;
  summary: string;
  statements: { statement_id: string; text: string; citation_ids: string[]; epistemic_label: string }[];
  items: Record<string, unknown>[];
}

export interface ReportAction {
  action_id: string;
  priority: string;
  title: string;
  rationale: string;
  source_link: string;
  status: string;
}

export interface ClaimLineage {
  claim_id: string;
  statement: string;
  stages: { stage: string; detail: string }[];
}

export interface InvestigationReport {
  id: string;
  investigation_case_id: string;
  report_number: string;
  version_number: number;
  status: string;
  is_stale: boolean;
  review_status: string;
  revision: number;
  content_hash: string;
  input_fingerprint: string;
  executive_summary: Record<string, number>;
  citation_validation: Record<string, number | null>;
  created_at: string;
  idempotent_reuse?: boolean;
  payload?: {
    sections: ReportSection[];
    citations: ReportCitation[];
    lineage: ClaimLineage[];
    actions: ReportAction[];
    technical_audit: Record<string, unknown>;
    disclaimer: string;
  };
}

export const generateReport = (caseId: string, forceNewVersion = false) =>
  unwrap<InvestigationReport>(`/api/v1/cases/${caseId}/reports/generate`, {
    method: "POST",
    body: JSON.stringify({ force_new_version: forceNewVersion }),
  });

export const getLatestReport = (caseId: string) =>
  unwrap<{ has_report: boolean; report: InvestigationReport | null }>(
    `/api/v1/cases/${caseId}/reports/latest`,
  );

export const listReports = (caseId: string) =>
  unwrap<InvestigationReport[]>(`/api/v1/cases/${caseId}/reports`);

export const reviewReport = (
  caseId: string,
  reportId: string,
  body: { action: string; expected_revision: number; comment?: string },
) =>
  unwrap<{ report: InvestigationReport }>(
    `/api/v1/cases/${caseId}/reports/${reportId}/review`,
    { method: "POST", body: JSON.stringify(body) },
  );

export const compareReports = (caseId: string, reportA: string, reportB: string) =>
  unwrap<{ report_a_version: number; report_b_version: number; content_changed: boolean; deltas: Record<string, number> }>(
    `/api/v1/cases/${caseId}/reports/compare?report_a=${encodeURIComponent(reportA)}&report_b=${encodeURIComponent(reportB)}`,
  );

export const getReportExportUrl = (caseId: string, reportId: string, format: "json" | "csv" | "html") =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/reports/${reportId}/export?format=${format}`;
