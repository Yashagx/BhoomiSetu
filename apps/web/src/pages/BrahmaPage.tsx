import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  Pause,
  Play,
  RefreshCw,
  Square,
  Workflow,
  XCircle,
} from "lucide-react";
import { listCasesForEntities, type CaseListItem } from "../services/entities";
import {
  cancelInvestigation,
  compareInvestigationRuns,
  getInvestigationExportUrl,
  getInvestigationStatus,
  getReviewQueue,
  listInvestigationRuns,
  pauseInvestigation,
  resumeInvestigation,
  retryInvestigation,
  startInvestigation,
  type OrchestrationRun,
  type OrchestrationStageRun,
  type ReviewQueueItem,
  type RunComparison,
} from "../services/orchestration";

const STAGE_BADGE: Record<string, string> = {
  COMPLETED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  REUSED: "bg-sky-100 text-sky-800 border-sky-200",
  RUNNING: "bg-amber-100 text-amber-800 border-amber-300",
  PENDING: "bg-slate-100 text-slate-600 border-slate-200",
  SKIPPED: "bg-slate-100 text-slate-500 border-slate-200",
  FAILED: "bg-rose-100 text-rose-800 border-rose-200",
  CANCELLED: "bg-slate-200 text-slate-700 border-slate-300",
};

const STAGE_ORDER = [
  "preflight",
  "integrity_validation",
  "ocr_coordinator",
  "document_intelligence",
  "entity_intelligence",
  "knowledge_graph",
  "cross_document_reasoning",
  "temporal_reasoning",
  "verification_critic",
  "evidence_completeness_gate",
  "report_generation",
  "result_assembly",
];

