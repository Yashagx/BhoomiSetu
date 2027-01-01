import { CheckCircle2, Cloud, GitCompare, Lock } from "lucide-react";

export type ProcessingMode = "STANDARD" | "AWS_ASSISTED" | "COMPARATIVE";

interface Props {
  value: ProcessingMode;
  onChange: (mode: ProcessingMode) => void;
  awsEnabled?: boolean;
}

export function IntelligenceModeSelector({ value, onChange, awsEnabled = false }: Props) {
  const modes: Array<{
    id: ProcessingMode;
    title: string;
    subtitle: string;
    badge: string;
    disabled: boolean;
    icon: typeof CheckCircle2;
  }> = [
    {
      id: "STANDARD",
      title: "Standard Intelligence",
      subtitle: "Built-in document processing, evidence verification, and reasoning. No managed foundation model calls.",
      badge: "Recommended Default",
      disabled: false,
      icon: CheckCircle2,
    },
    {
      id: "AWS_ASSISTED",
      title: "AWS-Enhanced Intelligence",
      subtitle: "Optional Amazon Bedrock processing with explicit data-transfer preview and cost cap.",
      badge: awsEnabled ? "Policy Enabled" : "Disabled by Policy",
      disabled: !awsEnabled,
      icon: Cloud,
    },
    {
      id: "COMPARATIVE",
      title: "Comparative Intelligence",
      subtitle: "Compare standard built-in, local model, and future cloud-assisted outputs side by side.",
      badge: "Cloud Benchmark Pending",
      disabled: false,
      icon: GitCompare,
    },
  ];

  return (
    <div className="grid md:grid-cols-3 gap-3">
      {modes.map((m) => {
        const Icon = m.icon;
        const active = value === m.id;
        return (
          <button
            key={m.id}
            type="button"
            disabled={m.disabled}
            onClick={() => onChange(m.id)}
            className={`text-left rounded-lg border p-4 transition-colors space-y-1.5 ${
              active ? "border-[#087F5B] bg-emerald-50/50" : "border-slate-200 bg-white hover:bg-slate-50"
            } ${m.disabled ? "opacity-65 cursor-not-allowed" : ""}`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#102A43]">
                {m.disabled ? <Lock className="h-4 w-4 text-slate-500" aria-hidden="true" /> : <Icon className="h-4 w-4 text-[#087F5B]" aria-hidden="true" />}
                {m.title}
              </span>
            </div>
            <p className="text-xs text-slate-600">{m.subtitle}</p>
            <div className="text-[11px] font-medium text-slate-500">{m.badge}</div>
          </button>
        );
      })}
    </div>
  );
}
