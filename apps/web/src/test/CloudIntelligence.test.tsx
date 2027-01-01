import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CloudIntelligencePage } from "../pages/CloudIntelligencePage";
import { LandingPage } from "../pages/LandingPage";

describe("Phase 6B.2 Cloud Intelligence & Landing", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            overall_status: "DISABLED",
            deployment_environment: "LOCAL",
            intelligence_mode: "STANDARD",
            cloud_model_execution: "DISABLED",
            region: "ap-south-1",
            credit_snapshot_status: "AWAITING_LIVE_CONSOLE_VERIFICATION",
            blockers: [],
            cost_estimates: [],
          }),
          { status: 200 },
        ),
      ),
    );
  });

  it("renders Cloud Intelligence Centre with honest disabled policy and model catalogue", async () => {
    render(
      <MemoryRouter>
        <CloudIntelligencePage />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Cloud Intelligence Centre")).toBeInTheDocument();
    expect(screen.getByText("amazon.nova-micro-v1:0")).toBeInTheDocument();
    expect(screen.getAllByText("Standard Intelligence").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Service Access Pending/i)).toBeInTheDocument();
  });

  it("renders institutional LandingPage headline", () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    );
    expect(screen.getByText("From Land Records to Evidence-Grounded Intelligence")).toBeInTheDocument();
  });
});
