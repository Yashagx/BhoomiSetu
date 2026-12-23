import { fetchJson } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetchJson<T>(path, init);
  return res.data;
}

export interface ModelsStatusResponse {
  active_provider: string;
  cloud_fallback_enabled: boolean;
  aws_execution_enabled: boolean;
  local_llamacpp?: {
    provider_id: string;
    available: boolean;
    ready: boolean;
    endpoint: string;
    configured_model: string;
    loaded_models: { id: string; owned_by: string }[];
    error: string | null;
  };
  local_ollama: {
    provider_id: string;
    available: boolean;
    ready: boolean;
    runtime_version: string | null;
    configured_model: string;
    installed_models: { name: string; size_bytes: number | null; digest: string }[];
    endpoint: string;
    error: string | null;
  };
  mock: { provider_id: string; available: boolean; ready: boolean; model_id: string };
  bedrock: {
    provider_id: string;
    available: boolean;
    ready: boolean;
    aws_execution_enabled: boolean;
    region: string;
    configured_model: string;
    status_label: string;
    live_verified: boolean;
  };
}

export interface CandidateSpan {
  page_number: number;
  word_ids: string[];
  text: string;
  confidences: number[];
}

export interface VerifiedCandidate {
  field_name: string;
  raw_value: string;
  normalized_value?: string | null;
  unit?: string | null;
  semantic_role?: string | null;
  page_number: number;
  extraction_method?: string;
  extraction_methods?: string[];
  original_model_citation?: string[];
  resolved_source_citation?: string[];
  resolution_method?: string;
  source_word_ids: string[];
  evidence_quote: string;
  supporting_text?: string;
  uncertainty?: string;
  evidence_status: string;
  verification_notes: string;
  verified_word_ids: string[];
  invalid_word_ids: string[];
  ocr_word_confidences: number[];
  candidate_spans?: CandidateSpan[];
  review_required?: boolean;
}

export interface ModelExecution {
  id: string;
  investigation_case_id: string;
  document_id: string;
  document_version_id: string;
  ocr_run_id: string;
  provider: string;
  model_identifier: string;
  execution_mode: string;
  cache_hit: boolean;
  status: string;
  validation_status: string;
  evidence_validation_status: string;
  structured_output: {
    document_summary?: string;
    detected_languages?: string[];
    missing_information?: string[];
    warnings?: string[];
  } | null;
  evidence_verification: {
    overall_status: string;
    total_candidates: number;
    supported_count: number;
    partially_supported_count: number;
    ambiguous_count?: number;
    unsupported_count: number;
    support_rate: number;
    candidates: VerifiedCandidate[];
    coverage?: {
      total_pages: number;
      total_words: number;
      words_inspected_deterministic?: number;
      deterministic_coverage_ratio?: number;
      words_submitted_to_model?: number;
      unique_model_words?: number;
      model_coverage_ratio?: number;
      chunk_count?: number;
      skipped_regions?: string[];
    };
    reconciliation?: {
      original_candidate_count: number;
      deduplicated_candidate_count: number;
      duplicate_count: number;
      conflicting_candidate_count: number;
    };
    stage_timings_ms?: Record<string, number>;
    disclaimer: string;
  } | null;
  input_tokens: number | null;
  output_tokens: number | null;
  retry_count: number;
  duration_ms: number | null;
  estimated_cost_usd: number | null;
  actual_recorded_cost_usd: number | null;
  warnings: string[];
  error_code: string | null;
  error_message: string | null;
  created_at: string;
}

export const getModelsStatus = () => unwrap<ModelsStatusResponse>("/api/v1/models/status");

export const triggerModelAnalysis = (
  documentId: string,
  body: { ocr_run_id?: string; provider?: string; text_source?: string; force_reprocess?: boolean; run_sync?: boolean },
) =>
  unwrap<ModelExecution>(`/api/v1/documents/${documentId}/model-analysis`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const getDocumentModelExecutions = (documentId: string, caseId?: string) =>
  unwrap<ModelExecution[]>(
    `/api/v1/documents/${documentId}/model-executions${caseId ? `?case_id=${caseId}` : ""}`,
  );
