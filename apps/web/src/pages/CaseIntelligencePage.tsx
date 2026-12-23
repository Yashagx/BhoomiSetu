import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, FileSearch, Play } from "lucide-react";
import {
  getCaseIntelligenceSummary,
  runCaseIntelligence,
  type CaseIntelligenceSummary,
} from "../services/intelligence";

export function CaseIntelligencePage() {
  const { id: caseId = "" } = useParams();
  const [summary, setSummary] = useState<CaseIntelligenceSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setSummary(await getCaseIntelligenceSummary(caseId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load case intelligence summary.");
    }
  };

  useEffect(() => {
    void load();
  }, [caseId]);

  const handleRunCase = async () => {
    setBusy(true);
    setError(null);
    try {
      await runCaseIntelligence(caseId, { execution_mode: "deterministic_only" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Case intelligence processing failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Link to={`/cases/${caseId}`} className="inline-flex items-center gap-1 text-xs text-slate-600 hover:text-navy">
            <ArrowLeft className="h-3.5 w-3.5" /> Case Workspace
          </Link>
          <span className="text-slate-300">/</span>
          <h1 className="text-lg font-semibold text-navy flex items-center gap-2">
            <FileSearch className="h-5 w-5 text-tealbrand" /> Case Intelligence Overview
          </h1>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void handleRunCase()}
          className="inline-flex items-center gap-1.5 rounded bg-navy px-3 py-1.5 text-xs font-medium text-white hover:bg-navy-light disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" /> Process Case Documents
        </button>
      </div>

      {error && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>}

      {summary && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-xs">
            {[
              ["Available", summary.documents_available],
              ["Processed", summary.documents_processed],
              ["Successful", summary.successful_runs],
              ["Unique Fields", summary.total_unique_candidates],
              ["Supported", summary.evidence_supported_candidates],
              ["Human Reviewed", summary.human_reviewed_candidates],
            ].map(([k, v]) => (
              <div key={String(k)} className="rounded-lg border border-slate-200 bg-white p-3">
                <div className="text-[10px] uppercase text-slate-500 font-medium">{k}</div>
                <div className="text-lg font-semibold text-navy mt-0.5">{v}</div>
              </div>
            ))}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Document</th>
                  <th className="px-4 py-2.5">Predicted Category</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Fields</th>
                  <th className="px-4 py-2.5">Evidence Cov</th>
                  <th className="px-4 py-2.5">Review Req</th>
                  <th className="px-4 py-2.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.documents.map((d) => (
                  <tr key={d.document_id}>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{d.document_name}</td>
                    <td className="px-4 py-2.5">{d.predicted_category ?? "—"}</td>
                    <td className="px-4 py-2.5">{d.processing_status}</td>
                    <td className="px-4 py-2.5">{d.extracted_field_count}</td>
                    <td className="px-4 py-2.5">{d.evidence_coverage != null ? `${Math.round(d.evidence_coverage * 100)}%` : "—"}</td>
                    <td className="px-4 py-2.5">{d.review_required_count}</td>
                    <td className="px-4 py-2.5">
                      <Link
                        to={`/cases/${caseId}/documents/${d.document_id}/intelligence`}
                        className="text-teal-700 font-medium hover:underline"
                      >
                        Open
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
