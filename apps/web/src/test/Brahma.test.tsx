import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { BrahmaPage } from "../pages/BrahmaPage";

describe("BRAHMA Investigation Control Centre", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders pipeline stages, opens agent detail panel, and displays review queue", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        let payload: unknown = {};
        if (url.includes("/api/v1/cases?") || url.endsWith("/api/v1/cases")) {
          payload = { items: [{ id: "case-1", case_number: "BS-2026-000001", title: "Test Case" }] };
        } else if (url.includes("/investigation/status")) {
          payload = {
            has_run: true,
            run: {
              id: "run-1",
              investigation_case_id: "case-1",
              workflow_version: "brahma_langgraph_v1.0.0",
              execution_mode: "standard",
              status: "COMPLETED",
              is_stale: false,
              current_node: "result_assembly",
              resume_from_stage: null,
              pause_requested: false,
              cancel_requested: false,
              blocked_reason: null,
              result_summary: {
                documents_processed: 5,
                fields_extracted: 42,
                resolved_entities: 18,
                graph_edges: 24,
                discrepancies_found: 3,
                temporal_events: 7,
              },
              stage_timings_ms: { preflight: 1.2 },
              warnings: [],
              errors: [],
              duration_ms: 120.5,
              aws_cost_usd: "0.000000",
              started_at: "2026-12-23T10:00:00Z",
              completed_at: "2026-12-23T10:00:01Z",
              created_at: "2026-12-23T10:00:00Z",
            },
            stages: [
              {
                id: "st-1",
                orchestration_run_id: "run-1",
                stage_name: "preflight",
                label: "Preflight",
                agent_name: "BRAHMA Preflight",
                responsibility: "Validates case isolation and safeguards.",
                status: "COMPLETED",
                execution_method: "deterministic",
                cache_decision: "miss",
                cache_reuse_reason: null,
                attempt_count: 1,
                duration_ms: 1.2,
                input_count: 5,
                output_count: 5,
                warning_count: 0,
                error_message: null,
                output_summary: { documents: 5 },
              },
            ],
          };
        } else if (url.includes("/investigation/runs")) {
          payload = [];
        } else if (url.includes("/investigation/review-queue")) {
          payload = {
            items: [
              {
                id: "finding:f1",
                case_id: "case-1",
                agent: "cross_document_reasoning",
                category: "AREA_MISMATCH",
                priority: "HIGH",
                reason: "D04: Land extent differs",
                recommended_action: "Verify survey record.",
                source_link: "/discrepancies",
                status: "OPEN",
                document_id: "doc-1",
              },
            ],
            total: 1,
          };
        }
        return new Response(JSON.stringify(payload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/investigation?caseId=case-1"]}>
        <Routes>
          <Route path="/investigation" element={<BrahmaPage />} />
        </Routes>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("BRAHMA Investigation Control Centre")).toBeInTheDocument();
    });
    expect(await screen.findByText(/1\. Preflight/)).toBeInTheDocument();
    expect(screen.getByText(/D04: Land extent differs/)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/1\. Preflight/));
    await waitFor(() => {
      expect(screen.getByText("Validates case isolation and safeguards.")).toBeInTheDocument();
    });
  });
});
