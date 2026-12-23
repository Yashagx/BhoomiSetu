import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, ExternalLink, FileSearch, Play, Printer, X } from "lucide-react";
import { listCasesForEntities, type CaseListItem } from "../services/entities";
import {
  compareReports,
  generateReport,
  getLatestReport,
  getReportExportUrl,
  listReports,
  reviewReport,
  type InvestigationReport,
  type ReportCitation,
} from "../services/reports";

type ViewMode = "brief" | "detailed" | "evidence" | "audit";

export function ReportsPage() {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState("");
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [versions, setVersions] = useState<InvestigationReport[]>([]);
  const [view, setView] = useState<ViewMode>("brief");
  const [selectedCitation, setSelectedCitation] = useState<ReportCitation | null>(null);
  const [cmpA, setCmpA] = useState("");
  const [cmpB, setCmpB] = useState("");
  const [cmpResult, setCmpResult] = useState<{ report_a_version: number; report_b_version: number; content_changed: boolean; deltas: Record<string, number> } | null>(null);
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
      const [latest, hist] = await Promise.all([getLatestReport(cid), listReports(cid)]);
      setReport(latest.report);
      setVersions(Array.isArray(hist) ? hist : []);
      if (hist.length >= 2 && !cmpA && !cmpB) {
        setCmpA(hist[1].id);
        setCmpB(hist[0].id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load investigation reports.");
    }
  };

  useEffect(() => {
    if (caseId) void loadData(caseId);
  }, [caseId]);

  const handleGenerate = async (forceNew = false) => {
    if (!caseId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const rep = await generateReport(caseId, forceNew);
      setReport(rep);
      setNotice(rep.idempotent_reuse ? `Loaded existing ${rep.report_number}.` : `Generated ${rep.report_number}.`);
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Report generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleReview = async (action: string) => {
    if (!report) return;
    setBusy(true);
    setError(null);
    try {
      await reviewReport(caseId, report.id, { action, expected_revision: report.revision });
      setNotice(`Report review updated (${action}).`);
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Report review failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!caseId || !cmpA || !cmpB) return;
    try {
      setCmpResult(await compareReports(caseId, cmpA, cmpB));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Comparison failed.");
    }
  };

  const sections = report?.payload?.sections ?? [];
  const citations = report?.payload?.citations ?? [];
  const lineage = report?.payload?.lineage ?? [];
  const actions = report?.payload?.actions ?? [];
  const citById = Object.fromEntries(citations.map((c) => [c.citation_id, c]));
  const es = report?.executive_summary ?? {};

  return (
    <div className="space-y-6">
      {/* Header (hidden when printing) */}
      <div className="flex flex-wrap items-start justify-between gap-4 print:hidden">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold text-[#102A43]">
            <FileSearch className="h-6 w-6 text-[#166534]" />
            Investigation Report Centre
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Immutable, evidence-grounded 14-section case briefs with sentence-level citations and claim lineage.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Select investigation case" value={caseId} onChange={(e) => { setCaseId(e.target.value); setSelectedCitation(null); }} className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800">
            {cases.length === 0 && <option value="">No cases available</option>}
            {cases.map((c) => <option key={c.id} value={c.id}>{c.case_number} — {c.title}</option>)}
          </select>
          <button type="button" disabled={!caseId || busy} onClick={() => void handleGenerate(false)} className="inline-flex items-center gap-1.5 rounded-md bg-[#166534] px-3 py-2 text-sm font-medium text-white hover:bg-[#14532d] disabled:opacity-50">
            <Play className="h-4 w-4" /> Generate Report
          </button>
          {report && (
            <>
              <button type="button" onClick={() => window.print()} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
                <Printer className="h-3.5 w-3.5" /> Print
              </button>
              <a href={getReportExportUrl(caseId, report.id, "html")} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
                HTML
              </a>
              <a href={getReportExportUrl(caseId, report.id, "json")} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" /> JSON
              </a>
              <a href={getReportExportUrl(caseId, report.id, "csv")} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" /> CSV
              </a>
            </>
          )}
        </div>
      </div>

      {error && <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 print:hidden">{error}</div>}
      {notice && <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 print:hidden">{notice}</div>}

      {!report ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No investigation report generated yet. Click <strong>Generate Report</strong> to create an immutable, evidence-linked case brief.
        </div>
      ) : (
        <>
          {/* Meta & View Switcher */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <strong className="text-sm text-[#102A43]">{report.report_number}</strong>
              <span className="rounded bg-emerald-100 px-2 py-0.5 font-semibold text-emerald-800">{report.status}</span>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">{report.review_status} (rev {report.revision})</span>
              <span className="font-mono text-slate-500">SHA-256: {report.content_hash.slice(0, 12)}…</span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 print:hidden">
              {(["brief", "detailed", "evidence", "audit"] as ViewMode[]).map((v) => (
                <button key={v} type="button" onClick={() => setView(v)} className={`rounded px-2.5 py-1 font-medium capitalize ${view === v ? "bg-[#102A43] text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}>
                  {v === "brief" ? "Executive Brief" : v === "detailed" ? "Detailed Report" : v === "evidence" ? "Evidence Register" : "Technical Audit"}
                </button>
              ))}
              <button type="button" disabled={busy} onClick={() => void handleReview("ACKNOWLEDGE")} className="ml-2 rounded bg-[#166534] px-2.5 py-1 text-white disabled:opacity-50">
                Acknowledge
              </button>
            </div>
          </div>

          {/* Disclaimer */}
          <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
            {report.payload?.disclaimer}
          </div>

          {/* Summary Cards */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Documents", val: es.documents_total ?? 0 },
              { label: "Entities", val: es.entities_resolved ?? 0 },
              { label: "Supported", val: es.supported_observations ?? 0 },
              { label: "Qualified", val: es.qualified_observations ?? 0 },
              { label: "Unresolved", val: es.missing_or_unresolved ?? 0 },
              { label: "Actions", val: es.actions_count ?? 0 },
            ].map((c) => (
              <div key={c.label} className="rounded-lg border border-slate-200 bg-white p-3">
                <div className="text-[11px] font-medium uppercase text-slate-500">{c.label}</div>
                <div className="mt-1 text-2xl font-semibold text-[#102A43]">{c.val}</div>
              </div>
            ))}
          </div>

          {/* Main Content + Evidence Drawer */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="space-y-4 lg:col-span-2">
              {(view === "brief" || view === "detailed") &&
                sections
                  .filter((s) => (view === "brief" ? [1, 2, 8, 9, 10, 12].includes(s.section_number) : true))
                  .map((sec) => (
                    <section key={sec.section_key} className="rounded-lg border border-slate-200 bg-white p-4">
                      <h2 className="text-sm font-semibold text-[#102A43]">
                        {sec.section_number}. {sec.title}
                      </h2>
                      <p className="mt-1 text-xs text-slate-600">{sec.summary}</p>
                      {sec.statements.map((st) => (
                        <div key={st.statement_id} className="mt-2 rounded bg-slate-50 px-3 py-2 text-xs text-slate-800">
                          <span>{st.text}</span>{" "}
                          {st.citation_ids.map((cid) => (
                            <button key={cid} type="button" onClick={() => citById[cid] && setSelectedCitation(citById[cid])} className="ml-1 inline-flex rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-800 hover:bg-emerald-200 print:hidden">
                              [{cid}]
                            </button>
                          ))}
                        </div>
                      ))}
                    </section>
                  ))}

              {view === "evidence" && (
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <h2 className="text-sm font-semibold text-[#102A43]">Evidence Register ({citations.length})</h2>
                  <div className="mt-3 divide-y divide-slate-100 text-xs">
                    {citations.map((c) => (
                      <div key={c.citation_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                        <div>
                          <span className="font-mono font-semibold text-[#166534]">[{c.citation_id}]</span>{" "}
                          <span>{c.label}</span>
                        </div>
                        <button type="button" onClick={() => setSelectedCitation(c)} className="text-xs font-medium text-[#166534] hover:underline">
                          Inspect
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {view === "audit" && (
                <div className="space-y-4">
                  <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
                    <h2 className="text-sm font-semibold text-[#102A43]">Citation Validation &amp; Provenance</h2>
                    <pre className="mt-2 overflow-auto rounded bg-slate-900 p-3 text-[11px] text-slate-100">
                      {JSON.stringify(report.citation_validation, null, 2)}
                    </pre>
                  </div>
                  {lineage.length > 0 && (
                    <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
                      <h2 className="text-sm font-semibold text-[#102A43]">Claim-to-Evidence Lineage Explorer</h2>
                      <div className="mt-2 space-y-2">
                        {lineage.slice(0, 8).map((ln) => (
                          <div key={ln.claim_id} className="rounded border border-slate-200 p-2.5">
                            <div className="font-semibold text-[#102A43]">{ln.statement}</div>
                            <ol className="mt-1 space-y-0.5 text-[11px] text-slate-600">
                              {ln.stages.map((st, idx) => (
                                <li key={idx}><strong>{st.stage}:</strong> {st.detail}</li>
                              ))}
                            </ol>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Right Sidebar: Evidence Drawer + Actions + Version Comparison */}
            <div className="space-y-4 print:hidden">
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-[#102A43]">Evidence Drawer</h2>
                  {selectedCitation && (
                    <button type="button" onClick={() => setSelectedCitation(null)} aria-label="Close drawer" className="text-slate-400 hover:text-slate-700">
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>
                {!selectedCitation ? (
                  <p className="mt-2 text-xs text-slate-500">Click any inline citation badge (e.g. [SRC-001]) to inspect source details without losing reading position.</p>
                ) : (
                  <div className="mt-2 space-y-2 text-xs">
                    <div className="font-mono font-semibold text-[#166534]">{selectedCitation.citation_id} ({selectedCitation.category})</div>
                    <div className="font-medium text-[#102A43]">{selectedCitation.label}</div>
                    <div className="rounded bg-slate-50 p-2 text-slate-600">{selectedCitation.excerpt || "—"}</div>
                    {selectedCitation.source_link && (
                      <Link to={selectedCitation.source_link} className="inline-flex items-center gap-1 font-medium text-[#166534] hover:underline">
                        Open Full Evidence <ExternalLink className="h-3 w-3" />
                      </Link>
                    )}
                  </div>
                )}
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h2 className="text-sm font-semibold text-[#102A43]">Action Checklist ({actions.length})</h2>
                {actions.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">No investigator actions generated.</p>
                ) : (
                  <div className="mt-2 space-y-2 text-xs">
                    {actions.slice(0, 8).map((a) => (
                      <div key={a.action_id} className="rounded border border-slate-200 p-2">
                        <div className="text-[10px] font-semibold uppercase text-[#166534]">{a.priority}</div>
                        <div className="font-medium text-[#102A43]">{a.title}</div>
                        <div className="mt-0.5 text-[11px] text-slate-600">{a.rationale}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {versions.length >= 2 && (
                <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
                  <h2 className="text-sm font-semibold text-[#102A43]">Version Comparison</h2>
                  <div className="mt-2 flex flex-col gap-2">
                    <select value={cmpA} onChange={(e) => setCmpA(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
                      {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number} ({v.status})</option>)}
                    </select>
                    <select value={cmpB} onChange={(e) => setCmpB(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
                      {versions.map((v) => <option key={v.id} value={v.id}>v{v.version_number} ({v.status})</option>)}
                    </select>
                    <button type="button" onClick={() => void handleCompare()} className="rounded bg-[#102A43] px-3 py-1 text-white">Compare Versions</button>
                  </div>
                  {cmpResult && (
                    <div className="mt-2 rounded bg-slate-50 p-2">
                      <div>Changed: <strong>{cmpResult.content_changed ? "Yes" : "No"}</strong></div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
