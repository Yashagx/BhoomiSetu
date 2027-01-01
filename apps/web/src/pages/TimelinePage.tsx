import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, Clock, Download, FileText, Network, Play } from "lucide-react";
import { listCasesForEntities, type CaseListItem } from "../services/entities";
import {
  getCaseTimeline,
  getTimelineAsOf,
  getTimelineEvent,
  getTimelineExportUrl,
  getTimelineReconciliation,
  reviewTimelineEvent,
  runCaseTimeline,
  type AsOfResult,
  type TemporalEvent,
  type TemporalReconciliation,
  type TimelinePayload,
} from "../services/timeline";

const PRECISION_BADGE: Record<string, string> = {
  EXACT_DAY: "bg-emerald-100 text-emerald-800",
  MONTH: "bg-blue-100 text-blue-800",
  YEAR: "bg-sky-100 text-sky-800",
  FINANCIAL_YEAR: "bg-indigo-100 text-indigo-800",
  DATE_RANGE: "bg-cyan-100 text-cyan-800",
  AMBIGUOUS: "bg-amber-100 text-amber-800",
  INVALID: "bg-rose-100 text-rose-800",
  UNKNOWN: "bg-slate-100 text-slate-700",
};

const RECON_BADGE: Record<string, string> = {
  POSSIBLY_EXPLAINED: "bg-emerald-100 text-emerald-800",
  EXPLAINED_BY_RECORDED_SEQUENCE: "bg-emerald-100 text-emerald-800",
  PERSISTS_AFTER_TEMPORAL_REVIEW: "bg-rose-100 text-rose-800",
  TEMPORAL_UNCERTAINTY: "bg-amber-100 text-amber-800",
  ADDITIONAL_EVIDENCE_REQUIRED: "bg-blue-100 text-blue-800",
  INSUFFICIENT_TEMPORAL_DATA: "bg-slate-100 text-slate-700",
};

