import { Clock } from "lucide-react";
import { Link } from "react-router-dom";
import { StatusBadge } from "./StatusBadge";

interface UnavailableFeatureProps {
  title: string;
  phase: string;
  summary: string;
  plannedCapabilities: string[];
}

export function UnavailableFeature({
  title,
  phase,
  summary,
  plannedCapabilities,
}: UnavailableFeatureProps) {
  return (
    <div className="max-w-3xl">
      <div className="bg-white border border-slate-200 rounded-lg p-6 sm:p-8 shadow-sm">
        <div className="flex flex-wrap items-center gap-3 mb-4">
          <div className="h-10 w-10 rounded-md bg-slate-100 flex items-center justify-center text-navy">
            <Clock className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-navy">{title}</h1>
            <div className="flex items-center gap-2 mt-0.5">
              <StatusBadge tone="planned" label={`Planned · ${phase}`} />
              <StatusBadge tone="off" label="Not Yet Implemented" />
            </div>
          </div>
        </div>
        <p className="text-sm text-ink leading-relaxed mb-5">{summary}</p>
        <div className="border-t border-slate-200 pt-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-muted mb-2.5">
            Planned Scope
          </h2>
          <ul className="space-y-1.5 text-sm text-slate-700 list-disc pl-5">
            {plannedCapabilities.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to="/"
            className="inline-flex items-center px-3.5 py-2 text-xs font-medium rounded-md bg-navy text-white hover:bg-navy-light transition-colors"
          >
            Return to Dashboard
          </Link>
          <Link
            to="/system/status"
            className="inline-flex items-center px-3.5 py-2 text-xs font-medium rounded-md border border-slate-300 text-ink hover:bg-slate-50 transition-colors"
          >
            View System Status
          </Link>
        </div>
      </div>
    </div>
  );
}
