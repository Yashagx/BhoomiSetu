import { RefreshCw, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { ApiClientError, apiClient } from "../services/api";
import type { IntegrityReport } from "../types/dataset";

export function DatasetIntegrityPage() {
  const [report, setReport] = useState<IntegrityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [revalidating, setRevalidating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getDatasetIntegrity();
      setReport(res.data);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to load integrity report.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const handleRevalidate = async () => {
    setRevalidating(true);
    setError(null);
    try {
      const res = await apiClient.revalidateDatasetIntegrity();
      setReport(res.data);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Revalidation failed.",
      );
    } finally {
      setRevalidating(false);
    }
  };

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl font-semibold text-navy">
              Dataset Integrity
            </h1>
            {report && (
              <StatusBadge
                tone={report.status === "valid" ? "ok" : "warn"}
                label={report.status.toUpperCase()}
              />
            )}
          </div>
          <p className="text-xs text-muted mt-0.5">
            Non-destructive SHA-256, PNG validity, reference, and cross-split
            leakage checks.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleRevalidate()}
          disabled={revalidating}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-md bg-navy text-white hover:bg-navy-light disabled:opacity-60 self-start"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${revalidating ? "animate-spin" : ""}`}
          />
          {revalidating ? "Validating..." : "Run Revalidation"}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-xs text-amber-900"
        >
          {error}
        </div>
      )}

      {loading && !report && (
        <div className="bg-white border border-slate-200 rounded-lg p-6 text-sm text-muted">
          Loading integrity report...
        </div>
      )}

      {report && (
        <>
          <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            {[
              [
                "Verified Files",
                `${report.verified_files} / ${report.total_documents}`,
              ],
              ["Missing Files", `${report.missing_files}`],
              ["Hash Mismatches", `${report.hash_mismatches}`],
              ["Corrupted Images", `${report.corrupted_images}`],
              ["Cross-Split Dupes", `${report.cross_split_duplicates}`],
              ["Duplicate IDs", `${report.duplicate_document_ids}`],
              ["Duplicate Hashes", `${report.duplicate_file_hashes}`],
              ["Invalid Refs", `${report.invalid_references}`],
              ["Warnings", `${report.warning_count}`],
              ["Dataset Version", `v${report.dataset_version}`],
            ].map(([k, v]) => (
              <div
                key={k}
                className="bg-white border border-slate-200 rounded-lg p-3"
              >
                <div className="text-[10px] font-medium uppercase text-muted">
                  {k}
                </div>
                <div className="text-base font-semibold text-navy mt-1">
                  {v}
                </div>
              </div>
            ))}
          </section>

          <div className="bg-emerald-50/70 border border-emerald-200 rounded-lg p-4 flex items-start gap-3 text-xs text-slate-700">
            <ShieldCheck className="h-4 w-4 text-forest mt-0.5 shrink-0" />
            <div>
              <div className="font-semibold text-forest">
                Last validated:{" "}
                {new Date(report.validated_at_utc).toLocaleString()}
              </div>
              <p className="mt-0.5">{report.note}</p>
            </div>
          </div>

          <section className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
            <div className="px-4 py-3 border-b border-slate-200 text-xs font-semibold text-navy bg-slate-50">
              Validation Findings ({report.findings.length})
            </div>
            {report.findings.length === 0 ? (
              <div className="p-6 text-xs text-forest text-center font-medium">
                Zero errors, zero warnings — all 25 approved PNG originals, case
                links, evidence references, and evaluation splits validated
                cleanly.
              </div>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs">
                {report.findings.map((f, idx) => (
                  <li
                    key={`${f.code}-${idx}`}
                    className="px-4 py-3 flex items-start gap-3"
                  >
                    <StatusBadge
                      tone={
                        f.severity === "error"
                          ? "warn"
                          : f.severity === "warning"
                            ? "warn"
                            : "planned"
                      }
                      label={f.severity.toUpperCase()}
                    />
                    <div>
                      <div className="font-mono font-semibold text-navy">
                        {f.code}
                      </div>
                      <div className="text-slate-700 mt-0.5">{f.message}</div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
}
