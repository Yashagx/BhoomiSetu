import { Cpu, Database, RefreshCw, Shield } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import type { SystemSnapshot } from "../hooks/useSystemData";
import { apiClient, getApiBaseUrl } from "../services/api";
import { getModelsStatus, type ModelsStatusResponse } from "../services/models";

interface SystemStatusPageProps {
  system: SystemSnapshot;
}

function toneForComponent(
  status: string,
): "ok" | "mock" | "warn" | "off" | "planned" {
  switch (status) {
    case "ready":
    case "implemented":
    case "connected":
      return "ok";
    case "mock":
      return "mock";
    case "not_configured":
    case "disabled":
      return "off";
    case "planned":
      return "planned";
    default:
      return "warn";
  }
}

export function SystemStatusPage({ system }: SystemStatusPageProps) {
  const {
    status,
    readiness,
    capabilities,
    loading,
    error,
    lastCheckedAt,
    refresh,
  } = system;
  const [dbStatus, setDbStatus] = useState<
    Awaited<ReturnType<typeof apiClient.getDatabaseStatus>>["data"] | null
  >(null);
  const [dbSummary, setDbSummary] = useState<
    Awaited<ReturnType<typeof apiClient.getDatabaseSummary>>["data"] | null
  >(null);
  const [budget, setBudget] = useState<
    Awaited<ReturnType<typeof apiClient.getBudgetSummary>>["data"] | null
  >(null);
  const [sync, setSync] = useState<
    Awaited<ReturnType<typeof apiClient.getDatasetSyncStatus>>["data"] | null
  >(null);
  const [modelsStatus, setModelsStatus] = useState<ModelsStatusResponse | null>(null);
  const [cloudReadiness, setCloudReadiness] = useState<{
    overall_status: string;
    region: string;
    credit_snapshot_status: string;
    blockers: string[];
    services: Array<{ service_id: string; label: string; readiness_status: string; credit_eligible: string; free_plan_compatible: string; note: string }>;
  } | null>(null);

  const loadPhase1C = useCallback(async () => {
    try {
      const [ds, dsum, bud, syn] = await Promise.all([
        apiClient.getDatabaseStatus(),
        apiClient.getDatabaseSummary(),
        apiClient.getBudgetSummary(),
        apiClient.getDatasetSyncStatus(),
      ]);
      setDbStatus(ds.data);
      setDbSummary(dsum.data);
      setBudget(bud.data);
      setSync(syn.data);
    } catch {
      setDbStatus(null);
      setDbSummary(null);
      setBudget(null);
      setSync(null);
    }
    try {
      const ms = await getModelsStatus();
      setModelsStatus(ms);
    } catch {
      setModelsStatus(null);
    }
    try {
      const cr = await fetch(`${getApiBaseUrl()}/api/v1/system/cloud-readiness`);
      if (cr.ok) {
        const data = await cr.json();
        if (data && Array.isArray(data.services) && Array.isArray(data.blockers)) {
          setCloudReadiness(data);
        }
      }
    } catch {
      setCloudReadiness(null);
    }
  }, []);

  useEffect(() => {
    void loadPhase1C();
  }, [loadPhase1C]);

  const handleRefreshAll = async () => {
    await Promise.all([refresh(), loadPhase1C()]);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-navy">System Status</h1>
          <p className="text-xs text-muted mt-0.5">
            Live backend response from{" "}
            <code className="font-mono">{getApiBaseUrl()}</code>
            {lastCheckedAt ? ` · Last checked ${lastCheckedAt}` : ""}
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleRefreshAll()}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-md bg-navy text-white hover:bg-navy-light disabled:opacity-60 self-start"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Refresh Now
        </button>
      </div>

      {loading && !status && (
        <div className="bg-white border border-slate-200 rounded-lg p-6 text-sm text-muted">
          Fetching live status from FastAPI backend...
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="bg-amber-50 border border-amber-200 rounded-lg p-5 space-y-2"
        >
          <div className="text-sm font-semibold text-amber-900">
            Backend Unavailable
          </div>
          <div className="text-xs text-amber-800">{error.message}</div>
          {error.info.requestId && (
            <div className="text-[11px] font-mono text-amber-700">
              Request ID: {error.info.requestId}
            </div>
          )}
          <button
            type="button"
            onClick={() => void refresh()}
            className="mt-1 px-3 py-1.5 text-xs font-medium rounded border border-amber-300 bg-white text-amber-900 hover:bg-amber-100"
          >
            Retry
          </button>
        </div>
      )}

      {status && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-navy">
              Runtime Snapshot
            </h2>
            <StatusBadge tone="ok" label={`v${status.version}`} />
          </div>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 divide-y sm:divide-y-0 sm:gap-px bg-slate-200">
            {[
              ["Backend", status.backend],
              ["Environment", status.environment],
              ["Database", status.database_status],
              ["LLM Provider", status.llm_provider],
              ["OCR Provider", status.ocr_provider],
              [
                "Storage Provider",
                `${status.storage_provider} (${status.storage_available ? "writable" : "unavailable"})`,
              ],
              ["AWS Execution", status.aws_execution ? "ENABLED" : "DISABLED"],
              ["AWS Region", status.aws_region],
              ["Request ID", status.request_id],
            ].map(([k, v]) => (
              <div key={k} className="bg-white px-5 py-3">
                <dt className="text-[11px] uppercase tracking-wider text-muted font-medium">
                  {k}
                </dt>
                <dd className="text-sm font-medium text-ink mt-0.5 break-all">
                  {v}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {dbStatus && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-navy flex items-center gap-2">
              <Database className="h-4 w-4 text-tealbrand" aria-hidden="true" />
              Database &amp; Persistence Status
            </h2>
            <StatusBadge
              tone={
                dbStatus.status === "connected"
                  ? "ok"
                  : dbStatus.status === "not_configured"
                    ? "off"
                    : "warn"
              }
              label={dbStatus.status}
            />
          </div>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-px bg-slate-200">
            {[
              ["Technology", dbStatus.technology],
              ["Migration Status", dbStatus.migration_status],
              ["Schema Revision", dbStatus.schema_revision ?? "—"],
              ["Persistence Mode", dbStatus.persistence_mode],
              [
                "Dataset Sync",
                sync
                  ? sync.synced
                    ? `Synced (${sync.active_dataset_version})`
                    : "Not synced"
                  : "—",
              ],
              [
                "Research Cases Registered",
                dbSummary?.counts
                  ? String(dbSummary.counts.research_dataset_cases)
                  : "—",
              ],
              [
                "Research Docs Registered",
                dbSummary?.counts
                  ? String(dbSummary.counts.research_dataset_documents)
                  : "—",
              ],
              [
                "Operational Cases",
                dbSummary?.counts
                  ? String(dbSummary.counts.operational_investigation_cases)
                  : "—",
              ],
              [
                "Last Synced",
                sync?.last_synced_at
                  ? new Date(sync.last_synced_at).toLocaleString()
                  : "—",
              ],
            ].map(([k, v]) => (
              <div key={k} className="bg-white px-5 py-3">
                <dt className="text-[11px] uppercase tracking-wider text-muted font-medium">
                  {k}
                </dt>
                <dd className="text-sm font-medium text-ink mt-0.5 break-all">
                  {v}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {modelsStatus && (modelsStatus.local_llamacpp || modelsStatus.local_ollama) && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between gap-2 flex-wrap">
            <h2 className="text-sm font-semibold text-navy flex items-center gap-2">
              <Cpu className="h-4 w-4 text-tealbrand" aria-hidden="true" />
              Model Intelligence &amp; Routing
            </h2>
            <StatusBadge
              tone={
                modelsStatus.local_llamacpp?.ready || modelsStatus.local_ollama.ready
                  ? "ok"
                  : modelsStatus.active_provider === "mock"
                    ? "mock"
                    : "warn"
              }
              label={
                modelsStatus.local_llamacpp?.ready
                  ? "Local llama.cpp Ready"
                  : modelsStatus.local_ollama.ready
                    ? "Local Model Ready"
                    : `Active: ${modelsStatus.active_provider}`
              }
            />
          </div>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-px bg-slate-200">
            {[
              ["Active LLM Provider", modelsStatus.active_provider],
              [
                "Local llama.cpp Runtime",
                modelsStatus.local_llamacpp?.ready
                  ? `Ready (${modelsStatus.local_llamacpp.endpoint})`
                  : modelsStatus.local_llamacpp?.available
                    ? "Starting / Not Ready"
                    : "Offline",
              ],
              ["Local Ollama Runtime", modelsStatus.local_ollama.available ? `Online (${modelsStatus.local_ollama.runtime_version ?? "local"})` : "Unavailable"],
              ["Configured Local Model", modelsStatus.local_llamacpp?.configured_model ?? modelsStatus.local_ollama.configured_model],
              [
                "Local Model Readiness",
                modelsStatus.local_llamacpp?.ready || modelsStatus.local_ollama.ready
                  ? "Ready"
                  : "Not installed / offline",
              ],
              ["Mock Provider", modelsStatus.mock.available ? "Available (mock-deterministic-v1)" : "Unavailable"],
              ["Amazon Bedrock Adapter", modelsStatus.bedrock.status_label],
              ["AWS Execution", modelsStatus.aws_execution_enabled ? "Enabled" : "DISABLED"],
              ["Cloud Fallback", modelsStatus.cloud_fallback_enabled ? "Enabled" : "DISABLED"],
            ].map(([k, v]) => (
              <div key={k} className="bg-white px-5 py-3">
                <dt className="text-[11px] uppercase tracking-wider text-muted font-medium">
                  {k}
                </dt>
                <dd className="text-sm font-medium text-ink mt-0.5 break-all">
                  {v}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {budget && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between gap-2 flex-wrap">
            <h2 className="text-sm font-semibold text-navy flex items-center gap-2">
              <Shield className="h-4 w-4 text-forest" aria-hidden="true" />
              Financial Safeguards (Application Ledger)
            </h2>
            <StatusBadge
              tone={budget.cloud_execution_enabled ? "warn" : "ok"}
              label={
                budget.cloud_execution_enabled
                  ? "Cloud Enabled"
                  : "Cloud Disabled"
              }
            />
          </div>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-px bg-slate-200">
            {[
              [
                "Project Budget Ceiling",
                `USD ${budget.project_budget_usd.toFixed(2)}`,
              ],
              [
                "Protected Reserve Policy",
                `USD ${budget.protected_reserve_usd.toFixed(2)}`,
              ],
              [
                "Suspension Threshold",
                `USD ${budget.suspension_threshold_usd.toFixed(2)}`,
              ],
              [
                "Out-of-Pocket Allowed",
                `USD ${budget.out_of_pocket_allowed_usd.toFixed(2)}`,
              ],
              [
                "Recorded Actual (App)",
                `USD ${budget.application_recorded_actual_usd}`,
              ],
              ["Active Reservations", `USD ${budget.active_reserved_usd}`],
              [
                "Remaining Before Suspend",
                `USD ${budget.remaining_before_suspend_usd}`,
              ],
              [
                "Live Billing Status",
                budget.live_billing_reconciliation_status,
              ],
            ].map(([k, v]) => (
              <div key={k} className="bg-white px-5 py-3">
                <dt className="text-[11px] uppercase tracking-wider text-muted font-medium">
                  {k}
                </dt>
                <dd className="text-xs font-semibold text-ink mt-1 break-words">
                  {v}
                </dd>
              </div>
            ))}
          </dl>
          <div className="px-5 py-2.5 bg-amber-50/60 border-t border-slate-200 text-[11px] text-amber-900">
            {budget.live_billing_reconciliation_status}. {budget.disclaimer}
          </div>
        </section>
      )}

      {readiness && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-navy">
              Component Readiness
            </h2>
            <StatusBadge
              tone={readiness.ready ? "ok" : "warn"}
              label={readiness.ready ? "Local Ready" : "Degraded"}
            />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-muted border-b border-slate-200">
                <tr>
                  <th className="px-5 py-2.5 font-semibold">Component</th>
                  <th className="px-5 py-2.5 font-semibold">Status</th>
                  <th className="px-5 py-2.5 font-semibold">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {readiness.components.map((c) => (
                  <tr key={c.name}>
                    <td className="px-5 py-3 font-medium text-navy whitespace-nowrap">
                      {c.name}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge
                        tone={toneForComponent(c.status)}
                        label={c.status}
                      />
                    </td>
                    <td className="px-5 py-3 text-slate-600 text-xs">
                      {c.detail}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {capabilities && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
          <div className="px-5 py-3.5 border-b border-slate-200">
            <h2 className="text-sm font-semibold text-navy">
              Implemented vs. Planned Capabilities
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-muted border-b border-slate-200">
                <tr>
                  <th className="px-5 py-2.5 font-semibold">Capability</th>
                  <th className="px-5 py-2.5 font-semibold">Phase</th>
                  <th className="px-5 py-2.5 font-semibold">Status</th>
                  <th className="px-5 py-2.5 font-semibold">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {capabilities.capabilities.map((cap) => (
                  <tr key={cap.id}>
                    <td className="px-5 py-2.5 font-medium text-navy whitespace-nowrap">
                      {cap.label}
                    </td>
                    <td className="px-5 py-2.5 text-xs text-muted whitespace-nowrap">
                      {cap.phase}
                    </td>
                    <td className="px-5 py-2.5">
                      <StatusBadge
                        tone={toneForComponent(cap.status)}
                        label={cap.status}
                      />
                    </td>
                    <td className="px-5 py-2.5 text-xs text-slate-600">
                      {cap.description}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {cloudReadiness && (
        <section className="bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-navy">Cloud Readiness & Financial Safeguards</h2>
              <p className="text-xs text-muted">
                Local fail-closed assessment ({cloudReadiness.region}) · Credit snapshot: {cloudReadiness.credit_snapshot_status} · Zero cloud calls executed
              </p>
            </div>
            <StatusBadge tone="off" label={cloudReadiness.overall_status} />
          </div>
          <div className="px-5 py-3 bg-amber-50 border-b border-amber-200 text-xs text-amber-900 space-y-1">
            {cloudReadiness.blockers.map((b) => (
              <div key={b}>• {b}</div>
            ))}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-muted border-b border-slate-200">
                <tr>
                  <th className="px-5 py-2 font-semibold">Service</th>
                  <th className="px-5 py-2 font-semibold">Status</th>
                  <th className="px-5 py-2 font-semibold">Credit Eligible</th>
                  <th className="px-5 py-2 font-semibold">Free Plan</th>
                  <th className="px-5 py-2 font-semibold">Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {cloudReadiness.services.map((svc) => (
                  <tr key={svc.service_id}>
                    <td className="px-5 py-2 font-medium text-navy whitespace-nowrap">{svc.label}</td>
                    <td className="px-5 py-2 text-xs font-mono text-slate-700 whitespace-nowrap">{svc.readiness_status}</td>
                    <td className="px-5 py-2 text-xs">{svc.credit_eligible}</td>
                    <td className="px-5 py-2 text-xs">{svc.free_plan_compatible}</td>
                    <td className="px-5 py-2 text-xs text-slate-600">{svc.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
