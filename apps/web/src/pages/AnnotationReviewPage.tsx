import { AlertTriangle, FileCheck2, Lock, Save } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { ApiClientError, apiClient, resolveAssetUrl } from "../services/api";
import type {
  AnnotationSummary,
  DiscrepanciesResponse,
  DocumentAnnotation,
} from "../types/dataset";

export function AnnotationReviewPage() {
  const [summary, setSummary] = useState<AnnotationSummary | null>(null);
  const [discrepancies, setDiscrepancies] =
    useState<DiscrepanciesResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string>("DOC-TN-001");
  const [detail, setDetail] = useState<DocumentAnnotation | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const [draftNorm, setDraftNorm] = useState("");
  const [draftNotes, setDraftNotes] = useState("");
  const [draftStatus, setDraftStatus] = useState("REQUIRES_REVIEW");
  const [reviewerName, setReviewerName] = useState("");

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sRes, dRes] = await Promise.all([
        apiClient.getAnnotationsSummary(),
        apiClient.getDiscrepancies(),
      ]);
      setSummary(sRes.data);
      setDiscrepancies(dRes.data);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Research annotation endpoints unavailable.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const loadDetail = useCallback(async (docId: string) => {
    try {
      const res = await apiClient.getDocumentAnnotation(docId);
      setDetail(res.data);
      const first = res.data.fields[0];
      if (first) {
        setDraftNorm(first.normalized_value ?? "");
        setDraftNotes(first.notes ?? "");
        setDraftStatus(first.verification_status);
        setReviewerName(first.reviewer ?? "");
      }
    } catch {
      setDetail(null);
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    if (summary && selectedId) {
      void loadDetail(selectedId);
    }
  }, [summary, selectedId, loadDetail]);

  const handleSave = async () => {
    if (!detail || detail.fields.length === 0) return;
    setSaveMessage(null);
    try {
      const res = await apiClient.saveAnnotationDraft(detail.document_id, {
        field_id: detail.fields[0].field_id,
        normalized_value: draftNorm || null,
        notes: draftNotes || null,
        verification_status: draftStatus,
        reviewer: draftStatus === "HUMAN_VERIFIED" ? reviewerName : null,
      });
      setDetail(res.data);
      setSaveMessage(
        "Saved atomically (previous version preserved in annotations/history/).",
      );
      void loadSummary();
    } catch (err) {
      setSaveMessage(
        err instanceof ApiClientError
          ? `Save blocked: ${err.message}`
          : "Failed to save draft.",
      );
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl font-semibold text-navy">
              Annotation Review
            </h1>
            <StatusBadge tone="warn" label="Isolated Research Mode" />
          </div>
          <p className="text-xs text-muted mt-0.5">
            Ground-truth labels and candidate discrepancies stay strictly
            separated from normal application endpoints and runtime inference.
          </p>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="bg-amber-50 border border-amber-200 rounded-lg p-4 flex items-start gap-2.5"
        >
          <Lock className="h-4 w-4 text-amber-800 mt-0.5 shrink-0" />
          <div className="text-xs text-amber-900">{error}</div>
        </div>
      )}

      {loading && !summary && (
        <div className="bg-white border border-slate-200 rounded-lg p-6 text-sm text-muted">
          Loading isolated research annotations...
        </div>
      )}

      {summary && (
        <>
          <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {[
              ["Annotation Scaffolds", `${summary.total_documents} / 25`],
              ["Requires Review", `${summary.requires_review_count}`],
              ["Human Verified", `${summary.human_verified_count}`],
              [
                "Candidate Discrepancies",
                `${summary.candidate_discrepancy_count}`,
              ],
            ].map(([k, v]) => (
              <div
                key={k}
                className="bg-white border border-slate-200 rounded-lg p-3.5"
              >
                <div className="text-[11px] font-medium text-muted uppercase">
                  {k}
                </div>
                <div className="text-lg font-semibold text-navy mt-1">{v}</div>
              </div>
            ))}
          </section>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
            <aside className="lg:col-span-4 bg-white border border-slate-200 rounded-lg overflow-hidden">
              <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-navy bg-slate-50">
                Select Document ({summary.documents.length})
              </div>
              <div className="max-h-[460px] overflow-y-auto divide-y divide-slate-100">
                {summary.documents.map((doc) => (
                  <button
                    key={doc.document_id}
                    type="button"
                    onClick={() => {
                      setSelectedId(doc.document_id);
                      setSaveMessage(null);
                    }}
                    className={`w-full text-left px-4 py-2.5 flex items-center justify-between gap-2 text-xs hover:bg-slate-50 ${
                      selectedId === doc.document_id
                        ? "bg-sky-50 border-l-2 border-navy"
                        : ""
                    }`}
                  >
                    <div>
                      <div className="font-mono font-semibold text-navy">
                        {doc.document_id}
                      </div>
                      <div className="text-[10px] text-muted">
                        {doc.case_id}
                      </div>
                    </div>
                    <StatusBadge
                      tone={
                        doc.overall_status === "HUMAN_VERIFIED" ? "ok" : "warn"
                      }
                      label={doc.overall_status}
                    />
                  </button>
                ))}
              </div>
            </aside>

            <section className="lg:col-span-8 space-y-4">
              {detail && (
                <div className="bg-white border border-slate-200 rounded-lg p-4 space-y-4 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-sm font-semibold text-navy">
                        {detail.document_id}
                      </span>
                      <span className="text-xs text-muted ml-2">
                        {detail.document_classification} ·{" "}
                        {detail.document_language.join(", ")}
                      </span>
                    </div>
                    <StatusBadge
                      tone={
                        detail.overall_status === "HUMAN_VERIFIED"
                          ? "ok"
                          : "warn"
                      }
                      label={detail.overall_status}
                    />
                  </div>

                  {/* Evidence Traceability Demonstrator */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="bg-slate-100 rounded border border-slate-200 overflow-hidden p-2">
                      <img
                        src={resolveAssetUrl(
                          `/api/v1/datasets/documents/${detail.document_id}/thumbnail`,
                        )}
                        alt={`${detail.document_id} source preview`}
                        className="w-full h-auto rounded"
                      />
                    </div>
                    <div className="space-y-3 text-xs">
                      <div className="p-3 bg-emerald-50/60 border border-emerald-200 rounded">
                        <div className="font-semibold text-forest flex items-center gap-1.5 mb-1">
                          <FileCheck2 className="h-3.5 w-3.5" /> Evidence
                          Traceability
                        </div>
                        {detail.evidence_references.map((ev) => (
                          <div
                            key={ev.evidence_id}
                            className="space-y-1 text-[11px] text-slate-700"
                          >
                            <div>
                              <strong>ID:</strong>{" "}
                              <span className="font-mono">
                                {ev.evidence_id}
                              </span>
                            </div>
                            <div>
                              <strong>Page:</strong> {ev.page_number} ·{" "}
                              <strong>Field:</strong>{" "}
                              {ev.field_id ?? "document-level"}
                            </div>
                            <div>
                              <strong>Bounding Box:</strong>{" "}
                              {ev.bounding_box
                                ? `${ev.coordinate_system}`
                                : "Unavailable (null — no fabricated highlight)"}
                            </div>
                            <div className="font-mono text-[10px] text-muted break-all">
                              Source SHA-256:{" "}
                              {ev.source_image_checksum.slice(0, 20)}…
                            </div>
                          </div>
                        ))}
                      </div>

                      <div className="text-[11px] space-y-1">
                        <div>
                          <strong className="text-navy">Missing:</strong>{" "}
                          {detail.missing_fields.join(", ") || "None"}
                        </div>
                        <div>
                          <strong className="text-navy">Uncertain:</strong>{" "}
                          {detail.uncertain_fields.join(", ") || "None"}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Draft Annotation Editor */}
                  {detail.fields[0] && (
                    <div className="border-t border-slate-200 pt-4 space-y-3 text-xs">
                      <div>
                        <div className="text-[10px] font-semibold uppercase text-muted">
                          Raw Observed Value (Immutable Seed)
                        </div>
                        <div className="mt-1 p-2.5 bg-slate-50 border border-slate-200 rounded text-ink">
                          {detail.fields[0].raw_value ?? "—"}
                        </div>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <label className="block">
                          <span className="text-[10px] font-semibold uppercase text-muted">
                            Normalized Value (Draft)
                          </span>
                          <input
                            type="text"
                            value={draftNorm}
                            onChange={(e) => setDraftNorm(e.target.value)}
                            className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded text-xs"
                          />
                        </label>
                        <label className="block">
                          <span className="text-[10px] font-semibold uppercase text-muted">
                            Verification Status
                          </span>
                          <select
                            value={draftStatus}
                            onChange={(e) => setDraftStatus(e.target.value)}
                            className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded text-xs bg-white"
                          >
                            <option value="UNANNOTATED">UNANNOTATED</option>
                            <option value="REQUIRES_REVIEW">
                              REQUIRES_REVIEW
                            </option>
                            <option value="AMBIGUOUS">AMBIGUOUS</option>
                            <option value="REJECTED">REJECTED</option>
                            <option value="HUMAN_VERIFIED">
                              HUMAN_VERIFIED (reviewer required)
                            </option>
                          </select>
                        </label>
                      </div>
                      {draftStatus === "HUMAN_VERIFIED" && (
                        <label className="block">
                          <span className="text-[10px] font-semibold uppercase text-muted">
                            Explicit Human Reviewer Name
                          </span>
                          <input
                            type="text"
                            value={reviewerName}
                            onChange={(e) => setReviewerName(e.target.value)}
                            placeholder="Required for HUMAN_VERIFIED"
                            className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded text-xs"
                          />
                        </label>
                      )}
                      <label className="block">
                        <span className="text-[10px] font-semibold uppercase text-muted">
                          Notes
                        </span>
                        <textarea
                          rows={2}
                          value={draftNotes}
                          onChange={(e) => setDraftNotes(e.target.value)}
                          className="mt-1 w-full px-2.5 py-1.5 border border-slate-300 rounded text-xs"
                        />
                      </label>
                      <div className="flex items-center gap-3 flex-wrap">
                        <button
                          type="button"
                          onClick={() => void handleSave()}
                          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded bg-navy text-white text-xs font-medium hover:bg-navy-light"
                        >
                          <Save className="h-3.5 w-3.5" /> Save Draft Version
                        </button>
                        {saveMessage && (
                          <span className="text-[11px] text-slate-700">
                            {saveMessage}
                          </span>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {discrepancies && (
                <div className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
                  <div className="px-4 py-3 border-b border-slate-200 flex items-center gap-2 bg-slate-50">
                    <AlertTriangle className="h-4 w-4 text-amber-700" />
                    <h2 className="text-xs font-semibold text-navy">
                      Candidate Discrepancies ({discrepancies.total} · Research
                      Taxonomy Only)
                    </h2>
                  </div>
                  <div className="divide-y divide-slate-100">
                    {discrepancies.candidates.map((c) => (
                      <div
                        key={c.discrepancy_id}
                        className="p-3.5 text-xs space-y-1"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-mono font-semibold text-navy">
                              {c.discrepancy_id}
                            </span>
                            <StatusBadge
                              tone="planned"
                              label={`${c.discrepancy_type} · ${c.taxonomy_label}`}
                            />
                          </div>
                          <StatusBadge
                            tone="warn"
                            label={c.verification_status}
                          />
                        </div>
                        <p className="text-slate-700">{c.explanation}</p>
                        <div className="text-[11px] text-muted">
                          Docs:{" "}
                          <span className="font-mono">
                            {c.involved_document_ids.join(", ")}
                          </span>{" "}
                          · Action: {c.recommended_review_action}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
