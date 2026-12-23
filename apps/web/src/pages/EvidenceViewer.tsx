import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeftRight, Columns2 } from "lucide-react";
import { fetchJson } from "../services/api";
import {
  base,
  categories,
  type Case,
  type DocumentRecord as Doc,
  type Version,
  label,
  send,
  useData,
  useGuard,
} from "../services/cases";
import { Pending } from "./CaseIndex";
import { EvidencePane, type Selection, type Box } from "./EvidencePane";
import { bytes, Integrity, reviews } from "./DocumentLibrary";

type Ref = {
  version_id: string;
  document_id: string;
  page: number;
  region: Box | null;
  version_number: number;
};
type Observation = {
  id: string;
  left: Ref;
  right: Ref;
  category: string;
  title: string;
  description: string;
  actor: string;
  review_status: string;
  created_at: string;
};
const notes = [
  "name_difference",
  "survey_reference_difference",
  "measurement_difference",
  "date_difference",
  "missing_information",
  "document_reference_mismatch",
  "other_observation",
];
const opts = (values: string[]) =>
  values.map((v) => (
    <option key={v} value={v}>
      {label(v)}
    </option>
  ));
const selection = (doc: Doc, v?: Version): Selection => ({
  doc,
  version: v || doc.latest_version,
  page: 1,
  angle: 0,
  scale: 1,
  fit: "page",
  region: null,
});
const ref = (item: Selection) => ({
  document_id: item.doc.id,
  version_id: item.version.id,
  page: item.page,
  region: item.region,
});
export function EvidenceViewer() {
  const path = base + "/" + useParams().id;
  const [params] = useSearchParams();
  const result = useData<Doc[]>(path + "/documents");
  const info = useData<Case>(path);
  if (!result.data) return <Pending {...result} />;
  if (!info.data) return <Pending {...info} />;
  const first = result.data.find((d) => d.id === params.get("doc"));
  if (!first) return <p role="alert">Document unavailable in this case.</p>;
  return (
    <Workbench
      key={path + first.id}
      initial={first}
      all={result.data}
      info={info.data}
      path={path}
      history={params.has("history")}
      compare={params.has("compare")}
    />
  );
}
function Workbench({
  initial,
  all,
  info,
  path,
  history,
  compare,
}: {
  initial: Doc;
  all: Doc[];
  info: Case;
  path: string;
  history: boolean;
  compare: boolean;
}) {
  const [docs, setDocs] = useState(all);
  const [items, set] = useState([
    selection(initial),
    selection(all.find((d) => d.id !== initial.id) || initial),
  ]);
  const [dual, toggle] = useState(compare);
  const [linked, link] = useState(false);
  const [changes, refresh] = useState(0);
  const [page, turn] = useState(1);
  const observations = useData<Observation[]>(
    path + "/observations?page=" + page,
    changes,
  );
  const [versions, cache] = useState<Record<string, Version[]>>({});
  const [error, fail] = useState("");
  const [notice, say] = useState("");
  const [busy, wait] = useState(false);
  const [dirty, mark] = useState(false);
  const key = useRef(crypto.randomUUID());
  useGuard(dirty);
  const left = items[0],
    doc = left.doc;
  const root = path + "/documents/";
  const locked = info.status === "ARCHIVED";
  const same = items[0].version.id === items[1].version.id;
  const ids = Array.from(
    new Set(items.slice(0, dual ? 2 : 1).map((i) => i.doc.id)),
  );
  async function historyOf(id: string) {
    if (versions[id]) return versions[id];
    const { data } = await fetchJson<Version[]>(root + id + "/versions");
    cache((old) => ({ ...old, [id]: data }));
    return data;
  }
  useEffect(() => {
    for (const id of ids) void historyOf(id).catch((e) => fail(e.message));
  }, [ids.join(",")]);
  function choose(index: number, d: Doc, v?: Version) {
    set((old) => old.map((it, n) => (n === index ? selection(d, v) : it)));
    say("");
    fail("");
  }
  function update(index: number, patch: Partial<Selection>) {
    set((old) =>
      old.map((it, n) =>
        n === index
          ? { ...it, ...patch }
          : linked && dual && patch.scale !== undefined
            ? { ...it, scale: patch.scale, fit: patch.fit || it.fit }
            : it,
      ),
    );
  }
  async function action(work: () => Promise<void>) {
    if (busy) return;
    wait(true);
    say("");
    fail("");
    try {
      await work();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function replace(d: Doc) {
    const { data } = await fetchJson<Version[]>(root + d.id + "/versions");
    cache((old) => ({ ...old, [d.id]: data }));
    setDocs((old) => old.map((v) => (v.id === d.id ? d : v)));
    set((old) =>
      old.map((it, i) =>
        it.doc.id !== d.id ? it : i === 0 ? selection(d) : { ...it, doc: d },
      ),
    );
  }
  function verify(i: Selection) {
    void action(async () => {
      const url = root + i.doc.id + "/versions/" + i.version.id;
      const result = await send<Version>(url + "/verify", {});
      const state = (await fetchJson<{ reason: string }>(url + "/eligibility"))
        .data;
      cache((old) => ({
        ...old,
        [i.doc.id]: (old[i.doc.id] || [result]).map((v) =>
          v.id === result.id ? result : v,
        ),
      }));
      set((old) =>
        old.map((it) =>
          it.version.id === result.id ? { ...it, version: result } : it,
        ),
      );
      say(
        "Integrity · " +
          label(result.integrity_status) +
          " · " +
          state.reason +
          " · OCR has not run.",
      );
    });
  }
  function reopen(o: Observation) {
    void action(async () => {
      const selections = await Promise.all(
        [o.left, o.right].map(async (r) => {
          const d = docs.find((d) => d.id === r.document_id);
          const v = (await historyOf(r.document_id)).find(
            (v) => v.id === r.version_id,
          );
          if (!d || !v) throw Error("A referenced version is unavailable.");
          return { ...selection(d, v), page: r.page, region: r.region };
        }),
      );
      set(selections);
      toggle(true);
      window.scrollTo(0, 0);
    });
  }
  function save(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    void action(async () => {
      await send(path + "/observations", {
        ...data,
        id: key.current,
        left: ref(left),
        right: ref(items[1]),
      });
      key.current = crypto.randomUUID();
      form.reset();
      mark(false);
      say("Human observation saved with both source versions.");
      turn(1);
      refresh(changes + 1);
    });
  }
  const pos = docs.findIndex((d) => d.id === doc.id);
  function navigate(delta: number) {
    choose(0, docs[(pos + delta + docs.length) % docs.length]);
  }
  return (
    <section className="cases review-workspace">
      <div className="spread">
        <Link
          className="font-semibold text-teal-800"
          to={"/documents?case_id=" + info.id}
        >
          ← Document Library
        </Link>
        <Link to={"/cases/" + info.id + "?tab=Documents"}>
          {info.case_number} · {info.title}
        </Link>
      </div>
      <div className="spread">
        <h1>{dual ? "Compare evidence" : "Document viewer"}</h1>
        <div className="flex flex-wrap gap-2 items-center">
          {dual ? (
            <>
              <label>
                <input
                  type="checkbox"
                  checked={linked}
                  onChange={(e) => {
                    link(e.target.checked);
                    if (e.target.checked)
                      update(1, { scale: left.scale, fit: left.fit });
                  }}
                />{" "}
                Link zoom
              </label>
              <button className="btn" onClick={() => set([items[1], items[0]])}>
                <ArrowLeftRight size={16} />
                Swap
              </button>
            </>
          ) : (
            <>
              <button
                className="btn"
                disabled={docs.length < 2}
                onClick={() => navigate(-1)}
              >
                Previous document
              </button>
              <button
                className="btn"
                disabled={docs.length < 2}
                onClick={() => navigate(1)}
              >
                Next document
              </button>
            </>
          )}
          <button
            className="btn primary"
            onClick={() => {
              if (!dirty || confirm("Discard unsaved observation?")) {
                mark(false);
                toggle(!dual);
              }
            }}
          >
            <Columns2 size={16} />
            {dual ? "Single view" : "Compare"}
          </button>
        </div>
      </div>
      {info.is_synthetic_sandbox && (
        <strong className="text-amber-800">Synthetic Research Case</strong>
      )}
      {dual && same && (
        <p className="problem">
          Select a different document or a different version on the right.
        </p>
      )}
      {error && (
        <p className="problem" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="tag" role="status">
          {notice}
        </p>
      )}
      <fieldset
        className={
          "grid gap-3 min-w-0 items-start " + (dual ? "lg:grid-cols-2" : "")
        }
        disabled={busy}
      >
        {items.slice(0, dual ? 2 : 1).map((item, i) => (
          <EvidencePane
            key={i}
            item={item}
            path={path}
            docs={docs}
            caseNumber={info.case_number}
            versions={versions[item.doc.id] || [item.version]}
            name={i ? "Right" : "Left"}
            update={(patch) => update(i, patch)}
            choose={(d, v) => choose(i, d, v)}
            locked={locked}
            verify={() => verify(item)}
          />
        ))}
      </fieldset>
      <p className="text-xs">
        Focus a page for shortcuts · + / − zoom · 0 reset · R rotate · ← / →
        change page. Select region and drag to mark a source.
      </p>
      {dual && !locked && (
        <form
          className="panel space-y-3"
          onSubmit={save}
          onChange={() => mark(true)}
        >
          <h2>Human observation</h2>
          <p>
            Record a manual comparison for review. No finding or legal
            conclusion is generated.
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            {items.map((it, i) => (
              <p key={i} className="tag">
                {it.doc.original_filename} · v{it.version.version_number} · page{" "}
                {it.page} · {it.region ? "region selected" : "whole page"}
              </p>
            ))}
          </div>
          <label>
            Observation title
            <input required maxLength={160} name="title" />
          </label>
          <label>
            Description
            <textarea name="description" required rows={3} maxLength={4000} />
          </label>
          <div className="flex flex-wrap gap-3 items-end">
            <label>
              Observation category<select name="category">{opts(notes)}</select>
            </label>
            <label>
              Review status<select name="review_status">{opts(reviews)}</select>
            </label>
            <button disabled={busy || same} className="btn primary">
              Save observation
            </button>
          </div>
        </form>
      )}
      <details className="panel space-y-4" open={history || undefined}>
        <summary>Version history · {doc.original_filename}</summary>
        {versions[doc.id]?.map((v) => (
          <div key={v.id} className="space-y-2 border-t pt-3">
            <div className="spread">
              <b>
                v{v.version_number} ·{" "}
                {v.id === doc.latest_version.id ? "Current" : "Historical"} ·{" "}
                {v.preprocessing_metadata.filename || doc.original_filename}
              </b>
              <Integrity value={v.integrity_status} />
            </div>
            <p>
              {new Date(v.created_at).toLocaleString()} ·{" "}
              {bytes(v.file_size_bytes)} ·{" "}
              {v.replacement_reason || "No replacement reason supplied"}
            </p>
            <p className="font-mono text-xs break-all">{v.checksum_sha256}</p>
            <button className="btn" onClick={() => choose(0, doc, v)}>
              View v{v.version_number}
            </button>{" "}
            {v.id !== left.version.id && (
              <button
                className="btn"
                onClick={() => {
                  choose(1, doc, v);
                  toggle(true);
                  window.scrollTo(0, 0);
                }}
              >
                Compare with v{v.version_number}
              </button>
            )}
          </div>
        ))}
        {!locked && !doc.archived_at && (
          <form
            className="flex gap-3 items-end flex-wrap"
            onSubmit={(e) => {
              e.preventDefault();
              const f = e.currentTarget;
              const data = new FormData(f);
              void action(async () => {
                await replace(
                  await send<Doc>(root + doc.id + "/versions", data),
                );
                f.reset();
                say("New version saved. Earlier evidence remains available.");
              });
            }}
          >
            <label className="min-w-0 flex-1 basis-52">
              New version
              <input
                name="file"
                required
                type="file"
                accept=".png,.jpeg,.jpg,.pdf"
              />
            </label>
            <label>
              Replacement reason
              <input name="reason" maxLength={500} required />
            </label>
            <button disabled={busy} className="btn primary">
              Upload version
            </button>
          </form>
        )}
      </details>
      {!locked && !doc.archived_at && (
        <details className="panel">
          <summary>Classification, grouping and review</summary>
          <form
            key={doc.id + doc.revision}
            className="grid sm:grid-cols-2 gap-3 mt-3"
            onSubmit={(e) => {
              e.preventDefault();
              const body = Object.fromEntries(new FormData(e.currentTarget));
              void action(async () => {
                await replace(
                  await send<Doc>(
                    root + doc.id,
                    { ...body, revision: doc.revision, action: "edit" },
                    "PATCH",
                  ),
                );
                say("Document details saved.");
              });
            }}
          >
            <label>
              Manual category
              <select name="document_type" defaultValue={doc.document_type}>
                {opts(Array.from(new Set([doc.document_type, ...categories])))}
              </select>
            </label>
            <label>
              Document group
              <input
                name="group_name"
                maxLength={96}
                defaultValue={doc.group_name || ""}
              />
            </label>
            <label>
              Review status
              <select name="review_status" defaultValue={doc.review_status}>
                {opts(reviews)}
              </select>
            </label>
            <label>
              Language hint
              <input
                maxLength={16}
                name="language_hint"
                defaultValue={doc.primary_language || ""}
              />
            </label>
            <button className="btn primary" disabled={busy}>
              Save metadata
            </button>
          </form>
        </details>
      )}
      <div className="panel space-y-3">
        <h2>Case observations</h2>
        {!observations.data ? (
          <Pending {...observations} />
        ) : !observations.data.length ? (
          "No human observations recorded."
        ) : (
          observations.data.map((o) => (
            <article key={o.id} className="border-t pt-3 space-y-2">
              <div className="spread">
                <b>{o.title}</b>
                <button className="btn" onClick={() => reopen(o)}>
                  Reopen sources
                </button>
              </div>
              <p>{o.description}</p>
              <p>
                {label(o.category)} · {label(o.review_status)} ·{" "}
                {label(o.actor)} · {new Date(o.created_at).toLocaleString()}
              </p>
              {[o.left, o.right].map((r) => (
                <p key={r.version_id} className="text-xs">
                  {docs.find((d) => d.id === r.document_id)?.original_filename}{" "}
                  · v{r.version_number} · page {r.page} ·{" "}
                  {r.region ? "region" : "page level"}
                </p>
              ))}
            </article>
          ))
        )}
        {page > 1 && (
          <button className="btn" onClick={() => turn(page - 1)}>
            Previous observations
          </button>
        )}
        {observations.data?.length === 25 && (
          <button className="btn" onClick={() => turn(page + 1)}>
            More observations
          </button>
        )}
      </div>
    </section>
  );
}
