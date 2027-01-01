import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, CheckCircle2, ClipboardCheck, Download, Play } from "lucide-react";
import { fetchJson, getApiBaseUrl } from "../services/api";

interface EvalReadiness {
  ready_for_real_evaluation: boolean;
  status: string;
  frozen_releases: string[];
  dataset_partition: string;
  note: string;
}

interface EvalRun {
  id: string;
  run_kind: string;
  status: string;
  summary: Record<string, number | string>;
  metrics: {
    label?: string;
    total_checks?: number;
    passed?: number;
    failed?: number;
    checks?: { name: string; passed: boolean }[];
  };
  limitations: string;
  created_at: string;
}

async function unwrap<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = init?.body ? { "Content-Type": "application/json", ...(init.headers ?? {}) } : init?.headers;
  const res = await fetchJson<T>(path, { ...init, headers });
  return res.data;
}

export function EvaluationPage() {
  const [readiness, setReadiness] = useState<EvalReadiness | null>(null);
  const [latest, setLatest] = useState<EvalRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = async () => {
    setError(null);
    try {
      const [rd, sum] = await Promise.all([
        unwrap<EvalReadiness>("/api/v1/research/evaluation/readiness"),
        unwrap<{ has_run: boolean; latest: EvalRun | null }>("/api/v1/research/evaluation/summary"),
      ]);
      setReadiness(rd);
      setLatest(sum.latest);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load evaluation status.");
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleRunControlled = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const run = await unwrap<EvalRun>("/api/v1/research/evaluation/run", {
        method: "POST",
        body: JSON.stringify({ run_kind: "CONTROLLED_DIAGNOSTIC" }),
      });
      setLatest(run);
      setNotice(`Controlled metric validation completed: ${run.summary.passed}/${run.summary.total_checks} checks passed.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Evaluation failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold text-[#102A43]">
            <BarChart3 className="h-6 w-6 text-[#166534]" />
            Evaluation Centre
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            OCR CER/WER, classification, 1-to-1 extraction, entity pairwise, discrepancy, temporal, IoU, and report metrics.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/research/experiments"
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-[#102A43] hover:bg-slate-50"
          >
            Experiments & Benchmarks
          </Link>
          <button type="button" disabled={busy} onClick={() => void handleRunControlled()} className="inline-flex items-center gap-1.5 rounded-md bg-[#166534] px-3.5 py-2 text-sm font-medium text-white hover:bg-[#14532d] disabled:opacity-50">
            <Play className="h-4 w-4" /> Run Controlled Metric Validation
          </button>
          <a href={`${getApiBaseUrl()}/api/v1/research/evaluation/export`} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
            <Download className="h-3.5 w-3.5" /> Export JSON
          </a>
        </div>
      </div>

      {error && <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>}
      {notice && <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</div>}

      {/* Real Ground-Truth Readiness Gate */}
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <strong>Real Evaluation Status: {readiness?.status ?? "LOADING"}</strong>
            <p className="mt-0.5 text-xs">{readiness?.note ?? "Checking frozen ground-truth releases..."}</p>
          </div>
          <Link to="/research/ground-truth" className="inline-flex items-center gap-1.5 rounded-md bg-[#102A43] px-3 py-1.5 text-xs font-medium text-white">
            <ClipboardCheck className="h-3.5 w-3.5" /> Open Ground Truth
          </Link>
        </div>
      </div>

      {/* Supported Metric Categories (Explicit Empty/Honest State) */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {[
          { label: "OCR (CER / WER)", status: "Awaiting GT" },
          { label: "Classification", status: "Awaiting GT" },
          { label: "Field Extraction", status: "Awaiting GT" },
          { label: "Entity Pairwise", status: "Awaiting GT" },
          { label: "Discrepancies", status: "Awaiting GT" },
          { label: "Temporal Ordering", status: "Awaiting GT" },
          { label: "Evidence IoU", status: "Awaiting GT" },
          { label: "Controlled Checks", status: latest?.metrics?.passed != null ? `${latest.metrics.passed}/${latest.metrics.total_checks} PASS` : "Not Run" },
        ].map((card) => (
          <div key={card.label} className="rounded-lg border border-slate-200 bg-white p-3.5">
            <div className="text-[11px] font-medium uppercase text-slate-500">{card.label}</div>
            <div className="mt-1 text-base font-semibold text-[#102A43]">{card.status}</div>
          </div>
        ))}
      </div>

      {/* Controlled Synthetic Metric Validation Results */}
      {latest && latest.run_kind === "CONTROLLED_DIAGNOSTIC" && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-[#102A43]">Controlled Synthetic Metric Validation</h2>
            <span className="rounded bg-sky-100 px-2 py-0.5 text-[11px] font-medium text-sky-800">Formula Verification Only (Not Real-World Accuracy)</span>
          </div>
          <p className="mt-1 text-xs text-slate-600">{latest.limitations}</p>
          <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {(latest.metrics?.checks ?? []).map((chk) => (
              <div key={chk.name} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs">
                <span className="font-mono text-slate-700">{chk.name}</span>
                <span className={`inline-flex items-center gap-1 font-semibold ${chk.passed ? "text-emerald-700" : "text-rose-700"}`}>
                  {chk.passed && <CheckCircle2 className="h-3.5 w-3.5" />}
                  {chk.passed ? "PASS" : "FAIL"}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
