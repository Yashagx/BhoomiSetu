export interface MethodSpec {
  method_id: string;
  name: string;
  family: string;
  description: string;
  requires_llm: boolean;
  enabled_components: string[];
  disabled_components: string[];
  supported_tasks: string[];
  availability_note?: string | null;
}

export interface AblationSpec {
  ablation_id: string;
  name: string;
  reference_method_id: string;
  removed_component: string;
  description: string;
  enabled_components: string[];
  disabled_components: string[];
  dependency_impacts: string[];
  valid: boolean;
}

export interface MethodsResponse {
  methods: MethodSpec[];
  ablations: AblationSpec[];
  local_llm_available: boolean;
  available_cases: string[];
  available_documents: number;
}

export interface ExperimentResultRow {
  id: string;
  run_id: string;
  method_id: string;
  method_name: string;
  is_ablation: boolean;
  removed_component?: string | null;
  status: string;
  input_documents: number;
  processed_documents: number;
  failed_documents: number;
  cases_covered: number;
  input_coverage_ratio: number;
  latency_ms: number;
  reference_metrics_status: string;
  payload: {
    metrics?: Record<string, number | string | null>;
    stage_timings_ms?: Record<string, number>;
    limitations?: string[];
    errors?: Array<{ category: string; agent: string; method_id: string; state?: string | null; document_id?: string | null; severity: string; detail: string }>;
    contributions?: Array<{ source_stage: string; method_id: string; case_code: string; document_id?: string | null; category: string; affected_item: string; explanation: string }>;
  };
}

export interface ExperimentRun {
  id: string;
  experiment_code: string;
  name: string;
  status: string;
  execution_mode: string;
  cache_policy: string;
  reference_release?: string | null;
  is_controlled_fixture: boolean;
  progress: { total_methods?: number; completed_methods?: number; last_method?: string | null; percent?: number };
  summary: {
    methods_completed?: number;
    total_latency_ms?: number;
    contribution_count?: number;
    reference_metrics_status?: string;
    error_summary?: { total: number; technical_failures: number; requires_ground_truth_confirmation: number; by_category: Record<string, number> };
  };
  completed_methods: string[];
  config_hash: string;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  results?: ExperimentResultRow[];
}

export interface ContributionItem {
  source_stage: string;
  method_id: string;
  case_code: string;
  document_id?: string | null;
  category: string;
  affected_item: string;
  previous_value?: string | null;
  updated_value?: string | null;
  responsible_rule: string;
  explanation: string;
}

export interface ErrorsResponse {
  run_id: string | null;
  summary: { total: number; technical_failures: number; requires_ground_truth_confirmation: number; by_category: Record<string, number>; by_agent: Record<string, number>; by_method: Record<string, number> };
  errors: Array<{ category: string; requires_ground_truth: boolean; state?: string | null; document_id?: string | null; agent: string; method_id: string; severity: string; detail: string }>;
}

import { getApiBaseUrl } from "./api";

const API = "/api/v1/research/experiments";

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const fullUrl = url.startsWith("http") ? url : `${getApiBaseUrl()}${url}`;
  const res = await fetch(fullUrl, init);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export const experimentsApi = {
  methods: () => req<MethodsResponse>(`${API}/methods`),
  runs: () => req<ExperimentRun[]>(`${API}/runs`),
  runDetail: (id: string) => req<ExperimentRun>(`${API}/runs/${id}`),
  startRun: (body: {
    name: string;
    method_ids: string[];
    ablation_ids: string[];
    execution_mode: string;
    cache_policy: string;
    run_async?: boolean;
  }) =>
    req<ExperimentRun>(`${API}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  cancelRun: (id: string) => req<ExperimentRun>(`${API}/runs/${id}/cancel`, { method: "POST" }),
  resumeRun: (id: string) => req<ExperimentRun>(`${API}/runs/${id}/resume`, { method: "POST" }),
  compare: (runId: string, methodA: string, methodB: string) =>
    req<{ comparable_population: boolean; latency_delta_ms: number; metric_deltas: Record<string, number | null>; note: string }>(
      `${API}/compare?run_id=${encodeURIComponent(runId)}&method_a=${encodeURIComponent(methodA)}&method_b=${encodeURIComponent(methodB)}`,
    ),
  contributions: (runId?: string) =>
    req<{ run_id: string | null; count: number; contributions: ContributionItem[] }>(
      runId ? `${API}/contributions?run_id=${encodeURIComponent(runId)}` : `${API}/contributions`,
    ),
  errors: (runId?: string) =>
    req<ErrorsResponse>(runId ? `${API}/errors?run_id=${encodeURIComponent(runId)}` : `${API}/errors`),
};
