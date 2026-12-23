import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Plus,
  FolderOpen,
  Files,
  ClipboardList,
  CircleDashed,
} from "lucide-react";
import {
  type Case,
  base,
  date,
  label,
  priorities,
  useData,
  send,
} from "../services/cases";

export function Pending({
  error,
  retry,
}: {
  error?: string;
  retry: () => void;
}) {
  return error ? (
    <div className="problem" role="alert">
      {error}{" "}
      <button className="btn" onClick={retry}>
        Retry
      </button>
    </div>
  ) : (
    <p role="status">Loading…</p>
  );
}
export function SandboxButton({ source }: { source: string }) {
  const go = useNavigate();
  const [busy, set] = useState(false);
  const [error, fail] = useState("");
  async function create() {
    set(true);
    fail("");
    try {
      const result = await send<{ case: Case }>(
        "/api/v1/research/sandbox/cases",
        { dataset_case_id: source },
      );
      go("/cases/" + result.case.id);
    } catch (e) {
      fail((e as Error).message);
      set(false);
    }
  }
  return (
    <div className="panel spread">
      <div>
        <b>{source || "Select one state above"}</b>
        <p>Replay five approved records without evaluation labels.</p>
      </div>
      <button
        className="btn primary"
        disabled={!source || busy}
        onClick={create}
      >
        {busy
          ? "Validating five files…"
          : "Create Research Sandbox Investigation"}
      </button>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

const createLink = (
  <Link className="btn primary" to="/cases/new">
    <Plus size={17} />
    New Investigation
  </Link>
);
function Rows({
  items,
  documents = false,
}: {
  items: Case[];
  documents?: boolean;
}) {
  return (
    <table className="records">
      <thead>
        <tr>
          {["Investigation", "Location", "Status", "Priority", "Files"].map(
            (h) => (
              <th key={h}>{h}</th>
            ),
          )}
        </tr>
      </thead>
      <tbody>
        {items.map((c) => (
          <tr key={c.id}>
            <td>
              <Link
                className="font-semibold text-teal-800 hover:underline"
                to={"/cases/" + c.id + (documents ? "?tab=Documents" : "")}
              >
                {c.title}
              </Link>
              <p className="text-xs mt-1 text-slate-500">
                {c.case_number} · {date(c.created_at)}
              </p>
              {c.is_synthetic_sandbox && <b>Synthetic Research Case</b>}
            </td>
            <td>
              {[c.district, c.state].filter(Boolean).join(", ") ||
                "Unspecified"}
            </td>
            <td>
              <span className="tag">{label(c.status)}</span>
            </td>
            <td
              className={
                ["URGENT", "HIGH"].includes(c.priority)
                  ? "text-amber-800 font-semibold"
                  : ""
              }
            >
              {label(c.priority)}
            </td>
            <td>
              {c.document_count}
              <span className="md:hidden"> files</span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

type Stats = {
  total_investigations: number;
  active_investigations: number;
  draft_investigations: number;
  uploaded_operational_documents: number;
  recent_investigations: Case[];
};
export function CaseStats() {
  const result = useData<Stats>(base + "/statistics");
  const s = result.data;
  if (!s) return <Pending {...result} />;
  return (
    <section className="cases">
      <div className="spread">
        <h2>Operational investigations</h2>
        {createLink}
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          s.total_investigations,
          s.active_investigations,
          s.draft_investigations,
          s.uploaded_operational_documents,
        ].map((n, i) => {
          const Icon = [FolderOpen, ClipboardList, CircleDashed, Files][i];
          return (
            <div key={i} className="panel">
              <Icon size={19} className="float-right text-teal-700" />
              <strong className="block text-2xl text-navy">{n}</strong>
              {
                [
                  "Total investigations",
                  "Active investigations",
                  "Draft investigations",
                  "Documents collected",
                ][i]
              }
            </div>
          );
        })}
      </div>
      <div className="panel">
        <div className="spread">
          <h2>
            {s.total_investigations
              ? "Recent investigations"
              : "No Investigation Cases Created Yet"}
          </h2>
          <Link className="text-teal-800 font-semibold" to="/cases">
            View all →
          </Link>
        </div>
        {s.recent_investigations.length ? (
          <Rows items={s.recent_investigations} />
        ) : (
          <p className="mt-2">
            No active records. Synthetic research cases are excluded.
          </p>
        )}
      </div>
    </section>
  );
}

export function CaseIndex({ documents = false }: { documents?: boolean }) {
  const initial = {
    search: "",
    priority: "",
    state: "",
    status: "",
    sort_by: "updated_at",
    sort_order: "desc",
    page: "1",
    page_size: "8",
    include_archived: "false",
    include_sandbox: "false",
  };
  const [q, set] = useState(initial);
  const update = (key: string, value: string) =>
    set({ ...q, page: "1", [key]: value });
  const result = useData<{ items: Case[]; total: number }>(
    base + "?" + new URLSearchParams(q),
  );
  const data = result.data;
  const page = Number(q.page);
  return (
    <section className="cases">
      <div className="spread">
        <div>
          <h1>{documents ? "Documents" : "Investigations"}</h1>
          <p>
            {documents
              ? "Select an investigation to view its files or upload evidence."
              : "Find a case or start an investigation."}
          </p>
        </div>
        {createLink}
      </div>
      <div className="panel space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <label className="lg:col-span-2">
            Search
            <input
              type="search"
              placeholder="Title, number or location"
              value={q.search}
              onChange={(e) => update("search", e.target.value)}
            />
          </label>
          <label>
            State
            <input
              placeholder="Any state"
              value={q.state}
              onChange={(e) => update("state", e.target.value)}
            />
          </label>
          {(["status", "priority"] as const).map((k) => (
            <label key={k}>
              {label(k)}
              <select
                aria-label={label(k)}
                value={q[k]}
                onChange={(e) => update(k, e.target.value)}
              >
                <option value="">All</option>
                {(k === "priority"
                  ? priorities
                  : [
                      "DRAFT",
                      "COLLECTING_DOCUMENTS",
                      "READY_FOR_ANALYSIS",
                      "ARCHIVED",
                    ]
                ).map((v) => (
                  <option key={v} value={v}>
                    {label(v)}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <div className="spread">
          <div className="flex flex-wrap gap-4">
            {(["include_archived", "include_sandbox"] as const).map((k) => (
              <label key={k}>
                <input
                  type="checkbox"
                  checked={q[k] === "true"}
                  onChange={(e) => update(k, String(e.target.checked))}
                />{" "}
                {k === "include_archived"
                  ? "Include archived"
                  : "Include research cases"}
              </label>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Sort by"
              value={q.sort_by}
              onChange={(e) => update("sort_by", e.target.value)}
            >
              {[
                "updated_at",
                "case_number",
                "priority",
                "title",
                "created_at",
              ].map((v) => (
                <option value={v} key={v}>
                  {label(v)}
                </option>
              ))}
            </select>
            <button
              className="btn"
              onClick={() =>
                update("sort_order", q.sort_order === "desc" ? "asc" : "desc")
              }
            >
              {q.sort_order === "desc" ? "↓ Descending" : "↑ Ascending"}
            </button>
            <button className="btn" onClick={() => set(initial)}>
              Clear
            </button>
          </div>
        </div>
      </div>
      {!data ? (
        <Pending {...result} />
      ) : (
        <div className="panel">
          {data.items.length ? (
            <Rows items={data.items} documents={documents} />
          ) : (
            <div className="py-10 text-center">
              <FolderOpen className="mx-auto mb-3 text-teal-700" />
              <h2>No matching investigations</h2>
              <p>Clear filters or create a new investigation.</p>
            </div>
          )}
          <div className="spread mt-4">
            <span>
              {data.total} records · Page {page} of{" "}
              {Math.ceil(data.total / 8) || 1}
            </span>
            <div className="flex gap-2">
              <button
                className="btn"
                disabled={page === 1}
                onClick={() => update("page", String(page - 1))}
              >
                Previous
              </button>
              <button
                className="btn"
                disabled={page * 8 >= data.total}
                onClick={() => update("page", String(page + 1))}
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
