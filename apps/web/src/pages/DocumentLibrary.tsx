import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { LayoutGrid, List, SlidersHorizontal, ShieldCheck } from "lucide-react";
import {
  base,
  categories,
  type DocumentRecord,
  label,
  send,
  useData,
} from "../services/cases";
import { getApiBaseUrl } from "../services/api";
import { Pending } from "./CaseIndex";

type Row = DocumentRecord & {
  case_number: string;
  state: string;
  synthetic: boolean;
  case_archived: boolean;
};
export const reviews = ["PENDING", "IN_REVIEW", "REVIEWED"];
const integrity = [
  "UNVERIFIED",
  "VERIFIED",
  "MISSING",
  "CHECKSUM_MISMATCH",
  "UNREADABLE",
];
export const bytes = (n: number) =>
  n < 1024
    ? n + " B"
    : n < 1048576
      ? (n / 1024).toFixed(1) + " KB"
      : (n / 1048576).toFixed(2) + " MB";
export function sourceURL(c: string, v: number, page = 1, small = false) {
  return (
    getApiBaseUrl() +
    c +
    "/preview?version_number=" +
    v +
    "&page=" +
    page +
    (small ? "&thumbnail=true" : "")
  );
}
export function Integrity({ value }: { value: string }) {
  return (
    <span
      className={
        "inline-flex gap-1 items-center text-xs font-semibold " +
        (value === "VERIFIED"
          ? "text-teal-700"
          : value === "UNVERIFIED"
            ? "text-slate-500"
            : "text-red-800")
      }
    >
      <ShieldCheck size={15} />
      {label(value)}
    </span>
  );
}
function Summary({ id, revision }: { id: string; revision: number }) {
  const r = useData<Record<string, number>>(
    base + "/" + id + "/integrity",
    revision,
  );
  return (
    <p className="text-sm text-slate-600">
      Integrity across all versions ·{" "}
      {r.data
        ? Object.entries(r.data)
            .map(([k, n]) => label(k) + " " + n)
            .join(" · ") || "No files"
        : r.error || "Loading…"}
    </p>
  );
}
export function DocumentLibrary() {
  const [params] = useSearchParams();
  const c = params.get("case_id") || "";
  return <Library key={c} c={c} />;
}
function Library({ c }: { c: string }) {
  const initial = {
    search: "",
    state: "",
    category: "",
    review: "",
    integrity: "",
    group: "",
    mime: "",
    case_number: "",
    uploaded: "",
    sort: "newest",
    archived: "false",
    page: "1",
  };
  const [q, set] = useState(initial);
  const [advanced, toggle] = useState(false);
  const [grid, view] = useState(true);
  const [version, refresh] = useState(0);
  const [message, say] = useState("");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const path =
    "/api/v1/documents?" +
    new URLSearchParams({
      ...Object.fromEntries(Object.entries(q).filter(([, v]) => v)),
      ...(c ? { case_id: c } : {}),
    });
  const result = useData<{ items: Row[]; total: number }>(path, version);
  const data = result.data;
  const page = Number(q.page);
  function bind(key: keyof typeof initial) {
    return {
      value: q[key],
      onChange: (e: { target: { value: string } }) =>
        set({ ...q, page: "1", [key]: e.target.value }),
    };
  }
  function filter(k: keyof typeof initial, name: string, items: string[]) {
    return (
      <select aria-label={name} {...bind(k)}>
        <option value="">{name}</option>
        {items.map((i) => (
          <option key={i} value={i}>
            {label(i)}
          </option>
        ))}
      </select>
    );
  }
  async function archive(d: Row) {
    const reason = d.archived_at
      ? null
      : prompt("Why archive this document? Use at least three characters.");
    if (!d.archived_at && !reason) return;
    if (
      d.archived_at &&
      !confirm("Restore this document to the active collection?")
    )
      return;
    wait(true);
    fail("");
    say("");
    try {
      await send(
        base + "/" + d.investigation_case_id + "/documents/" + d.id,
        {
          action: d.archived_at ? "restore" : "archive",
          revision: d.revision,
          reason,
        },
        "PATCH",
      );
      say(d.archived_at ? "Document restored." : "Document archived.");
      refresh(version + 1);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function render(d: Row) {
    const v = d.latest_version,
      root = "/cases/" + d.investigation_case_id,
      open = root + "/review?doc=" + d.id;
    const file = base + "/" + d.investigation_case_id + "/documents/" + d.id;
    const thumb = (
      <Link
        to={open}
        className={
          "block bg-slate-100 rounded-lg overflow-hidden " +
          (grid ? "h-40 p-2" : "h-20 w-20 p-1")
        }
      >
        {["VERIFIED", "UNVERIFIED"].includes(v.integrity_status) ? (
          <img
            className="object-contain w-full h-full"
            key={v.id}
            loading="lazy"
            alt={"Preview " + d.original_filename}
            src={sourceURL(file, v.version_number, 1, true)}
          />
        ) : (
          <span>Check integrity</span>
        )}
      </Link>
    );
    const title = (
      <div>
        <Link to={open} className="text-navy font-semibold hover:underline">
          {d.original_filename}
        </Link>
        <p>
          {label(d.document_type)} · v{v.version_number}
        </p>
        <Link to={root + "?tab=Documents"} className="text-teal-800">
          {d.case_number}
        </Link>{" "}
        · {d.state || "No state"}
        {d.group_name && <p>Group · {d.group_name}</p>}
        {d.synthetic && (
          <b className="block text-amber-800">Synthetic Research Case</b>
        )}
      </div>
    );
    const details = (
      <div className="text-xs leading-5">
        <p>
          {v.mime_type.split("/")[1].toUpperCase()} · {bytes(v.file_size_bytes)}{" "}
          · {label(d.processing_status)}
        </p>
        <p>{new Date(v.created_at).toLocaleString("en-IN")}</p>
        <p>
          {label(d.review_status)}{" "}
          {d.archived_at || d.case_archived ? "· Archived" : ""}
        </p>
        <Integrity value={v.integrity_status} />
      </div>
    );
    const actions = (
      <div className="flex flex-wrap gap-x-3 gap-y-2 text-sm font-semibold text-teal-800">
        <Link to={open}>Open</Link>
        <Link to={open + "&compare=1"}>Compare</Link>
        <Link to={open + "&history=1"}>Versions</Link>
        {!d.case_archived && (
          <button disabled={busy} onClick={() => void archive(d)}>
            {d.archived_at ? "Restore" : "Archive"}
          </button>
        )}
      </div>
    );
    return grid ? (
      <article key={d.id} className="panel space-y-3">
        {thumb}
        {title}
        {details}
        {actions}
      </article>
    ) : (
      <tr key={d.id}>
        <td>{thumb}</td>
        <td>{title}</td>
        <td>{details}</td>
        <td>{actions}</td>
      </tr>
    );
  }
  return (
    <section className="cases">
      <div className="spread">
        <div>
          <h1>Document Library</h1>
          <p>
            {c ? "Investigation documents" : "All operational investigations"}
          </p>
        </div>
        {c ? (
          <div className="flex gap-3 items-center">
            <Link to="/documents">All operational files</Link>
            <Link className="btn primary" to={"/cases/" + c + "?tab=Documents"}>
              Case workspace
            </Link>
          </div>
        ) : (
          <Link to="/cases" className="btn primary">
            Choose investigation
          </Link>
        )}
      </div>
      {c && <Summary id={c} revision={version} />}
      <div className="panel space-y-3">
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-[2fr_1.4fr_1fr_auto]">
          <input
            aria-label="Search documents"
            placeholder="Filename or case title"
            type="search"
            {...bind("search")}
          />
          {filter("category", "All categories", categories)}
          <select aria-label="File format" {...bind("mime")}>
            <option value="">All formats</option>
            <option value="application/pdf">PDF</option>
            <option value="image/png">PNG</option>
            <option value="image/jpeg">JPEG</option>
          </select>
          <button
            className="btn"
            aria-expanded={advanced}
            onClick={() => toggle(!advanced)}
          >
            <SlidersHorizontal size={16} />
            Filters
          </button>
        </div>
        {advanced && (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <label>
              Case number
              <input {...bind("case_number")} />
            </label>
            <label>
              State
              <input {...bind("state")} />
            </label>
            <label>
              Group
              <input {...bind("group")} />
            </label>
            <label>
              Upload date
              <input type="date" {...bind("uploaded")} />
            </label>
            <label>Review{filter("review", "All reviews", reviews)}</label>
            <label>
              Integrity{filter("integrity", "All outcomes", integrity)}
            </label>
          </div>
        )}
        <div className="spread">
          <label>
            <input
              type="checkbox"
              checked={q.archived === "true"}
              onChange={(e) =>
                set({ ...q, archived: String(e.target.checked), page: "1" })
              }
            />{" "}
            Include archived
          </label>
          <button className="text-teal-800" onClick={() => set(initial)}>
            Reset filters
          </button>
        </div>
      </div>
      <div className="spread">
        <b>
          {data
            ? data.total + (data.total === 1 ? " document" : " documents")
            : "Retrieving documents…"}
        </b>
        <div className="flex flex-wrap gap-2">
          <select aria-label="Sort documents" {...bind("sort")}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="filename">Filename</option>
          </select>
          <button
            className="btn"
            aria-label="Grid view"
            aria-pressed={grid}
            onClick={() => view(true)}
          >
            <LayoutGrid size={17} />
          </button>
          <button
            className="btn"
            aria-label="Table view"
            aria-pressed={!grid}
            onClick={() => view(false)}
          >
            <List size={17} />
          </button>
        </div>
      </div>
      {message && <p role="status">{message}</p>}
      {error && (
        <p role="alert" className="problem">
          {error}
        </p>
      )}
      {!data ? (
        <Pending {...result} />
      ) : !data.items.length ? (
        <div className="panel py-10 text-center">
          <h2>No matching documents</h2>
          <p>Clear filters or open an investigation to upload evidence.</p>
        </div>
      ) : grid ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {data.items.map(render)}
        </div>
      ) : (
        <div className="panel overflow-auto">
          <table className="w-full table-fixed text-left min-w-[640px] library-table">
            <thead>
              <tr>
                <th className="w-24">Page</th>
                <th>Document</th>
                <th>File and status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>{data.items.map(render)}</tbody>
          </table>
        </div>
      )}
      <div className="spread">
        <button
          className="btn"
          disabled={page === 1}
          onClick={() => set({ ...q, page: String(page - 1) })}
        >
          Previous
        </button>
        Page {page}
        <button
          className="btn"
          disabled={!data || page * 12 >= data.total}
          onClick={() => set({ ...q, page: String(page + 1) })}
        >
          Next
        </button>
      </div>
    </section>
  );
}
