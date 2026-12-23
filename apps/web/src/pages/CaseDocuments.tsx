import { Link } from "react-router-dom";
import { UploadQueue } from "./UploadQueue";
import { useState, useEffect } from "react";
import { FileCheck2, ScanText } from "lucide-react";
import { getCaseOCRStatus, triggerCaseBatchOCR, type CaseOCRStatus } from "../services/ocr";
import {
  categories,
  type DocumentRecord,
  type Version,
  label,
  date,
  useData,
} from "../services/cases";
import { getApiBaseUrl } from "../services/api";
import { Pending } from "./CaseIndex";

interface Props {
  onCount?: (n: number) => void;
  path: string;
  locked: boolean;
  dirty: (v: boolean) => void;
  run: (suffix: string, body: FormData, notice: string) => Promise<void>;
}
function Upload({
  run,
  dirty,
  suffix = "",
}: {
  run: Props["run"];
  dirty: Props["dirty"];
  suffix?: string;
}) {
  return (
    <form
      className="flex flex-wrap gap-3 items-end"
      onSubmit={(e) => {
        e.preventDefault();
        void run(
          "/documents" + suffix,
          new FormData(e.currentTarget),
          "Upload validated and saved.",
        );
      }}
    >
      {!suffix && (
        <label>
          Document category
          <select name="document_type">
            {categories.map((v) => (
              <option key={v} value={v}>
                {label(v)}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="flex-1 basis-52">
        {suffix ? "Replacement file" : "Select file"}
        <input
          required
          name="file"
          type="file"
          accept=".png,.jpg,.jpeg,.pdf"
          onChange={(e) => dirty(!!e.target.files?.length)}
        />
      </label>
      {suffix && (
        <label>
          Reason for replacement
          <input name="reason" required maxLength={500} />
        </label>
      )}
      <button className="btn primary">
        {suffix ? "Upload new version" : "Upload document"}
      </button>
    </form>
  );
}

function Versions({ path }: { path: string }) {
  const result = useData<Version[]>(path + "/versions");
  const [current, set] = useState<Version>();
  const [page, turn] = useState(1);
  const [broken, fail] = useState(false);
  if (!result.data) return <Pending {...result} />;
  return (
    <div className="space-y-3">
      <h2>Version history</h2>
      {result.data.map((v) => (
        <div className="spread" key={v.version_number}>
          <span>
            v{v.version_number} · {v.preprocessing_metadata.filename} ·{" "}
            {date(v.created_at)} · {v.file_size_bytes} bytes
          </span>
          <button
            className="btn"
            onClick={() => {
              set(v);
              turn(1);
              fail(false);
            }}
          >
            Preview v{v.version_number}
          </button>
        </div>
      ))}
      {current && (
        <>
          <div className="spread">
            <b>
              Version {current.version_number} · Page {page} of{" "}
              {current.page_count}
            </b>
            <div>
              <button
                className="btn"
                disabled={page <= 1}
                onClick={() => turn(page - 1)}
              >
                Previous
              </button>{" "}
              <button
                className="btn"
                disabled={page >= current.page_count}
                onClick={() => turn(page + 1)}
              >
                Next
              </button>
            </div>
          </div>
          {broken ? (
            <p role="alert">
              Preview unavailable. Check the stored file and checksum.
            </p>
          ) : (
            <img
              className="max-h-[65vh] mx-auto"
              key={current.id + ":" + page}
              alt="Document preview"
              onError={() => fail(true)}
              src={
                getApiBaseUrl() +
                path +
                "/preview?version_number=" +
                current.version_number +
                "&page=" +
                page
              }
            />
          )}
        </>
      )}
    </div>
  );
}
export function CaseDocuments({ path, locked, run, dirty, onCount }: Props) {
  const result = useData<DocumentRecord[]>(path + "/documents");
  useEffect(() => {
    if (result.data)
      onCount?.(result.data.filter((d) => !d.archived_at).length);
  }, [result.data, onCount]);
  const [active, select] = useState("");
  const caseId = path.split("/").pop() ?? "";
  const [ocrSummary, setOcrSummary] = useState<CaseOCRStatus | null>(null);
  const [ocrBusy, setOcrBusy] = useState(false);
  const [ocrMsg, setOcrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!caseId) return;
    void getCaseOCRStatus(caseId).then(setOcrSummary).catch(() => null);
  }, [caseId, result.data]);

  const handleBatchOCR = async () => {
    if (!caseId) return;
    setOcrBusy(true);
    setOcrMsg(null);
    try {
      const res = await triggerCaseBatchOCR(caseId, {
        languages: ocrSummary?.recommended_languages,
        preprocessing_profile: "standard",
      });
      setOcrMsg(`Batch OCR queued: ${res.started} started, ${res.cached_or_active} cached/active, ${res.failed} failed.`);
      const updated = await getCaseOCRStatus(caseId);
      setOcrSummary(updated);
    } catch (e) {
      setOcrMsg(e instanceof Error ? e.message : "Batch OCR request failed.");
    } finally {
      setOcrBusy(false);
    }
  };

  return (
    <>
      <div className="spread flex-wrap gap-2">
        <div className="flex flex-wrap gap-2 items-center">
          <Link
            to={"/documents?case_id=" + caseId}
            className="btn"
          >
            Open Document Library
          </Link>
          {!locked && (
            <button
              type="button"
              disabled={ocrBusy || !result.data?.length}
              onClick={() => void handleBatchOCR()}
              className="btn primary inline-flex items-center gap-1.5"
            >
              <ScanText size={16} /> Process All Eligible Documents
            </button>
          )}
        </div>
        <span className="text-xs text-slate-600">
          {ocrSummary
            ? `OCR: ${ocrSummary.completed}/${ocrSummary.total_eligible} done · ${ocrSummary.processing} active · ${ocrSummary.failed} failed`
            : "Inspect versions, compare records and verify integrity"}
        </span>
      </div>
      {ocrMsg && <p className="text-xs text-teal-800 bg-teal-50 border border-teal-200 rounded px-3 py-2">{ocrMsg}</p>}
      {!locked && <UploadQueue path={path} dirty={dirty} done={result.retry} />}
      {!locked && (
        <details className="panel space-y-2">
          <summary className="cursor-pointer">Single file upload</summary>
          <Upload run={run} dirty={dirty} />
          <p className="text-xs">
            PNG, JPEG or PDF · Default limits of 15 MB per file and 25 documents
            per case
          </p>
        </details>
      )}
      {!result.data ? (
        <Pending {...result} />
      ) : !result.data.length ? (
        <p>No documents collected yet.</p>
      ) : (
        result.data.map((doc) => {
          const v = doc.latest_version;
          const meta = v.preprocessing_metadata;
          return (
            <article key={doc.id} className="panel space-y-3">
              <div className="spread">
                <div>
                  <h2>{doc.original_filename}</h2>
                  <p>
                    {label(doc.document_type)} · {v.mime_type} ·{" "}
                    {v.file_size_bytes.toLocaleString("en-IN")} bytes ·{" "}
                    {meta.image_width
                      ? meta.image_width + " × " + meta.image_height + " px"
                      : v.page_count + " pages"}{" "}
                    · v{v.version_number} {meta.source_dataset_document_id}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Link
                    className="btn"
                    to={
                      "/cases/" +
                      doc.investigation_case_id +
                      "/review?doc=" +
                      doc.id
                    }
                  >
                    Inspect
                  </Link>
                  <Link
                    className="btn inline-flex items-center gap-1"
                    to={
                      "/cases/" +
                      doc.investigation_case_id +
                      "/documents/" +
                      doc.id +
                      "/ocr"
                    }
                  >
                    <ScanText size={14} /> OCR Viewer
                  </Link>
                </div>
                {doc.archived_at && <b>Archived</b>}
                <span className="tag">
                  <FileCheck2 size={16} />
                  {label(doc.processing_status)}
                </span>
              </div>
              <p className="text-xs text-slate-500 break-all font-mono">
                SHA-256 · {v.checksum_sha256}
              </p>
              <button
                className="btn"
                aria-expanded={active === doc.id}
                onClick={() => select(active === doc.id ? "" : doc.id)}
              >
                Preview &amp; versions
              </button>
              {active === doc.id && (
                <>
                  <Versions path={path + "/documents/" + doc.id} />
                  {!locked && !doc.archived_at && (
                    <Upload
                      run={run}
                      dirty={dirty}
                      suffix={"/" + doc.id + "/versions"}
                    />
                  )}
                </>
              )}
            </article>
          );
        })
      )}
    </>
  );
}
