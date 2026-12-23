import { fetchJson, getApiBaseUrl } from "./api";

export interface OCRLanguageOption {
  code: string;
  label: string;
}

export interface OCRStatusResponse {
  ocr_enabled: boolean;
  configured_provider: string;
  available: boolean;
  is_mock: boolean;
  engine_name: string;
  engine_version: string | null;
  default_language: string;
  available_languages: OCRLanguageOption[];
  missing_required_languages: string[];
  state_language_suggestions: Record<string, string>;
  aws_execution_enabled: boolean;
  error?: string | null;
}

export interface OCRConfidenceSummary {
  average_confidence: number | null;
  valid_word_count: number;
  total_word_count: number;
  high_confidence_count: number;
  medium_confidence_count: number;
  low_confidence_count: number;
  low_confidence_ratio: number;
  note?: string;
}

export interface OCRCorrection {
  id: string;
  ocr_run_id: string;
  page_number: number;
  word_identifier: string | null;
  original_value: string | null;
  corrected_value: string;
  region_reference: { x: number; y: number; width: number; height: number } | null;
  reason: string | null;
  actor_type: string;
  actor_reference: string;
  created_at: string;
}

export interface OCRRunSummary {
  id: string;
  investigation_case_id: string;
  document_id: string;
  document_version_id: string;
  source_checksum: string;
  engine_name: string;
  engine_version: string | null;
  is_mock: boolean;
  language_configuration: string;
  preprocessing_profile: string;
  status: string;
  cache_hit: boolean;
  page_count: number;
  confidence_summary: OCRConfidenceSummary;
  warnings: string[];
  error_message: string | null;
  duration_ms: number | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface OCRWord {
  word_identifier: string;
  text: string;
  confidence: number | null;
  page_number: number;
  block_number: number;
  paragraph_number: number;
  line_number: number;
  normalized_bounding_box: { x: number; y: number; width: number; height: number } | null;
  original_coordinate_reference: { x: number; y: number; width: number; height: number } | null;
  coordinate_mappable: boolean;
}

export interface OCRPageDetail {
  id: string;
  ocr_run_id: string;
  page_number: number;
  original_width: number | null;
  original_height: number | null;
  processed_width: number | null;
  processed_height: number | null;
  extraction_method: string;
  language_hints: string[];
  raw_text: string | null;
  normalized_text: string | null;
  confidence_summary: OCRConfidenceSummary;
  word_count: number;
  transformation_metadata: Record<string, unknown>;
  warnings: string[];
  processing_duration_ms: number | null;
  words: OCRWord[];
  corrections: OCRCorrection[];
}

export interface CaseOCRStatus {
  case_id: string;
  recommended_languages: string;
  total_eligible: number;
  completed: number;
  processing: number;
  failed: number;
  skipped: number;
  documents: {
    document_id: string;
    filename: string;
    status: string;
    latest_run_id: string | null;
    languages: string | null;
    average_confidence: number | null;
    completed_at: string | null;
  }[];
}

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetchJson<T>(path, init);
  return res.data;
}

export const getOCRStatus = () => unwrap<OCRStatusResponse>("/api/v1/ocr/status");

export const getCaseOCRStatus = (caseId: string) =>
  unwrap<CaseOCRStatus>(`/api/v1/cases/${caseId}/ocr/status`);

export const triggerDocumentOCR = (
  documentId: string,
  body: { languages?: string; preprocessing_profile?: string; force_reprocess?: boolean; run_sync?: boolean },
) =>
  unwrap<OCRRunSummary>(`/api/v1/documents/${documentId}/ocr`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const triggerCaseBatchOCR = (
  caseId: string,
  body: { languages?: string; preprocessing_profile?: string; force_reprocess?: boolean },
) =>
  unwrap<{ total_eligible: number; started: number; cached_or_active: number; failed: number }>(
    `/api/v1/cases/${caseId}/ocr`,
    { method: "POST", body: JSON.stringify(body) },
  );

export const getDocumentOCRRuns = (documentId: string, caseId?: string) =>
  unwrap<OCRRunSummary[]>(
    `/api/v1/documents/${documentId}/ocr/runs${caseId ? `?case_id=${caseId}` : ""}`,
  );

export const getOCRRunPage = (runId: string, pageNumber: number, caseId?: string) =>
  unwrap<OCRPageDetail>(
    `/api/v1/ocr/runs/${runId}/pages/${pageNumber}${caseId ? `?case_id=${caseId}` : ""}`,
  );

export const retryOCRRun = (runId: string) =>
  unwrap<OCRRunSummary>(`/api/v1/ocr/runs/${runId}/retry`, { method: "POST" });

export const submitOCRCorrection = (
  runId: string,
  body: { page_number: number; word_identifier?: string | null; corrected_value: string; reason?: string },
) =>
  unwrap<OCRCorrection>(`/api/v1/ocr/runs/${runId}/corrections`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const getDocumentPreviewUrl = (caseId: string, documentId: string, page = 1) =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/documents/${documentId}/preview?page=${page}`;
