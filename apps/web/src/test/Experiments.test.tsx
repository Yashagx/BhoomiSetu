import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ExperimentsPage } from "../pages/ExperimentsPage";

describe("ExperimentsPage", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/methods")) {
          return new Response(
            JSON.stringify({
              methods: [
                {
                  method_id: "M1",
                  name: "Deterministic Rules Baseline",
                  family: "baseline",
                  description: "Rule-based baseline.",
                  requires_llm: false,
                  enabled_components: [],
                  disabled_components: [],
                  supported_tasks: [],
                },
              ],
              ablations: [
                {
                  ablation_id: "A1",
                  name: "Without Local LLM",
                  reference_method_id: "M8",
                  removed_component: "local_llm",
                  description: "Det only.",
                  enabled_components: [],
                  disabled_components: [],
                  dependency_impacts: [],
                  valid: true,
                },
              ],
              local_llm_available: false,
              available_cases: ["Tamil Nadu"],
              available_documents: 25,
            }),
            { status: 200 },
          );
        }
        return new Response(JSON.stringify([]), { status: 200 });
      }),
    );
  });

  it("renders Experiments & Benchmarks with honest awaiting reference data notice", async () => {
    render(
      <MemoryRouter>
        <ExperimentsPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Experiments & Benchmarks")).toBeInTheDocument();
    expect(await screen.findByText("Rule-based baseline.")).toBeInTheDocument();
    expect(screen.getAllByText(/Awaiting verified reference data/i).length).toBeGreaterThan(0);
  });
});
