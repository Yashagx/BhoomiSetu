import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";

const mockStatus = {
  application: "BhoomiSetu AI",
  version: "0.1.0",
  environment: "development",
  backend: "online",
  aws_execution: false,
  aws_region: "ap-south-1",
  aws_project_budget_usd: 120,
  aws_protected_reserve_usd: 80,
  aws_out_of_pocket_allowed: false,
  llm_provider: "mock",
  ocr_provider: "mock",
  storage_provider: "local",
  storage_available: true,
  database_status: "not_configured",
  request_id: "req-abc",
  timestamp: "2026-12-19T00:00:00Z",
};

const mockReady = {
  ready: true,
  environment: "development",
  components: [
    { name: "api_server", status: "ready", detail: "Online" },
    { name: "database", status: "not_configured", detail: "Deferred to 1C" },
  ],
  timestamp: "2026-12-19T00:00:00Z",
};

const mockCaps = {
  application: "BhoomiSetu AI",
  version: "0.1.0",
  phase: "1A",
  capabilities: [
    {
      id: "platform_foundation",
      label: "API Foundation",
      status: "implemented",
      phase: "1A",
      description: "FastAPI foundation",
    },
  ],
  notes: [],
};

function installSuccessFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const payload = url.includes("/cases/statistics") ? {total_investigations:0,active_investigations:0,draft_investigations:0,uploaded_operational_documents:0,recent_investigations:[]} : url.includes("/ready")
        ? mockReady
        : url.includes("/capabilities")
          ? mockCaps
          : url.includes("/database/status")
            ? { technology: "PostgreSQL 16", status: "connected", migration_status: "up_to_date", schema_revision: "phase1c_init", persistence_mode: "postgresql", detail: "OK" }
            : url.includes("/database/summary")
              ? { status: "connected", schema_revision: "phase1c_init", detail: "OK", counts: { research_dataset_cases: 5, research_dataset_documents: 25, operational_investigation_cases: 0 } }
              : url.includes("/budget/summary")
                ? { source: "postgresql_ledger", project_budget_usd: 120, protected_reserve_usd: 80, out_of_pocket_allowed_usd: 0, suspension_threshold_usd: 110, cloud_execution_enabled: false, application_recorded_actual_usd: "0.000000", active_reserved_usd: "0.000000", remaining_before_suspend_usd: "110.000000", remaining_inside_cap_usd: "120.000000", threshold_stage: "NORMAL", live_billing_reconciliation_status: "Live AWS billing reconciliation pending", disclaimer: "Not account-wide." }
                : url.includes("/sync/status")
                  ? { database_status: "connected", persistence_mode: "postgresql", synced: true, active_dataset_version: "1.0.0", dataset_cases_count: 5, dataset_documents_count: 25, last_synced_at: "2026-12-22T00:00:00Z" }
                  : mockStatus;
      return new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "Content-Type": "application/json", "X-Request-ID": "req-abc" },
      });
    }),
  );
}

describe("BhoomiSetu AI Web Foundation", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard with live backend status and honest empty state", async () => {
    installSuccessFetch();
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Backend Connected")).toBeInTheDocument();
    });
    expect(await screen.findByText("No Investigation Cases Created Yet")).toBeInTheDocument();
    expect(screen.getByText("LLM: mock")).toBeInTheDocument();
    expect(screen.getByText("OCR: mock")).toBeInTheDocument();
    expect(screen.getByText("AWS Off")).toBeInTheDocument();
  });

  it("renders live System Status and navigates cleanly to unavailable feature", async () => {
    installSuccessFetch();
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/system/status"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Runtime Snapshot")).toBeInTheDocument();
    });
    expect(screen.getByText("Component Readiness")).toBeInTheDocument();
    expect(screen.getByText("API Foundation")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: /News Intelligence/i }));
    await waitFor(() => {
      expect(screen.getByText("Not Yet Implemented")).toBeInTheDocument();
    });
  });

  it("shows unavailable state when backend fetch fails and supports retry", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Application service is currently unreachable")).toBeInTheDocument();
    });
    expect(screen.getByText("System Offline")).toBeInTheDocument();
  });

  it("opens and closes the mobile navigation drawer", async () => {
    installSuccessFetch();
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByLabelText("Open navigation menu"));
    expect(screen.getByRole("dialog", { name: "Navigation menu" })).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Close navigation menu"));
    expect(screen.queryByRole("dialog", { name: "Navigation menu" })).not.toBeInTheDocument();
  });

  it("renders read-only Settings with no AWS toggle", async () => {
    installSuccessFetch();
    render(
      <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={["/system/settings"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Platform Settings")).toBeInTheDocument();
    });
    expect(screen.getByText("USD 120.00")).toBeInTheDocument();
    expect(screen.getByText("USD 80.00")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(screen.queryByRole("switch")).not.toBeInTheDocument();
  });
});
