import { fetchJson, getApiBaseUrl } from "./api";

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body
    ? { "Content-Type": "application/json", ...(init.headers ?? {}) }
    : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export interface OrchestrationRun {
  id: string;
  investigation_case_id: string;
  workflow_version: string;
  execution_mode: string;
  status: string;
  is_stale: boolean;
  current_node: string | null;
  resume_from_stage: string | null;
  pause_requested: boolean;
  cancel_requested: boolean;
  blocked_reason: string | null;
  result_summary: Record<string, unknown>;
  stage_timings_ms: Record<string, number>;
  warnings: string[];
  errors: Record<string, unknown>[];
  duration_ms: number | null;
  aws_cost_usd: string;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  idempotent_reuse?: boolean;
}

export interface OrchestrationStageRun {
  id: string;
  orchestration_run_id: string;
  stage_name: string;
  label: string;
  agent_name: string;
  responsibility: string;
  status: string;
  execution_method: string;
  cache_decision: string;
  cache_reuse_reason: string | null;
  attempt_count: number;
  duration_ms: number | null;
  input_count: number;
  output_count: number;
  warning_count: number;
  error_message: string | null;
  output_summary: Record<string, unknown>;
}

export interface ReviewQueueItem {
  id: string;
  case_id: string;
  agent: string;
  category: string;
  priority: string;
  reason: string;
  recommended_action: string;
  source_link: string;
  status: string;
  document_id: string | null;
}

export interface RunComparison {
  run_a_id: string;
  run_b_id: string;
  run_a_duration_ms: number | null;
  run_b_duration_ms: number | null;
  run_a_reused_stages: string[];
  run_b_reused_stages: string[];
  deltas: Record<string, number>;
}

export const startInvestigation = (
  caseId: string,
  body: { execution_mode: string; force_reprocess?: boolean; run_sync?: boolean },
) =>
  unwrap<OrchestrationRun>(`/api/v1/cases/${caseId}/investigation/run`, {
    method: "POST",
    body: JSON.stringify(body),
  });

export const getInvestigationStatus = (caseId: string) =>
  unwrap<{ has_run: boolean; run: OrchestrationRun | null; stages: OrchestrationStageRun[] }>(
    `/api/v1/cases/${caseId}/investigation/status`,
  );

export const listInvestigationRuns = (caseId: string) =>
  unwrap<OrchestrationRun[]>(`/api/v1/cases/${caseId}/investigation/runs`);

export const pauseInvestigation = (caseId: string, runId: string) =>
  unwrap<OrchestrationRun>(`/api/v1/cases/${caseId}/investigation/runs/${runId}/pause`, {
    method: "POST",
  });

export const cancelInvestigation = (caseId: string, runId: string) =>
  unwrap<OrchestrationRun>(`/api/v1/cases/${caseId}/investigation/runs/${runId}/cancel`, {
    method: "POST",
  });

export const resumeInvestigation = (caseId: string, runId: string) =>
  unwrap<{ run_id: string; status: string }>(
    `/api/v1/cases/${caseId}/investigation/runs/${runId}/resume`,
    { method: "POST" },
  );

export const retryInvestigation = (caseId: string, runId: string) =>
  unwrap<{ new_run_id: string; status: string }>(
    `/api/v1/cases/${caseId}/investigation/runs/${runId}/retry`,
    { method: "POST" },
  );

export const getReviewQueue = (
  caseId: string,
  params: { agent?: string; priority?: string } = {},
) => {
  const qs = new URLSearchParams();
  if (params.agent) qs.set("agent", params.agent);
  if (params.priority) qs.set("priority", params.priority);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return unwrap<{ items: ReviewQueueItem[]; total: number }>(
    `/api/v1/cases/${caseId}/investigation/review-queue${suffix}`,
  );
};

export const compareInvestigationRuns = (caseId: string, runA: string, runB: string) =>
  unwrap<RunComparison>(
    `/api/v1/cases/${caseId}/investigation/comparison?run_a=${encodeURIComponent(runA)}&run_b=${encodeURIComponent(runB)}`,
  );

export const getInvestigationExportUrl = (caseId: string, format: "json" | "csv") =>
  `${getApiBaseUrl()}/api/v1/cases/${caseId}/investigation/export?format=${format}`;
