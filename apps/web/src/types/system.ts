export interface HealthResponse {
  status: "ok";
  application: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ComponentReadiness {
  name: string;
  status: "ready" | "not_configured" | "disabled" | "unavailable" | "mock";
  detail: string;
}

export interface ReadinessResponse {
  ready: boolean;
  environment: string;
  components: ComponentReadiness[];
  timestamp: string;
}

export interface SystemStatusResponse {
  application: string;
  version: string;
  environment: string;
  backend: "online";
  aws_execution: boolean;
  aws_region: string;
  aws_project_budget_usd: number;
  aws_protected_reserve_usd: number;
  aws_out_of_pocket_allowed: boolean;
  llm_provider: string;
  ocr_provider: string;
  storage_provider: string;
  storage_available: boolean;
  database_status: "not_configured" | "unavailable" | "connected";
  request_id: string;
  timestamp: string;
}

export interface CapabilityItem {
  id: string;
  label: string;
  status: "implemented" | "mock" | "planned" | "deferred";
  phase: string;
  description: string;
}

export interface CapabilitiesResponse {
  application: string;
  version: string;
  phase: string;
  capabilities: CapabilityItem[];
  notes: string[];
}

export interface ApiErrorInfo {
  message: string;
  status?: number;
  errorCode?: string;
  requestId?: string;
}
