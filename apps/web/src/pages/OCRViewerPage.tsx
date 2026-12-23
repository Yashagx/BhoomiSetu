import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Eye,
  Play,
  RefreshCw,
  RotateCw,
  Search,
  Sparkles,
  ZoomIn,
  ZoomOut,
  AlertTriangle,
} from "lucide-react";
import {
  getDocumentModelExecutions,
  triggerModelAnalysis,
  type ModelExecution,
  type VerifiedCandidate,
} from "../services/models";
import {
  getDocumentOCRRuns,
  getDocumentPreviewUrl,
  getOCRRunPage,
  getOCRStatus,
  retryOCRRun,
  submitOCRCorrection,
  triggerDocumentOCR,
  type OCRPageDetail,
  type OCRRunSummary,
  type OCRStatusResponse,
  type OCRWord,
} from "../services/ocr";

const LANG_PRESETS = [
  { code: "eng", label: "English (eng)" },
  { code: "tam+eng", label: "Tamil + English (tam+eng)" },
  { code: "kan+eng", label: "Kannada + English (kan+eng)" },
  { code: "mar+eng", label: "Marathi + English (mar+eng)" },
  { code: "tel+eng", label: "Telugu + English (tel+eng)" },
  { code: "ben+eng", label: "Bengali + English (ben+eng)" },
];

const PROFILES = [
  { value: "minimal", label: "Minimal (Original)" },
  { value: "standard", label: "Standard (CLAHE + Denoise)" },
  { value: "scanned_enhanced", label: "Scanned Enhanced (Deskew + Adaptive)" },
];

function confColor(conf: number | null): string {
  if (conf === null) return "border-slate-300 bg-slate-100/20";
  if (conf >= 85) return "border-emerald-500/80 bg-emerald-400/15";
  if (conf >= 60) return "border-amber-500/80 bg-amber-400/15";
  return "border-rose-500/90 bg-rose-400/25";
}

