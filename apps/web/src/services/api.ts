import type {
  AnnotationSummary,
  CaseRegistryResponse,
  DatasetDocumentsResponse,
  DatasetSummary,
  DiscrepanciesResponse,
  DocumentAnnotation,
  IntegrityReport,
} from "../types/dataset";
import type {
  ApiErrorInfo,
  CapabilitiesResponse,
  ReadinessResponse,
  SystemStatusResponse,
} from "../types/system";

const DEFAULT_BASE_URL = "http://127.0.0.1:8000";
const REQUEST_TIMEOUT_MS = 6000;

export function getApiBaseUrl(): string {
  const configured = import.meta.env?.VITE_API_BASE_URL;
  if (typeof configured === "string" && configured.trim()) {
    return configured.replace(/\/+$/, "");
  }
  if (typeof window !== "undefined") {
    const h = window.location.hostname;
    if (h !== "localhost" && h !== "127.0.0.1") {
      return "";
    }
  }
  return DEFAULT_BASE_URL;
}

export class ApiClientError extends Error {
  info: ApiErrorInfo;
  constructor(info: ApiErrorInfo) {
    super(info.message);
    this.name = "ApiClientError";
    this.info = info;
  }
}

export async function fetchJson<T>(
  path: string,
  options: RequestInit = {},
): Promise<{ data: T; requestId: string | null }> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), options.method === "POST" ? 60000 : REQUEST_TIMEOUT_MS);
  const url = `${getApiBaseUrl()}${path}`;

  try {
    const response = await fetch(url, {
      method: options.method ?? "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json", ...(options.headers ?? {}) },
      body: options.body,
      signal: controller.signal,
    });
    const reqId = response.headers.get("X-Request-ID");
    if (!response.ok) {
      let message = `Application service returned HTTP ${response.status}.`;
      let errorCode: string | undefined;
      try {
        const errBody = await response.json();
        if (errBody?.message) message = String(errBody.message);
        else if (errBody?.detail) message = String(errBody.detail);
        if (errBody?.error_code) errorCode = String(errBody.error_code);
      } catch {
        // non-JSON error body
      }
      if (response.status === 401 && !errorCode) {
        errorCode = "SESSION_EXPIRED";
        message = "Your session has expired. Please sign in again.";
      } else if (response.status === 403 && !errorCode) {
        errorCode = "ACCESS_RESTRICTED";
      } else if (response.status === 503 && !errorCode) {
        errorCode = "SERVICE_UNAVAILABLE";
      }
      throw new ApiClientError({
        message,
        status: response.status,
        errorCode,
        requestId: reqId ?? undefined,
      });
    }
    const data = (await response.json()) as T;
    return { data, requestId: reqId };
  } catch (err) {
    if (err instanceof ApiClientError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError({
        message: "Request timed out while contacting the application service.",
        errorCode: "TIMEOUT",
      });
    }
    throw new ApiClientError({
      message: "The application service is currently unavailable. Please retry in a moment.",
      errorCode: "NETWORK_UNAVAILABLE",
    });
  } finally {
    window.clearTimeout(timer);
  }
}

export function resolveAssetUrl(path: string): string {
  return path.startsWith("http") ? path : `${getApiBaseUrl()}${path}`;
}

export const apiClient = {
  getSystemStatus: () => fetchJson<SystemStatusResponse>("/api/v1/system/status"),
  getReadiness: () => fetchJson<ReadinessResponse>("/api/v1/ready"),
  getCapabilities: () => fetchJson<CapabilitiesResponse>("/api/v1/system/capabilities"),
  getDatasetSummary: () => fetchJson<DatasetSummary>("/api/v1/datasets/summary"),
  getDatasetDocuments: (params: Record<string, string | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v && v.trim()) qs.set(k, v.trim());
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return fetchJson<DatasetDocumentsResponse>(`/api/v1/datasets/documents${suffix}`);
  },
  getDatasetCases: () => fetchJson<CaseRegistryResponse>("/api/v1/datasets/cases"),
  getDatasetIntegrity: () => fetchJson<IntegrityReport>("/api/v1/datasets/integrity"),
  revalidateDatasetIntegrity: () =>
    fetchJson<IntegrityReport>("/api/v1/datasets/integrity/revalidate", { method: "POST" }),
  getAnnotationsSummary: () => fetchJson<AnnotationSummary>("/api/v1/research/annotations/summary"),
  getDocumentAnnotation: (docId: string) =>
    fetchJson<DocumentAnnotation>(`/api/v1/research/annotations/${encodeURIComponent(docId)}`),
  saveAnnotationDraft: (
    docId: string,
    payload: {
      field_id: string;
      normalized_value: string | null;
      notes: string | null;
      verification_status: string;
      reviewer: string | null;
    },
  ) =>
    fetchJson<DocumentAnnotation>(`/api/v1/research/annotations/${encodeURIComponent(docId)}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getDiscrepancies: (caseId?: string) =>
    fetchJson<DiscrepanciesResponse>(
      `/api/v1/research/discrepancies${caseId ? `?case_id=${encodeURIComponent(caseId)}` : ""}`,
    ),
  getDatabaseStatus: () =>
    fetchJson<{
      technology: string;
      status: string;
      migration_status: string;
      schema_revision: string | null;
      persistence_mode: string;
      detail: string;
    }>("/api/v1/system/database/status"),
  getDatabaseSummary: () =>
    fetchJson<{
      status: string;
      schema_revision: string | null;
      detail: string;
      counts: Record<string, number> | null;
    }>("/api/v1/system/database/summary"),
  getBudgetSummary: () =>
    fetchJson<{
      source: string;
      project_budget_usd: number;
      protected_reserve_usd: number;
      out_of_pocket_allowed_usd: number;
      suspension_threshold_usd: number;
      cloud_execution_enabled: boolean;
      application_recorded_actual_usd: string;
      active_reserved_usd: string;
      remaining_before_suspend_usd: string;
      remaining_inside_cap_usd: string;
      threshold_stage: string;
      live_billing_reconciliation_status: string;
      disclaimer: string;
    }>("/api/v1/system/budget/summary"),
  getDatasetSyncStatus: () =>
    fetchJson<{
      database_status: string;
      persistence_mode: string;
      synced: boolean;
      active_dataset_version: string | null;
      dataset_cases_count: number;
      dataset_documents_count: number;
      last_synced_at: string | null;
    }>("/api/v1/datasets/sync/status"),
};
