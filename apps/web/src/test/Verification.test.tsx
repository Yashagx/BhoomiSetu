import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { VerificationPage } from "../pages/VerificationPage";

describe("Verification & Critic Centre", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard, findings table, and V01-V10 checklist detail workspace", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let payload: unknown = {};
        if (url.includes("/api/v1/cases?") || url.endsWith("/api/v1/cases")) {
          payload = { items: [{ id: "case-1", case_number: "BS-2026-000001", title: "Test Case" }] };
        } else if (url.includes("/verification/summary")) {
          payload = {
            has_run: true,
            run: { is_stale: false },
            summary: { findings_examined: 2, supported: 1, supported_with_qualifications: 1, insufficient_evidence: 0, withheld_from_report: 0, correction_attempts: 0 },
          };
        } else if (url.includes("/verification/findings/fv-1")) {
          payload = {
            id: "fv-1",
            verification_run_id: "vr-1",
            finding_id: "f-1",
            rule_id: "D04",
            title: "Land extent differs",
            original_severity: "MEDIUM",
            verdict: "SUPPORTED",
            disposition: "RETAIN_REPORT_READY",
            evidence_strength: "STRONG",
            source_document_ids: ["d1", "d2"],
            original_values: ["0.82 ha", "0.84 ha"],
            reconstructed_values: ["8200", "8400"],
            recalculated_measurements: { abs_diff_sqm: "200.00" },
            counter_evidence: [],
            independent_source_count: 2,
            total_source_refs: 2,
            checks: [
              { check_code: "V06", check_name: "Numerical and Unit Verification", status: "PASS", explanation: "Independently verified: 200.00 sqm.", critical: false, evidence_refs: [] },
            ],
            failed_checks: [],
            warnings: [],
            alternative_explanations: [],
            suggested_correction: null,
            correction_attempts: [],
            requires_human_review: false,
            review_status: "OPEN",
            revision: 1,
            review_history: [],
          };
        } else if (url.includes("/verification/findings")) {
          payload = {
            items: [
              {
                id: "fv-1",
                verification_run_id: "vr-1",
                finding_id: "f-1",
                rule_id: "D04",
                title: "Land extent differs",
                original_severity: "MEDIUM",
                verdict: "SUPPORTED",
                disposition: "RETAIN_REPORT_READY",
                evidence_strength: "STRONG",
                source_document_ids: ["d1", "d2"],
                original_values: ["0.82 ha", "0.84 ha"],
                reconstructed_values: [],
                recalculated_measurements: {},
                counter_evidence: [],
                independent_source_count: 2,
                total_source_refs: 2,
                checks: [],
                failed_checks: [],
                warnings: [],
                alternative_explanations: [],
                suggested_correction: null,
                correction_attempts: [],
                requires_human_review: false,
                review_status: "OPEN",
                revision: 1,
              },
            ],
            total: 1,
            is_stale: false,
          };
        }
        return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/intelligence/verification"]}>
        <Routes>
          <Route path="/intelligence/verification" element={<VerificationPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Verification & Critic Centre")).toBeInTheDocument();
    });
    expect(await screen.findByText(/D04: Land extent differs/)).toBeInTheDocument();
    fireEvent.click(screen.getByText(/D04: Land extent differs/));
    await waitFor(() => {
      expect(screen.getByText(/V06 · Numerical and Unit Verification/)).toBeInTheDocument();
    });
  });
});
