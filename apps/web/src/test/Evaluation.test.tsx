import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EvaluationPage } from "../pages/EvaluationPage";

describe("Evaluation Centre", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders awaiting reference state and runs controlled metric validation", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        let payload: unknown = {};
        if (url.includes("/evaluation/readiness")) {
          payload = { ready_for_real_evaluation: false, status: "AWAITING_REFERENCE_DATA", frozen_releases: [], dataset_partition: "exposed_development_diagnostic", note: "Freeze GT first." };
        } else if (url.includes("/evaluation/summary")) {
          payload = { has_run: false, latest: null };
        } else if (url.includes("/evaluation/run") && init?.method === "POST") {
          payload = {
            id: "ev-1",
            run_kind: "CONTROLLED_DIAGNOSTIC",
            status: "COMPLETED",
            summary: { total_checks: 15, passed: 15, failed: 0 },
            metrics: { total_checks: 15, passed: 15, failed: 0, checks: [{ name: "ocr_cer_perfect", passed: true }] },
            limitations: "Controlled only.",
            created_at: "2026-12-31T00:00:00Z",
          };
        }
        return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/outputs/evaluation"]}>
        <Routes>
          <Route path="/outputs/evaluation" element={<EvaluationPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText(/AWAITING_REFERENCE_DATA/)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Run Controlled Metric Validation/i }));
    await waitFor(() => {
      expect(screen.getByText("15/15 PASS")).toBeInTheDocument();
    });
  });
});
