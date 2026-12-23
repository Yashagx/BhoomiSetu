import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Download, FileText, Play, ShieldAlert, ShieldCheck } from "lucide-react";
import { listCasesForEntities, type CaseListItem } from "../services/entities";
import {
  getVerificationDetail,
  getVerificationExportUrl,
  getVerificationSummary,
  listVerificationFindings,
  reviewVerification,
  runCaseVerification,
  type FindingVerification,
} from "../services/verification";

const VERDICT_BADGE: Record<string, string> = {
  SUPPORTED: "bg-emerald-100 text-emerald-800",
  SUPPORTED_WITH_QUALIFICATIONS: "bg-sky-100 text-sky-800",
  TEMPORALLY_CONTEXTUALIZED: "bg-indigo-100 text-indigo-800",
  INSUFFICIENT_EVIDENCE: "bg-amber-100 text-amber-800",
  NON_COMPARABLE: "bg-rose-100 text-rose-800",
  CONTRADICTED_BY_EVIDENCE: "bg-rose-100 text-rose-800",
  STALE_SOURCE: "bg-slate-200 text-slate-800",
  REQUIRES_HUMAN_REVIEW: "bg-amber-100 text-amber-800",
};

const CHECK_BADGE: Record<string, string> = {
  PASS: "bg-emerald-100 text-emerald-800",
  FAIL: "bg-rose-100 text-rose-800",
  WARNING: "bg-amber-100 text-amber-800",
  UNKNOWN: "bg-slate-100 text-slate-700",
  NOT_APPLICABLE: "bg-slate-100 text-slate-500",
};