export function TimelinePage() {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState("");
  const [timeline, setTimeline] = useState<TimelinePayload | null>(null);
  const [recons, setRecons] = useState<TemporalReconciliation[]>([]);
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [selected, setSelected] = useState<TemporalEvent | null>(null);
  const [comment, setComment] = useState("");
  const [cutoffDate, setCutoffDate] = useState("2025-12-31");
  const [asOf, setAsOf] = useState<AsOfResult | null>(null);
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
      const [tl, rc] = await Promise.all([
        getCaseTimeline(cid, { event_type: eventTypeFilter || undefined }),
        getTimelineReconciliation(cid),
      ]);
      setTimeline(tl);
      setRecons(rc.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load timeline.");
    }
  };

  useEffect(() => {
    if (caseId) void loadData(caseId);
  }, [caseId, eventTypeFilter]);

  const handleBuild = async () => {
    if (!caseId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await runCaseTimeline(caseId, false);
      setNotice(res.cache_hit ? "Loaded cached temporal timeline." : "Temporal timeline built.");
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to build timeline.");
    } finally {
      setBusy(false);
    }
  };

  const handleSelectEvent = async (ev: TemporalEvent) => {
    setSelected(ev);
    setComment("");
    try {
      const full = await getTimelineEvent(caseId, ev.id);
      setSelected(full);
    } catch {
      // keep list item if detail fetch fails
    }
  };

  const handleReview = async (action: string) => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      await reviewTimelineEvent(caseId, selected.id, {
        action,
        expected_revision: selected.revision,
        comment: comment.trim() || undefined,
      });
      const updated = await getTimelineEvent(caseId, selected.id);
      setSelected(updated);
      setComment("");
      setNotice(`Event review recorded (${updated.review_status}).`);
      await loadData(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Event review failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleAsOf = async () => {
    if (!caseId || !cutoffDate) return;
    setError(null);
    try {
      setAsOf(await getTimelineAsOf(caseId, cutoffDate));
    } catch (e) {
      setError(e instanceof Error ? e.message : "As-of Date query failed.");
    }
  };

  const summary = timeline?.summary ?? {};
  const datedEvents = timeline?.dated_events ?? [];
  const undatedEvents = timeline?.undated_events ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#102A43]">Investigation Timeline</h1>
          <p className="mt-1 text-sm text-slate-600">
            Interval-aware chronological evidence, date semantic roles, As-of Date view, and discrepancy reconciliation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select investigation case"
            value={caseId}
            onChange={(e) => {
              setCaseId(e.target.value);
              setSelected(null);
              setAsOf(null);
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
            onClick={() => void handleBuild()}
            disabled={!caseId || busy}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#166534] px-3 py-2 text-sm font-medium text-white hover:bg-[#14532d] disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            Build Timeline
          </button>
          {caseId && timeline?.has_run && (
            <>
              <a
                href={getTimelineExportUrl(caseId, "json")}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                JSON
              </a>
              <a
                href={getTimelineExportUrl(caseId, "csv")}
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
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </div>
      )}
      {timeline?.is_stale && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Timeline is marked stale because upstream documents or findings changed. Rebuild to refresh.
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium uppercase text-slate-500">Total Events</div>
          <div className="mt-1 text-2xl font-semibold text-[#102A43]">{summary.events_reconstructed ?? 0}</div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium uppercase text-slate-500">Dated Events</div>
          <div className="mt-1 text-2xl font-semibold text-[#166534]">{summary.dated_events ?? 0}</div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium uppercase text-slate-500">Undated Events</div>
          <div className="mt-1 text-2xl font-semibold text-amber-700">{summary.undated_events ?? 0}</div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium uppercase text-slate-500">Definite Orderings</div>
          <div className="mt-1 text-2xl font-semibold text-[#102A43]">{summary.definite_orderings ?? 0}</div>
        </div>
      </div>

      {/* As-of Date Panel */}
      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Calendar className="h-4 w-4 text-[#166534]" />
            <h2 className="text-sm font-semibold text-[#102A43]">As-of Date Intelligence</h2>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="date"
              aria-label="As-of cutoff date"
              value={cutoffDate}
              onChange={(e) => setCutoffDate(e.target.value)}
              className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
            />
            <button
              type="button"
              onClick={() => void handleAsOf()}
              disabled={!caseId || !timeline?.has_run}
              className="rounded-md bg-[#102A43] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1b3a57] disabled:opacity-50"
            >
              Query As-of
            </button>
          </div>
        </div>
        {asOf && (
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs md:grid-cols-4">
            <div className="rounded bg-emerald-50 p-2.5">
              <div className="font-semibold text-emerald-900">Occurred by {asOf.cutoff_date}</div>
              <div className="mt-1 text-lg font-bold text-emerald-800">{asOf.events_occurred_by_date.length}</div>
            </div>
            <div className="rounded bg-blue-50 p-2.5">
              <div className="font-semibold text-blue-900">Issued by {asOf.cutoff_date}</div>
              <div className="mt-1 text-lg font-bold text-blue-800">{asOf.records_issued_by_date.length}</div>
            </div>
            <div className="rounded bg-amber-50 p-2.5">
              <div className="font-semibold text-amber-900">Retrospective Records</div>
              <div className="mt-1 text-lg font-bold text-amber-800">{asOf.retrospective_later_records.length}</div>
            </div>
            <div className="rounded bg-slate-100 p-2.5">
              <div className="font-semibold text-slate-800">Uncertain Inclusion</div>
              <div className="mt-1 text-lg font-bold text-slate-700">{asOf.uncertain_inclusion.length}</div>
            </div>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Chronological Timeline Column */}
        <div className="space-y-4 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-[#102A43]">
              <Clock className="h-4 w-4 text-[#166534]" />
              Chronological Events ({datedEvents.length} dated, {undatedEvents.length} undated)
            </h2>
            <select
              aria-label="Filter by event type"
              value={eventTypeFilter}
              onChange={(e) => setEventTypeFilter(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All event types</option>
              <option value="DOCUMENT_ISSUED">Document Issued</option>
              <option value="SALE_DEED_EXECUTED">Sale Deed Executed</option>
              <option value="SALE_DEED_REGISTERED">Sale Deed Registered</option>
              <option value="LAND_TRANSACTION_RECORDED">Land Transaction</option>
              <option value="MUTATION_RECORDED">Mutation Recorded</option>
              <option value="REVENUE_RECORD_SNAPSHOT">Revenue Snapshot</option>
              <option value="UNKNOWN">Unknown</option>
            </select>
          </div>

          {!timeline?.has_run ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              No timeline built yet for this case. Click <strong>Build Timeline</strong> to reconstruct chronological events.
            </div>
          ) : (
            <>
              <div className="space-y-3 border-l-2 border-[#166534]/30 pl-4">
                {datedEvents.length === 0 && (
                  <p className="text-sm text-slate-500">No dated events matched the current filter.</p>
                )}
                {datedEvents.map((ev) => (
                  <button
                    key={ev.id}
                    type="button"
                    onClick={() => void handleSelectEvent(ev)}
                    className={`w-full rounded-lg border p-3.5 text-left transition ${
                      selected?.id === ev.id
                        ? "border-[#166534] bg-emerald-50/40"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#166534]">
                        {ev.normalized_date ?? `${ev.earliest_date} → ${ev.latest_date}`}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <span className={`rounded px-2 py-0.5 text-[11px] font-medium ${PRECISION_BADGE[ev.date_precision] ?? PRECISION_BADGE.UNKNOWN}`}>
                          {ev.date_precision}
                        </span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                          {ev.review_status}
                        </span>
                      </div>
                    </div>
                    <div className="mt-1 font-medium text-[#102A43]">{ev.title}</div>
                    <div className="mt-1 text-xs text-slate-600">
                      Role: {ev.date_semantic_role} · Type: {ev.event_type} · Page {ev.source_page}
                    </div>
                  </button>
                ))}
              </div>

              {undatedEvents.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50/40 p-4">
                  <h3 className="text-xs font-semibold uppercase text-amber-900">
                    Undated / Invalid Events ({undatedEvents.length})
                  </h3>
                  <div className="mt-2 space-y-2">
                    {undatedEvents.map((ev) => (
                      <button
                        key={ev.id}
                        type="button"
                        onClick={() => void handleSelectEvent(ev)}
                        className="w-full rounded border border-amber-200 bg-white p-2.5 text-left text-xs hover:bg-amber-50"
                      >
                        <div className="font-medium text-[#102A43]">{ev.title}</div>
                        <div className="text-slate-600">
                          Raw: {ev.raw_date || "—"} · Precision: {ev.date_precision}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {/* Inspector & Reconciliation Column */}
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-[#102A43]">Event Inspector</h2>
            {!selected ? (
              <p className="mt-2 text-xs text-slate-500">Select an event from the timeline to inspect evidence and record human review.</p>
            ) : (
              <div className="mt-3 space-y-3 text-xs">
                <div>
                  <div className="font-semibold text-[#102A43]">{selected.title}</div>
                  <div className="text-slate-600">
                    Raw date: {selected.raw_date || "—"} · Normalized: {selected.normalized_date || "—"}
                  </div>
                  <div className="text-slate-600">
                    Bounds: {selected.earliest_date || "—"} to {selected.latest_date || "—"}
                  </div>
                </div>
                <div className="rounded bg-slate-50 p-2.5">
                  <div className="font-semibold text-slate-700">Evidence Text</div>
                  <div className="mt-1 whitespace-pre-wrap text-slate-600">{selected.evidence_text || "—"}</div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Link
                    to={`/cases/${caseId}/documents/${selected.source_document_id}/ocr`}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-slate-700 hover:bg-slate-50"
                  >
                    <FileText className="h-3.5 w-3.5" />
                    Open Evidence
                  </Link>
                  <Link
                    to={`/graph`}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-slate-700 hover:bg-slate-50"
                  >
                    <Network className="h-3.5 w-3.5" />
                    Open Knowledge Graph
                  </Link>
                </div>
                <div className="border-t border-slate-200 pt-3">
                  <div className="mb-1 font-semibold text-slate-700">
                    Human Review (rev {selected.revision} · {selected.review_status})
                  </div>
                  <textarea
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    placeholder="Optional reviewer note..."
                    rows={2}
                    className="w-full rounded border border-slate-300 p-2 text-xs"
                  />
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleReview("CONFIRM_EVENT")}
                      className="rounded bg-[#166534] px-2.5 py-1 text-white hover:bg-[#14532d] disabled:opacity-50"
                    >
                      Confirm Event
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleReview("FLAG_DATE_AMBIGUOUS")}
                      className="rounded bg-amber-600 px-2.5 py-1 text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      Flag Ambiguous
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleReview("REOPEN")}
                      className="rounded border border-slate-300 px-2.5 py-1 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      Reopen
                    </button>
                  </div>
                  {selected.review_history && selected.review_history.length > 0 && (
                    <div className="mt-3 space-y-1 border-t border-slate-100 pt-2">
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

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-[#102A43]">Discrepancy Reconciliation ({recons.length})</h2>
            {recons.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No discrepancy findings reconciled yet.</p>
            ) : (
              <div className="mt-2 space-y-2">
                {recons.map((r) => (
                  <div key={r.id} className="rounded border border-slate-200 p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[#102A43]">{r.rule_id}</span>
                      <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${RECON_BADGE[r.reconciliation_state] ?? "bg-slate-100 text-slate-700"}`}>
                        {r.reconciliation_state}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-600">{r.explanation}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
