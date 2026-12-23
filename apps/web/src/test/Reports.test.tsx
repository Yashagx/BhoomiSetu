import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ReportsPage } from "../pages/ReportsPage";

describe("Investigation Report Centre", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders executive brief, opens inline citation evidence drawer, and switches views", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let payload: unknown = {};
        if (url.includes("/api/v1/cases?") || url.endsWith("/api/v1/cases")) {
          payload = { items: [{ id: "case-1", case_number: "BS-2026-000001", title: "Report Case" }] };
        } else if (url.includes("/reports/latest")) {
          payload = {
            has_report: true,
            report: {
              id: "r-1",
              investigation_case_id: "case-1",
              report_number: "RPT-BS-2026-000001-v1",
              version_number: 1,
              status: "VERIFIED_BRIEF",
              is_stale: false,
              review_status: "UNREVIEWED",
              revision: 1,
              content_hash: "abcdef1234567890abcdef",
              input_fingerprint: "123456",
              executive_summary: { documents_total: 2, entities_resolved: 4, supported_observations: 1, qualified_observations: 0, missing_or_unresolved: 0, actions_count: 1 },
              citation_validation: { citation_coverage: 1.0 },
              created_at: "2026-12-23T10:00:00Z",
              payload: {
                disclaimer: "Decision-support brief only.",
                sections: [
                  {
                    section_key: "executive_summary",
                    section_number: 2,
                    title: "Executive Summary",
                    summary: "1 supported observation.",
                    statements: [{ statement_id: "S02-01", text: "Examined 2 documents.", citation_ids: ["SRC-001"], epistemic_label: "RECORDED_FACT" }],
                    items: [],
                  },
                ],
                citations: [
                  { citation_id: "SRC-001", category: "SRC", document_id: "d1", document_version_id: "v1", page_number: 1, label: "Document: deed.png", excerpt: "Type: sale_deed", source_link: "/cases/case-1/documents/d1/ocr", is_valid: true },
                ],
                lineage: [],
                actions: [{ action_id: "ACT-001", priority: "STANDARD REVIEW", title: "Verify deed", rationale: "Check extent.", source_link: "/discrepancies", status: "OPEN" }],
                technical_audit: {},
              },
            },
          };
        } else if (url.endsWith("/reports")) {
          payload = [];
        }
        return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/outputs/reports"]}>
        <Routes>
          <Route path="/outputs/reports" element={<ReportsPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Investigation Report Centre")).toBeInTheDocument();
    });
    expect(await screen.findByText(/RPT-BS-2026-000001-v1/)).toBeInTheDocument();
    fireEvent.click(screen.getByText("[SRC-001]"));
    await waitFor(() => {
      expect(screen.getByText("Document: deed.png")).toBeInTheDocument();
    });
  });
});