export function OCRViewerPage() {
  const { id: caseId = "", docId = "" } = useParams();
  const [ocrStatus, setOcrStatus] = useState<OCRStatusResponse | null>(null);
  const [runs, setRuns] = useState<OCRRunSummary[]>([]);
  const [activeRunId, setActiveRunId] = useState<string>("");
  const [pageDetail, setPageDetail] = useState<OCRPageDetail | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [languages, setLanguages] = useState("eng");
  const [profile, setProfile] = useState("standard");
  const [textMode, setTextMode] = useState<"raw" | "normalized">("raw");
  const [searchQuery, setSearchQuery] = useState("");
  const [onlyLowConf, setOnlyLowConf] = useState(false);
  const [showBoxes, setShowBoxes] = useState(true);
  const [selectedWordId, setSelectedWordId] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [corrText, setCorrText] = useState("");
  const [corrReason, setCorrReason] = useState("");
  const [modelRuns, setModelRuns] = useState<ModelExecution[]>([]);
  const [highlightedWordIds, setHighlightedWordIds] = useState<Set<string>>(new Set());
  const [modelBusy, setModelBusy] = useState(false);

  const latestModelRun = modelRuns[0] ?? null;

  const loadModelRuns = async () => {
    try {
      const list = await getDocumentModelExecutions(docId, caseId);
      setModelRuns(list);
    } catch {
      // Optional preview section — keep OCR viewer functional even if unavailable
    }
  };

  useEffect(() => {
    void loadModelRuns();
  }, [caseId, docId]);

  useEffect(() => {
    if (!latestModelRun || !["QUEUED", "PROCESSING"].includes(latestModelRun.status)) return;
    const t = window.setInterval(() => void loadModelRuns(), 2500);
    return () => window.clearInterval(t);
  }, [latestModelRun?.id, latestModelRun?.status]);

  const handleModelAnalysis = async (forceReprocess = false) => {
    if (!activeRun || activeRun.status !== "COMPLETED") return;
    setModelBusy(true);
    setError(null);
    setNotice(null);
    try {
      const ex = await triggerModelAnalysis(docId, {
        ocr_run_id: activeRun.id,
        text_source: "raw_ocr",
        force_reprocess: forceReprocess,
      });
      setNotice(
        ex.cache_hit
          ? `Loaded cached Model Analysis (${ex.model_identifier}).`
          : `Model Analysis ${ex.status.toLowerCase()} (${ex.provider}: ${ex.model_identifier}).`,
      );
      await loadModelRuns();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Model analysis failed.");
    } finally {
      setModelBusy(false);
    }
  };

  const handleSelectCandidate = (cand: VerifiedCandidate) => {
    setPageNumber(cand.page_number);
    // Never highlight unrelated words for UNSUPPORTED or AMBIGUOUS_MATCH candidates
    if (cand.evidence_status === "UNSUPPORTED" || cand.evidence_status === "AMBIGUOUS_MATCH") {
      setHighlightedWordIds(new Set());
      setSelectedWordId(null);
      return;
    }
    const ids = cand.resolved_source_citation?.length
      ? cand.resolved_source_citation
      : cand.verified_word_ids;
    setHighlightedWordIds(new Set(ids));
    if (ids[0]) {
      setSelectedWordId(ids[0]);
    }
    setShowBoxes(true);
  };

  const handleSelectSpan = (pageNum: number, wordIds: string[]) => {
    setPageNumber(pageNum);
    setHighlightedWordIds(new Set(wordIds));
    if (wordIds[0]) setSelectedWordId(wordIds[0]);
    setShowBoxes(true);
  };

  const activeRun = useMemo(() => runs.find((r) => r.id === activeRunId) ?? null, [runs, activeRunId]);

  const loadRuns = async (selectId?: string) => {
    try {
      const list = await getDocumentOCRRuns(docId, caseId);
      setRuns(list);
      const chosen = selectId ?? (activeRunId || list[0]?.id || "");
      if (chosen) setActiveRunId(chosen);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load OCR runs.");
    }
  };

  useEffect(() => {
    void getOCRStatus().then(setOcrStatus).catch(() => null);
    void loadRuns();
  }, [caseId, docId]);

  // Bounded polling only while active run is QUEUED or PROCESSING
  useEffect(() => {
    if (!activeRun || !["QUEUED", "PROCESSING"].includes(activeRun.status)) return;
    const timer = window.setInterval(() => {
      void loadRuns(activeRun.id);
    }, 2000);
    return () => window.clearInterval(timer);
  }, [activeRun?.id, activeRun?.status]);

  useEffect(() => {
    if (!activeRun || activeRun.status !== "COMPLETED") {
      setPageDetail(null);
      return;
    }
    void getOCRRunPage(activeRun.id, pageNumber, caseId)
      .then((d) => setPageDetail(d))
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load page OCR data."));
  }, [activeRun?.id, activeRun?.status, pageNumber, caseId]);

  const handleRunOCR = async (forceReprocess = false) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const run = await triggerDocumentOCR(docId, {
        languages,
        preprocessing_profile: profile,
        force_reprocess: forceReprocess,
      });
      setNotice(
        run.status === "COMPLETED"
          ? `Loaded existing cached OCR run (${run.language_configuration}, ${run.preprocessing_profile}).`
          : `OCR job ${run.status.toLowerCase()} (${run.language_configuration}).`,
      );
      await loadRuns(run.id);
      setPageNumber(1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start OCR.");
    } finally {
      setBusy(false);
    }
  };

  const handleRetry = async () => {
    if (!activeRun) return;
    setBusy(true);
    setError(null);
    try {
      const run = await retryOCRRun(activeRun.id);
      setNotice(`Retry queued (new run ${run.id.slice(0, 8)}).`);
      await loadRuns(run.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Retry failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeRun || !selectedWordId || !corrText.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await submitOCRCorrection(activeRun.id, {
        page_number: pageNumber,
        word_identifier: selectedWordId,
        corrected_value: corrText.trim(),
        reason: corrReason.trim() || "Manual OCR review correction",
      });
      setNotice("Human correction saved separately (raw OCR preserved).");
      setCorrText("");
      setCorrReason("");
      const updated = await getOCRRunPage(activeRun.id, pageNumber, caseId);
      setPageDetail(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save correction.");
    } finally {
      setBusy(false);
    }
  };

  const filteredWords: OCRWord[] = useMemo(() => {
    if (!pageDetail) return [];
    return pageDetail.words.filter((w) => {
      if (onlyLowConf && (w.confidence === null || w.confidence >= 60)) return false;
      if (searchQuery.trim() && !w.text.toLowerCase().includes(searchQuery.trim().toLowerCase())) return false;
      return true;
    });
  }, [pageDetail, onlyLowConf, searchQuery]);

  const selectedWord = useMemo(
    () => pageDetail?.words.find((w) => w.word_identifier === selectedWordId) ?? null,
    [pageDetail, selectedWordId],
  );

  const wordCorrections = useMemo(() => {
    if (!pageDetail) return new Map<string, string>();
    const m = new Map<string, string>();
    for (const c of pageDetail.corrections) {
      if (c.word_identifier && !m.has(c.word_identifier)) {
        m.set(c.word_identifier, c.corrected_value);
      }
    }
    return m;
  }, [pageDetail]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to={`/cases/${caseId}`}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-teal-700 hover:underline mb-1"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Case Workspace
          </Link>
          <h1 className="text-xl font-bold text-slate-900">Interactive OCR Evidence Viewer</h1>
          <p className="text-xs text-slate-600">
            Local CPU OCR ({ocrStatus?.engine_version ?? ocrStatus?.configured_provider ?? "checking…"}) · Engine confidence is a review heuristic, not measured accuracy.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="OCR language preset"
            value={languages}
            onChange={(e) => setLanguages(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            {LANG_PRESETS.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
          <select
            aria-label="Preprocessing profile"
            value={profile}
            onChange={(e) => setProfile(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            {PROFILES.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleRunOCR(false)}
            className="inline-flex items-center gap-1.5 rounded-md bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" /> Run OCR
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleRunOCR(true)}
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Reprocess
          </button>
          <button
            type="button"
            disabled={modelBusy || !activeRun || activeRun.status !== "COMPLETED"}
            onClick={() => void handleModelAnalysis(false)}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-40"
          >
            <Sparkles className="h-3.5 w-3.5" /> Analyse Extracted Text
          </button>
        </div>
      </div>

      {ocrStatus && !ocrStatus.available && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{ocrStatus.error ?? "Local OCR engine is unavailable."}</span>
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-800">{error}</div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-xs text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {runs.length > 0 && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <span className="font-semibold text-slate-700">OCR Run History:</span>
          <select
            aria-label="Select OCR run"
            value={activeRunId}
            onChange={(e) => {
              setActiveRunId(e.target.value);
              setPageNumber(1);
              setSelectedWordId(null);
            }}
            className="rounded border border-slate-300 px-2 py-1 text-xs"
          >
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.status} · {r.language_configuration} · {r.preprocessing_profile} ·{" "}
                {r.confidence_summary.average_confidence != null
                  ? `conf ${r.confidence_summary.average_confidence}%`
                  : "no conf"}{" "}
                · {new Date(r.created_at).toLocaleTimeString()}
              </option>
            ))}
          </select>
          {activeRun && (
            <>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium">{activeRun.status}</span>
              <span className="text-slate-600">
                Engine: {activeRun.engine_name} {activeRun.is_mock ? "(MOCK)" : ""}
              </span>
              {activeRun.duration_ms != null && (
                <span className="text-slate-600">{Math.round(activeRun.duration_ms)} ms</span>
              )}
              {activeRun.status === "FAILED" && (
                <button
                  type="button"
                  onClick={() => void handleRetry()}
                  className="rounded border border-amber-400 bg-amber-50 px-2 py-0.5 text-amber-900 hover:bg-amber-100"
                >
                  Retry
                </button>
              )}
            </>
          )}
        </div>
      )}

      {/* Split Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* LEFT PANEL: Source Document + Word Region Overlays */}
        <div className="rounded-lg border border-slate-200 bg-white overflow-hidden flex flex-col">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs">
            <span className="font-semibold text-slate-800">Source Document (Page {pageNumber})</span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setShowBoxes((v) => !v)}
                className={`inline-flex items-center gap-1 rounded border px-2 py-1 ${showBoxes ? "border-teal-600 bg-teal-50 text-teal-800" : "border-slate-300 bg-white"}`}
              >
                <Eye className="h-3.5 w-3.5" /> Regions
              </button>
              <button type="button" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))} className="rounded border border-slate-300 bg-white p-1" aria-label="Zoom out">
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="w-10 text-center">{Math.round(zoom * 100)}%</span>
              <button type="button" onClick={() => setZoom((z) => Math.min(2.5, z + 0.25))} className="rounded border border-slate-300 bg-white p-1" aria-label="Zoom in">
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button type="button" onClick={() => setRotation((r) => (r + 90) % 360)} className="rounded border border-slate-300 bg-white p-1" aria-label="Rotate">
                <RotateCw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div className="overflow-auto bg-slate-100 p-3 min-h-[420px] max-h-[680px]">
            <div
              className="relative inline-block origin-top-left transition-transform"
              style={{ transform: `scale(${zoom}) rotate(${rotation}deg)` }}
            >
              <img
                src={getDocumentPreviewUrl(caseId, docId, pageNumber)}
                alt={`Source document page ${pageNumber}`}
                className="block max-w-full rounded shadow-sm bg-white"
              />
              {showBoxes &&
                pageDetail &&
                pageDetail.words.map((w) => {
                  const box = w.normalized_bounding_box;
                  if (!box || !w.coordinate_mappable) return null;
                  const isSelected = w.word_identifier === selectedWordId;
                  const isTraced = highlightedWordIds.has(w.word_identifier);
                  return (
                    <button
                      key={w.word_identifier}
                      type="button"
                      title={`${w.text} (${w.confidence ?? "—"}%)`}
                      onClick={() => {
                        setSelectedWordId(w.word_identifier);
                        setCorrText(wordCorrections.get(w.word_identifier) ?? w.text);
                      }}
                      className={`absolute border transition-colors ${confColor(w.confidence)} ${isTraced ? "ring-2 ring-amber-500 bg-amber-300/40 z-20" : isSelected ? "ring-2 ring-blue-700 z-10" : "hover:ring-1 hover:ring-teal-700"}`}
                      style={{
                        left: `${box.x * 100}%`,
                        top: `${box.y * 100}%`,
                        width: `${box.width * 100}%`,
                        height: `${box.height * 100}%`,
                      }}
                    />
                  );
                })}
            </div>
          </div>

          {activeRun && activeRun.page_count > 1 && (
            <div className="flex items-center justify-between border-t border-slate-200 px-3 py-2 text-xs">
              <button
                type="button"
                disabled={pageNumber <= 1}
                onClick={() => setPageNumber((p) => p - 1)}
                className="rounded border border-slate-300 px-2 py-1 disabled:opacity-40"
              >
                Previous page
              </button>
              <span>
                Page {pageNumber} of {activeRun.page_count}
              </span>
              <button
                type="button"
                disabled={pageNumber >= activeRun.page_count}
                onClick={() => setPageNumber((p) => p + 1)}
                className="rounded border border-slate-300 px-2 py-1 disabled:opacity-40"
              >
                Next page
              </button>
            </div>
          )}
        </div>

        {/* RIGHT PANEL: Extracted Text, Confidence Filter & Human Correction */}
        <div className="rounded-lg border border-slate-200 bg-white overflow-hidden flex flex-col">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setTextMode("raw")}
                className={`rounded px-2 py-1 font-medium ${textMode === "raw" ? "bg-slate-900 text-white" : "bg-white border border-slate-300"}`}
              >
                Raw OCR
              </button>
              <button
                type="button"
                onClick={() => setTextMode("normalized")}
                className={`rounded px-2 py-1 font-medium ${textMode === "normalized" ? "bg-slate-900 text-white" : "bg-white border border-slate-300"}`}
              >
                Normalized
              </button>
            </div>
            <label className="inline-flex items-center gap-1.5 text-xs">
              <input
                type="checkbox"
                checked={onlyLowConf}
                onChange={(e) => setOnlyLowConf(e.target.checked)}
              />
              Low confidence (&lt;60%)
            </label>
          </div>

          <div className="border-b border-slate-200 px-3 py-2 flex items-center gap-2">
            <Search className="h-3.5 w-3.5 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search recognized words…"
              className="w-full text-xs outline-none"
            />
          </div>

          {!pageDetail ? (
            <div className="p-6 text-center text-xs text-slate-500">
              {activeRun?.status === "PROCESSING" || activeRun?.status === "QUEUED"
                ? "OCR job is running locally… please wait."
                : "Select languages and click Run OCR to extract real text from this document."}
            </div>
          ) : (
            <div className="p-3 space-y-3 overflow-auto max-h-[640px]">
              <div className="grid grid-cols-3 gap-2 text-center text-[11px]">
                <div className="rounded bg-slate-50 border border-slate-200 p-2">
                  <div className="text-slate-500">Avg Engine Conf</div>
                  <div className="font-bold text-slate-900">
                    {pageDetail.confidence_summary.average_confidence != null
                      ? `${pageDetail.confidence_summary.average_confidence}%`
                      : "N/A"}
                  </div>
                </div>
                <div className="rounded bg-slate-50 border border-slate-200 p-2">
                  <div className="text-slate-500">Words</div>
                  <div className="font-bold text-slate-900">{pageDetail.word_count}</div>
                </div>
                <div className="rounded bg-rose-50 border border-rose-200 p-2">
                  <div className="text-rose-700">Low Conf (&lt;60)</div>
                  <div className="font-bold text-rose-800">
                    {pageDetail.confidence_summary.low_confidence_count ?? 0}
                  </div>
                </div>
              </div>

              {/* Word chips for interactive highlight */}
              <div className="flex flex-wrap gap-1 rounded border border-slate-200 bg-slate-50 p-2 max-h-48 overflow-auto">
                {filteredWords.length === 0 ? (
                  <span className="text-xs text-slate-500">No words match current filter.</span>
                ) : (
                  filteredWords.map((w) => {
                    const isSel = w.word_identifier === selectedWordId;
                    const corrected = wordCorrections.get(w.word_identifier);
                    return (
                      <button
                        key={w.word_identifier}
                        type="button"
                        onClick={() => {
                          setSelectedWordId(w.word_identifier);
                          setCorrText(corrected ?? w.text);
                        }}
                        className={`rounded border px-1.5 py-0.5 text-xs ${
                          isSel
                            ? "border-blue-700 bg-blue-100 text-blue-900 font-semibold"
                            : w.confidence !== null && w.confidence < 60
                              ? "border-rose-300 bg-rose-50 text-rose-900"
                              : "border-slate-200 bg-white text-slate-800 hover:bg-teal-50"
                        }`}
                      >
                        {corrected ?? w.text}
                        {corrected && <span className="ml-1 text-[10px] text-teal-700">*</span>}
                      </button>
                    );
                  })
                )}
              </div>

              {selectedWord && (
                <form
                  onSubmit={(e) => void handleSaveCorrection(e)}
                  className="rounded border border-blue-200 bg-blue-50/50 p-3 space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-blue-950">
                      Word {selectedWord.word_identifier} · Raw OCR:{" "}
                      <code className="rounded bg-white px-1">{selectedWord.text}</code>
                    </span>
                    <span className="text-slate-600">
                      Conf: {selectedWord.confidence ?? "N/A"}%
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <input
                      value={corrText}
                      onChange={(e) => setCorrText(e.target.value)}
                      placeholder="Corrected value"
                      className="flex-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    />
                    <input
                      value={corrReason}
                      onChange={(e) => setCorrReason(e.target.value)}
                      placeholder="Reason (optional)"
                      className="flex-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    />
                    <button
                      type="submit"
                      disabled={busy || !corrText.trim()}
                      className="rounded bg-blue-700 px-3 py-1 font-medium text-white hover:bg-blue-800 disabled:opacity-50"
                    >
                      Save correction
                    </button>
                  </div>
                  <div className="text-[11px] text-slate-600">
                    Saved separately in <code>ocr_corrections</code>; raw OCR output is never overwritten.
                  </div>
                </form>
              )}

              <div>
                <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  {textMode === "raw" ? "Raw Engine Text" : "Normalized Text (NFC + Indic digits)"} · Method:{" "}
                  {pageDetail.extraction_method}
                </div>
                <pre className="whitespace-pre-wrap rounded border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800 font-mono max-h-56 overflow-auto">
                  {(textMode === "raw" ? pageDetail.raw_text : pageDetail.normalized_text) || "(empty)"}
                </pre>
              </div>
            </div>
          )}
        </div>
      </div>
      {/* Phase 3B Click-to-Trace Model Analysis — Research Preview */}
      {latestModelRun && (
        <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-teal-700" />
              <h2 className="text-sm font-semibold text-slate-900">
                Model Analysis — Research Preview
              </h2>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium">
                {latestModelRun.status}
              </span>
              <span className="rounded bg-teal-50 border border-teal-200 px-2 py-0.5 text-teal-800">
                {latestModelRun.provider}: {latestModelRun.model_identifier}
              </span>
              {latestModelRun.cache_hit && (
                <span className="rounded bg-blue-50 border border-blue-200 px-2 py-0.5 text-blue-800">
                  Cached
                </span>
              )}
            </div>
            <span className="text-slate-500">
              Evidence: {latestModelRun.evidence_validation_status}
              {latestModelRun.duration_ms != null ? ` · ${Math.round(latestModelRun.duration_ms)} ms` : ""}
            </span>
          </div>

          {latestModelRun.structured_output?.document_summary && (
            <p className="text-slate-700 bg-slate-50 border border-slate-200 rounded p-2.5">
              {latestModelRun.structured_output.document_summary}
            </p>
          )}

          {latestModelRun.evidence_verification?.coverage && (
            <div className="flex flex-wrap items-center gap-3 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-700">
              <span>
                <strong>Deterministic coverage:</strong>{" "}
                {Math.round((latestModelRun.evidence_verification.coverage.deterministic_coverage_ratio ?? 1) * 100)}%
                ({latestModelRun.evidence_verification.coverage.words_inspected_deterministic ?? latestModelRun.evidence_verification.coverage.total_words}/
                {latestModelRun.evidence_verification.coverage.total_words} words)
              </span>
              {latestModelRun.evidence_verification.coverage.model_coverage_ratio != null && (
                <span>
                  <strong>Model coverage:</strong>{" "}
                  {Math.round(latestModelRun.evidence_verification.coverage.model_coverage_ratio * 100)}%
                  ({latestModelRun.evidence_verification.coverage.unique_model_words ?? 0}/
                  {latestModelRun.evidence_verification.coverage.total_words} words)
                </span>
              )}
              {latestModelRun.evidence_verification.reconciliation && (
                <span>
                  <strong>Reconciled:</strong>{" "}
                  {latestModelRun.evidence_verification.reconciliation.deduplicated_candidate_count} unique
                  {latestModelRun.evidence_verification.reconciliation.duplicate_count > 0
                    ? ` · ${latestModelRun.evidence_verification.reconciliation.duplicate_count} dup merged`
                    : ""}
                  {latestModelRun.evidence_verification.reconciliation.conflicting_candidate_count > 0
                    ? ` · ${latestModelRun.evidence_verification.reconciliation.conflicting_candidate_count} conflict(s)`
                    : ""}
                </span>
              )}
              {(latestModelRun.evidence_verification.coverage.model_coverage_ratio ?? 1) < 0.99 && (
                <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-amber-900 font-medium">
                  <AlertTriangle className="h-3 w-3" /> Partial model coverage
                </span>
              )}
            </div>
          )}

          {latestModelRun.evidence_verification && latestModelRun.evidence_verification.candidates.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {latestModelRun.evidence_verification.candidates.map((cand, idx) => {
                const st = cand.evidence_status;
                const badgeCls =
                  st === "EXACT_MATCH" || st === "SUPPORTED"
                    ? "bg-emerald-100 text-emerald-800"
                    : st === "NORMALIZED_MATCH"
                      ? "bg-teal-100 text-teal-800"
                      : st === "AMBIGUOUS_MATCH" || st === "PARTIAL_MATCH" || st === "PARTIALLY_SUPPORTED"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-rose-100 text-rose-800";
                const method = cand.extraction_method ?? "LOCAL_LLM";
                const methodCls =
                  method === "HYBRID"
                    ? "bg-indigo-50 text-indigo-800 border-indigo-200"
                    : method === "DETERMINISTIC"
                      ? "bg-slate-100 text-slate-800 border-slate-300"
                      : "bg-cyan-50 text-cyan-800 border-cyan-200";
                return (
                  <div
                    key={`${cand.field_name}-${idx}`}
                    className="rounded border border-slate-200 hover:border-teal-500 p-2.5 space-y-1.5 transition-colors"
                  >
                    <button
                      type="button"
                      onClick={() => handleSelectCandidate(cand)}
                      className="w-full text-left space-y-1"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="font-semibold text-slate-900 uppercase text-[11px]">
                          {cand.field_name.replaceAll("_", " ")}
                          {cand.semantic_role ? ` · ${cand.semantic_role.replaceAll("_", " ")}` : ""}
                        </span>
                        <div className="flex items-center gap-1">
                          <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${methodCls}`}>
                            {method}
                          </span>
                          <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${badgeCls}`}>
                            {st}
                          </span>
                        </div>
                      </div>
                      <div className="font-medium text-slate-800">
                        {cand.raw_value || "(empty)"}
                        {cand.normalized_value && cand.normalized_value !== cand.raw_value && (
                          <span className="ml-1.5 text-[11px] font-normal text-slate-500">
                            (norm: {cand.normalized_value})
                          </span>
                        )}
                      </div>
                      {cand.supporting_text && (
                        <div className="text-[11px] text-slate-600">
                          Source span: <code className="rounded bg-slate-100 px-1">{cand.supporting_text}</code>
                        </div>
                      )}
                      <div className="text-[11px] text-slate-500">
                        Page {cand.page_number} · Words: {cand.verified_word_ids.join(", ") || "none verified"}
                        {cand.ocr_word_confidences.length > 0
                          ? ` · OCR conf: ${Math.round(cand.ocr_word_confidences.reduce((a, b) => a + b, 0) / cand.ocr_word_confidences.length)}%`
                          : ""}
                        {cand.review_required ? " · Review required" : ""}
                      </div>
                      {st === "UNSUPPORTED" && (
                        <div className="text-[11px] text-rose-700">
                          Evidence unavailable — no unrelated OCR words highlighted.
                        </div>
                      )}
                    </button>
                    {st === "AMBIGUOUS_MATCH" && cand.candidate_spans && cand.candidate_spans.length > 0 && (
                      <div className="pt-1 border-t border-amber-200 flex flex-wrap gap-1 items-center">
                        <span className="text-[10px] text-amber-900 font-medium">Possible spans:</span>
                        {cand.candidate_spans.map((sp, si) => (
                          <button
                            key={si}
                            type="button"
                            onClick={() => handleSelectSpan(sp.page_number, sp.word_ids)}
                            className="rounded border border-amber-300 bg-amber-50 hover:bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-950"
                          >
                            {sp.word_ids.join("+")} ({sp.text})
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {latestModelRun.error_message && (
            <div className="rounded border border-rose-200 bg-rose-50 p-2 text-rose-800">
              {latestModelRun.error_message}
            </div>
          )}
          <p className="text-[11px] text-slate-500">
            Preliminary candidate extraction only — NOT legal verification or factual accuracy. Click any candidate to highlight its supporting OCR source words.
          </p>
        </section>
      )}
    </div>
  );
}
