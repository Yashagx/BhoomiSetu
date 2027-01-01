import { SandboxButton } from "./CaseIndex";
import {
  ChevronLeft,
  ChevronRight,
  FolderOpen,
  Grid,
  List,
  Maximize2,
  RotateCcw,
  Search,
  ZoomIn,
  ZoomOut,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { ApiClientError, apiClient, resolveAssetUrl } from "../services/api";
import type {
  CaseRecord,
  DatasetSummary,
  PublicDocument,
} from "../types/dataset";

const LANG_LABELS: Record<string, string> = {
  en: "English",
  ta: "Tamil",
  kn: "Kannada",
  mr: "Marathi",
  te: "Telugu",
  bn: "Bengali",
};

export function DatasetExplorerPage() {
  const [summary, setSummary] = useState<DatasetSummary | null>(null);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [documents, setDocuments] = useState<PublicDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedState, setSelectedState] = useState<string>("");
  const [selectedCase, setSelectedCase] = useState<string>("");
  const [selectedType, setSelectedType] = useState<string>("");
  const [selectedLang, setSelectedLang] = useState<string>("");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState<"id" | "state" | "type">("id");
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");

  const [activeDoc, setActiveDoc] = useState<PublicDocument | null>(null);
  const [zoom, setZoom] = useState<number>(1);
  const [rotation, setRotation] = useState<number>(0);
  const [fitWidth, setFitWidth] = useState(true);
  const [errorKind, setErrorKind] = useState<
    | null
    | "ACCESS_DENIED"
    | "DATASET_NOT_CONFIGURED"
    | "SERVICE_UNAVAILABLE"
    | "UNEXPECTED_ERROR"
  >(null);
  const previewContainerRef = useRef<HTMLDivElement | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    setErrorKind(null);
    try {
      const [sumRes, caseRes, docRes] = await Promise.all([
        apiClient.getDatasetSummary(),
        apiClient.getDatasetCases(),
        apiClient.getDatasetDocuments({ limit: "100" }),
      ]);
      setSummary(sumRes.data);
      setCases(caseRes.data.cases);
      setDocuments(docRes.data.documents);
    } catch (err) {
      setSummary(null);
      setCases([]);
      setDocuments([]);
      if (err instanceof ApiClientError) {
        const st = err.info.status;
        if (st === 401 || st === 403) {
          setErrorKind("ACCESS_DENIED");
          setError("You do not have permission to access this reference dataset. Please sign in or contact your administrator.");
        } else if (st === 503) {
          setErrorKind("DATASET_NOT_CONFIGURED");
          setError("The reference dataset is currently unavailable. Please retry or contact your administrator.");
        } else if (err.info.errorCode === "NETWORK_UNAVAILABLE" || err.info.errorCode === "TIMEOUT") {
          setErrorKind("SERVICE_UNAVAILABLE");
          setError(err.message);
        } else {
          setErrorKind("UNEXPECTED_ERROR");
          setError(err.message || "Unable to load reference dataset.");
        }
      } else {
        setErrorKind("UNEXPECTED_ERROR");
        setError("Unable to load reference dataset.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const docTypes = useMemo(
    () => Array.from(new Set(documents.map((d) => d.document_type))).sort(),
    [documents],
  );
  const languages = useMemo(
    () =>
      Array.from(
        new Set(
          documents.flatMap((d) => [
            d.primary_language,
            ...d.secondary_languages,
          ]),
        ),
      ).sort(),
    [documents],
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return documents.filter((d) => {
      if (selectedState && d.state !== selectedState) return false;
      if (selectedCase && d.case_id !== selectedCase) return false;
      if (selectedType && d.document_type !== selectedType) return false;
      if (
        selectedLang &&
        ![d.primary_language, ...d.secondary_languages].includes(selectedLang)
      ) {
        return false;
      }
      if (
        q &&
        !d.document_id.toLowerCase().includes(q) &&
        !(d.document_title ?? "").toLowerCase().includes(q) &&
        !d.original_filename.toLowerCase().includes(q) &&
        !d.state.toLowerCase().includes(q) &&
        !(d.village ?? "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    }).sort((a, b) => {
      if (sortBy === "state") return a.state.localeCompare(b.state) || a.document_id.localeCompare(b.document_id);
      if (sortBy === "type") return a.document_type.localeCompare(b.document_type) || a.document_id.localeCompare(b.document_id);
      return a.document_id.localeCompare(b.document_id);
    });
  }, [
    documents,
    selectedState,
    selectedCase,
    selectedType,
    selectedLang,
    search,
    sortBy,
  ]);

  const activeCaseDocs = useMemo(() => {
    if (!activeDoc) return [];
    return documents.filter((d) => d.case_id === activeDoc.case_id);
  }, [activeDoc, documents]);

  const openDoc = (doc: PublicDocument) => {
    setActiveDoc(doc);
    setZoom(1);
    setRotation(0);
    setFitWidth(true);
  };

  const stepDoc = (delta: number) => {
    if (!activeDoc || activeCaseDocs.length === 0) return;
    const idx = activeCaseDocs.findIndex(
      (d) => d.document_id === activeDoc.document_id,
    );
    if (idx < 0) return;
    const next =
      activeCaseDocs[
        (idx + delta + activeCaseDocs.length) % activeCaseDocs.length
      ];
    openDoc(next);
  };

  const handleFullscreen = () => {
    if (previewContainerRef.current?.requestFullscreen) {
      void previewContainerRef.current.requestFullscreen();
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl font-semibold text-navy">
              Dataset Explorer
            </h1>
            <StatusBadge tone="planned" label="Synthetic Reference Data" />
            {summary && (
              <StatusBadge tone="ok" label={`v${summary.dataset_version}`} />
            )}
          </div>
          <p className="text-xs text-muted mt-0.5">
            Browse reference land records from multiple states, document
            categories and languages.
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setViewMode("grid")}
            aria-label="Grid view"
            className={`p-2 rounded border text-xs ${
              viewMode === "grid"
                ? "bg-navy text-white border-navy"
                : "bg-white text-slate-600 border-slate-300"
            }`}
          >
            <Grid className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setViewMode("table")}
            aria-label="Table view"
            className={`p-2 rounded border text-xs ${
              viewMode === "table"
                ? "bg-navy text-white border-navy"
                : "bg-white text-slate-600 border-slate-300"
            }`}
          >
            <List className="h-4 w-4" />
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="bg-amber-50 border border-amber-200 rounded-lg p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
        >
          <div>
            <div className="text-xs font-semibold text-amber-900">
              {errorKind === "ACCESS_DENIED"
                ? "ACCESS RESTRICTED"
                : errorKind === "DATASET_NOT_CONFIGURED"
                  ? "DATASET UNAVAILABLE"
                  : errorKind === "SERVICE_UNAVAILABLE"
                    ? "SERVICE UNAVAILABLE"
                    : "UNABLE TO LOAD DATASET"}
            </div>
            <div className="text-xs text-amber-900 mt-0.5">{error}</div>
          </div>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="px-3 py-1.5 text-xs font-medium rounded border border-amber-300 bg-white text-amber-900 hover:bg-amber-100 self-start sm:self-center shrink-0"
          >
            Retry
          </button>
        </div>
      )}

      {summary && (
        <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            ["Approved Documents", `${summary.total_documents}`],
            ["Fictional Cases", `${summary.total_cases}`],
            ["States Represented", `${summary.states.length}`],
            [
              "Verified Integrity",
              `${summary.verified_files} / ${summary.total_documents} (${summary.integrity_status})`,
            ],
          ].map(([k, v]) => (
            <div
              key={k}
              className="bg-white border border-slate-200 rounded-lg p-3.5"
            >
              <div className="text-[11px] font-medium text-muted uppercase tracking-wider">
                {k}
              </div>
              <div className="text-lg font-semibold text-navy mt-1">{v}</div>
            </div>
          ))}
        </section>
      )}

      {/* State Filter Pills (only shown when dataset loaded cleanly) */}
      {!error && (
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => {
            setSelectedState("");
            setSelectedCase("");
          }}
          className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors ${
            !selectedState && !selectedCase
              ? "bg-navy text-white border-navy"
              : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
          }`}
        >
          All States ({documents.length})
        </button>
        {cases.map((c) => {
          const active = selectedState === c.state;
          return (
            <button
              key={c.case_id}
              type="button"
              onClick={() => {
                setSelectedState(active ? "" : c.state);
                setSelectedCase(active ? "" : c.case_id);
              }}
              className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors ${
                active
                  ? "bg-forest text-white border-forest"
                  : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
              }`}
            >
              {c.state} ({c.document_count})
            </button>
          );
        })}
      </div>
      )}

      {summary?.research_mode_enabled && (
        <SandboxButton source={selectedCase} />
      )}
      {/* Search & Secondary Filters (hidden on hard load failure) */}
      {!error && (
      <div className="bg-white border border-slate-200 rounded-lg p-3 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <label className="relative flex items-center">
          <Search
            className="h-4 w-4 text-muted absolute left-2.5"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, title, locality..."
            aria-label="Search documents"
            className="w-full pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-tealbrand"
          />
        </label>
        <select
          value={selectedType}
          onChange={(e) => setSelectedType(e.target.value)}
          aria-label="Filter by document type"
          className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
        >
          <option value="">All Document Types</option>
          {docTypes.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          value={selectedLang}
          onChange={(e) => setSelectedLang(e.target.value)}
          aria-label="Filter by language"
          className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
        >
          <option value="">All Languages</option>
          {languages.map((lg) => (
            <option key={lg} value={lg}>
              {LANG_LABELS[lg] ?? lg} ({lg})
            </option>
          ))}
        </select>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as "id" | "state" | "type")}
          aria-label="Sort documents"
          className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
        >
          <option value="id">Sort: Document ID</option>
          <option value="state">Sort: State</option>
          <option value="type">Sort: Category</option>
        </select>
        <div className="flex items-center justify-between text-xs text-muted px-1">
          <span>
            Showing <strong className="text-navy">{filtered.length}</strong> of{" "}
            {documents.length}
          </span>
          {(selectedState ||
            selectedCase ||
            selectedType ||
            selectedLang ||
            search) && (
            <button
              type="button"
              onClick={() => {
                setSelectedState("");
                setSelectedCase("");
                setSelectedType("");
                setSelectedLang("");
                setSearch("");
              }}
              className="text-tealbrand hover:underline font-medium"
            >
              Reset
            </button>
          )}
        </div>
      </div>
      )}

      {/* Main Content + Optional Split Viewer */}
      <div
        className={
          activeDoc ? "grid grid-cols-1 xl:grid-cols-12 gap-4 items-start" : ""
        }
      >
        <div className={activeDoc ? "xl:col-span-5" : ""}>
          {loading ? (
            <div className="bg-white border border-slate-200 rounded-lg p-8 text-sm text-muted text-center">
              Loading approved reference records...
            </div>
          ) : error ? null : documents.length === 0 ? (
            <div className="bg-white border border-dashed border-slate-300 rounded-lg p-8 text-center">
              <FolderOpen className="h-6 w-6 text-muted mx-auto mb-2" />
              <div className="text-sm font-medium text-navy">
                No reference documents available
              </div>
              <div className="text-xs text-muted mt-1">
                No approved documents are currently registered in this dataset.
              </div>
            </div>
          ) : filtered.length === 0 ? (
            <div className="bg-white border border-dashed border-slate-300 rounded-lg p-8 text-center">
              <FolderOpen className="h-6 w-6 text-muted mx-auto mb-2" />
              <div className="text-sm font-medium text-navy">
                No documents match your current filters
              </div>
              <div className="text-xs text-muted mt-1">
                Adjust search or filter criteria.
              </div>
            </div>
          ) : viewMode === "grid" ? (
            <div
              className={`grid gap-3 ${
                activeDoc
                  ? "grid-cols-1 sm:grid-cols-2 xl:grid-cols-1"
                  : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
              }`}
            >
              {filtered.map((doc) => {
                const isActive = activeDoc?.document_id === doc.document_id;
                return (
                  <button
                    key={doc.document_id}
                    type="button"
                    onClick={() => openDoc(doc)}
                    className={`text-left bg-white rounded-lg border overflow-hidden transition-shadow hover:shadow-md ${
                      isActive
                        ? "border-navy ring-2 ring-navy/20"
                        : "border-slate-200"
                    }`}
                  >
                    <div className="aspect-[4/3] bg-slate-100 overflow-hidden flex items-center justify-center">
                      <img
                        src={resolveAssetUrl(doc.thumbnail_url)}
                        alt={`${doc.document_title ?? doc.original_filename} thumbnail`}
                        loading="lazy"
                        className="w-full h-full object-cover object-top"
                      />
                    </div>
                    <div className="p-3 space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-mono font-semibold text-navy">
                          {doc.document_id}
                        </span>
                        <StatusBadge tone="ok" label="Verified SHA" />
                      </div>
                      <div className="text-xs font-medium text-ink line-clamp-1">
                        {doc.document_title ?? doc.original_filename}
                      </div>
                      <div className="flex flex-wrap gap-1 text-[10px] text-muted">
                        <span>{doc.state}</span>
                        <span>·</span>
                        <span>{doc.document_type}</span>
                        <span>·</span>
                        <span>
                          {[
                            doc.primary_language,
                            ...doc.secondary_languages,
                          ].join("+")}
                        </span>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 text-[11px] uppercase text-muted border-b border-slate-200">
                    <tr>
                      <th className="px-3.5 py-2.5">Doc ID</th>
                      <th className="px-3.5 py-2.5">State</th>
                      <th className="px-3.5 py-2.5">Title</th>
                      <th className="px-3.5 py-2.5">Type</th>
                      <th className="px-3.5 py-2.5">Lang</th>
                      <th className="px-3.5 py-2.5">Case</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filtered.map((doc) => (
                      <tr
                        key={doc.document_id}
                        onClick={() => openDoc(doc)}
                        className={`cursor-pointer hover:bg-slate-50 ${
                          activeDoc?.document_id === doc.document_id
                            ? "bg-sky-50"
                            : ""
                        }`}
                      >
                        <td className="px-3.5 py-2.5 font-mono font-semibold text-navy whitespace-nowrap">
                          {doc.document_id}
                        </td>
                        <td className="px-3.5 py-2.5 whitespace-nowrap">
                          {doc.state}
                        </td>
                        <td className="px-3.5 py-2.5">
                          {doc.document_title ?? doc.original_filename}
                        </td>
                        <td className="px-3.5 py-2.5 whitespace-nowrap">
                          {doc.document_type}
                        </td>
                        <td className="px-3.5 py-2.5 whitespace-nowrap">
                          {[
                            doc.primary_language,
                            ...doc.secondary_languages,
                          ].join(", ")}
                        </td>
                        <td className="px-3.5 py-2.5 font-mono whitespace-nowrap">
                          {doc.case_id}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Document Inspection Split Panel */}
        {activeDoc && (
          <section className="xl:col-span-7 bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 bg-slate-50">
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono text-xs font-semibold text-navy">
                    {activeDoc.document_id}
                  </span>
                  <StatusBadge tone="planned" label={activeDoc.case_id} />
                  <StatusBadge tone="ok" label="Immutable Original" />
                </div>
                <div className="text-sm font-medium text-ink truncate mt-0.5">
                  {activeDoc.document_title ?? activeDoc.original_filename}
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => stepDoc(-1)}
                  aria-label="Previous document in case"
                  className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => stepDoc(1)}
                  aria-label="Next document in case"
                  className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setActiveDoc(null)}
                  aria-label="Close document viewer"
                  className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100 ml-1"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            {/* Zoom Toolbar */}
            <div className="px-4 py-2 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => {
                    setFitWidth(false);
                    setZoom((z) =>
                      Math.max(0.5, Number((z - 0.25).toFixed(2))),
                    );
                  }}
                  aria-label="Zoom out"
                  className="p-1.5 rounded border border-slate-300 hover:bg-slate-50"
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </button>
                <span className="font-mono text-[11px] w-12 text-center">
                  {fitWidth ? "Fit" : `${Math.round(zoom * 100)}%`}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setFitWidth(false);
                    setZoom((z) => Math.min(3, Number((z + 0.25).toFixed(2))));
                  }}
                  aria-label="Zoom in"
                  className="p-1.5 rounded border border-slate-300 hover:bg-slate-50"
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setRotation((r) => (r + 90) % 360)}
                  className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                >
                  Rotate {rotation > 0 ? `(${rotation}°)` : ""}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setFitWidth(false);
                    setZoom(1);
                    setRotation(0);
                  }}
                  className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50 inline-flex items-center gap-1"
                >
                  <RotateCcw className="h-3 w-3" /> Reset
                </button>
                <button
                  type="button"
                  onClick={() => setFitWidth(true)}
                  className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                >
                  Fit Width
                </button>
              </div>
              <button
                type="button"
                onClick={handleFullscreen}
                className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50 inline-flex items-center gap-1"
              >
                <Maximize2 className="h-3 w-3" /> Fullscreen
              </button>
            </div>

            <div
              ref={previewContainerRef}
              className="bg-slate-100 max-h-[520px] overflow-auto p-3 flex justify-center items-start"
            >
              <img
                src={resolveAssetUrl(activeDoc.preview_url)}
                alt={`${activeDoc.document_title ?? activeDoc.original_filename} preview`}
                style={
                  fitWidth
                    ? { width: "100%", height: "auto", transform: rotation ? `rotate(${rotation}deg)` : undefined }
                    : { width: `${zoom * 100}%`, maxWidth: "none", transform: rotation ? `rotate(${rotation}deg)` : undefined }
                }
                className="rounded shadow-sm bg-white"
              />
            </div>

            {/* Metadata Footer */}
            <dl className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs border-t border-slate-200 bg-white">
              <div>
                <dt className="text-muted text-[10px] uppercase">
                  Jurisdiction
                </dt>
                <dd className="font-medium text-ink">
                  {activeDoc.jurisdiction ?? activeDoc.state}
                </dd>
              </div>
              <div>
                <dt className="text-muted text-[10px] uppercase">
                  Languages / Scripts
                </dt>
                <dd className="font-medium text-ink">
                  {[
                    activeDoc.primary_language,
                    ...activeDoc.secondary_languages,
                  ]
                    .map((l) => LANG_LABELS[l] ?? l)
                    .join(", ")}{" "}
                  ({activeDoc.script.join(", ")})
                </dd>
              </div>
              <div>
                <dt className="text-muted text-[10px] uppercase">
                  Dimensions / Size
                </dt>
                <dd className="font-medium text-ink">
                  {activeDoc.image_width}×{activeDoc.image_height}px ·{" "}
                  {(activeDoc.file_size_bytes / (1024 * 1024)).toFixed(2)} MB
                </dd>
              </div>
              <div>
                <dt className="text-muted text-[10px] uppercase">
                  SHA-256 Prefix
                </dt>
                <dd className="font-mono text-[11px] text-navy break-all">
                  {activeDoc.checksum_sha256.slice(0, 24)}…
                </dd>
              </div>
            </dl>
          </section>
        )}
      </div>
    </div>
  );
}
