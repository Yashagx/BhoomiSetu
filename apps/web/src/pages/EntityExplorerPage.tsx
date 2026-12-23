import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GitCompare, Search, Users } from "lucide-react";
import {
  getCaseEntitySummary,
  getEntityMatchDetail,
  listCaseEntities,
  listCasesForEntities,
  listEntityMatches,
  resolveCaseEntities,
  reviewEntityMatch,
  type CaseListItem,
  type EntityMatch,
  type EntityMatchReviewEntry,
  type ResolvedEntity,
} from "../services/entities";

const ENTITY_TYPES = ["", "PERSON", "LAND_PARCEL", "ORGANIZATION", "GOVERNMENT_AUTHORITY", "TRANSACTION", "DOCUMENT"];

export function EntityExplorerPage() {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState<string>("");
  const [summary, setSummary] = useState<Record<string, number>>({});
  const [hasRun, setHasRun] = useState(false);
  const [entities, setEntities] = useState<ResolvedEntity[]>([]);
  const [matches, setMatches] = useState<EntityMatch[]>([]);
  const [typeFilter, setTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [selectedMatch, setSelectedMatch] = useState<EntityMatch | null>(null);
  const [matchHistory, setMatchHistory] = useState<EntityMatchReviewEntry[]>([]);
  const [reason, setReason] = useState("");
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

  const loadCase = async (cid: string, et = typeFilter, q = search) => {
    if (!cid) return;
    setError(null);
    try {
      const [sum, ent, mts] = await Promise.all([
        getCaseEntitySummary(cid),
        listCaseEntities(cid, { entity_type: et || undefined, search: q || undefined }),
        listEntityMatches(cid),
      ]);
      setHasRun(sum.has_run);
      setSummary(sum.summary || {});
      setEntities(ent.items);
      setMatches(mts);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load entities.");
    }
  };

  useEffect(() => {
    if (caseId) void loadCase(caseId, typeFilter, search);
  }, [caseId, typeFilter]);

  const handleDiscover = async () => {
    if (!caseId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await resolveCaseEntities(caseId, false);
      setNotice(res.cache_hit ? "Loaded cached entity resolution run." : "Entity resolution completed.");
      await loadCase(caseId);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Entity discovery failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleOpenMatch = async (m: EntityMatch) => {
    setSelectedMatch(m);
    setReason("");
    try {
      const d = await getEntityMatchDetail(caseId, m.id);
      setMatchHistory(d.review_history);
    } catch {
      setMatchHistory([]);
    }
  };

  const handleMatchAction = async (action: string) => {
    if (!selectedMatch) return;
    setBusy(true);
    setError(null);
    try {
      const res = await reviewEntityMatch(caseId, selectedMatch.id, {
        action,
        expected_revision: selectedMatch.revision,
        reason: reason || undefined,
      });
      setSelectedMatch(res.match);
      setMatchHistory((prev) => [...prev, res.review]);
      setMatches((prev) => prev.map((x) => (x.id === res.match.id ? res.match : x)));
      setNotice(`Match updated: ${res.match.match_status} (rev ${res.match.revision}).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to submit review.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-navy flex items-center gap-2">
            <Users className="h-5 w-5 text-tealbrand" /> Entity Explorer
          </h1>
          <p className="text-xs text-muted mt-0.5">
            Conservative cross-document entity resolution, parcel matching, and explainable match review.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={caseId}
            onChange={(e) => setCaseId(e.target.value)}
            className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="">Select investigation…</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title} ({c.state})
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busy || !caseId}
            onClick={() => void handleDiscover()}
            className="rounded bg-navy px-3.5 py-1.5 text-xs font-medium text-white hover:bg-navy-light disabled:opacity-50"
          >
            Discover Entities
          </button>
        </div>
      </div>

      {error && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>}
      {notice && <div className="rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">{notice}</div>}

      {!caseId ? (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Select an investigation to explore extracted entities.
        </div>
      ) : !hasRun ? (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-xs text-slate-600">
          No entity resolution run yet. Ensure Document Intelligence has run on at least one document, then click <strong>Discover Entities</strong>.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 text-xs">
            {[
              ["People", summary.person_mentions ?? 0],
              ["Parcels", summary.parcel_mentions ?? 0],
              ["Gov Auth", summary.government_authority_mentions ?? 0],
              ["Transactions", summary.transaction_mentions ?? 0],
              ["Mentions", summary.total_mentions ?? 0],
              ["Matches", summary.candidate_matches ?? 0],
              ["Review Req", summary.review_required_matches ?? 0],
            ].map(([k, v]) => (
              <div key={String(k)} className="rounded-lg border border-slate-200 bg-white p-3">
                <div className="text-[10px] uppercase text-slate-500 font-medium">{k}</div>
                <div className="text-lg font-semibold text-navy mt-0.5">{v}</div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              {ENTITY_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t || "All entity types"}
                </option>
              ))}
            </select>
            <div className="flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs">
              <Search className="h-3.5 w-3.5 text-slate-400" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void loadCase(caseId, typeFilter, search)}
                placeholder="Search entity name…"
                className="outline-none"
              />
            </div>
            <button
              type="button"
              onClick={() => void loadCase(caseId, typeFilter, search)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs hover:bg-slate-50"
            >
              Filter
            </button>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Entity</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Roles</th>
                  <th className="px-4 py-2.5">Mentions</th>
                  <th className="px-4 py-2.5">Docs</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {entities.map((e) => (
                  <tr key={e.id}>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{e.display_name}</td>
                    <td className="px-4 py-2.5">{e.entity_type}</td>
                    <td className="px-4 py-2.5">{e.roles.join(", ") || "—"}</td>
                    <td className="px-4 py-2.5">{e.mention_count}</td>
                    <td className="px-4 py-2.5">{e.document_count}</td>
                    <td className="px-4 py-2.5">{e.resolution_status}</td>
                    <td className="px-4 py-2.5">
                      <Link to={`/cases/${caseId}/entities/${e.id}`} className="text-teal-700 font-medium hover:underline">
                        Open
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {matches.length > 0 && (
            <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3 text-xs">
              <h2 className="text-sm font-semibold text-navy flex items-center gap-2">
                <GitCompare className="h-4 w-4 text-tealbrand" /> Explainable Candidate Matches ({matches.length})
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {matches.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => void handleOpenMatch(m)}
                    className={`text-left rounded border p-2.5 space-y-1 ${selectedMatch?.id === m.id ? "border-amber-500 bg-amber-50/40" : "border-slate-200 hover:border-teal-400"}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">{m.raw_value_a} ↔ {m.raw_value_b}</span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold">{m.match_status}</span>
                    </div>
                    <div className="text-[11px] text-slate-600">{m.explanation}</div>
                  </button>
                ))}
              </div>

              {selectedMatch && (
                <div className="rounded border border-blue-200 bg-blue-50/40 p-3 space-y-2">
                  <div className="font-semibold text-blue-950">
                    Side-by-Side Match Review (rev {selectedMatch.revision}) — {selectedMatch.match_status}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded bg-white border border-slate-200 p-2">
                      <strong>Reference A:</strong> {selectedMatch.raw_value_a} (norm: {selectedMatch.normalized_a})
                    </div>
                    <div className="rounded bg-white border border-slate-200 p-2">
                      <strong>Reference B:</strong> {selectedMatch.raw_value_b} (norm: {selectedMatch.normalized_b})
                    </div>
                  </div>
                  <div className="text-[11px] space-y-1">
                    <div><strong>Matching:</strong> {selectedMatch.matching_features.join("; ") || "None"}</div>
                    <div><strong>Conflicting:</strong> {selectedMatch.conflicting_features.join("; ") || "None"}</div>
                    <div><strong>Missing:</strong> {selectedMatch.missing_attributes.join(", ") || "None"}</div>
                  </div>
                  <input
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Decision reason (optional)"
                    className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                  />
                  <div className="flex flex-wrap gap-1.5">
                    <button type="button" disabled={busy} onClick={() => void handleMatchAction("CONFIRM_MATCH")} className="rounded bg-emerald-700 px-2.5 py-1 text-white">Confirm Match</button>
                    <button type="button" disabled={busy} onClick={() => void handleMatchAction("REJECT_MATCH")} className="rounded bg-rose-700 px-2.5 py-1 text-white">Reject Match</button>
                    <button type="button" disabled={busy} onClick={() => void handleMatchAction("KEEP_SEPARATE")} className="rounded bg-slate-700 px-2.5 py-1 text-white">Keep Separate</button>
                    <button type="button" disabled={busy} onClick={() => void handleMatchAction("FLAG_UNCERTAIN")} className="rounded bg-amber-600 px-2.5 py-1 text-white">Flag Uncertain</button>
                    <button type="button" disabled={busy} onClick={() => void handleMatchAction("REOPEN")} className="rounded border border-slate-300 bg-white px-2.5 py-1">Reopen</button>
                  </div>
                  {matchHistory.length > 0 && (
                    <div className="border-t border-blue-200 pt-2 text-[11px] space-y-0.5">
                      <div className="font-semibold">Review History:</div>
                      {matchHistory.map((h) => (
                        <div key={h.id}>{h.action}: {h.previous_status} → {h.new_status}{h.reason ? ` (${h.reason})` : ""}</div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}
