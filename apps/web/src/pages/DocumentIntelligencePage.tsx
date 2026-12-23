import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  FileSearch,
  RefreshCw,
  RotateCw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  exportDocumentIntelligence,
  getDocumentIntelligenceHistory,
  getFieldEvidence,
  getLatestDocumentIntelligence,
  runDocumentIntelligence,
  submitFieldReview,
  type FieldReviewEntry,
  type IntelligenceField,
  type IntelligenceRun,
} from "../services/intelligence";
import { getDocumentPreviewUrl, getOCRRunPage, type OCRPageDetail } from "../services/ocr";

const GROUP_SECTIONS: { key: string; label: string }[] = [
  { key: "document", label: "1. Document Information" },
  { key: "parties", label: "2. Parties & Ownership Claims" },
  { key: "parcel", label: "3. Land Parcel Details" },
  { key: "location", label: "4. Location" },
  { key: "measurements", label: "5. Land Measurements" },
  { key: "transaction", label: "6. Transaction Details" },
  { key: "revenue", label: "7. Revenue Information" },
];

export function DocumentIntelligencePage() {
  const { id: caseId = "", docId = "" } = useParams();
  const [run, setRun] = useState<IntelligenceRun | null>(null);
  const [history, setHistory] = useState<IntelligenceRun[]>([]);
  const [ocrPage, setOcrPage] = useState<OCRPageDetail | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [highlightedWordIds, setHighlightedWordIds] = useState<Set<string>>(new Set());
  const [selectedField, setSelectedField] = useState<IntelligenceField | null>(null);
  const [reviewHistory, setReviewHistory] = useState<FieldReviewEntry[]>([]);
  const [editVal, setEditVal] = useState("");
  const [reason, setReason] = useState("");
  const [execMode, setExecMode] = useState<"hybrid_local_llm" | "deterministic_only">("hybrid_local_llm");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [latest, hist] = await Promise.all([
        getLatestDocumentIntelligence(docId, caseId).catch(() => null),
        getDocumentIntelligenceHistory(docId, caseId).catch(() => []),
      ]);
      setRun(latest);
      setHistory(hist);
      if (latest?.ocr_run_id) {
        const pg = await getOCRRunPage(latest.ocr_run_id, pageNumber).catch(() => null);
        setOcrPage(pg);
      }
    } catch {
      // keep page navigable
    }
  };

  useEffect(() => {
    void loadAll();
  }, [caseId, docId]);

  useEffect(() => {
    if (!run?.ocr_run_id) return;
    void getOCRRunPage(run.ocr_run_id, pageNumber).then(setOcrPage).catch(() => null);
  }, [run?.ocr_run_id, pageNumber]);

  const handleExtract = async (force = false) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await runDocumentIntelligence(docId, {
        execution_mode: execMode,
        force_reprocess: force,
      });
      setRun(res);
      setNotice(
        res.cache_hit
          ? `Loaded cached intelligence run (${res.predicted_category}).`
          : `Extraction ${res.status.toLowerCase()} (${res.predicted_category}, ${res.fields?.length ?? 0} fields).`,
      );
      const hist = await getDocumentIntelligenceHistory(docId, caseId).catch(() => []);
      setHistory(hist);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Document intelligence extraction failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSelectField = async (f: IntelligenceField) => {
    setSelectedField(f);
    setEditVal(f.human_value ?? f.raw_value ?? "");
    setReason("");
    setPageNumber(f.page_number);
    if (f.evidence_match_status === "UNSUPPORTED" || f.evidence_match_status === "AMBIGUOUS_MATCH") {
      setHighlightedWordIds(new Set());
    } else {
      setHighlightedWordIds(new Set(f.source_word_ids));
    }
    try {
      const ev = await getFieldEvidence(f.id, caseId);
      setReviewHistory(ev.review_history);
    } catch {
      setReviewHistory([]);
    }
  };

  const handleReview = async (action: "CONFIRM" | "CORRECT" | "REJECT" | "FLAG_UNCERTAIN") => {
    if (!selectedField) return;
    setBusy(true);
    setError(null);
    try {
      const resp = await submitFieldReview(
        selectedField.id,
        {
          action,
          expected_revision: selectedField.revision,
          new_value: action === "CORRECT" ? editVal : undefined,
          reason: reason || undefined,
        },
        caseId,
      );
      setSelectedField(resp.field);
      setReviewHistory((prev) => [...prev, resp.review]);
      setRun((prev) =>
        prev
          ? {
              ...prev,
              fields: (prev.fields ?? []).map((x) => (x.id === resp.field.id ? resp.field : x)),
            }
          : prev,
      );
      setNotice(`Saved review: ${resp.field.review_status} (rev ${resp.field.revision}).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Review submission failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async () => {
    try {
      const data = await exportDocumentIntelligence(docId, caseId);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `bhoomisetu-intelligence-${docId.slice(0, 8)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setNotice("Exported sanitized structured JSON.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed.");
    }
  };

  const grouped = useMemo(() => {
    const m: Record<string, IntelligenceField[]> = {};
    for (const f of run?.fields ?? []) {
      (m[f.field_group] ??= []).push(f);
    }
    return m;
  }, [run?.fields]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Link to={`/cases/${caseId}/documents/${docId}/ocr`} className="inline-flex items-center gap-1 text-xs text-slate-600 hover:text-navy">
            <ArrowLeft className="h-3.5 w-3.5" /> OCR Viewer
          </Link>
          <span className="text-slate-300">/</span>
          <h1 className="text-lg font-semibold text-navy flex items-center gap-2">
            <FileSearch className="h-5 w-5 text-tealbrand" />
            Document Intelligence
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={execMode}
            onChange={(e) => setExecMode(e.target.value as "hybrid_local_llm" | "deterministic_only")}
            className="rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
          >
            <option value="hybrid_local_llm">Hybrid (Deterministic + Qwen3)</option>
            <option value="deterministic_only">Deterministic Only (Fast)</option>
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleExtract(false)}
            className="inline-flex items-center gap-1.5 rounded bg-navy px-3 py-1.5 text-xs font-medium text-white hover:bg-navy-light disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} />
            Extract Document Intelligence
          </button>
          {run && (
            <button
              type="button"
              onClick={() => void handleExport()}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Export JSON
            </button>
          )}
        </div>
      </div>

      {error && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>}
      {notice && (
        <div className="rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900 flex items-center gap-1.5">
          <CheckCircle2 className="h-3.5 w-3.5" /> {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* LEFT PANEL: Source Document & Evidence Highlighting */}
        <div className="rounded-lg border border-slate-200 bg-white overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs">
            <span className="font-medium text-slate-700">Source Document (Page {pageNumber})</span>
            <div className="flex items-center gap-1">
              <button type="button" onClick={() => setZoom((z) => Math.max(0.5, z - 0.15))} className="p-1 rounded hover:bg-slate-200" aria-label="Zoom out">
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <button type="button" onClick={() => setZoom((z) => Math.min(2.2, z + 0.15))} className="p-1 rounded hover:bg-slate-200" aria-label="Zoom in">
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button type="button" onClick={() => setRotation((r) => (r + 90) % 360)} className="p-1 rounded hover:bg-slate-200" aria-label="Rotate">
                <RotateCw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
          <div className="overflow-auto p-3 bg-slate-100 max-h-[680px]">
            <div className="relative inline-block origin-top-left" style={{ transform: `scale(${zoom}) rotate(${rotation}deg)` }}>
              <img src={getDocumentPreviewUrl(caseId, docId, pageNumber)} alt="Source document" className="block max-w-full rounded border border-slate-300 bg-white" />
              {ocrPage?.words.map((w) => {
                if (!highlightedWordIds.has(w.word_identifier)) return null;
                const bb = w.normalized_bounding_box;
                if (!bb) return null;
                return (
                  <div
                    key={w.word_identifier}
                    title={`${w.word_identifier}: ${w.text}`}
                    className="absolute border-2 border-amber-500 bg-amber-300/35 ring-2 ring-amber-500 pointer-events-none"
                    style={{
                      left: `${bb.x * 100}%`,
                      top: `${bb.y * 100}%`,
                      width: `${bb.width * 100}%`,
                      height: `${bb.height * 100}%`,
                    }}
                  />
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT PANEL: Canonical Sections & Human Field Review */}
        <div className="space-y-3">
          {!run ? (
            <div className="rounded-lg border border-slate-200 bg-white p-6 text-center text-xs text-slate-600">
              Click <strong>Extract Document Intelligence</strong> to classify and extract canonical evidence-linked fields.
            </div>
          ) : (
            <>
              <div className="rounded-lg border border-slate-200 bg-white p-3 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="rounded bg-navy px-2 py-0.5 text-white font-medium uppercase text-[10px]">
                      {run.predicted_category.replaceAll("_", " ")}
                    </span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium">
                      Signal: {run.classification_confidence}
                    </span>
                    <span className={`rounded px-2 py-0.5 text-[10px] font-semibold ${run.status === "COMPLETED" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                      {run.status}
                    </span>
                    {run.fallback_used && (
                      <span className="rounded bg-amber-50 border border-amber-200 px-1.5 py-0.5 text-[10px] text-amber-900">
                        Deterministic fallback
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-500">
                    {run.duration_ms != null ? `${Math.round(run.duration_ms)} ms` : ""} · Runs: {history.length}
                  </span>
                </div>
                <p className="text-slate-700 bg-slate-50 border border-slate-200 rounded p-2">{run.summary_text}</p>
                <div className="flex flex-wrap gap-3 text-[11px] text-slate-600">
                  <span>Expected coverage: <strong>{Math.round((run.completeness.expected_field_coverage ?? 0) * 100)}%</strong></span>
                  <span>Unique: <strong>{run.completeness.total_unique_candidates ?? 0}</strong></span>
                  <span>Supported: <strong>{run.completeness.supported_count ?? 0}</strong></span>
                  <span>Ambiguous: <strong>{run.completeness.ambiguous_count ?? 0}</strong></span>
                </div>
              </div>

              {GROUP_SECTIONS.map(({ key, label }) => {
                const items = grouped[key] ?? [];
                return (
                  <details key={key} open={items.length > 0} className="rounded-lg border border-slate-200 bg-white overflow-hidden">
                    <summary className="cursor-pointer bg-slate-50 px-3 py-2 text-xs font-semibold text-navy flex items-center justify-between">
                      <span>{label}</span>
                      <span className="text-[11px] font-normal text-slate-500">{items.length} field(s)</span>
                    </summary>
                    {items.length === 0 ? (
                      <div className="px-3 py-2 text-[11px] text-slate-400">No reliable candidates extracted.</div>
                    ) : (
                      <div className="divide-y divide-slate-100">
                        {items.map((f) => (
                          <button
                            key={f.id}
                            type="button"
                            onClick={() => void handleSelectField(f)}
                            className={`w-full text-left px-3 py-2 text-xs hover:bg-teal-50/40 ${selectedField?.id === f.id ? "bg-amber-50/60" : ""}`}
                          >
                            <div className="flex flex-wrap items-center justify-between gap-1">
                              <span className="font-semibold text-slate-800 uppercase text-[10px]">
                                {f.field_name.replaceAll("_", " ")}
                                {f.semantic_role ? ` · ${f.semantic_role.replaceAll("_", " ")}` : ""}
                              </span>
                              <div className="flex items-center gap-1">
                                <span className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px]">{f.extraction_method}</span>
                                <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                                  f.evidence_match_status === "EXACT_MATCH" || f.evidence_match_status === "NORMALIZED_MATCH"
                                    ? "bg-emerald-100 text-emerald-800"
                                    : f.evidence_match_status === "AMBIGUOUS_MATCH" || f.evidence_match_status === "PARTIAL_MATCH"
                                      ? "bg-amber-100 text-amber-800"
                                      : "bg-rose-100 text-rose-800"
                                }`}>
                                  {f.evidence_match_status}
                                </span>
                                <span className="rounded bg-blue-50 text-blue-800 px-1.5 py-0.5 text-[10px]">{f.review_status}</span>
                              </div>
                            </div>
                            <div className="font-medium text-slate-900 mt-0.5">
                              {f.human_value ?? f.raw_value ?? "(empty)"}
                              {f.normalized_value && f.normalized_value !== (f.human_value ?? f.raw_value) && (
                                <span className="ml-1.5 text-[11px] font-normal text-slate-500">(norm: {f.normalized_value})</span>
                              )}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              Page {f.page_number} · Words: {f.source_word_ids.join(", ") || "none"}
                              {f.ocr_confidence != null ? ` · OCR conf: ${f.ocr_confidence}%` : ""}
                            </div>
                          </button>
                        ))}
                      </div>
                    )}
                  </details>
                );
              })}

              {run.completeness.missing_fields && run.completeness.missing_fields.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <strong>8. Missing or Uncertain Information:</strong>{" "}
                  Missing expected profile fields: {run.completeness.missing_fields.join(", ")}
                </div>
              )}

              {selectedField && (
                <div className="rounded-lg border border-blue-200 bg-blue-50/40 p-3 space-y-2 text-xs">
                  <div className="font-semibold text-blue-950">
                    Human Review — {selectedField.field_name.replaceAll("_", " ")} (rev {selectedField.revision})
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <input
                      value={editVal}
                      onChange={(e) => setEditVal(e.target.value)}
                      placeholder="Human-corrected value"
                      className="flex-1 min-w-[160px] rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    />
                    <input
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="Review reason (optional)"
                      className="flex-1 min-w-[160px] rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    />
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <button type="button" disabled={busy} onClick={() => void handleReview("CONFIRM")} className="rounded bg-emerald-700 px-2.5 py-1 text-white font-medium hover:bg-emerald-800">Confirm</button>
                    <button type="button" disabled={busy || !editVal.trim()} onClick={() => void handleReview("CORRECT")} className="rounded bg-blue-700 px-2.5 py-1 text-white font-medium hover:bg-blue-800">Correct</button>
                    <button type="button" disabled={busy} onClick={() => void handleReview("FLAG_UNCERTAIN")} className="rounded bg-amber-600 px-2.5 py-1 text-white font-medium hover:bg-amber-700">Flag Uncertain</button>
                    <button type="button" disabled={busy} onClick={() => void handleReview("REJECT")} className="rounded bg-rose-700 px-2.5 py-1 text-white font-medium hover:bg-rose-800">Reject</button>
                  </div>
                  {reviewHistory.length > 0 && (
                    <div className="border-t border-blue-200 pt-2 space-y-1 text-[11px] text-slate-700">
                      <div className="font-semibold">Revision History:</div>
                      {reviewHistory.map((r) => (
                        <div key={r.id}>
                          {r.action}: {r.previous_status} → {r.new_status}
                          {r.new_value ? ` ("${r.new_value}")` : ""}
                          {r.reason ? ` — ${r.reason}` : ""}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
