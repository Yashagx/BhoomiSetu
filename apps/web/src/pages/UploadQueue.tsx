import { useRef, useState } from "react";
import { UploadCloud, X } from "lucide-react";
import { categories, label, send, useData } from "../services/cases";
import { getApiBaseUrl } from "../services/api";

type Entry = {
  id: string;
  name: string;
  category: string;
  size: number;
  status: string;
  reason: string;
  checksum: string;
  file?: File;
  percent?: number;
};
type Batch = {
  id: string;
  items: Entry[];
  created_at: string;
  counts: Record<string, number>;
};
type Limits = {
  remaining: number;
  limit: number;
  max_bytes: number;
  batches: Batch[];
};

export function fileIssue(f: File, max: number) {
  if (!f.size) return "Empty file";
  if (f.size > max) return "Size exceeds the case limit";
  if (!/\.(jpe?g|png|pdf)$/i.test(f.name)) return "Use PNG, JPEG or PDF";
  if (
    f.name.includes("..") ||
    /^[. ]|[<>:"|?*\\/\u202a-\u202e]/.test(f.name) ||
    f.name.length > 200
  )
    return "Unsafe filename";
  return "";
}
async function hash(f: File) {
  const digest = await crypto.subtle.digest("SHA-256", await f.arrayBuffer());
  return Array.from(new Uint8Array(digest), (v) =>
    v.toString(16).padStart(2, "0"),
  ).join("");
}
function transfer(path: string, file: File, progress: (v: number) => void) {
  return new Promise<Entry>((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", getApiBaseUrl() + path);
    request.responseType = "json";
    request.timeout = 90000;
    request.upload.onprogress = (e) => {
      if (e.lengthComputable) progress(Math.floor((e.loaded / e.total) * 100));
    };
    request.onload = () =>
      request.status === 200
        ? resolve(request.response)
        : reject(
            new Error(
              request.response?.message || "Upload failed. Check batch status.",
            ),
          );
    request.ontimeout = request.onerror = () =>
      reject(new Error("Connection lost. Retry with this file."));
    const data = new FormData();
    data.append("file", file);
    request.send(data);
  });
}
export function UploadQueue({
  path,
  dirty,
  done,
}: {
  path: string;
  dirty: (state: boolean) => void;
  done: () => void;
}) {
  const endpoint = path + "/batches";
  const limits = useData<Limits>(endpoint);
  const [list, set] = useState<Entry[]>([]);
  const [batch, register] = useState("");
  const [bulk, assign] = useState("unknown");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const registration = useRef({ payload: "", id: "" });
  const cancel = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  const count = (state: string) =>
    list.filter((i) => i.status === state).length;
  const patch = (id: string, values: Partial<Entry>) =>
    set((old) => old.map((i) => (i.id === id ? { ...i, ...values } : i)));
  const available = limits.data?.remaining ?? 0;
  function add(files: FileList) {
    if (busy || batch || !limits.data) return;
    if (list.length + files.length > 200) {
      fail("Select at most 200 items for review.");
      return;
    }
    const incoming = Array.from(files, (file) => {
      const reason = fileIssue(file, limits.data!.max_bytes);
      return {
        id: crypto.randomUUID(),
        name: file.name,
        category: bulk,
        size: file.size,
        status: reason ? "REJECTED" : "READY",
        reason,
        file,
        checksum: "",
      };
    });
    fail("");
    set([...list, ...incoming]);
    dirty(true);
  }
  function reset() {
    set([]);
    register("");
    fail("");
    dirty(false);
  }
  async function run(only?: string) {
    if (busy) return;
    wait(true);
    cancel.current = false;
    fail("");
    let id = batch;
    try {
      let work = list.filter(
        (i) =>
          i.file &&
          (!only || i.id === only) &&
          ["READY", "QUEUED", "FAILED"].includes(i.status),
      );
      if (work.length > available)
        throw Error("Remove files or archive documents to free capacity.");
      if (!id) {
        const items = [];
        for (const item of work) {
          patch(item.id, { status: "VALIDATING" });
          const checksum = await hash(item.file!);
          items.push({
            id: item.id,
            name: item.name,
            category: item.category,
            size: item.size,
            checksum,
          });
          patch(item.id, { checksum, status: "READY" });
        }
        const payload = JSON.stringify(items);
        if (registration.current.payload !== payload)
          registration.current = { payload, id: crypto.randomUUID() };
        id = registration.current.id;
        const created = await send<Batch>(endpoint, { id, items });
        const terminal = new Set(
          created.items
            .filter((i) => !["QUEUED", "FAILED"].includes(i.status))
            .map((i) => i.id),
        );
        work = work.filter((i) => !terminal.has(i.id));
        register(created.id);
        for (const item of created.items) patch(item.id, item);
      }
      const url = endpoint + "/" + id;
      async function worker() {
        while (work.length && !cancel.current) {
          const item = work.shift()!;
          patch(item.id, {
            status: "UPLOADING",
            reason: "",
            percent: undefined,
          });
          try {
            const result = await transfer(
              url + "/items/" + item.id,
              item.file!,
              (percent) => patch(item.id, { percent }),
            );
            patch(item.id, {
              ...result,
              file: result.status === "FAILED" ? item.file : undefined,
            });
          } catch (e) {
            patch(item.id, { status: "FAILED", reason: (e as Error).message });
          }
        }
      }
      await Promise.all([worker(), worker()]);
      if (cancel.current) {
        const response = await send<Batch>(url + "/cancel", {});
        for (const item of response.items) patch(item.id, item);
      }
      dirty(false);
      done();
      limits.retry();
    } catch (e) {
      fail((e as Error).message);
      set((old) =>
        old.map((i) =>
          i.status === "VALIDATING" ? { ...i, status: "READY" } : i,
        ),
      );
    } finally {
      wait(false);
    }
  }
  async function reselect(i: Entry, f?: File) {
    if (!f) return;
    if (
      f.name !== i.name ||
      f.size !== i.size ||
      (await hash(f)) !== i.checksum
    ) {
      fail("Select the original file with the same name and checksum.");
      return;
    }
    patch(i.id, { file: f });
    fail("");
    dirty(true);
  }
  const choices = categories.map((c) => (
    <option key={c} value={c}>
      {label(c)}
    </option>
  ));
  return (
    <div className="panel space-y-4">
      <div className="spread">
        <h2>Upload queue</h2>
        <span>
          {limits.data
            ? available +
              " active slots available · " +
              limits.data.max_bytes / 1024 ** 2 +
              " MB per file"
            : limits.error || "Checking capacity…"}
        </span>
      </div>
      {!batch && (
        <>
          <input
            className="sr-only"
            aria-label="Choose multiple files"
            type="file"
            multiple
            ref={input}
            accept=".png,.jpg,.jpeg,.pdf"
            onChange={(e) => {
              if (e.target.files) add(e.target.files);
              e.target.value = "";
            }}
          />
          <button
            className="w-full rounded-lg border-2 border-dashed border-teal-300 bg-teal-50/60 p-5 text-teal-900 hover:bg-teal-50 disabled:opacity-60"
            disabled={busy || !limits.data}
            onClick={() => input.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              add(e.dataTransfer.files);
            }}
          >
            <UploadCloud className="mx-auto mb-1" />
            <b>Choose files or drop them here</b>
            <br />
            PNG, JPG and PDF · Review categories before submitting
          </button>
        </>
      )}
      {!!list.length && (
        <>
          {!batch && (
            <div className="spread">
              <label>
                Category for all files
                <select
                  disabled={busy}
                  value={bulk}
                  onChange={(e) => {
                    assign(e.target.value);
                    set(list.map((i) => ({ ...i, category: e.target.value })));
                  }}
                >
                  {choices}
                </select>
              </label>
              <p>Assigned by you · Server validation follows upload</p>
            </div>
          )}
          <ul className="divide-y">
            {list.map((i) => (
              <li
                key={i.id}
                className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_12rem_minmax(0,1fr)_auto] items-center gap-2 py-3"
              >
                <div>
                  <b>{i.name}</b>
                  <p className="text-xs">
                    {i.name.split(".").pop()?.toUpperCase()} ·{" "}
                    {i.size.toLocaleString()} bytes
                  </p>
                </div>
                {batch ? (
                  <span>{label(i.category)}</span>
                ) : (
                  <select
                    aria-label={"Category for " + i.name}
                    value={i.category}
                    disabled={busy}
                    onChange={(e) => patch(i.id, { category: e.target.value })}
                  >
                    {choices}
                  </select>
                )}
                <div>
                  <strong
                    className={
                      ["FAILED", "REJECTED", "DUPLICATE"].includes(i.status)
                        ? "text-amber-800"
                        : "text-teal-800"
                    }
                  >
                    {label(i.status)}
                  </strong>
                  {i.status === "UPLOADING" && (
                    <progress
                      max="100"
                      value={i.percent}
                      aria-label="Bytes sent"
                      className="block max-w-full"
                    />
                  )}
                  <p className="text-xs">
                    {i.reason ||
                      (i.status === "COMPLETED"
                        ? "Validated"
                        : i.status === "READY"
                          ? "Local checks passed"
                          : "")}
                  </p>
                </div>
                {!busy &&
                  (!batch ? (
                    <button
                      aria-label={"Remove " + i.name}
                      onClick={() => {
                        set(list.filter((v) => v.id !== i.id));
                        dirty(list.length > 1);
                      }}
                    >
                      <X size={18} />
                    </button>
                  ) : ["FAILED", "QUEUED"].includes(i.status) ? (
                    i.file ? (
                      <button className="btn" onClick={() => void run(i.id)}>
                        Retry
                      </button>
                    ) : (
                      <label>
                        Reselect original
                        <input
                          className="max-w-40"
                          type="file"
                          onChange={(e) =>
                            void reselect(i, e.target.files?.[0])
                          }
                        />
                      </label>
                    )
                  ) : null)}
              </li>
            ))}
          </ul>
          <div className="spread">
            <b role="status">
              {count("COMPLETED")} successful · {count("DUPLICATE")} duplicate ·{" "}
              {count("REJECTED")} rejected · {count("FAILED")} failed
            </b>
            <div className="flex flex-wrap gap-2">
              {busy ? (
                <button
                  className="btn"
                  onClick={() => {
                    cancel.current = true;
                  }}
                >
                  Cancel pending
                </button>
              ) : (
                <>
                  <button className="btn" onClick={reset}>
                    Clear queue
                  </button>
                  {!batch ? (
                    <button
                      className="btn primary"
                      disabled={!count("READY") || count("READY") > available}
                      onClick={() => void run()}
                    >
                      Upload {count("READY")}{" "}
                      {count("READY") === 1 ? "file" : "files"}
                    </button>
                  ) : (
                    <>
                      {count("QUEUED") > 0 && (
                        <button
                          className="btn"
                          onClick={async () => {
                            try {
                              const b = await send<Batch>(
                                endpoint + "/" + batch + "/cancel",
                                {},
                              );
                              set(b.items);
                              limits.retry();
                            } catch (e) {
                              fail((e as Error).message);
                            }
                          }}
                        >
                          Cancel pending
                        </button>
                      )}
                      {list.some(
                        (i) =>
                          i.file && ["FAILED", "QUEUED"].includes(i.status),
                      ) && (
                        <button
                          className="btn primary"
                          onClick={() => void run()}
                        >
                          Retry eligible files
                        </button>
                      )}
                    </>
                  )}
                </>
              )}
            </div>
          </div>
          {!batch && count("READY") > available && (
            <p className="problem">
              Remove files to fit the remaining capacity.
            </p>
          )}
        </>
      )}
      {error && (
        <p className="problem" role="alert">
          {error}
        </p>
      )}
      {!!limits.data?.batches?.length && (
        <details>
          <summary className="cursor-pointer">
            Recent batches · Review or resume
          </summary>
          <p className="my-2">
            After a refresh, reselect the original files for unfinished items.
          </p>
          {limits.data.batches.map((b) => (
            <button
              key={b.id}
              disabled={busy || (!batch && !!list.length)}
              className="block text-left text-teal-800 py-2"
              onClick={() => {
                register(b.id);
                set(b.items);
                fail("");
              }}
            >
              {new Date(b.created_at).toLocaleString()} ·{" "}
              {Object.entries(b.counts)
                .map(([k, n]) => n + " " + label(k))
                .join(" · ")}
            </button>
          ))}
        </details>
      )}
    </div>
  );
}
