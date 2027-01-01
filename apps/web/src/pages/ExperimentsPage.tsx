import {
  Activity,
  AlertTriangle,
  BarChart3,
  Download,
  FlaskConical,
  GitCompare,
  History,
  Layers,
  Play,
  RefreshCw,
  Square,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getApiBaseUrl } from "../services/api";
import {
  experimentsApi,
  type ContributionItem,
  type ErrorsResponse,
  type ExperimentRun,
  type MethodsResponse,
} from "../services/experiments";

type TabId = "overview" | "configure" | "compare" | "ablation" | "performance" | "errors" | "contributions" | "history";

export function ExperimentsPage() {
  const [tab, setTab] = useState<TabId>("overview");
  const [meta, setMeta] = useState<MethodsResponse | null>(null);
  const [runs, setRuns] = useState<ExperimentRun[]>([]);
  const [selectedRun, setSelectedRun] = useState<ExperimentRun | null>(null);
  const [contributions, setContributions] = useState<ContributionItem[]>([]);
  const [errorsData, setErrorsData] = useState<ErrorsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [runName, setRunName] = useState("Comparative Benchmark (M1, M4–M8)");
  const [selectedMethods, setSelectedMethods] = useState<string[]>(["M1", "M4", "M5", "M6", "M7", "M8"]);
  const [selectedAblations, setSelectedAblations] = useState<string[]>([]);
  const [cachePolicy, setCachePolicy] = useState<"use_cache" | "fresh_no_cache">("use_cache");
  const [cmpA, setCmpA] = useState("M1");
  const [cmpB, setCmpB] = useState("M8");
  const [cmpOut, setCmpOut] = useState<{ comparable_population: boolean; latency_delta_ms: number; metric_deltas: Record<string, number | null>; note: string } | null>(null);

  const loadAll = useCallback(async (focusRunId?: string) => {
    try {
      setError(null);
      const [m, rs] = await Promise.all([experimentsApi.methods(), experimentsApi.runs()]);
      setMeta(m);
      setRuns(rs);
      const targetId = focusRunId ?? rs[0]?.id;
      if (targetId) {
        const [det, ct, er] = await Promise.all([
          experimentsApi.runDetail(targetId),
          experimentsApi.contributions(targetId),
          experimentsApi.errors(targetId),
        ]);
        setSelectedRun(det);
        setContributions(ct.contributions);
        setErrorsData(er);
      } else {
        setSelectedRun(null);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load experiments.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const toggleItem = (list: string[], id: string, setter: (v: string[]) => void) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleStart = async () => {
    if (selectedMethods.length === 0 && selectedAblations.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const created = await experimentsApi.startRun({
        name: runName,
        method_ids: selectedMethods,
        ablation_ids: selectedAblations,
        execution_mode: selectedMethods.some((m) => m === "M2" || m === "M3") ? "hybrid_with_local_llm" : "deterministic_only",
        cache_policy: cachePolicy,
        run_async: false,
      });
      await loadAll(created.id);
      setTab("compare");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start experiment.");
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!selectedRun) return;
    setBusy(true);
    try {
      const out = await experimentsApi.compare(selectedRun.id, cmpA, cmpB);
      setCmpOut(out);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Comparison failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async (id: string) => {
    await experimentsApi.cancelRun(id);
    await loadAll(id);
  };

  const handleResume = async (id: string) => {
    setBusy(true);
    try {
      await experimentsApi.resumeRun(id);
      await loadAll(id);
    } finally {
      setBusy(false);
    }
  };

  const results = selectedRun?.results ?? [];
  const methodRows = results.filter((r) => !r.is_ablation);
  const ablationRows = results.filter((r) => r.is_ablation);
  const maxLatency = Math.max(1, ...results.map((r) => r.latency_ms));

  const tabs: Array<{ id: TabId; label: string; icon: typeof Activity }> = [
    { id: "overview", label: "Overview", icon: FlaskConical },
    { id: "configure", label: "Run Experiment", icon: Play },
    { id: "compare", label: "Compare Methods", icon: GitCompare },
    { id: "ablation", label: "Component Analysis", icon: Layers },
    { id: "performance", label: "Performance", icon: BarChart3 },
    { id: "errors", label: "Error Analysis", icon: AlertTriangle },
    { id: "contributions", label: "Contributions", icon: Activity },
    { id: "history", label: "History", icon: History },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-navy">Experiments & Benchmarks</h1>
          <p className="text-sm text-slate-600 mt-1">
            Comparative multi-agent evaluation, controlled component ablations, reproducibility tracking, and error diagnostics.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/outputs/evaluation"
            className="px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          >
            Evaluation Centre
          </Link>
          <button
            type="button"
            onClick={() => void loadAll(selectedRun?.id)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
          {selectedRun && (
            <a
              href={`${getApiBaseUrl()}/api/v1/research/experiments/export?run_id=${encodeURIComponent(selectedRun.id)}&fmt=json`}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md bg-navy text-white hover:opacity-90"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Export JSON
            </a>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-800">{error}</div>
      )}

      <div className="flex flex-wrap gap-1 border-b border-slate-200 pb-2">
        {tabs.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                tab === t.id ? "bg-navy text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {t.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Loading experiment registry...</div>
      ) : (
        <>
          {tab === "overview" && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                <div className="bg-white border border-slate-200 rounded-lg p-4">
                  <div className="text-xs text-slate-500">Registered Methods</div>
                  <div className="text-2xl font-semibold text-navy mt-1">{meta?.methods.length ?? 0}</div>
                  <div className="text-[11px] text-slate-500 mt-1">{meta?.ablations.length ?? 0} ablation configs</div>
                </div>
                <div className="bg-white border border-slate-200 rounded-lg p-4">
                  <div className="text-xs text-slate-500">Available Corpus</div>
                  <div className="text-2xl font-semibold text-navy mt-1">{meta?.available_documents ?? 0}</div>
                  <div className="text-[11px] text-slate-500 mt-1">{meta?.available_cases.length ?? 0} investigation cases</div>
                </div>
                <div className="bg-white border border-slate-200 rounded-lg p-4">
                  <div className="text-xs text-slate-500">Completed Experiments</div>
                  <div className="text-2xl font-semibold text-navy mt-1">{runs.filter((r) => r.status === "COMPLETED").length}</div>
                  <div className="text-[11px] text-slate-500 mt-1">{runs.length} total recorded</div>
                </div>
                <div className="bg-white border border-slate-200 rounded-lg p-4">
                  <div className="text-xs text-slate-500">Local AI Model</div>
                  <div className="text-base font-semibold mt-1 text-slate-800">
                    {meta?.local_llm_available ? "Available" : "Unavailable on this server"}
                  </div>
                  <div className="text-[11px] text-amber-700 mt-1">Accuracy: Awaiting verified reference data</div>
                </div>
              </div>

              <div className="bg-slate-50 border border-slate-200 rounded-lg p-4 text-xs text-slate-700 space-y-1.5">
                <div>
                  Accuracy metrics will become available after verified reference annotations are published in the{" "}
                  <Link to="/research/ground-truth" className="underline font-medium text-navy">
                    Ground Truth &amp; Validation Centre
                  </Link>
                  . Diagnostic counts below measure pipeline execution behavior only.
                </div>
                <details className="text-[11px] text-slate-500">
                  <summary className="cursor-pointer font-medium text-slate-600">Learn More: Evaluation Methodology</summary>
                  <div className="mt-1 space-y-0.5">
                    <div><strong>Precision / Recall / F1:</strong> Measure field extraction exactness and completeness against verified labels.</div>
                    <div><strong>CER / WER:</strong> Character and Word Error Rate measuring OCR transcription fidelity.</div>
                    <div><strong>Evidence Support:</strong> Checks whether each extracted claim maps to an actual source span.</div>
                  </div>
                </details>
              </div>

              <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
                    <tr>
                      <th className="px-4 py-2.5">Method</th>
                      <th className="px-4 py-2.5">Family</th>
                      <th className="px-4 py-2.5">Description</th>
                      <th className="px-4 py-2.5">Runtime</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {meta?.methods.map((m) => (
                      <tr key={m.method_id}>
                        <td className="px-4 py-2.5 font-mono font-semibold text-navy">{m.method_id}</td>
                        <td className="px-4 py-2.5 capitalize text-slate-600">{m.family.replace("_", " ")}</td>
                        <td className="px-4 py-2.5 text-slate-700">{m.description}</td>
                        <td className="px-4 py-2.5 text-xs">
                          {m.requires_llm ? (
                            <span className={meta.local_llm_available ? "text-emerald-700" : "text-amber-700"}>
                              {meta.local_llm_available ? "LLM Ready" : "Requires llama.cpp"}
                            </span>
                          ) : (
                            <span className="text-emerald-700">Deterministic Ready</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === "configure" && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-5">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1" htmlFor="exp-name">
                  Experiment Name
                </label>
                <input
                  id="exp-name"
                  value={runName}
                  onChange={(e) => setRunName(e.target.value)}
                  className="w-full max-w-md border border-slate-300 rounded-md px-3 py-1.5 text-sm"
                />
              </div>

              <div>
                <div className="text-xs font-medium text-slate-700 mb-2">Comparative Methods (M1–M8)</div>
                <div className="flex flex-wrap gap-2">
                  {meta?.methods.map((m) => (
                    <button
                      key={m.method_id}
                      type="button"
                      onClick={() => toggleItem(selectedMethods, m.method_id, setSelectedMethods)}
                      className={`px-3 py-1.5 rounded-md text-xs border font-medium ${
                        selectedMethods.includes(m.method_id)
                          ? "bg-navy text-white border-navy"
                          : "bg-white text-slate-700 border-slate-300"
                      }`}
                    >
                      {m.method_id} · {m.requires_llm ? "LLM" : "Det"}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="text-xs font-medium text-slate-700 mb-2">Agent Ablations (A1–A8)</div>
                <div className="flex flex-wrap gap-2">
                  {meta?.ablations.map((a) => (
                    <button
                      key={a.ablation_id}
                      type="button"
                      onClick={() => toggleItem(selectedAblations, a.ablation_id, setSelectedAblations)}
                      className={`px-3 py-1.5 rounded-md text-xs border font-medium ${
                        selectedAblations.includes(a.ablation_id)
                          ? "bg-emerald-700 text-white border-emerald-700"
                          : "bg-white text-slate-700 border-slate-300"
                      }`}
                    >
                      {a.ablation_id} (−{a.removed_component})
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1" htmlFor="cache-pol">
                    Cache Policy
                  </label>
                  <select
                    id="cache-pol"
                    value={cachePolicy}
                    onChange={(e) => setCachePolicy(e.target.value as "use_cache" | "fresh_no_cache")}
                    className="border border-slate-300 rounded-md px-3 py-1.5 text-sm"
                  >
                    <option value="use_cache">Use Stage Cache</option>
                    <option value="fresh_no_cache">Fresh (No Cache)</option>
                  </select>
                </div>
                <div className="pt-5">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleStart()}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-md bg-navy text-white text-sm font-medium disabled:opacity-50"
                  >
                    <Play className="h-4 w-4" aria-hidden="true" />
                    {busy ? "Running..." : "Execute Experiment"}
                  </button>
                </div>
              </div>
            </div>
          )}

          {tab === "compare" && (
            <div className="space-y-4">
              {selectedRun ? (
                <>
                  <div className="bg-white border border-slate-200 rounded-lg p-4 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="text-sm font-semibold text-navy">
                        {selectedRun.name} <span className="font-mono text-xs text-slate-500">({selectedRun.experiment_code})</span>
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5">
                        Status: {selectedRun.status} · Hash: <code>{selectedRun.config_hash.slice(0, 12)}</code> · Accuracy:{" "}
                        <code>AWAITING_REFERENCE_DATA</code>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        value={cmpA}
                        onChange={(e) => setCmpA(e.target.value)}
                        className="border border-slate-300 rounded px-2 py-1 text-xs"
                        aria-label="Method A"
                      >
                        {results.map((r) => (
                          <option key={r.method_id} value={r.method_id}>
                            {r.method_id}
                          </option>
                        ))}
                      </select>
                      <span className="text-xs text-slate-500">vs</span>
                      <select
                        value={cmpB}
                        onChange={(e) => setCmpB(e.target.value)}
                        className="border border-slate-300 rounded px-2 py-1 text-xs"
                        aria-label="Method B"
                      >
                        {results.map((r) => (
                          <option key={r.method_id} value={r.method_id}>
                            {r.method_id}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={() => void handleCompare()}
                        className="px-3 py-1 rounded bg-navy text-white text-xs font-medium"
                      >
                        Compare Pair
                      </button>
                    </div>
                  </div>

                  {cmpOut && (
                    <div className="bg-slate-50 border border-slate-200 rounded-lg p-4 text-xs space-y-2">
                      <div className="font-semibold text-navy">
                        Paired Delta ({cmpA} → {cmpB}) · Comparable Population: {String(cmpOut.comparable_population)} · Latency Δ:{" "}
                        {cmpOut.latency_delta_ms} ms
                      </div>
                      <div className="text-slate-600">{cmpOut.note}</div>
                    </div>
                  )}

                  <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-slate-50 text-slate-500 uppercase">
                        <tr>
                          <th className="px-3 py-2.5">Method</th>
                          <th className="px-3 py-2.5">Status</th>
                          <th className="px-3 py-2.5">Coverage</th>
                          <th className="px-3 py-2.5">Fields</th>
                          <th className="px-3 py-2.5">Entities</th>
                          <th className="px-3 py-2.5">Findings</th>
                          <th className="px-3 py-2.5">Events</th>
                          <th className="px-3 py-2.5">Latency (ms)</th>
                          <th className="px-3 py-2.5">Ref. Accuracy</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {(methodRows.length ? methodRows : results).map((r) => (
                          <tr key={r.id}>
                            <td className="px-3 py-2 font-mono font-semibold text-navy">{r.method_id}</td>
                            <td className="px-3 py-2">{r.status}</td>
                            <td className="px-3 py-2">
                              {r.processed_documents}/{r.input_documents}
                            </td>
                            <td className="px-3 py-2">{r.payload.metrics?.total_fields ?? "—"}</td>
                            <td className="px-3 py-2">{r.payload.metrics?.resolved_entities ?? "—"}</td>
                            <td className="px-3 py-2">{r.payload.metrics?.discrepancy_findings ?? "—"}</td>
                            <td className="px-3 py-2">{r.payload.metrics?.temporal_events ?? "—"}</td>
                            <td className="px-3 py-2">{r.latency_ms.toFixed(1)}</td>
                            <td className="px-3 py-2 text-amber-700">{r.reference_metrics_status}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : (
                <div className="bg-white border border-slate-200 rounded-lg p-6 text-sm text-slate-500">
                  No experiment run selected yet. Use <strong>Configure & Run</strong> to execute a comparative benchmark.
                </div>
              )}
            </div>
          )}

          {tab === "ablation" && (
            <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-500 uppercase">
                  <tr>
                    <th className="px-3 py-2.5">Ablation</th>
                    <th className="px-3 py-2.5">Removed Component</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Fields</th>
                    <th className="px-3 py-2.5">Findings</th>
                    <th className="px-3 py-2.5">Latency (ms)</th>
                    <th className="px-3 py-2.5">Note</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ablationRows.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-6 text-slate-500">
                        No ablation runs in the selected experiment. Include A1–A8 in <strong>Configure & Run</strong>.
                      </td>
                    </tr>
                  ) : (
                    ablationRows.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 font-mono font-semibold text-navy">{r.method_id}</td>
                        <td className="px-3 py-2">{r.removed_component}</td>
                        <td className="px-3 py-2">{r.status}</td>
                        <td className="px-3 py-2">{r.payload.metrics?.total_fields ?? "—"}</td>
                        <td className="px-3 py-2">{r.payload.metrics?.discrepancy_findings ?? "—"}</td>
                        <td className="px-3 py-2">{r.latency_ms.toFixed(1)}</td>
                        <td className="px-3 py-2 text-slate-600">{(r.payload.limitations ?? [])[0] ?? "—"}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}

          {tab === "performance" && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
              <div className="text-sm font-semibold text-navy">Measured Latency by Method / Ablation (ms)</div>
              {results.length === 0 ? (
                <div className="text-xs text-slate-500">No measurements yet.</div>
              ) : (
                results.map((r) => (
                  <div key={r.id} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-mono font-medium text-navy">
                        {r.method_id} — {r.method_name}
                      </span>
                      <span>{r.latency_ms.toFixed(2)} ms</span>
                    </div>
                    <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${r.is_ablation ? "bg-emerald-600" : "bg-navy"}`}
                        style={{ width: `${Math.max(2, (r.latency_ms / maxLatency) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "errors" && (
            <div className="space-y-3">
              <div className="grid grid-cols-3 gap-3 text-xs">
                <div className="bg-white border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500">Total Recorded Errors</div>
                  <div className="text-xl font-semibold text-navy">{errorsData?.summary.total ?? 0}</div>
                </div>
                <div className="bg-white border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500">Technical Failures</div>
                  <div className="text-xl font-semibold text-rose-700">{errorsData?.summary.technical_failures ?? 0}</div>
                </div>
                <div className="bg-white border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500">Requires GT Confirmation</div>
                  <div className="text-xl font-semibold text-amber-700">
                    {errorsData?.summary.requires_ground_truth_confirmation ?? 0}
                  </div>
                </div>
              </div>
              <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 text-slate-500 uppercase">
                    <tr>
                      <th className="px-3 py-2">Category</th>
                      <th className="px-3 py-2">Method</th>
                      <th className="px-3 py-2">Agent</th>
                      <th className="px-3 py-2">Document</th>
                      <th className="px-3 py-2">Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(errorsData?.errors ?? []).length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-4 py-6 text-slate-500">
                          No technical errors recorded for this experiment run.
                        </td>
                      </tr>
                    ) : (
                      (errorsData?.errors ?? []).map((e, i) => (
                        <tr key={`${e.category}-${i}`}>
                          <td className="px-3 py-2 font-mono">{e.category}</td>
                          <td className="px-3 py-2">{e.method_id}</td>
                          <td className="px-3 py-2">{e.agent}</td>
                          <td className="px-3 py-2">{e.document_id ?? "—"}</td>
                          <td className="px-3 py-2">{e.detail}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === "contributions" && (
            <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-500 uppercase">
                  <tr>
                    <th className="px-3 py-2">Stage</th>
                    <th className="px-3 py-2">Method</th>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2">Case</th>
                    <th className="px-3 py-2">Explanation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {contributions.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-slate-500">
                        No transformation contributions recorded for this run yet.
                      </td>
                    </tr>
                  ) : (
                    contributions.map((c, idx) => (
                      <tr key={`${c.category}-${idx}`}>
                        <td className="px-3 py-2">{c.source_stage}</td>
                        <td className="px-3 py-2 font-mono">{c.method_id}</td>
                        <td className="px-3 py-2 font-mono">{c.category}</td>
                        <td className="px-3 py-2">{c.case_code}</td>
                        <td className="px-3 py-2">{c.explanation}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}

          {tab === "history" && (
            <div className="bg-white border border-slate-200 rounded-lg overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-500 uppercase">
                  <tr>
                    <th className="px-3 py-2.5">Code</th>
                    <th className="px-3 py-2.5">Name</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Methods</th>
                    <th className="px-3 py-2.5">Config Hash</th>
                    <th className="px-3 py-2.5">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {runs.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-slate-500">
                        No historical experiment runs persisted yet.
                      </td>
                    </tr>
                  ) : (
                    runs.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 font-mono text-navy">{r.experiment_code}</td>
                        <td className="px-3 py-2">{r.name}</td>
                        <td className="px-3 py-2">{r.status}</td>
                        <td className="px-3 py-2">{r.completed_methods.join(", ") || "—"}</td>
                        <td className="px-3 py-2 font-mono">{r.config_hash.slice(0, 10)}</td>
                        <td className="px-3 py-2 space-x-2">
                          <button
                            type="button"
                            onClick={() => {
                              void loadAll(r.id);
                              setTab("compare");
                            }}
                            className="text-navy underline"
                          >
                            Open
                          </button>
                          {(r.status === "RUNNING" || r.status === "PENDING") && (
                            <button type="button" onClick={() => void handleCancel(r.id)} className="text-rose-700 inline-flex items-center gap-0.5">
                              <Square className="h-3 w-3" aria-hidden="true" />
                              Cancel
                            </button>
                          )}
                          {(r.status === "CANCELLED" || r.status === "PARTIAL" || r.status === "FAILED") && (
                            <button type="button" onClick={() => void handleResume(r.id)} className="text-emerald-700 underline">
                              Resume
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
