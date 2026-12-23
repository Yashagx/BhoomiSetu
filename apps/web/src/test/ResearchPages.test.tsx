import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";

const mockDocs = [
  {
    document_id: "DOC-TN-001",
    dataset_version: "1.0.0",
    case_id: "CASE-TN-001",
    original_filename: "Patta.png",
    state: "Tamil Nadu",
    district: "Chengalpattu",
    taluk_or_tehsil: "Tambaram",
    village: "Perungalathur",
    jurisdiction: "Perungalathur, TN",
    document_type: "ownership_record",
    document_subtype: "Patta Chitta",
    document_title: "Patta Chitta - Land Ownership Record",
    issuing_authority: null,
    issue_date: null,
    primary_language: "ta",
    secondary_languages: ["en"],
    script: ["Tamil", "Latin"],
    file_format: "png",
    mime_type: "image/png",
    file_size_bytes: 1615724,
    image_width: 1536,
    image_height: 1024,
    page_count: 1,
    checksum_sha256: "a".repeat(64),
    synthetic_status: true,
    approval_status: "guide_approved_synthetic",
    processing_status: "unprocessed_original",
    preview_url: "/api/v1/datasets/documents/DOC-TN-001/preview",
    thumbnail_url: "/api/v1/datasets/documents/DOC-TN-001/thumbnail",
  },
];

describe("Phase 1B Research Workspace Pages", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let body: unknown = { application: "BhoomiSetu AI", version: "0.1.0", environment: "development", backend: "online", aws_execution: false, aws_region: "ap-south-1", aws_project_budget_usd: 120, aws_protected_reserve_usd: 80, aws_out_of_pocket_allowed: false, llm_provider: "mock", ocr_provider: "mock", storage_provider: "local", storage_available: true, database_status: "not_configured", request_id: "r1", timestamp: "2026-12-22T00:00:00Z" };
        if (url.includes("/datasets/summary")) {
          body = { dataset_name: "Test", dataset_version: "1.0.0", manifest_version: "1.0.0", total_documents: 25, total_cases: 5, states: ["Tamil Nadu"], state_distribution: { "Tamil Nadu": 5 }, document_type_distribution: {}, language_distribution: {}, integrity_status: "valid", verified_files: 25, originals_preserved_in_place: true, research_mode_enabled: true };
        } else if (url.includes("/datasets/cases")) {
          body = { registry_version: "1.0.0", dataset_version: "1.0.0", total_cases: 5, states_represented: ["Tamil Nadu"], cases: [{ case_id: "CASE-TN-001", case_title: "TN", state: "Tamil Nadu", district: "Chengalpattu", locality: "Perungalathur", domain: "land_acquisition", synthetic_status: true, document_ids: ["DOC-TN-001"], document_count: 5, dataset_version: "1.0.0", annotation_status: "REQUIRES_REVIEW", validation_status: "valid", review_status: "pending_human_review" }] };
        } else if (url.includes("/datasets/documents")) {
          body = { total: 1, offset: 0, limit: 100, documents: mockDocs };
        } else if (url.includes("/datasets/integrity")) {
          body = { dataset_version: "1.0.0", manifest_version: "1.0.0", validated_at_utc: "2026-12-22T00:00:00Z", status: "valid", total_documents: 25, verified_files: 25, missing_files: 0, hash_mismatches: 0, duplicate_document_ids: 0, duplicate_file_hashes: 0, corrupted_images: 0, invalid_references: 0, cross_split_duplicates: 0, error_count: 0, warning_count: 0, info_count: 0, findings: [], note: "Clean." };
        } else if (url.includes("/research/annotations/summary")) {
          body = { total_documents: 25, by_status: { REQUIRES_REVIEW: 25 }, human_verified_count: 0, requires_review_count: 25, candidate_discrepancy_count: 9, confirmed_discrepancy_count: 0, documents: [{ document_id: "DOC-TN-001", case_id: "CASE-TN-001", overall_status: "REQUIRES_REVIEW", field_count: 1, evidence_count: 1, missing_fields: [], uncertain_fields: [] }] };
        } else if (url.includes("/research/annotations/DOC-TN-001")) {
          body = { annotation_version: "1.0.0", dataset_version: "1.0.0", document_id: "DOC-TN-001", case_id: "CASE-TN-001", document_classification: "ownership_record", document_language: ["ta", "en"], overall_status: "REQUIRES_REVIEW", missing_fields: ["issue_date"], uncertain_fields: ["issuing_authority"], fields: [{ field_id: "F1", document_id: "DOC-TN-001", field_name: "summary", raw_value: "Sample raw", normalized_value: null, data_type: "string", original_language: "ta", page_number: 1, bounding_box: null, evidence_text: "Sample", annotation_source: "manifest_note", annotation_method: "seed", verification_status: "REQUIRES_REVIEW", reviewer: null, reviewed_at: null, notes: null }], evidence_references: [{ evidence_id: "EV-1", dataset_version: "1.0.0", case_id: "CASE-TN-001", document_id: "DOC-TN-001", page_number: 1, field_id: "F1", raw_text: "Sample raw", source_image_checksum: "a".repeat(64), bounding_box: null, coordinate_system: "unavailable", extraction_method: "seed", confidence: null, verification_status: "REQUIRES_REVIEW" }], updated_at_utc: "2026-12-22T00:00:00Z", notes: null };
        } else if (url.includes("/research/discrepancies")) {
          body = { annotation_version: "1.0.0", dataset_version: "1.0.0", taxonomy: { D04: "Land extent mismatch" }, total: 1, candidates: [{ discrepancy_id: "DISC-TN-001", case_id: "CASE-TN-001", discrepancy_type: "D04", taxonomy_label: "Land extent mismatch", nature: "direct_contradiction", involved_document_ids: ["DOC-TN-001"], observed_values: {}, expected_relationship: "Match", explanation: "Extent mismatch candidate", severity_annotation: "high", verification_status: "REQUIRES_REVIEW", ambiguity_notes: null, recommended_review_action: "Survey check" }] };
        }
        return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );
  });

  it("renders Dataset Explorer, toggles table view, opens document viewer & zooms", async () => {
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/research/dataset"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText("DOC-TN-001")).toBeInTheDocument());
    fireEvent.click(screen.getByLabelText("Table view"));
    expect(screen.getByRole("table")).toBeInTheDocument();
    fireEvent.click(screen.getByText("DOC-TN-001"));
    await waitFor(() => expect(screen.getByLabelText("Zoom in")).toBeInTheDocument());
    fireEvent.click(screen.getByLabelText("Zoom in"));
    expect(screen.getByText("125%")).toBeInTheDocument();
  });

  it("renders Annotation Review with isolated notice & null-safe evidence traceability", async () => {
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/research/annotations"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText("Isolated Research Mode")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText("Evidence Traceability")).toBeInTheDocument());
    expect(screen.getByText(/Unavailable \(null/)).toBeInTheDocument();
    expect(screen.getByText("DISC-TN-001")).toBeInTheDocument();
  });

  it("renders Dataset Integrity dashboard with valid counts", async () => {
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/research/integrity"]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText("VALID")).toBeInTheDocument());
    expect(screen.getByText("25 / 25")).toBeInTheDocument();
  });
});
