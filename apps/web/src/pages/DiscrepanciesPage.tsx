import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Download, Network, Play, Search } from "lucide-react";
import {
  getDiscrepanciesExportUrl,
  getFindingHistory,
  getReasoningSummary,
  listDiscrepancies,
  reviewDiscrepancyFinding,
  runCaseReasoning,
  type DiscrepancyFinding,
  type FindingReviewEntry,
} from "../services/discrepancies";
import { listCasesForEntities, type CaseListItem } from "../services/entities";

const SEV_BADGE: Record<string, string> = {
  HIGH: "bg-rose-100 text-rose-800",
  MEDIUM: "bg-amber-100 text-amber-800",
  LOW: "bg-blue-100 text-blue-800",
  INFORMATIONAL: "bg-slate-100 text-slate-700",
};

export function DiscrepanciesPage() {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState("");
  const [hasRun, setHasRun] = useState(false);
  const [isStale, setIsStale] = useState(false);
  const [summary, setSummary] = useState<Record<string, number>>({});
  const [findings, setFindings] = useState<DiscrepancyFinding[]>([]);
  const [sevFilter, setSevFilter] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<DiscrepancyFinding | null>(null);
  const [history, setHistory] = useState<FindingReviewEntry[]>([]);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    void listCasesForEntities()
      .then((res) => {
        const list = Array.isArray(res?.items) ? res.items : [];
        setCases(list);
        if (list[0]) setCaseId(list[0].id);
      })
      .catch(() => setCases([]));
  }, []);

  const loadData = async (cid = caseId) => {
    if (!cid) return;
    setError(null);
    try {
      const [sum, list] = await Promise.all([
        getReasoningSummary(cid),
        listDiscrepancies(cid, { severity: sevFilter || undefined, search: search || undefined }),
      ]);
      setHasRun(sum.has_run);
      setIsStale(Boolean(sum.run?.is_stale || list.is_stale));
      setSummary(sum.summary || {});
      setFindings(list.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load discrepancies.");
    }
  };

  useEffect(() => {
    if (caseId) void loadData(caseId);
  }, [caseId, sevFilter]);

  const handleRun = async () => {
    if (!caseId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await runCaseReasoning(caseId, false);
      setNotice(res.cache_hit ? "Loaded cached cross-document analysis." : "Cross-document analysis completed.");
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cross-document analysis failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSelect = async (f: DiscrepancyFinding) => {
    setSelected(f);
    setComment("");
    try {
      setHistory(await getFindingHistory(caseId, f.id));
    } catch {
      setHistory([]);
    }
  };

  const handleReview = async (action: string) => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const res = await reviewDiscrepancyFinding(caseId, selected.id, {
        action,
        expected_revision: selected.revision,
        comment: comment || undefined,
      });
      setSelected(res.finding);
      setHistory((prev) => [...prev, res.review]);
      setFindings((prev) => prev.map((x) => (x.id === res.finding.id ? res.finding : x)));
      setNotice(`Finding updated: ${res.finding.review_status} (rev ${res.finding.revision}).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Review failed.");
    } finally {
      setBusy(false);
    }
  };

  const bySev = (summary as any).by_severity || {};

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-navy flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-amber-600" /> Discrepancies &amp; Cross-Document Reasoning
          </h1>
          <p className="text-xs text-muted">
            Deterministic decision support only — never establishes legal ownership, fraud, or title validity.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <select value={caseId} onChange={(e) => setCaseId(e.target.value)} className="rounded border border-slate-300 bg-white px-2 py-1.5 text-xs">
            <option value="">Select investigation…</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.title} ({c.state})</option>
            ))}
          </select>
          <button type="button" disabled={busy || !caseId} onClick={() => void handleRun()} className="inline-flex items-center gap-1 rounded bg-navy px-3 py-1.5 text-xs text-white hover:bg-navy-light disabled:opacity-50">
            <Play className="h-3.5 w-3.5" /> Run Cross-Document Analysis
          </button>
          {caseId && hasRun && (
            <>
              <a href={getDiscrepanciesExportUrl(caseId, "json")} className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1.5 text-xs hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" /> JSON
              </a>
              <a href={getDiscrepanciesExportUrl(caseId, "csv")} className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1.5 text-xs hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" /> CSV
              </a>
            </>
          )}
        </div>
      </div>

      {isStale && (
        <div className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          Upstream data changed — this analysis may be stale. Re-run Cross-Document Analysis.
        </div>
      )}
      {error && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>}
      {notice && <div className="rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">{notice}</div>}

      {!hasRun ? (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-xs text-slate-600">
          No cross-document analysis has been executed for this investigation yet. Click <strong>Run Cross-Document Analysis</strong>.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs">
            {[
              ["Total Findings", summary.total_findings ?? 0],
              ["High Priority", bySev.HIGH ?? 0],
              ["Missing Evidence", summary.missing_evidence_count ?? 0],
              ["Awaiting Review", summary.open_count ?? 0],
              ["Comparisons", summary.total_comparisons ?? 0],
            ].map(([k, v]) => (
              <div key={String(k)} className="rounded-lg border border-slate-200 bg-white p-3">
                <div className="text-[10px] uppercase text-slate-500 font-medium">{k}</div>
                <div className="text-lg font-semibold text-navy mt-0.5">{v}</div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select value={sevFilter} onChange={(e) => setSevFilter(e.target.value)} className="rounded border border-slate-300 bg-white px-2 py-1.5">
              <option value="">All severities</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
              <option value="INFORMATIONAL">INFORMATIONAL</option>
            </select>
            <div className="flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1.5">
              <Search className="h-3.5 w-3.5 text-slate-400" />
              <input value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === "Enter" && void loadData(caseId)} placeholder="Search findings…" className="outline-none" />
            </div>
            <button type="button" onClick={() => void loadData(caseId)} className="rounded border border-slate-300 bg-white px-2.5 py-1.5 hover:bg-slate-50">Filter</button>
            <Link to="/graph" className="ml-auto inline-flex items-center gap-1 text-teal-700 font-medium hover:underline">
              <Network className="h-3.5 w-3.5" /> Open Knowledge Graph
            </Link>
          </div>

          {findings.length === 0 ? (
            <div className="rounded-lg border border-slate-200 bg-white p-6 text-center text-xs text-slate-600">
              No discrepancies detected for the selected filters. (Absence of alerts does not establish legal validity.)
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-3">
              <div className="lg:col-span-3 rounded-lg border border-slate-200 bg-white divide-y divide-slate-100">
                {findings.map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => void handleSelect(f)}
                    className={`w-full text-left p-3 text-xs space-y-1 hover:bg-slate-50 ${selected?.id === f.id ? "bg-amber-50/50" : ""}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="font-semibold text-slate-900">{f.rule_id} · {f.title}</span>
                      <div className="flex items-center gap-1">
                        <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${SEV_BADGE[f.severity] ?? "bg-slate-100"}`}>{f.severity}</span>
                        <span className="rounded bg-blue-50 text-blue-800 px-1.5 py-0.5 text-[10px]">{f.review_status}</span>
                      </div>
                    </div>
                    <div className="text-[11px] text-slate-600">{f.description}</div>
                    <div className="text-[10px] text-slate-500">
                      Evidence strength: {f.evidence_strength} · Docs: {f.source_document_ids.length}
                    </div>
                  </button>
                ))}
              </div>

              <div className="lg:col-span-2 rounded-lg border border-slate-200 bg-white p-3 space-y-3 text-xs">
                {!selected ? (
                  <div className="text-slate-500 py-8 text-center">Select a finding to inspect justification, evidence, and review controls.</div>
                ) : (
                  <>
                    <div>
                      <div className="font-semibold text-navy">{selected.rule_id} — {selected.title}</div>
                      <div className="text-[11px] text-slate-500">rev {selected.revision} · {selected.review_status} · {selected.eligibility_status}</div>
                    </div>
                    <div className="space-y-1.5 text-[11px] bg-slate-50 border border-slate-200 rounded p-2.5">
                      <div><strong>Observed:</strong> {selected.explanation_structured.what_observed || selected.description}</div>
                      <div><strong>Why compared:</strong> {selected.explanation_structured.why_compared || selected.eligibility_reason}</div>
                      <div><strong>Calculation:</strong> {selected.explanation_structured.how_calculated}</div>
                      <div><strong>Next check:</strong> {selected.recommended_verification_action}</div>
                    </div>
                    {selected.alternative_explanations.length > 0 && (
                      <div className="text-[11px]">
                        <strong>Alternative explanations:</strong>
                        <ul className="list-disc ml-4 text-slate-600">
                          {selected.alternative_explanations.map((a, i) => <li key={i}>{a}</li>)}
                        </ul>
                      </div>
                    )}
                    <div className="flex flex-wrap gap-1.5">
                      {selected.source_document_ids.map((did) => (
                        <Link key={did} to={`/cases/${caseId}/documents/${did}/ocr`} className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] text-teal-700 hover:bg-slate-50">
                          Open Evidence ({did.slice(0, 8)})
                        </Link>
                      ))}
                    </div>
                    <div className="border-t border-slate-200 pt-2 space-y-2">
                      <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Reviewer comment (optional)" className="w-full rounded border border-slate-300 px-2 py-1 text-xs" />
                      <div className="flex flex-wrap gap-1">
                        <button type="button" disabled={busy} onClick={() => void handleReview("CONFIRM_OBSERVATION")} className="rounded bg-emerald-700 px-2 py-1 text-white text-[11px]">Confirm</button>
                        <button type="button" disabled={busy} onClick={() => void handleReview("DISMISS")} className="rounded bg-slate-700 px-2 py-1 text-white text-[11px]">Dismiss</button>
                        <button type="button" disabled={busy} onClick={() => void handleReview("FLAG_UNCERTAIN")} className="rounded bg-amber-600 px-2 py-1 text-white text-[11px]">Uncertain</button>
                        <button type="button" disabled={busy} onClick={() => void handleReview("MARK_EXTRACTION_ERROR")} className="rounded bg-rose-700 px-2 py-1 text-white text-[11px]">OCR Error</button>
                        <button type="button" disabled={busy} onClick={() => void handleReview("REOPEN")} className="rounded border border-slate-300 px-2 py-1 text-[11px]">Reopen</button>
                      </div>
                      {history.length > 0 && (
                        <div className="text-[11px] text-slate-600 space-y-0.5 pt-1">
                          <strong>Review History:</strong>
                          {history.map((h) => (
                            <div key={h.id}>{h.action}: {h.previous_status} → {h.new_status}{h.comment ? ` (${h.comment})` : ""}</div>
                          ))}
                        </div>
                      )}
                    </div>
                  </>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
