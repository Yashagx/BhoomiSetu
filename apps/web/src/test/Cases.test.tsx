import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import { it, expect, vi, afterEach } from "vitest";
import { CaseWorkspace } from "../pages/CaseWorkspace";
import { CaseForm } from "../pages/CaseForm";
import { CaseIndex } from "../pages/CaseIndex";

const record = {
  id: "1",
  title: "Fictional road",
  case_number: "BS-2026-000007",
  version: 1,
  status: "DRAFT",
  priority: "LOW",
  investigation_type: "other",
  created_at: "2026-12-23",
};
function start(path = "/cases/1") {
  let saved = record;
  const mock = vi.fn(async (url: string, o: RequestInit) => {
    if (url.endsWith("/archive")) saved = { ...saved, status: "ARCHIVED" };
    if (url.endsWith("/restore")) saved = record;
    const value = url.endsWith("/summary")
      ? {
          case: saved,
          parcels: [],
          readiness: {
            items: [],
            open_request_ids: [],
            missing_categories: [],
            readiness_percent: 25,
            recommended_next_action: "Prepare files",
          },
        }
      : url.endsWith("/notes")
        ? [{ id: "2", content: "Follow up", category: "general" }]
        : url.endsWith("/activity")
          ? [{ id: "3", event_type: "case_created", sanitized_metadata: {} }]
          : url.endsWith("/documents")
            ? []
            : o.method === "POST"
              ? saved
              : { items: [record], total: 1 };
    return Response.json(value);
  });
  vi.stubGlobal("fetch", mock);
  render(
    <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}} initialEntries={[path]}>
      <Routes>
        <Route path="/cases" element={<CaseIndex />} />
        <Route path="/cases/new" element={<CaseForm />} />
        <Route path="/cases/:id" element={<CaseWorkspace />} />
      </Routes>
    </MemoryRouter>,
  );
  return mock;
}
afterEach(() => vi.unstubAllGlobals());
async function button(name: RegExp) {
  fireEvent.click(await screen.findByRole("button", { name }));
}
it("lists and opens case readiness", async () => {
  start("/cases");
  fireEvent.click(await screen.findByText(record.title));
  expect(await screen.findByText("25%")).toBeInTheDocument();
});
it("keeps Unicode and parcel values through review", async () => {
  const mock = start("/cases/new");
  fireEvent.change(screen.getByLabelText("Investigation title"), {
    target: { value: "भूमि review" },
  });
  await button(/Continue/);
  fireEvent.change(screen.getByLabelText("Parcel reference 1"), {
    target: { value: "F-05" },
  });
  await button(/Continue/);
  expect(screen.getByText("F-05")).toBeInTheDocument();
  await button(/Create investigation/);
  expect(JSON.parse(String(mock.mock.calls[0][1].body)).title).toBe(
    "भूमि review",
  );
  await screen.findByText("25%");
});
it("opens uploads, notes and activity", async () => {
  start();
  await button(/Documents/);
  expect(screen.getByLabelText("Select file")).toHaveAttribute("type", "file");
  await button(/Notes/);
  await screen.findByText("Follow up");
  await button(/Activity/);
  await screen.findByText("Case created");
});
it("archives then restores a case", async () => {
  start();
  await button(/^Archive$/);
  fireEvent.change(screen.getByLabelText("Archive reason"), {
    target: { value: "Demo done" },
  });
  await button(/Confirm archive/);
  await button(/Restore/);
  expect(await screen.findByText("Draft")).toBeInTheDocument();
});
it("shows an error without presenting fabricated counts", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({ message: "Database offline" }, { status: 503 }),
    ),
  );
  render(
    <MemoryRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}}>
      <CaseIndex />
    </MemoryRouter>,
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Database offline",
  );
});
