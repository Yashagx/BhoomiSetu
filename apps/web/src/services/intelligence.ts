import { fetchJson } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface IntelligenceField {
  id: string;
  field_id: string;
  intelligence_run_id: string;
  document_id: string;
  ocr_run_id: string;
  field_group: string;
  field_name: string;
  semantic_role: string | null;
  raw_value: string | null;
  normalized_value: string | null;
  human_value: string | null;
  value_type: string;
  extraction_method: string;
  extraction_methods: string[];
  page_number: number;
  source_word_ids: string[];
  supporting_text: string;
  ocr_confidence: number | null;
  evidence_match_status: string;
  normalization_status: string;
  review_status: string;
  revision: number;
  uncertainty_reason: string | null;
  candidate_spans: { page_number: number; word_ids: string[]; text: string; confidences: number[] }[];
  extra: Record<string, unknown>;
}

export interface FieldReviewEntry {
  id: string;
  action: string;
  previous_status: string;
  new_status: string;
  previous_value: string | null;
  new_value: string | null;
  reason: string | null;
  reviewer: string;
  created_at: string;
}

export interface IntelligenceRun {
  id: string;
  investigation_case_id: string;
  document_id: string;
  document_version_id: string;
  ocr_run_id: string;
  agent_version: string;
  extraction_rule_version: string;
  schema_version: string;
  execution_mode: string;
  cache_hit: boolean;
  status: string;
  predicted_category: string;
  classification_confidence: string;
  classification: {
    predicted_category: string;
    classification_confidence: string;
    alternatives?: { category: string; score: number }[];
    matched_signals?: string[];
    ambiguous?: boolean;
  };
  canonical_record: Record<string, unknown>;
  summary_text: string;
  summary_evidence_field_ids: string[];
  completeness: {
    expected_fields?: string[];
    present_expected_count?: number;
    expected_field_coverage?: number;
    missing_fields?: string[];
    total_unique_candidates?: number;
    supported_count?: number;
    ambiguous_count?: number;
    unsupported_count?: number;
    review_required_count?: number;
  };
  coverage: {
    total_pages?: number;
    total_words?: number;
    deterministic_coverage_ratio?: number;
    model_coverage_ratio?: number;
    unique_model_words?: number;
  };
  reconciliation: {
    original_candidate_count?: number;
    deduplicated_candidate_count?: number;
    duplicate_count?: number;
    conflicting_candidate_count?: number;
  };
  model_invocations: number;
  model_valid_json: boolean | null;
  fallback_used: boolean;
  duration_ms: number | null;
  warnings: string[];
  error_message: string | null;
  created_at: string;
  fields?: IntelligenceField[];
}

export interface CaseIntelligenceSummary {
  investigation_case_id: string;
  documents_available: number;
  documents_processed: number;
  documents_awaiting: number;
  successful_runs: number;
  partial_runs: number;
  failed_runs: number;
  total_unique_candidates: number;
  evidence_supported_candidates: number;
  ambiguous_candidates: number;
  missing_expected_fields: number;
  human_reviewed_candidates: number;
  documents: {
    document_id: string;
    document_name: string;
    predicted_category: string | null;
    processing_status: string;
    extracted_field_count: number;
    evidence_coverage: number | null;
    review_required_count: number;
    run_id?: string;
  }[];
}

export const runDocumentIntelligence = (
  docId: string,
  body: { ocr_run_id?: string; execution_mode?: string; force_reprocess?: boolean },
) =>
  unwrap<IntelligenceRun>(`/api/v1/documents/${docId}/intelligence`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const getLatestDocumentIntelligence = (docId: string, caseId?: string) =>
  unwrap<IntelligenceRun>(`/api/v1/documents/${docId}/intelligence${caseId ? `?case_id=${caseId}` : ""}`);

export const getDocumentIntelligenceHistory = (docId: string, caseId?: string) =>
  unwrap<IntelligenceRun[]>(`/api/v1/documents/${docId}/intelligence/history${caseId ? `?case_id=${caseId}` : ""}`);

export const submitFieldReview = (
  fieldId: string,
  body: { action: string; expected_revision: number; new_value?: string; reason?: string },
  caseId?: string,
) =>
  unwrap<{ field: IntelligenceField; review: FieldReviewEntry }>(
    `/api/v1/intelligence/fields/${fieldId}/review${caseId ? `?case_id=${caseId}` : ""}`,
    { method: "POST", body: JSON.stringify(body) },
  );

export const getFieldEvidence = (fieldId: string, caseId?: string) =>
  unwrap<{ field: IntelligenceField; review_history: FieldReviewEntry[] }>(
    `/api/v1/intelligence/fields/${fieldId}/evidence${caseId ? `?case_id=${caseId}` : ""}`,
  );

export const runCaseIntelligence = (
  caseId: string,
  body: { execution_mode?: string; force_reprocess?: boolean },
) =>
  unwrap<{ investigation_case_id: string; processed: number }>(`/api/v1/cases/${caseId}/intelligence`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const getCaseIntelligenceSummary = (caseId: string) =>
  unwrap<CaseIntelligenceSummary>(`/api/v1/cases/${caseId}/intelligence/summary`);

export const exportDocumentIntelligence = (docId: string, caseId?: string) =>
  unwrap<Record<string, unknown>>(`/api/v1/documents/${docId}/intelligence/export${caseId ? `?case_id=${caseId}` : ""}`);
