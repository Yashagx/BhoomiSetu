import { RefreshCw, Shield } from "lucide-react";
import { CaseStats } from "./CaseIndex";
import { StatusBadge } from "../components/StatusBadge";
import type { SystemSnapshot } from "../hooks/useSystemData";

interface DashboardPageProps {
  system: SystemSnapshot;
}

export function DashboardPage({ system }: DashboardPageProps) {
  const { status, loading, error, refresh } = system;

  return (
    <div className="space-y-6">
      {/* Intro Header */}
      <section className="bg-white border border-slate-200 rounded-lg p-6 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="flex items-center gap-2 flex-wrap">
              <StatusBadge
                tone="ok"
                label={status?.environment === "production" ? "AWS Hosted" : "Local Installation"}
              />
              <StatusBadge
                tone={status ? "ok" : error ? "warn" : "off"}
                label={
                  loading
                    ? "Connecting..."
                    : status
                      ? "Backend Connected"
                      : "Backend Unavailable"
                }
              />
            </div>
            <h1 className="text-2xl font-semibold tracking-tight text-navy">
              BhoomiSetu AI
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">
              Multi-agent, evidence-grounded intelligence workspace for
              organizing land and public records, tracing entity relationships,
              and flagging potential discrepancies for authorized human review.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-md border border-slate-300 bg-white text-ink hover:bg-slate-50 disabled:opacity-60 self-start shrink-0"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Refresh Status
          </button>
        </div>
      </section>

      {/* Error Notice when backend unavailable */}
      {error && (
        <section
          role="alert"
          className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm text-amber-900 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
        >
          <div>
            <div className="font-semibold">
              Application service is currently unreachable
            </div>
            <div className="text-xs mt-0.5 text-amber-800">{error.message}</div>
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            className="px-3 py-1.5 text-xs font-medium rounded border border-amber-300 bg-white text-amber-900 hover:bg-amber-100 self-start sm:self-center shrink-0"
          >
            Retry Connection
          </button>
        </section>
      )}

      {!loading && <CaseStats />}
      {/* Live Runtime Snapshot (zero fabricated metrics) */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs font-medium text-muted uppercase tracking-wider">
            Execution Mode
          </div>
          <div className="mt-2 flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-navy">
              {status ? `${status.environment} (local-first)` : "Unknown"}
            </span>
            <StatusBadge
              tone={
                status?.aws_execution === false ? "ok" : status ? "warn" : "off"
              }
              label={
                status ? (status.aws_execution ? "AWS On" : "AWS Off") : "N/A"
              }
            />
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs font-medium text-muted uppercase tracking-wider">
            AI &amp; OCR Providers
          </div>
          <div className="mt-2 flex items-center gap-2 flex-wrap">
            <StatusBadge
              tone={status?.llm_provider === "mock" ? "mock" : "off"}
              label={`LLM: ${status?.llm_provider ?? "—"}`}
            />
            <StatusBadge
              tone={status?.ocr_provider === "mock" ? "mock" : "off"}
              label={`OCR: ${status?.ocr_provider ?? "—"}`}
            />
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs font-medium text-muted uppercase tracking-wider">
            Storage Provider
          </div>
          <div className="mt-2 flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-navy">
              {status?.storage_provider ?? "—"}
            </span>
            <StatusBadge
              tone={status?.storage_available ? "ok" : "off"}
              label={
                status
                  ? status.storage_available
                    ? "Available"
                    : "Unavailable"
                  : "N/A"
              }
            />
          </div>
        </div>
      </section>

      {/* Decision-Support Notice */}
      <section className="bg-emerald-50/70 border border-emerald-200 rounded-lg px-4 py-3 flex items-start gap-3">
        <Shield
          className="h-4 w-4 text-forest mt-0.5 shrink-0"
          aria-hidden="true"
        />
        <p className="text-xs text-slate-700 leading-relaxed">
          <span className="font-semibold text-forest">
            Human-in-the-Loop Boundary:
          </span>{" "}
          BhoomiSetu AI is strictly decision support. It never independently
          declares legal ownership, fraud, criminal liability, compensation
          entitlement, or tender eligibility.
        </p>
      </section>
    </div>
  );
}
