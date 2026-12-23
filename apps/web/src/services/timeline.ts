import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface TemporalEvent {
  id: string;
  event_id: string;
  temporal_run_id: string;
  investigation_case_id: string;
  event_type: string;
  title: string;
  raw_date: string | null;
  normalized_date: string | null;
  earliest_date: string | null;
  latest_date: string | null;
  date_precision: string;
  date_semantic_role: string;
  source_document_id: string;
  source_document_version_id: string | null;
  source_page: number;
  ocr_word_ids: string[];
  evidence_text: string;
  related_person_names: string[];
  related_parcel_refs: string[];
  party_roles: string[];
  extraction_method: string;
  evidence_strength: string;
  review_status: string;
  inference_status: string;
  uncertainty_reasons: string[];
  document_issue_date: string | null;
  revision: number;
  review_history?: TemporalEventReviewEntry[];
}

export interface TemporalEventReviewEntry {
  id: string;
  action: string;
  previous_status: string;
  new_status: string;
  comment: string | null;
  reviewer: string;
  created_at: string;
}

export interface TemporalReconciliation {
  id: string;
  finding_id: string;
  rule_id: string;
  reconciliation_state: string;
  explanation: string;
  supporting_event_ids: string[];
  original_severity: string;
  recommended_priority: string;
}

export interface TemporalObservation {
  type?: string;
  title?: string;
  description?: string;
  severity?: string;
  [key: string]: unknown;
}

export interface TimelinePayload {
  investigation_case_id: string;
  has_run: boolean;
  run_id?: string;
  is_stale: boolean;
  summary: Record<string, number | string | null>;
  temporal_observations: TemporalObservation[];
  dated_events: TemporalEvent[];
  undated_events: TemporalEvent[];
  total: number;
}

export interface AsOfResult {
  has_run: boolean;
  cutoff_date: string;
  events_occurred_by_date: TemporalEvent[];
  records_issued_by_date: TemporalEvent[];
  retrospective_later_records: TemporalEvent[];
  uncertain_inclusion: TemporalEvent[];
  excluded_future: TemporalEvent[];
}

export const runCaseTimeline = (caseId: string, force_reprocess = false) =>
  unwrap<{ id: string; cache_hit: boolean; summary: Record<string, unknown> }>(
    `/api/v1/cases/${caseId}/timeline/run`,
    { method: "POST", body: JSON.stringify({ force_reprocess }) },
  );

export const getCaseTimeline = (
  caseId: string,
  params: { event_type?: string; precision?: string; review_status?: string } = {},
) => {
  const qs = new URLSearchParams();
  if (params.event_type) qs.set("event_type", params.event_type);
  if (params.precision) qs.set("precision", params.precision);
  if (params.review_status) qs.set("review_status", params.review_status);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return unwrap<TimelinePayload>(`/api/v1/cases/${caseId}/timeline${suffix}`);
};

export const getTimelineEvent = (caseId: string, eventId: string) =>
  unwrap<TemporalEvent>(`/api/v1/cases/${caseId}/timeline/events/${eventId}`);

export const getTimelineReconciliation = (caseId: string) =>
  unwrap<{ items: TemporalReconciliation[]; total: number }>(
    `/api/v1/cases/${caseId}/timeline/reconciliation`,
  );

export const getTimelineAsOf = (caseId: string, cutoffDate: string) =>
  unwrap<AsOfResult>(
    `/api/v1/cases/${caseId}/timeline/as-of?date=${encodeURIComponent(cutoffDate)}`,
  );

export const reviewTimelineEvent = (
  caseId: string,
  eventId: string,
  body: { action: string; expected_revision: number; comment?: string; reviewer?: string },
) =>
  unwrap<{ event: TemporalEvent; review: TemporalEventReviewEntry }>(
    `/api/v1/cases/${caseId}/timeline/events/${eventId}/review`,
    { method: "POST", body: JSON.stringify(body) },
  );

export const getTimelineExportUrl = (caseId: string, format: "json" | "csv") =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/timeline/export?format=${format}`;
