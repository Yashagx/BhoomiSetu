import { Lock } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import type { SystemSnapshot } from "../hooks/useSystemData";
import { getApiBaseUrl } from "../services/api";

interface SettingsPageProps {
  system: SystemSnapshot;
}

export function SettingsPage({ system }: SettingsPageProps) {
  const { status } = system;

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-navy">
          Platform Settings
        </h1>
        <p className="text-xs text-muted mt-0.5">
          Read-only view of backend-enforced configuration and financial
          guardrails.
        </p>
      </div>

      <div className="bg-slate-50 border border-slate-200 rounded-lg p-4 flex items-start gap-3">
        <Lock
          className="h-4 w-4 text-navy mt-0.5 shrink-0"
          aria-hidden="true"
        />
        <p className="text-xs text-slate-700 leading-relaxed">
          <span className="font-semibold text-navy">
            Backend-Controlled Safety:
          </span>{" "}
          AWS execution, spending caps, and provider selection cannot be changed
          from the browser. No AWS credentials or secrets are ever exposed to
          the frontend.
        </p>
      </div>

      <section className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-100 shadow-sm">
        {[
          {
            label: "Configured API Base URL",
            value: getApiBaseUrl() || "Same-origin (/api/v1)",
            badge: <StatusBadge tone="planned" label="API Endpoint" />,
          },
          {
            label: "AWS Execution",
            value: status
              ? status.aws_execution
                ? "Enabled"
                : "Disabled (default)"
              : "Unavailable",
            badge: (
              <StatusBadge
                tone={status?.aws_execution === false ? "ok" : "off"}
                label="Read-only"
              />
            ),
          },
          {
            label: "Cumulative Project Budget Ceiling",
            value: status
              ? `USD ${status.aws_project_budget_usd.toFixed(2)}`
              : "USD 120.00 (policy)",
            badge: <StatusBadge tone="planned" label="Policy Cap" />,
          },
          {
            label: "Protected Unused Credit Reserve",
            value: status
              ? `USD ${status.aws_protected_reserve_usd.toFixed(2)}`
              : "USD 80.00 (policy)",
            badge: <StatusBadge tone="ok" label="Protected" />,
          },
          {
            label: "Out-of-Pocket Expenditure Allowed",
            value: status
              ? status.aws_out_of_pocket_allowed
                ? "Yes"
                : "No (USD 0.00)"
              : "No (policy)",
            badge: <StatusBadge tone="ok" label="Locked" />,
          },
          {
            label: "Active Providers",
            value: status
              ? `LLM: ${status.llm_provider} · OCR: ${status.ocr_provider} · Storage: ${status.storage_provider}`
              : "Service unavailable",
            badge: <StatusBadge tone="mock" label={status?.environment === "production" ? "Hosted" : "Local"} />,
          },
        ].map((row) => (
          <div
            key={row.label}
            className="px-5 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2"
          >
            <div>
              <div className="text-xs font-medium text-muted">{row.label}</div>
              <div className="text-sm font-medium text-ink mt-0.5 break-all">
                {row.value}
              </div>
            </div>
            {row.badge}
          </div>
        ))}
      </section>
    </div>
  );
}
