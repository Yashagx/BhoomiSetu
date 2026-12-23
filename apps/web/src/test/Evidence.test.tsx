import {
  fireEvent,
  render,
  screen,
  within,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { it, expect, vi, afterEach } from "vitest";
import { fileIssue, UploadQueue } from "../pages/UploadQueue";
import { original, rectangle } from "../pages/EvidencePane";
import { EvidenceViewer } from "../pages/EvidenceViewer";
import { DocumentLibrary } from "../pages/DocumentLibrary";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
const future = { v7_startTransition: true, v7_relativeSplatPath: true };
const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));
const file = (name: string) => new File(["sheet"], name, { type: "image/png" });
async function queue(batches: unknown[] = []) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({ remaining: 1, limit: 25, max_bytes: 1048576, batches }),
    ),
  );
  render(<UploadQueue path="/api/v1/cases/c" dirty={vi.fn()} done={vi.fn()} />);
  await screen.findByText(/1 active slots/);
}
it("flags invalid local choices before submission", () => {
  expect(fileIssue(file("foo.png"), 2)).toMatch(/Size/);
  expect(fileIssue(file("../sheet.jpg"), 10)).toMatch(/Unsafe/);
  expect(fileIssue(new File([], "sheet.pdf"), 10)).toMatch(/Empty/);
  expect(fileIssue(file("தமிழ்.jpeg"), 10)).toBe("");
});
it("enforces available slots, bulk classification and individual overrides", async () => {
  await queue();
  fireEvent.change(screen.getByLabelText("Choose multiple files"), {
    target: { files: [file("a.png"), file("b.png"), file("c.doc")] },
  });
  expect(screen.getByText("Upload 2 files")).toBeDisabled();
  expect(screen.getByText("Use PNG, JPEG or PDF")).toBeVisible();
  fireEvent.change(screen.getByLabelText("Category for all files"), {
    target: { value: "patta" },
  });
  expect(screen.getByLabelText("Category for a.png")).toHaveValue("patta");
  fireEvent.change(screen.getByLabelText("Category for b.png"), {
    target: { value: "sale_deed" },
  });
  expect(screen.getByLabelText("Category for a.png")).toHaveValue("patta");
  click("Remove a.png");
  expect(screen.getByText("Upload 1 file")).toBeEnabled();
  click("Clear queue");
  expect(screen.queryByText("b.png")).toBeNull();
});
it("recovers only unfinished items and refuses replacement filenames", async () => {
  const items = ["COMPLETED", "DUPLICATE", "FAILED"].map((status, id) => ({
    status,
    id: String(id),
    name: id + ".png",
    size: 5,
    category: "patta",
  }));
  await queue([
    {
      id: "q",
      items,
      created_at: new Date().toISOString(),
      counts: { FAILED: 1 },
    },
  ]);
  fireEvent.click(screen.getByText(/Recent batches/));
  fireEvent.click(screen.getByText(/1 Failed/));
  expect(screen.getByRole("status")).toHaveTextContent(
    "1 successful · 1 duplicate · 0 rejected · 1 failed",
  );
  fireEvent.change(screen.getByLabelText("Reselect original"), {
    target: { files: [file("wrong.png")] },
  });
  expect(await screen.findByText(/Select the original file/)).toBeVisible();
  expect(fetch).toHaveBeenCalledTimes(1);
});
it("maps reverse drags through all four rotations back to the same original rectangle", () => {
  for (const [angle, x, y] of [
    [0, 0.25, 0.5],
    [90, 0.5, 0.25],
    [180, 0.75, 0.5],
    [270, 0.5, 0.75],
  ]) {
    expect(rectangle([0.75, 0.875], original(x, y, angle))).toEqual({
      x: 0.25,
      y: 0.5,
      width: 0.5,
      height: 0.375,
    });
  }
});
it("omits unset date and case filters and can switch to the table", async () => {
  const mock = vi.fn(async (_url: string) =>
    Response.json({ total: 0, items: [] }),
  );
  vi.stubGlobal("fetch", mock);
  render(
    <MemoryRouter future={future}>
      <DocumentLibrary />
    </MemoryRouter>,
  );
  await screen.findByText("No matching documents");
  const query = new URL(mock.mock.calls[0][0]).searchParams;
  expect(query.has("uploaded") || query.has("case_id")).toBe(false);
  click("Table view");
  expect(screen.getByRole("button", { name: "Table view" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});
it("links zoom, selects historical sources and submits a human observation with exact references", async () => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  const old = HTMLElement.prototype.scrollTo;
  HTMLElement.prototype.scrollTo = vi.fn();
  const version = (id: string, n = 2) => ({
    id,
    version_number: n,
    mime_type: "image/png",
    file_size_bytes: 20,
    page_count: 1,
    created_at: "2026-12-23",
    integrity_status: "UNVERIFIED",
    checksum_sha256: "a".repeat(64),
    preprocessing_metadata: {},
  });
  const docs = ["a", "b"].map((id) => ({
    id,
    original_filename: id + ".png",
    document_type: "patta",
    review_status: "PENDING",
    processing_status: "validated",
    latest_version: version(id + "2"),
  }));
  let body: unknown;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, o: RequestInit) => {
      if (o.method === "POST") body = JSON.parse(o.body as string);
      const id = url.includes("/a/") ? "a" : "b";
      return Response.json(
        url.endsWith("/documents")
          ? docs
          : url.includes("/observations")
            ? []
            : url.endsWith("/versions")
              ? [version(id + "2"), version(id + "1", 1)]
              : {
                  title: "Teaching case",
                  case_number: "BS-2026-000001",
                  status: "DRAFT",
                },
      );
    }),
  );
  try {
    render(
      <MemoryRouter
        future={future}
        initialEntries={["/cases/c/review?doc=a&compare=1"]}
      >
        <Routes>
          <Route path="/cases/:id/review" element={<EvidenceViewer />} />
        </Routes>
      </MemoryRouter>,
    );
    const right = await screen.findByRole("region", { name: "Right evidence" });
    await waitFor(() =>
      expect(within(right).getAllByRole("option")).toHaveLength(4),
    );
    fireEvent.click(screen.getByLabelText("Link zoom"));
    fireEvent.click(within(right).getByRole("button", { name: "Zoom in" }));
    expect(screen.getAllByText("125%")).toHaveLength(2);
    fireEvent.change(screen.getByLabelText("Right version"), {
      target: { value: "b1" },
    });
    fireEvent.change(screen.getByLabelText("Observation title"), {
      target: { value: "Date check" },
    });
    fireEvent.change(screen.getByLabelText("Description"), {
      target: { value: "Please compare dates on page one." },
    });
    click("Save observation");
    await waitFor(() =>
      expect(body).toMatchObject({
        left: { version_id: "a2", page: 1 },
        right: { version_id: "b1", page: 1 },
      }),
    );
  } finally {
    HTMLElement.prototype.scrollTo = old;
  }
});
