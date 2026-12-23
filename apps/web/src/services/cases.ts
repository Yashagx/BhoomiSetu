import { useEffect, useState } from "react";
import { fetchJson } from "./api";

export const base = "/api/v1/cases";
export const types = [
  "land_acquisition",
  "land_record_verification",
  "property_due_diligence",
  "ownership_claim_review",
  "survey_boundary_review",
  "infrastructure_project_investigation",
  "other",
];
export const priorities = ["LOW", "MEDIUM", "HIGH", "URGENT"];
export const categories = [
  "ownership_record",
  "sale_deed",
  "mutation_record",
  "survey_record",
  "encumbrance_certificate",
  "tax_receipt",
  "property_card",
  "patta",
  "khatian",
  "pahani",
  "pattadar_passbook",
  "court_or_dispute_record",
  "government_notice",
  "supporting_document",
  "unknown",
  "other",
];
export const label = (s: string) =>
  s.charAt(0).toUpperCase() + s.slice(1).replaceAll("_", " ").toLowerCase();
export const date = (s: string) =>
  new Date(s).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
export interface Case {
  id: string;
  case_number: string;
  title: string;
  description: string;
  priority: string;
  investigation_type: string;
  state: string;
  district: string;
  village: string;
  taluk_or_tehsil: string;
  country: string;
  jurisdiction: string;
  status: string;
  created_at: string;
  version: number;
  document_count: number;
  is_synthetic_sandbox: boolean;
  archive_reason: string;
  source_dataset_version: string;
  source_dataset_case_id: string;
}
export interface Summary {
  case: Case;
  parcels: {
    id: string;
    parcel_reference: string;
    survey_number: string;
    patta_khatian_reference: string;
  }[];
  readiness: {
    readiness_percent: number;
    completed_count: number;
    total_count: number;
    items: { key: string; label: string; completed: boolean }[];
    recommended_next_action: string;
    missing_categories: string[];
    open_request_ids: string[];
  };
  notes_count: number;
  documents_count: number;
}
export interface Version {
  id: string;
  document_id: string;
  integrity_status: string;
  verified_at: string | null;
  replacement_reason: string | null;
  version_number: number;
  checksum_sha256: string;
  mime_type: string;
  file_size_bytes: number;
  page_count: number;
  created_at: string;
  preprocessing_metadata: {
    filename?: string;
    source_dataset_document_id?: string;
    image_width?: number;
    image_height?: number;
  };
}
export interface DocumentRecord {
  current_version_number: number;
  investigation_case_id: string;
  archived_at: string | null;
  archive_reason: string | null;
  group_name: string | null;
  review_status: string;
  revision: number;
  primary_language: string | null;
  id: string;
  original_filename: string;
  document_type: string;
  processing_status: string;
  latest_version: Version;
}
export const send = async <T = unknown>(
  path: string,
  payload: object,
  method = "POST",
) =>
  (
    await fetchJson<T>(
      path,
      payload instanceof FormData
        ? { method, body: payload }
        : {
            method,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          },
    )
  ).data;

export function useData<T>(path: string, revision = 0) {
  const [result, set] = useState<{ path: string; data?: T; error?: string }>({
    path: "",
  });
  const [retry, reload] = useState(0);
  useEffect(() => {
    let current = true;
    set({ path });
    fetchJson<T>(path)
      .then((r) => {
        if (current) set({ path, data: r.data });
      })
      .catch((e) => {
        if (current) set({ path, error: e.message });
      });
    return () => {
      current = false;
    };
  }, [path, revision, retry]);
  return {
    data: result.path === path ? result.data : undefined,
    error: result.path === path ? result.error : undefined,
    retry: () => reload(retry + 1),
  };
}

export function useGuard(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const unload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    const click = (e: MouseEvent) => {
      if (
        (e.target as Element).closest("a") &&
        !confirm("Discard unsaved changes?")
      ) {
        e.stopPropagation();
        e.preventDefault();
      }
    };
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", click, true);
    return () => {
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", click, true);
    };
  }, [dirty]);
}
