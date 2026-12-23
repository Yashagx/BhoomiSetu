import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CheckCircle2, Circle, MapPin } from "lucide-react";
import {
  type Summary,
  base,
  date,
  label,
  send,
  useData,
  useGuard,
} from "../services/cases";
import { Pending } from "./CaseIndex";
import { CaseForm } from "./CaseForm";
import { CaseDocuments } from "./CaseDocuments";

type Note = {
  id: string;
  content: string;
  category: string;
  created_at: string;
};
type Event = {
  id: string;
  event_type: string;
  timestamp: string;
  sanitized_metadata: {
    reason?: string;
    changed_fields?: string[];
    new_status?: string;
    category?: string;
    version_number?: number;
    counts?: Record<string, number>;
    result?: string;
    document_type?: string;
  };
};
function History({ path }: { path: string }) {
  const result = useData<Event[]>(path + "/activity");
  return !result.data ? (
    <Pending {...result} />
  ) : (
    <ol className="panel divide-y">
      {result.data.map((e) => {
        const m = e.sanitized_metadata;
        return (
          <li key={e.id} className="py-3 spread">
            <div>
              <b>{label(e.event_type)}</b>
              <p>
                {[
                  m.new_status && label(m.new_status),
                  m.reason,
                  m.result,
                  m.counts &&
                    Object.entries(m.counts)
                      .map(([k, n]) => n + " " + label(k))
                      .join(", "),
                  m.changed_fields?.map(label).join(", "),
                  m.category && label(m.category),
                  m.document_type && label(m.document_type),
                  m.version_number && "Version " + m.version_number,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
            <time>{new Date(e.timestamp).toLocaleString("en-IN")}</time>
          </li>
        );
      })}
    </ol>
  );
}
type Action = (suffix: string, body: object, notice?: string) => Promise<void>;
function Notes({
  path,
  run,
  open,
  locked,
  dirty,
}: {
  path: string;
  run: Action;
  open: string[];
  locked: boolean;
  dirty: (v: boolean) => void;
}) {
  const result = useData<Note[]>(path + "/notes");
  const [content, set] = useState("");
  const [category, choose] = useState("general");
  return (
    <>
      {!locked && (
        <form
          className="panel space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            void run("/notes", { content, category }, "Note saved.");
          }}
        >
          <label>
            New note
            <textarea
              required
              maxLength={4000}
              rows={3}
              value={content}
              onChange={(e) => {
                set(e.target.value);
                dirty(!!e.target.value);
              }}
            />
          </label>
          <div className="spread">
            <select
              aria-label="Note category"
              value={category}
              onChange={(e) => choose(e.target.value)}
            >
              {[
                "general",
                "observation",
                "document_request",
                "follow_up",
                "review_comment",
              ].map((v) => (
                <option value={v} key={v}>
                  {label(v)}
                </option>
              ))}
            </select>
            <button className="btn primary" disabled={!content.trim()}>
              Add note
            </button>
          </div>
        </form>
      )}
      {!result.data ? (
        <Pending {...result} />
      ) : !result.data.length ? (
        <p>No notes yet.</p>
      ) : (
        [...result.data].reverse().map((n) => (
          <article className="panel" key={n.id}>
            <div className="spread">
              <span className="tag">{label(n.category)}</span>
              <time>{new Date(n.created_at).toLocaleString("en-IN")}</time>
            </div>
            <p className="whitespace-pre-wrap mt-2">{n.content}</p>
            {n.category === "document_request" &&
              (open.includes(n.id) ? (
                !locked && (
                  <button
                    className="btn mt-3"
                    onClick={() => void run("/notes/" + n.id + "/resolve", {})}
                  >
                    Resolve request
                  </button>
                )
              ) : (
                <small>Resolved</small>
              ))}
          </article>
        ))
      )}
    </>
  );
}
const tabs = ["Overview", "Documents", "Notes", "Activity"];
export function CaseWorkspace() {
  const { id } = useParams();
  return <Workspace key={id} path={base + "/" + id} />;
}
function Workspace({ path }: { path: string }) {
  const [query, select] = useSearchParams();
  const tab = tabs.find((t) => query.get("tab") === t) || tabs[0];
  const [count, onCount] = useState<number>();
  const [revision, refresh] = useState(0);
  const [editing, edit] = useState(false);
  const [archive, setArchive] = useState(false);
  const [busy, wait] = useState(false);
  const [dirty, mark] = useState(false);
  const [error, fail] = useState("");
  const [notice, notify] = useState("");
  useGuard(dirty);
  const result = useData<Summary>(path + "/summary", revision);
  const reload = () => {
    mark(false);
    edit(false);
    setArchive(false);
    fail("");
    onCount(undefined);
    refresh(revision + 1);
  };
  const run: Action = async (suffix, body, message = "Changes saved.") => {
    if (busy) return;
    wait(true);
    fail("");
    notify("");
    try {
      await send(path + suffix, body);
      reload();
      notify(message);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  };
  if (!result.data) return <Pending {...result} />;
  const {
    case: c,
    readiness: r,
    parcels,
    documents_count,
    notes_count,
  } = result.data;
  const locked = c.status === "ARCHIVED";
  const expected_version = c.version;
  const leave = () => {
    if (dirty && !confirm("Discard unsaved changes?")) return false;
    mark(false);
    setArchive(false);
    fail("");
    notify("");
    return true;
  };
  if (editing)
    return <CaseForm existing={c} cancel={() => edit(false)} saved={reload} />;
  const target =
    c.status === "DRAFT"
      ? "COLLECTING_DOCUMENTS"
      : c.status === "READY_FOR_ANALYSIS"
        ? "COLLECTING_DOCUMENTS"
        : "READY_FOR_ANALYSIS";
  return (
    <section className="cases">
      <Link to="/cases" className="text-teal-800 font-semibold">
        ← Investigations
      </Link>
      <header className="panel spread">
        <div className="min-w-0 space-y-2">
          <div className="flex gap-2 items-center flex-wrap">
            <b className="font-mono text-teal-800">{c.case_number}</b>
            <span className="tag">{label(c.status)}</span>
            <strong>{label(c.priority)} priority</strong>
          </div>
          <h1>{c.title}</h1>
          <p>
            <MapPin size={15} className="inline" />{" "}
            {[c.district, c.state, c.country].filter(Boolean).join(", ")} ·
            Created {date(c.created_at)}
          </p>
          {c.is_synthetic_sandbox && (
            <b className="block text-amber-800">
              Synthetic Research Case · {c.source_dataset_case_id} · v
              {c.source_dataset_version}
            </b>
          )}
          {locked && <p>Archived · {c.archive_reason}</p>}
        </div>
        <div className="flex gap-2">
          {locked ? (
            <button
              className="btn primary"
              onClick={() =>
                void run(
                  "/restore",
                  { expected_version },
                  "Investigation restored.",
                )
              }
            >
              Restore
            </button>
          ) : (
            <>
              <button
                className="btn"
                disabled={busy}
                onClick={() => {
                  if (leave()) edit(true);
                }}
              >
                Edit
              </button>
              <button
                className="btn"
                disabled={busy}
                onClick={() => {
                  if (leave()) setArchive(true);
                }}
              >
                Archive
              </button>
            </>
          )}
        </div>
      </header>
      {archive && (
        <form
          className="panel space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            void run(
              "/archive",
              {
                expected_version,
                reason: new FormData(e.currentTarget).get("reason"),
              },
              "Investigation archived.",
            );
          }}
        >
          <label>
            Archive reason
            <input
              required
              minLength={3}
              name="reason"
              maxLength={500}
              onChange={(e) => mark(!!e.target.value)}
            />
          </label>
          <button className="btn primary" disabled={busy}>
            Confirm archive
          </button>{" "}
          <button
            className="btn"
            type="button"
            onClick={() => {
              setArchive(false);
              mark(false);
            }}
          >
            Cancel
          </button>
        </form>
      )}
      <nav
        aria-label="Investigation sections"
        className="flex flex-wrap border-b"
      >
        {tabs.map((t, i) => (
          <button
            key={t}
            disabled={busy}
            aria-current={tab === t ? "page" : undefined}
            className={
              "px-2 sm:px-5 py-3 text-xs sm:text-sm font-semibold border-b-2 " +
              (tab === t
                ? "border-teal-700 text-teal-800"
                : "border-transparent")
            }
            onClick={() => {
              if (t !== tab && leave()) {
                select({ tab: t });
                if (tab === "Documents") reload();
              }
            }}
          >
            {t}
            {(i === 1 || i === 2) && (
              <span className="hidden sm:inline">
                {" "}
                ({i === 1 ? (count ?? documents_count) : notes_count})
              </span>
            )}
          </button>
        ))}
      </nav>
      {error && (
        <p role="alert" className="problem">
          {error}{" "}
          {error.includes("Version conflict") && (
            <button className="btn" onClick={reload}>
              Reload latest
            </button>
          )}
        </p>
      )}
      {(notice || busy) && (
        <p className="tag" role="status">
          {busy
            ? tab === "Documents"
              ? "Uploading and validating…"
              : "Saving…"
            : notice}
        </p>
      )}
      <fieldset
        disabled={busy || archive}
        className="space-y-4 min-w-0"
        key={revision + tab}
      >
        {tab === "Overview" && (
          <div className="grid lg:grid-cols-2 gap-4 items-start">
            <article className="panel space-y-4">
              <h2>Case information</h2>
              <dl className="facts">
                {Object.entries({
                  "Investigation type": label(c.investigation_type),
                  Purpose: c.description,
                  Jurisdiction: c.jurisdiction,
                  "Taluk or tehsil": c.taluk_or_tehsil,
                  Village: c.village,
                  "Record version": c.version,
                }).map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v || "—"}</dd>
                  </div>
                ))}
              </dl>
              <h2>Parcel references</h2>
              <div>
                {parcels.map((p) => (
                  <span className="tag mr-1" key={p.id}>
                    {p.parcel_reference ||
                      p.survey_number ||
                      p.patta_khatian_reference}
                  </span>
                ))}
                {!parcels.length && "No references recorded."}
              </div>
              {!locked && (
                <>
                  <form
                    className="flex items-end gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void run("/parcels", {
                        parcel_reference: new FormData(e.currentTarget).get(
                          "ref",
                        ),
                      });
                    }}
                  >
                    <label className="flex-1">
                      New parcel reference
                      <input
                        name="ref"
                        maxLength={128}
                        required
                        onChange={(e) => mark(!!e.target.value)}
                      />
                    </label>
                    <button className="btn">Add parcel</button>
                  </form>
                  <button
                    className="btn"
                    disabled={
                      target === "READY_FOR_ANALYSIS" && !documents_count
                    }
                    onClick={() =>
                      void run("/transition", {
                        target_status: target,
                        expected_version,
                      })
                    }
                  >
                    {target === "READY_FOR_ANALYSIS"
                      ? "Mark ready for analysis"
                      : "Collect documents"}
                  </button>
                </>
              )}
            </article>
            <article className="panel space-y-3">
              <div className="spread">
                <h2>Document readiness</h2>
                <strong className="text-2xl text-teal-800">
                  {r.readiness_percent}%
                </strong>
              </div>
              <progress
                aria-label="Preparation"
                value={r.readiness_percent}
                max="100"
                className="w-full accent-teal-700 h-2"
              />
              <p>
                {r.completed_count} of {r.total_count} preparation checks
                complete
              </p>
              <ul className="space-y-2">
                {r.items.map((item) => {
                  const Icon = item.completed ? CheckCircle2 : Circle;
                  return (
                    <li className="flex gap-2" key={item.key}>
                      <Icon
                        size={17}
                        className={
                          "shrink-0 mt-0.5 " +
                          (item.completed ? "text-teal-700" : "text-slate-400")
                        }
                      />
                      <span>
                        <span className="sr-only">
                          {item.completed ? "Complete" : "Pending"}
                        </span>
                        {item.label.replaceAll("_", " ")}
                      </span>
                    </li>
                  );
                })}
              </ul>
              {!!r.missing_categories.length && (
                <p>Missing · {r.missing_categories.map(label).join(", ")}</p>
              )}
              <p className="p-3 rounded-lg bg-teal-50 text-teal-900">
                <b>Next step</b> ·{" "}
                {locked
                  ? "Restore to resume collection."
                  : r.recommended_next_action.replaceAll("_", " ")}
              </p>
              <p className="text-xs">
                Project checklist only. No legal determination or AI assessment.
              </p>
            </article>
          </div>
        )}
        {tab === "Notes" && (
          <Notes
            path={path}
            run={run}
            open={r.open_request_ids}
            locked={locked}
            dirty={mark}
          />
        )}
        {tab === "Activity" && <History path={path} />}
        {tab === "Documents" && (
          <CaseDocuments
            onCount={onCount}
            path={path}
            run={run}
            locked={locked}
            dirty={mark}
          />
        )}
      </fieldset>
    </section>
  );
}