export function BrahmaPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState(searchParams.get("caseId") ?? "");
  const [mode, setMode] = useState("standard");
  const [run, setRun] = useState<OrchestrationRun | null>(null);
  const [stages, setStages] = useState<OrchestrationStageRun[]>([]);
  const [runs, setRuns] = useState<OrchestrationRun[]>([]);
  const [selectedStage, setSelectedStage] = useState<OrchestrationStageRun | null>(null);
  const [queue, setQueue] = useState<ReviewQueueItem[]>([]);
  const [agentFilter, setAgentFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [cmpA, setCmpA] = useState("");
  const [cmpB, setCmpB] = useState("");
  const [comparison, setComparison] = useState<RunComparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    void listCasesForEntities()
      .then((res) => {
        const list = Array.isArray(res?.items) ? res.items : [];
        setCases(list);
        if (!caseId && list[0]) {
          setCaseId(list[0].id);
        }
      })
      .catch(() => setCases([]));
  }, []);

  const loadAll = async (cid = caseId) => {
    if (!cid) return;
    try {
      const [st, hist, rq] = await Promise.all([
        getInvestigationStatus(cid),
        listInvestigationRuns(cid),
        getReviewQueue(cid, {
          agent: agentFilter || undefined,
          priority: priorityFilter || undefined,
        }),
      ]);
      setRun(st.run);
      const ordered = [...(st.stages || [])].sort(
        (a, b) => STAGE_ORDER.indexOf(a.stage_name) - STAGE_ORDER.indexOf(b.stage_name),
      );
      setStages(ordered);
      setRuns(Array.isArray(hist) ? hist : []);
      setQueue(rq.items || []);
      if (selectedStage) {
        const updated = ordered.find((x) => x.stage_name === selectedStage.stage_name);
        if (updated) setSelectedStage(updated);
      }
      if (hist.length >= 2 && !cmpA && !cmpB) {
        setCmpA(hist[1].id);
        setCmpB(hist[0].id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load BRAHMA status.");
    }
  };

  useEffect(() => {
    if (caseId) {
      setSearchParams({ caseId }, { replace: true });
      void loadAll(caseId);
    }
  }, [caseId, agentFilter, priorityFilter]);

  // Bounded polling while a run is actively queued/running
  useEffect(() => {
    if (!caseId || !run || !["QUEUED", "RUNNING"].includes(run.status)) return;
    const timer = window.setInterval(() => {
      void loadAll(caseId);
    }, 1800);
    return () => window.clearInterval(timer);
  }, [caseId, run?.status]);

  const handleStart = async (forceReprocess = false) => {
    if (!caseId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await startInvestigation(caseId, {
        execution_mode: mode,
        force_reprocess: forceReprocess,
        run_sync: true,
      });
      setNotice(
        res.idempotent_reuse
          ? `Returned existing run (${res.status}).`
          : `BRAHMA workflow finished: ${res.status}.`,
      );
      await loadAll(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to run investigation.");
    } finally {
      setBusy(false);
    }
  };

  const handleControl = async (action: "pause" | "cancel" | "resume" | "retry") => {
    if (!caseId || !run) return;
    setBusy(true);
    setError(null);
    try {
      if (action === "pause") await pauseInvestigation(caseId, run.id);
      else if (action === "cancel") await cancelInvestigation(caseId, run.id);
      else if (action === "resume") await resumeInvestigation(caseId, run.id);
      else await retryInvestigation(caseId, run.id);
      setNotice(`Control action '${action}' sent.`);
      await loadAll(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : `Action '${action}' failed.`);
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!caseId || !cmpA || !cmpB) return;
    try {
      setComparison(await compareInvestigationRuns(caseId, cmpA, cmpB));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Run comparison failed.");
    }
  };

  const summary = (run?.result_summary ?? {}) as Record<string, number | string | string[]>;
  const isActive = run ? ["QUEUED", "RUNNING"].includes(run.status) : false;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold text-[#102A43]">
            <Workflow className="h-6 w-6 text-[#166534]" />
            BRAHMA Investigation Control Centre
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Unified LangGraph multi-agent orchestration with durable checkpoints, cache reuse, and human review queue.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select investigation case"
            value={caseId}
            onChange={(e) => {
              setCaseId(e.target.value);
              setSelectedStage(null);
              setComparison(null);
            }}
            className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
          >
            {cases.length === 0 && <option value="">No cases available</option>}
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.case_number} — {c.title}
              </option>
            ))}
          </select>
          <select
            aria-label="Execution mode"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
          >
            <option value="standard">Standard Investigation</option>
            <option value="hybrid_local_ai">Hybrid Local AI</option>
            <option value="incremental">Incremental Re-analysis</option>
          </select>
          <button
            type="button"
            disabled={!caseId || busy}
            onClick={() => void handleStart(false)}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#166534] px-3.5 py-2 text-sm font-semibold text-white hover:bg-[#14532d] disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            Run Full Investigation
          </button>
          {caseId && run && (
            <>
              <a
                href={getInvestigationExportUrl(caseId, "json")}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                JSON
              </a>
              <a
                href={getInvestigationExportUrl(caseId, "csv")}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                CSV
              </a>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>
      )}
      {notice && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</div>
      )}

      {/* Control Bar */}
      {run && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm">
          <div className="flex flex-wrap items-center gap-3">
            <span className={`rounded border px-2.5 py-0.5 text-xs font-semibold ${STAGE_BADGE[run.status] ?? "bg-slate-100 text-slate-700"}`}>
              {run.status}
            </span>
            <span className="text-slate-600">Mode: <strong>{run.execution_mode}</strong></span>
            <span className="text-slate-600">Duration: <strong>{run.duration_ms != null ? `${run.duration_ms.toFixed(1)} ms` : "—"}</strong></span>
            <span className="text-slate-600">AWS Cost: <strong>${run.aws_cost_usd}</strong></span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {isActive && (
              <>
                <button type="button" onClick={() => void handleControl("pause")} className="inline-flex items-center gap-1 rounded border border-amber-300 px-2.5 py-1 text-xs font-medium text-amber-800 hover:bg-amber-50">
                  <Pause className="h-3.5 w-3.5" /> Pause Safely
                </button>
                <button type="button" onClick={() => void handleControl("cancel")} className="inline-flex items-center gap-1 rounded border border-rose-300 px-2.5 py-1 text-xs font-medium text-rose-800 hover:bg-rose-50">
                  <Square className="h-3.5 w-3.5" /> Cancel
                </button>
              </>
            )}
            {run.status === "PAUSED" && (
              <button type="button" onClick={() => void handleControl("resume")} className="inline-flex items-center gap-1 rounded bg-[#166534] px-2.5 py-1 text-xs font-medium text-white">
                <Play className="h-3.5 w-3.5" /> Resume
              </button>
            )}
            <button type="button" disabled={busy} onClick={() => void handleStart(true)} className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50">
              <RefreshCw className="h-3.5 w-3.5" /> Re-run Analysis
            </button>
          </div>
        </div>
      )}

      {/* Unified Summary Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
        {[
          { label: "Documents", val: summary.documents_processed ?? 0, to: "/documents" },
          { label: "Fields", val: summary.fields_extracted ?? 0, to: caseId ? `/cases/${caseId}/intelligence` : "/cases" },
          { label: "Entities", val: summary.resolved_entities ?? 0, to: "/entities" },
          { label: "Graph Edges", val: summary.graph_edges ?? 0, to: "/graph" },
          { label: "Discrepancies", val: summary.discrepancies_found ?? 0, to: "/discrepancies" },
          { label: "Events", val: summary.temporal_events ?? 0, to: "/timeline" },
          { label: "Review Queue", val: queue.length, to: "#review-queue" },
          { label: "AWS Spend", val: `$${run?.aws_cost_usd ?? "0.00"}`, to: "/system/status" },
        ].map((card) => (
          <Link key={card.label} to={card.to} className="rounded-lg border border-slate-200 bg-white p-3 transition hover:border-[#166534]">
            <div className="text-[11px] font-medium uppercase text-slate-500">{card.label}</div>
            <div className="mt-1 text-lg font-semibold text-[#102A43]">{String(card.val)}</div>
          </Link>
        ))}
      </div>

      {/* 10-Stage LangGraph Pipeline + Agent Detail */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-4 lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-[#102A43]">BRAHMA Execution Pipeline (LangGraph StateGraph)</h2>
          {stages.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No orchestration run yet. Click <strong>Run Full Investigation</strong> to execute the compiled LangGraph workflow.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {stages.map((st, idx) => (
                <button
                  key={st.id}
                  type="button"
                  onClick={() => setSelectedStage(st)}
                  className={`rounded-lg border p-3 text-left transition ${
                    selectedStage?.id === st.id ? "border-[#166534] bg-emerald-50/40" : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#102A43]">
                      {idx + 1}. {st.label}
                    </span>
                    <span className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-medium ${STAGE_BADGE[st.status] ?? STAGE_BADGE.PENDING}`}>
                      {st.status === "COMPLETED" && <CheckCircle2 className="h-3 w-3" />}
                      {st.status === "FAILED" && <XCircle className="h-3 w-3" />}
                      {st.status === "RUNNING" && <Clock className="h-3 w-3" />}
                      {st.status}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                    <span>{st.agent_name}</span>
                    <span>{st.duration_ms != null ? `${st.duration_ms.toFixed(1)} ms` : "—"} · out {st.output_count}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h2 className="text-sm font-semibold text-[#102A43]">Agent Detail Panel</h2>
          {!selectedStage ? (
            <p className="mt-2 text-xs text-slate-500">Select any stage in the pipeline to inspect its execution details, cache decision, and output summary.</p>
          ) : (
            <div className="mt-3 space-y-2.5 text-xs">
              <div>
                <div className="font-semibold text-[#102A43]">{selectedStage.agent_name}</div>
                <p className="mt-0.5 text-slate-600">{selectedStage.responsibility}</p>
              </div>
              <div className="grid grid-cols-2 gap-2 rounded bg-slate-50 p-2.5">
                <div>Status: <strong>{selectedStage.status}</strong></div>
                <div>Cache: <strong>{selectedStage.cache_decision}</strong></div>
                <div>Method: <strong>{selectedStage.execution_method}</strong></div>
                <div>Attempts: <strong>{selectedStage.attempt_count}</strong></div>
                <div>Inputs: <strong>{selectedStage.input_count}</strong></div>
                <div>Outputs: <strong>{selectedStage.output_count}</strong></div>
              </div>
              {selectedStage.cache_reuse_reason && (
                <div className="rounded border border-sky-200 bg-sky-50 p-2 text-sky-900">{selectedStage.cache_reuse_reason}</div>
              )}
              {selectedStage.error_message && (
                <div className="rounded border border-rose-200 bg-rose-50 p-2 text-rose-800">{selectedStage.error_message}</div>
              )}
              <pre className="max-h-40 overflow-auto rounded bg-slate-900 p-2 text-[11px] text-slate-100">
                {JSON.stringify(selectedStage.output_summary, null, 2)}
              </pre>
            </div>
          )}
        </div>
      </div>

      {/* Unified Human Review Queue */}
      <div id="review-queue" className="rounded-lg border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-[#102A43]">Unified Human Review Queue ({queue.length})</h2>
          <div className="flex flex-wrap items-center gap-2">
            <select aria-label="Filter review queue by agent" value={agentFilter} onChange={(e) => setAgentFilter(e.target.value)} className="rounded border border-slate-300 px-2 py-1 text-xs">
              <option value="">All agents</option>
              <option value="document_intelligence">Document Intelligence</option>
              <option value="entity_intelligence">Entity Intelligence</option>
              <option value="cross_document_reasoning">Cross-Document Reasoning</option>
              <option value="temporal_reasoning">Temporal Reasoning</option>
            </select>
            <select aria-label="Filter review queue by priority" value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)} className="rounded border border-slate-300 px-2 py-1 text-xs">
              <option value="">All priorities</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
          </div>
        </div>
        {queue.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500">No pending human review items matched the current filters.</p>
        ) : (
          <div className="mt-3 divide-y divide-slate-100">
            {queue.slice(0, 20).map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                <div>
                  <span className="font-semibold text-[#102A43]">[{item.priority}] {item.agent}</span>
                  <span className="ml-2 text-slate-600">{item.reason}</span>
                </div>
                <Link to={item.source_link} className="inline-flex items-center gap-1 font-medium text-[#166534] hover:underline">
                  Inspect <ExternalLink className="h-3 w-3" />
                </Link>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Investigation History & Comparison */}
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="text-sm font-semibold text-[#102A43]">Investigation Run History & Comparison ({runs.length})</h2>
        {runs.length >= 2 && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <select aria-label="Compare run A" value={cmpA} onChange={(e) => setCmpA(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
              {runs.map((r) => <option key={r.id} value={r.id}>{r.created_at.slice(0, 19)} ({r.status})</option>)}
            </select>
            <span>vs</span>
            <select aria-label="Compare run B" value={cmpB} onChange={(e) => setCmpB(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
              {runs.map((r) => <option key={r.id} value={r.id}>{r.created_at.slice(0, 19)} ({r.status})</option>)}
            </select>
            <button type="button" onClick={() => void handleCompare()} className="rounded bg-[#102A43] px-3 py-1 text-white">Compare Runs</button>
          </div>
        )}
        {comparison && (
          <div className="mt-3 grid grid-cols-2 gap-2 rounded bg-slate-50 p-3 text-xs sm:grid-cols-4">
            {Object.entries(comparison.deltas).map(([k, v]) => (
              <div key={k}>
                <span className="text-slate-500">{k}:</span> <strong>{v >= 0 ? `+${v}` : v}</strong>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