export function VerificationPage() {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState("");
  const [hasRun, setHasRun] = useState(false);
  const [isStale, setIsStale] = useState(false);
  const [summary, setSummary] = useState<Record<string, number>>({});
  const [items, setItems] = useState<FindingVerification[]>([]);
  const [verdictFilter, setVerdictFilter] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<FindingVerification | null>(null);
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
        getVerificationSummary(cid),
        listVerificationFindings(cid, { verdict: verdictFilter || undefined, search: search || undefined }),
      ]);
      setHasRun(sum.has_run);
      setIsStale(Boolean(sum.run?.is_stale || list.is_stale));
      setSummary(sum.summary || {});
      setItems(list.items || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load verification results.");
    }
  };

  useEffect(() => {
    if (caseId) void loadData(caseId);
  }, [caseId, verdictFilter]);

  const handleRun = async () => {
    if (!caseId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await runCaseVerification(caseId, "method_c_full_critic", false);
      setNotice(res.cache_hit ? "Loaded cached Critic verification." : "Independent Critic verification completed.");
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Critic verification failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSelect = async (fv: FindingVerification) => {
    setSelected(fv);
    setComment("");
    try {
      setSelected(await getVerificationDetail(caseId, fv.id));
    } catch {
      // keep list row
    }
  };

  const handleReview = async (action: string) => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      await reviewVerification(caseId, selected.id, {
        action,
        expected_revision: selected.revision,
        comment: comment.trim() || undefined,
      });
      const updated = await getVerificationDetail(caseId, selected.id);
      setSelected(updated);
      setComment("");
      setNotice(`Review recorded (${updated.review_status}).`);
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Review failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold text-[#102A43]">
            <ShieldCheck className="h-6 w-6 text-[#166534]" />
            Verification &amp; Critic Centre
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Independent V01–V10 evidence checks, Decimal recalculation, counter-evidence search, and bounded self-correction.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select investigation case"
            value={caseId}
            onChange={(e) => {
              setCaseId(e.target.value);
              setSelected(null);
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
          <button
            type="button"
            disabled={!caseId || busy}
            onClick={() => void handleRun()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#166534] px-3 py-2 text-sm font-medium text-white hover:bg-[#14532d] disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            Run Critic Verification
          </button>
          {caseId && hasRun && (
            <>
              <a href={getVerificationExportUrl(caseId, "json")} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" /> JSON
              </a>
              <a href={getVerificationExportUrl(caseId, "csv")} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
                <Download className="h-3.5 w-3.5" /> CSV
              </a>
            </>
          )}
        </div>
      </div>

      {error && <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>}
      {notice && <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</div>}
      {isStale && <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">Verification is stale due to upstream updates. Re-run Critic Verification.</div>}

      {/* Dashboard */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: "Examined", val: summary.findings_examined ?? 0 },
          { label: "Supported", val: summary.supported ?? 0 },
          { label: "Qualified", val: summary.supported_with_qualifications ?? 0 },
          { label: "Insufficient", val: summary.insufficient_evidence ?? 0 },
          { label: "Withheld", val: summary.withheld_from_report ?? 0 },
          { label: "Corrections", val: summary.correction_attempts ?? 0 },
        ].map((c) => (
          <div key={c.label} className="rounded-lg border border-slate-200 bg-white p-3.5">
            <div className="text-[11px] font-medium uppercase text-slate-500">{c.label}</div>
            <div className="mt-1 text-2xl font-semibold text-[#102A43]">{c.val}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Table */}
        <div className="space-y-3 lg:col-span-2">
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="search"
              placeholder="Search rule or title..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void loadData(caseId)}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
            <select aria-label="Filter by verdict" value={verdictFilter} onChange={(e) => setVerdictFilter(e.target.value)} className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
              <option value="">All verdicts</option>
              <option value="SUPPORTED">SUPPORTED</option>
              <option value="SUPPORTED_WITH_QUALIFICATIONS">SUPPORTED_WITH_QUALIFICATIONS</option>
              <option value="INSUFFICIENT_EVIDENCE">INSUFFICIENT_EVIDENCE</option>
              <option value="TEMPORALLY_CONTEXTUALIZED">TEMPORALLY_CONTEXTUALIZED</option>
              <option value="NON_COMPARABLE">NON_COMPARABLE</option>
              <option value="CONTRADICTED_BY_EVIDENCE">CONTRADICTED_BY_EVIDENCE</option>
              <option value="STALE_SOURCE">STALE_SOURCE</option>
            </select>
          </div>

          {!hasRun ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              No Critic verification run yet. Click <strong>Run Critic Verification</strong> to audit findings across V01–V10.
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-lg border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
              No verified findings matched the current filter.
            </div>
          ) : (
            <div className="space-y-2">
              {items.map((fv) => (
                <button
                  key={fv.id}
                  type="button"
                  onClick={() => void handleSelect(fv)}
                  className={`w-full rounded-lg border p-3.5 text-left transition ${
                    selected?.id === fv.id ? "border-[#166534] bg-emerald-50/40" : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-[#102A43]">{fv.rule_id}: {fv.title}</span>
                    <span className={`rounded px-2 py-0.5 text-[11px] font-medium ${VERDICT_BADGE[fv.verdict] ?? "bg-slate-100 text-slate-700"}`}>
                      {fv.verdict}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-600">
                    <span>Disposition: {fv.disposition}</span>
                    <span>Failed checks: {fv.failed_checks.length > 0 ? fv.failed_checks.join(", ") : "None"}</span>
                    <span>Review: {fv.review_status}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Critic Detail Workspace */}
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h2 className="text-sm font-semibold text-[#102A43]">Critic Detail Workspace</h2>
          {!selected ? (
            <p className="mt-2 text-xs text-slate-500">Select a verified finding to inspect the V01–V10 checklist, counter-evidence, and human review controls.</p>
          ) : (
            <div className="mt-3 space-y-3 text-xs">
              <div>
                <div className="font-semibold text-[#102A43]">{selected.rule_id}: {selected.title}</div>
                <div className="mt-1 text-slate-600">
                  Verdict: <strong>{selected.verdict}</strong> · Independent sources: {selected.independent_source_count}/{selected.total_source_refs}
                </div>
              </div>

              {Object.keys(selected.recalculated_measurements || {}).length > 0 && (
                <div className="rounded bg-slate-50 p-2.5">
                  <div className="font-semibold text-slate-700">Independent Decimal Calculation</div>
                  <pre className="mt-1 text-[11px] text-slate-600">{JSON.stringify(selected.recalculated_measurements, null, 2)}</pre>
                </div>
              )}

              <div>
                <div className="mb-1.5 font-semibold text-slate-700">V01–V10 Verification Checklist</div>
                <div className="space-y-1.5">
                  {selected.checks.map((chk) => (
                    <div key={chk.check_code} className="rounded border border-slate-200 p-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#102A43]">{chk.check_code} · {chk.check_name}</span>
                        <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${CHECK_BADGE[chk.status] ?? "bg-slate-100"}`}>{chk.status}</span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-600">{chk.explanation}</p>
                    </div>
                  ))}
                </div>
              </div>

              {selected.counter_evidence.length > 0 && (
                <div className="rounded border border-amber-200 bg-amber-50 p-2.5">
                  <div className="flex items-center gap-1 font-semibold text-amber-900">
                    <ShieldAlert className="h-3.5 w-3.5" /> Counter-Evidence ({selected.counter_evidence.length})
                  </div>
                  {selected.counter_evidence.map((ce, i) => (
                    <div key={i} className="mt-1 text-[11px] text-amber-800">{ce.summary}</div>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                <Link to="/discrepancies" className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-slate-700 hover:bg-slate-50">
                  <FileText className="h-3.5 w-3.5" /> Discrepancies
                </Link>
                <Link to="/timeline" className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-slate-700 hover:bg-slate-50">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Timeline
                </Link>
              </div>

              <div className="border-t border-slate-200 pt-3">
                <div className="mb-1 font-semibold text-slate-700">Human Review (rev {selected.revision} · {selected.review_status})</div>
                <textarea value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Optional reviewer note..." rows={2} className="w-full rounded border border-slate-300 p-2 text-xs" />
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <button type="button" disabled={busy} onClick={() => void handleReview("ACKNOWLEDGE")} className="rounded bg-[#166534] px-2 py-1 text-white disabled:opacity-50">Acknowledge</button>
                  <button type="button" disabled={busy} onClick={() => void handleReview("ACCEPT_QUALIFICATION")} className="rounded bg-sky-700 px-2 py-1 text-white disabled:opacity-50">Accept Qualification</button>
                  <button type="button" disabled={busy} onClick={() => void handleReview("DISAGREE_CRITIC")} className="rounded bg-amber-600 px-2 py-1 text-white disabled:opacity-50">Disagree</button>
                  <button type="button" disabled={busy} onClick={() => void handleReview("REOPEN")} className="rounded border border-slate-300 px-2 py-1 text-slate-700 disabled:opacity-50">Reopen</button>
                </div>
                {selected.review_history && selected.review_history.length > 0 && (
                  <div className="mt-2 space-y-1 border-t border-slate-100 pt-2">
                    <div className="font-semibold text-slate-600">Review History</div>
                    {selected.review_history.map((h) => (
                      <div key={h.id} className="text-[11px] text-slate-500">
                        {h.action} ({h.previous_status} → {h.new_status}) by {h.reviewer}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
