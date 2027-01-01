import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ResearchAnnotationsPage } from "../pages/ResearchAnnotationsPage";

describe("Ground Truth & Validation Centre", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard with 25 documents, 5 cases, and 50 comparison pairs", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let payload: unknown = [];
        if (url.includes("/annotations/summary")) {
          payload = {
            total_documents: 25,
            total_cases: 5,
            by_status: { NOT_STARTED: 25 },
            by_state: {},
            comparison_pairs_total: 50,
            comparison_pairs_annotated: 0,
            human_verified_count: 0,
            assisted_reviewed_count: 0,
            frozen_releases: 0,
            dataset_partition: "exposed_development_diagnostic",
          };
        } else if (url.includes("/annotations/documents")) {
          payload = [];
        } else if (url.includes("/annotations/comparisons")) {
          payload = [];
        } else if (url.includes("/ground-truth/versions")) {
          payload = [];
        }
        return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/research/ground-truth"]}>
        <Routes>
          <Route path="/research/ground-truth" element={<ResearchAnnotationsPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Ground Truth & Validation Centre")).toBeInTheDocument();
    });
    expect(await screen.findByText("25")).toBeInTheDocument();
    expect(screen.getByText("0/50")).toBeInTheDocument();
  });
});
