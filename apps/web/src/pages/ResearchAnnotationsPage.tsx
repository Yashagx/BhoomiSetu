import { useEffect, useState } from "react";
import { ClipboardCheck, Download, Eye, EyeOff, Lock, Save, ShieldCheck } from "lucide-react";
import {
  getAssistedSuggestions,
  getGtExportUrl,
  getResearchAnnotationSummary,
  listGtVersions,
  listResearchAnnotationDocs,
  listResearchComparisons,
  runResearchQualityAudit,
  saveResearchAnnotationDoc,
  type ComparisonPair,
  type GroundTruthReleaseItem,
  type ResearchAnnotationRecord,
  type ResearchAnnotationSummary,
} from "../services/annotations";

type Tab = "dashboard" | "annotate" | "comparisons" | "quality" | "releases";

export function ResearchAnnotationsPage() {
  const [tab, setTab] = useState<Tab>("dashboard");
  const [summary, setSummary] = useState<ResearchAnnotationSummary | null>(null);
  const [docs, setDocs] = useState<ResearchAnnotationRecord[]>([]);
  const [selected, setSelected] = useState<ResearchAnnotationRecord | null>(null);
  const [assistedMode, setAssistedMode] = useState(false);
  const [suggestionText, setSuggestionText] = useState<string | null>(null);
  const [docType, setDocType] = useState("");
  const [transcription, setTranscription] = useState("");
  const [notes, setNotes] = useState("");
  const [pairs, setPairs] = useState<ComparisonPair[]>([]);
  const [releases, setReleases] = useState<GroundTruthReleaseItem[]>([]);
  const [quality, setQuality] = useState<{ documents_checked: number; errors: number; warnings: number; informational: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    setError(null);
    try {
      const [sum, docList, cmpList, relList] = await Promise.all([
        getResearchAnnotationSummary(),
        listResearchAnnotationDocs(!assistedMode),
        listResearchComparisons(),
        listGtVersions(),
      ]);
      setSummary(sum);
      setDocs(docList);
      setPairs(cmpList);
      setReleases(relList);
      if (!selected && docList[0]) {
        selectDoc(docList[0]);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load annotation workspace.");
    }
  };

  useEffect(() => {
    void loadAll();
  }, [assistedMode]);

  const selectDoc = (d: ResearchAnnotationRecord) => {
    setSelected(d);
    setDocType(d.classification_data?.document_type ?? "");
    setTranscription(d.ocr_transcription ?? "");
    setNotes(d.notes ?? "");
    setSuggestionText(null);
  };

  const handleLoadSuggestion = async () => {
    if (!selected) return;
    setError(null);
    try {
      const res = await getAssistedSuggestions(selected.document_id);
      setSuggestionText(res.available ? res.ocr_preview ?? "" : "No precomputed OCR available.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load suggestions.");
    }
  };

  const handleSave = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await saveResearchAnnotationDoc(selected.document_id, {
        expected_revision: selected.revision,
        annotation_mode: assistedMode ? "ASSISTED_DRAFT" : "INDEPENDENT_MANUAL",
        assistance_exposed: assistedMode,
        status: assistedMode ? "HUMAN_REVIEWED_ASSISTED" : "DRAFT",
        classification_data: { document_type: docType },
        ocr_transcription: transcription,
        notes,
      });
      selectDoc(updated);
      setNotice(`Saved draft for ${updated.neutral_ref} (rev ${updated.revision}, provenance: ${updated.provenance_origin}).`);
      await loadAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleQuality = async () => {
    setError(null);
    try {
      setQuality(await runResearchQualityAudit());
      setTab("quality");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Quality audit failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold text-[#102A43]">
            <ClipboardCheck className="h-6 w-6 text-[#166534]" />
            Ground Truth &amp; Validation Centre
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Review reference documents, validate extracted information and manage verified evaluation datasets.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {([
            ["dashboard", "Overview"],
            ["annotate", "Annotate"],
            ["comparisons", "Comparisons"],
            ["quality", "Quality"],
            ["releases", "Releases"],
          ] as Array<[Tab, string]>).map(([t, label]) => (
            <button key={t} type="button" onClick={() => setTab(t)} className={`rounded px-3 py-1.5 text-xs font-medium ${tab === t ? "bg-[#102A43] text-white" : "bg-white border border-slate-300 text-slate-700"}`}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>}
      {notice && <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</div>}

      <div className="rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-700 space-y-1.5">
        <div>
          Reference data is prepared from synthetic land records. Only reviewed and approved annotations are included in verified evaluation releases.
        </div>
        <details className="text-[11px] text-slate-500">
          <summary className="cursor-pointer font-medium text-slate-600">Technical Details</summary>
          <div className="mt-1">
            Internal partition: <code>exposed_development_diagnostic</code>. Unreviewed machine drafts are never counted as verified reference annotations.
          </div>
        </details>
      </div>

      {tab === "dashboard" && summary && (() => {
        const reviewedPct = summary.total_documents > 0
          ? Math.round((summary.human_verified_count / summary.total_documents) * 100)
          : 0;
        const byState = docs.reduce<Record<string, number>>((acc, d) => {
          acc[d.state] = (acc[d.state] ?? 0) + 1;
          return acc;
        }, {});
        return (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Reference Documents", val: summary.total_documents },
              { label: "Reference Cases", val: summary.total_cases },
              { label: "Reviewed Documents", val: summary.human_verified_count },
              { label: "Assisted Reviews", val: summary.assisted_reviewed_count },
              { label: "Comparisons Completed", val: `${summary.comparison_pairs_annotated}/${summary.comparison_pairs_total}` },
              { label: "Published Releases", val: summary.frozen_releases },
            ].map((c) => (
              <div key={c.label} className="rounded-lg border border-slate-200 bg-white p-3.5">
                <div className="text-[11px] font-medium uppercase text-slate-500">{c.label}</div>
                <div className="mt-1 text-2xl font-semibold text-[#102A43]">{c.val}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[#102A43]">Validation Progress</span>
                <span className="font-mono text-slate-600">{summary.human_verified_count} / {summary.total_documents} ({reviewedPct}%)</span>
              </div>
              <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div className="h-full bg-[#166534] transition-all" style={{ width: `${reviewedPct}%` }} />
              </div>
              <div className="text-[11px] text-slate-500">
                {summary.total_documents === 0
                  ? "Reference scaffolds will appear once the reference dataset is initialized."
                  : summary.human_verified_count === 0
                    ? "Pending initial human review. Published releases remain locked until verified records exist."
                    : "Verified records are eligible for inclusion in a published evaluation release."}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-2">
              <div className="text-xs font-semibold text-[#102A43]">State-wise Reference Distribution</div>
              {Object.keys(byState).length === 0 ? (
                <div className="text-xs text-slate-500">No reference documents loaded yet.</div>
              ) : (
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
                  {Object.entries(byState).sort().map(([st, cnt]) => (
                    <div key={st} className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5 border border-slate-100">
                      <span className="text-slate-700 truncate">{st}</span>
                      <strong className="text-[#102A43]">{cnt}</strong>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => setTab("annotate")} className="rounded-md bg-[#166534] px-3.5 py-2 text-sm font-medium text-white">Start / Continue Annotation</button>
            <button type="button" onClick={() => void handleQuality()} className="rounded-md border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700">Validate Dataset</button>
          </div>
        </div>
        );
      })()}

      {tab === "annotate" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <div className="mb-2 flex items-center justify-between text-xs">
              <strong className="text-[#102A43]">Scaffolds ({docs.length})</strong>
              <button type="button" onClick={() => setAssistedMode(!assistedMode)} className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-[11px]">
                {assistedMode ? <><Eye className="h-3 w-3" /> Assisted</> : <><EyeOff className="h-3 w-3" /> Blind</>}
              </button>
            </div>
            <div className="max-h-96 space-y-1 overflow-auto text-xs">
              {docs.map((d) => (
                <button key={d.id} type="button" onClick={() => selectDoc(d)} className={`flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left ${selected?.id === d.id ? "bg-emerald-50 font-semibold text-[#166534]" : "hover:bg-slate-50"}`}>
                  <span>{d.neutral_ref} ({d.state})</span>
                  <span className="text-[10px] text-slate-500">{d.status}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4 text-xs lg:col-span-2">
            {!selected ? (
              <p className="text-slate-500">Select a document scaffold.</p>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <strong className="text-sm text-[#102A43]">{selected.neutral_ref}</strong>
                    <span className="ml-2 text-slate-500">rev {selected.revision} · {selected.status} · {selected.provenance_origin}</span>
                  </div>
                  {assistedMode && (
                    <button type="button" onClick={() => void handleLoadSuggestion()} className="rounded border border-amber-300 bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-900">
                      Load Machine Draft Suggestion
                    </button>
                  )}
                </div>
                {suggestionText !== null && (
                  <pre className="max-h-32 overflow-auto rounded border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-900">{suggestionText}</pre>
                )}
                <label className="block">
                  <span className="font-semibold text-slate-700">Document Classification</span>
                  <input value={docType} onChange={(e) => setDocType(e.target.value)} placeholder="e.g., ownership_record, sale_deed, unknown" className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5" />
                </label>
                <label className="block">
                  <span className="font-semibold text-slate-700">Manual Reference OCR Transcription</span>
                  <textarea value={transcription} onChange={(e) => setTranscription(e.target.value)} rows={4} placeholder="Enter original-script text directly from the source image..." className="mt-1 w-full rounded border border-slate-300 p-2" />
                </label>
                <label className="block">
                  <span className="font-semibold text-slate-700">Notes</span>
                  <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} className="mt-1 w-full rounded border border-slate-300 p-2" />
                </label>
                <button type="button" disabled={busy || selected.status === "FROZEN"} onClick={() => void handleSave()} className="inline-flex items-center gap-1.5 rounded bg-[#166534] px-3 py-1.5 font-medium text-white disabled:opacity-50">
                  <Save className="h-3.5 w-3.5" /> Save Draft
                </button>
              </>
            )}
          </div>
        </div>
      )}

      {tab === "comparisons" && (
        <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
          <h2 className="mb-2 text-sm font-semibold text-[#102A43]">Cross-Document Comparison Index ({pairs.length} unordered pairs)</h2>
          <div className="max-h-96 divide-y divide-slate-100 overflow-auto">
            {pairs.map((p) => (
              <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span><strong>{p.state}</strong>: {p.doc_a_id} ↔ {p.doc_b_id}</span>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium">{p.label}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "quality" && (
        <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-[#102A43]"><ShieldCheck className="h-4 w-4 text-[#166534]" /> Annotation Quality Audit</h2>
            <button type="button" onClick={() => void handleQuality()} className="rounded bg-[#102A43] px-3 py-1 text-white">Run Audit</button>
          </div>
          {quality && (
            <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded bg-slate-50 p-3">Checked: <strong>{quality.documents_checked}</strong></div>
              <div className="rounded bg-rose-50 p-3 text-rose-800">Errors: <strong>{quality.errors}</strong></div>
              <div className="rounded bg-amber-50 p-3 text-amber-800">Warnings: <strong>{quality.warnings}</strong></div>
              <div className="rounded bg-sky-50 p-3 text-sky-800">Info: <strong>{quality.informational}</strong></div>
            </div>
          )}
        </div>
      )}

      {tab === "releases" && (
        <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs">
          <h2 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-[#102A43]"><Lock className="h-4 w-4 text-[#166534]" /> Published Reference Releases ({releases.length})</h2>
          {releases.length === 0 ? (
            <p className="text-slate-500">No published reference releases yet. Complete human-reviewed annotations before publishing a release.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {releases.map((rel) => (
                <div key={rel.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div>
                    <strong className="text-[#102A43]">{rel.version_tag}</strong>
                    <span className="ml-2 text-slate-500">docs={rel.included_documents} · indep={rel.independent_count} · assisted={rel.assisted_count} · SHA-256={rel.checksum_sha256.slice(0, 12)}…</span>
                  </div>
                  <a href={getGtExportUrl(rel.version_tag)} className="inline-flex items-center gap-1 font-medium text-[#166534] hover:underline">
                    <Download className="h-3.5 w-3.5" /> Export
                  </a>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
