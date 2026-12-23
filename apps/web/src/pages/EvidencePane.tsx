import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  RotateCw,
  Maximize,
  Scan,
  MoveHorizontal,
  BoxSelect,
  Undo2,
} from "lucide-react";
import { type DocumentRecord, type Version, label } from "../services/cases";
import { sourceURL, Integrity, bytes } from "./DocumentLibrary";
export type Box = { x: number; y: number; width: number; height: number };
export type Selection = {
  doc: DocumentRecord;
  version: Version;
  page: number;
  region: Box | null;
  angle: number;
  scale: number;
  fit: "page" | "width";
};
export function original(x: number, y: number, angle: number) {
  switch (angle) {
    case 90:
      return [y, 1 - x];
    case 180:
      return [1 - x, 1 - y];
    case 270:
      return [1 - y, x];
    default:
      return [x, y];
  }
}
export function rectangle(a: number[], b: number[]): Box {
  return {
    x: Math.min(a[0], b[0]),
    y: Math.min(a[1], b[1]),
    width: Math.abs(a[0] - b[0]),
    height: Math.abs(a[1] - b[1]),
  };
}
type Props = {
  name: string;
  path: string;
  item: Selection;
  docs: DocumentRecord[];
  versions: Version[];
  update: (v: Partial<Selection>) => void;
  choose: (d: DocumentRecord, v?: Version) => void;
  verify: () => void;
  locked: boolean;
  caseNumber: string;
};
export function EvidencePane({
  name,
  path,
  item,
  docs,
  versions,
  update,
  choose,
  verify,
  locked,
  caseNumber,
}: Props) {
  const { doc, version: v, page, angle, region, fit, scale } = item;
  const container = useRef<HTMLDivElement>(null);
  const view = useRef<HTMLDivElement>(null);
  const paper = useRef<HTMLDivElement>(null);
  const [size, resize] = useState([400, 480]);
  const [dims, setDims] = useState([1, 1]);
  const [draw, select] = useState(false);
  const activeImage = useRef<HTMLImageElement>(null);
  const [loaded, show] = useState("");
  const [bad, fail] = useState("");
  const drag = useRef<{
    start: number[];
    x: number;
    y: number;
    left: number;
    top: number;
  } | null>(null);
  const root = path + "/documents/" + doc.id;
  const url = sourceURL(root, v.version_number, page);
  const block = !["UNVERIFIED", "VERIFIED"].includes(v.integrity_status);
  const odd = angle % 180 !== 0;
  const w = dims[odd ? 1 : 0],
    h = dims[odd ? 0 : 1];
  const ratio =
    Math.min(
      (size[0] - 16) / w,
      fit === "page" ? (size[1] - 16) / h : Infinity,
    ) * scale;
  useEffect(() => {
    const el = view.current!;
    const measure = () => resize([el.clientWidth, el.clientHeight]);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  useLayoutEffect(() => {
    drag.current = null;
    show("");
    fail("");
    select(false);
    view.current?.scrollTo(0, 0);
  }, [url]);
  const zoom = (factor: number) =>
    update({ scale: Math.min(6, Math.max(0.25, scale * factor)) });
  const reset = () => update({ scale: 1, fit: "page", angle: 0 });
  function turn(n: number) {
    if (n >= 1 && n <= v.page_count) update({ page: n, region: null });
  }
  function point(e: React.PointerEvent) {
    const rect = paper.current!.getBoundingClientRect();
    const clip = (x: number) => Math.min(1, Math.max(0, x));
    return original(
      clip((e.clientX - rect.left) / rect.width),
      clip((e.clientY - rect.top) / rect.height),
      angle,
    );
  }
  function move(e: React.PointerEvent) {
    const d = drag.current;
    if (!d) return;
    if (draw) update({ region: rectangle(d.start, point(e)) });
    else {
      view.current!.scrollLeft = d.left + d.x - e.clientX;
      view.current!.scrollTop = d.top + d.y - e.clientY;
    }
  }
  const tool = (
    title: string,
    Icon: typeof ZoomIn,
    action: () => void,
    disabled = false,
  ) => (
    <button
      title={title}
      aria-label={title}
      className="tool"
      disabled={disabled}
      onClick={action}
    >
      <Icon size={17} />
    </button>
  );
  return (
    <div
      className="evidence-pane min-w-0 bg-white rounded-xl border overflow-hidden"
      ref={container}
      role="region"
      aria-label={name + " evidence"}
    >
      <div className="flex flex-wrap gap-2 p-3">
        <select
          className="flex-1 min-w-0 w-36"
          aria-label={name + " document"}
          value={doc.id}
          onChange={(e) => choose(docs.find((d) => d.id === e.target.value)!)}
        >
          {docs.map((d) => (
            <option key={d.id} value={d.id}>
              {d.original_filename}
              {d.archived_at ? " · Archived" : ""}
            </option>
          ))}
        </select>
        <select
          className="w-28"
          aria-label={name + " version"}
          value={v.id}
          onChange={(e) =>
            choose(
              doc,
              versions.find((ver) => ver.id === e.target.value),
            )
          }
        >
          {versions.map((ver) => (
            <option key={ver.id} value={ver.id}>
              v{ver.version_number}
              {ver.version_number === doc.latest_version.version_number
                ? " · Latest"
                : ""}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-wrap gap-0.5 justify-center items-center border-y py-1 bg-slate-50">
        {tool("Zoom out", ZoomOut, () => zoom(0.8))}
        <small className="w-10 text-center">{Math.round(scale * 100)}%</small>
        {tool("Zoom in", ZoomIn, () => zoom(1.25))}
        {tool("Fit width", MoveHorizontal, () =>
          update({ fit: "width", scale: 1 }),
        )}
        {tool("Fit page", Scan, () => update({ fit: "page", scale: 1 }))}
        {tool("Rotate left", RotateCcw, () =>
          update({ angle: (angle + 270) % 360 }),
        )}
        {tool("Rotate right", RotateCw, () =>
          update({ angle: (angle + 90) % 360 }),
        )}
        {tool("Reset view", Undo2, reset)}
        {tool("Fullscreen", Maximize, () => {
          if (document.fullscreenElement) void document.exitFullscreen();
          else void container.current?.requestFullscreen();
        })}
        <button
          aria-label="Select region"
          title="Select region"
          className="tool"
          aria-pressed={draw}
          onClick={() => select(!draw)}
        >
          <BoxSelect size={17} />
        </button>
      </div>
      <div
        ref={view}
        tabIndex={0}
        aria-label="Evidence page"
        className={
          "evidence-stage " + (draw ? "cursor-crosshair" : "cursor-grab")
        }
        onKeyDown={(e) => {
          if (
            ["+", "=", "-", "0", "r", "ArrowLeft", "ArrowRight"].includes(e.key)
          ) {
            e.preventDefault();
            if (e.key === "r") update({ angle: (angle + 90) % 360 });
            else if (e.key === "0") reset();
            else if (e.key.startsWith("Arrow"))
              turn(page + (e.key === "ArrowRight" ? 1 : -1));
            else zoom(e.key === "-" ? 0.8 : 1.25);
          }
        }}
      >
        {block || bad === url ? (
          <p className="problem m-4" role="alert">
            Preview unavailable. Verify integrity and inspect the source.
          </p>
        ) : (
          <>
            {loaded !== url && (
              <p className="p-3 text-white" role="status">
                Rendering page…
              </p>
            )}
            <div
              style={{
                width: w * ratio,
                height: h * ratio,
                visibility: loaded === url ? "visible" : "hidden",
              }}
              className="relative m-auto"
            >
              <div
                ref={paper}
                className="absolute select-none touch-none"
                style={{
                  width: dims[0] * ratio,
                  height: dims[1] * ratio,
                  top: "50%",
                  left: "50%",
                  transform: "translate(-50%,-50%) rotate(" + angle + "deg)",
                }}
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  drag.current = {
                    start: point(e),
                    x: e.clientX,
                    y: e.clientY,
                    left: view.current!.scrollLeft,
                    top: view.current!.scrollTop,
                  };
                  view.current?.focus({ preventScroll: true });
                }}
                onPointerMove={move}
                onPointerCancel={() => {
                  drag.current = null;
                }}
                onPointerUp={(e) => {
                  if (draw && drag.current) {
                    const box = rectangle(drag.current.start, point(e));
                    update({
                      region:
                        box.width > 0.002 && box.height > 0.002 ? box : null,
                    });
                    select(false);
                  }
                  drag.current = null;
                }}
              >
                <img
                  key={url}
                  ref={activeImage}
                  alt={name + " page " + page}
                  draggable={false}
                  onError={(e) => {
                    if (activeImage.current === e.currentTarget) fail(url);
                  }}
                  onLoad={(e) => {
                    if (activeImage.current !== e.currentTarget) return;
                    setDims([
                      e.currentTarget.naturalWidth,
                      e.currentTarget.naturalHeight,
                    ]);
                    show(url);
                    fail("");
                  }}
                  src={url}
                  className="w-full h-full pointer-events-none bg-white shadow-lg"
                />
                {region && (
                  <div
                    data-testid="region"
                    className="absolute border-2 border-amber-500 bg-amber-300/25 pointer-events-none"
                    style={{
                      left: region.x * 100 + "%",
                      top: region.y * 100 + "%",
                      width: region.width * 100 + "%",
                      height: region.height * 100 + "%",
                    }}
                  />
                )}
              </div>
            </div>
          </>
        )}
      </div>
      <div className="spread p-2 text-xs">
        <div className="flex items-center">
          {tool("Previous page", ChevronLeft, () => turn(page - 1), page === 1)}
          Page {page} of {v.page_count}
          {tool(
            "Next page",
            ChevronRight,
            () => turn(page + 1),
            page === v.page_count,
          )}
        </div>
        {region ? (
          <button
            className="text-teal-800"
            onClick={() => update({ region: null })}
          >
            Clear region
          </button>
        ) : (
          <span>{draw ? "Draw a rectangle" : "Drag to pan"}</span>
        )}
        <Integrity value={v.integrity_status} />
      </div>
      {v.page_count > 1 && !block && (
        <details className="px-3 pb-2">
          <summary>Page thumbnails</summary>
          <div className="flex overflow-auto gap-2">
            {Array.from({ length: v.page_count }, (_, n) => n + 1)
              .filter((n) => Math.abs(n - page) <= 2)
              .map((n) => (
                <button
                  key={v.id + ":" + n}
                  className="shrink-0 p-1"
                  onClick={() => turn(n)}
                >
                  <img
                    loading="lazy"
                    alt={"Page " + n}
                    className="h-16"
                    src={sourceURL(root, v.version_number, n, true)}
                  />
                  {n}
                </button>
              ))}
          </div>
        </details>
      )}
      <details className="border-t p-3">
        <summary>Document metadata</summary>
        <dl className="facts text-xs">
          {Object.entries({
            Case: caseNumber,
            "Document ID": doc.id,
            "Version ID": v.id,
            Filename:
              v.preprocessing_metadata.filename || doc.original_filename,
            Category: label(doc.document_type),
            "Viewing / current":
              "v" + v.version_number + " / v" + doc.current_version_number,
            "File size": bytes(v.file_size_bytes),
            "SHA-256": v.checksum_sha256,
            Uploaded: new Date(v.created_at).toLocaleString(),
            Validation: doc.processing_status,
            Pages: v.page_count,
            Integrity: v.integrity_status,
            Checked: v.verified_at
              ? new Date(v.verified_at).toLocaleString()
              : "Pending",
            Group: doc.group_name,
            "Archive reason": doc.archive_reason,
          }).map(([k, val]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{val || "—"}</dd>
            </div>
          ))}
        </dl>
      </details>
      {!locked && (
        <button className="btn m-2" onClick={verify}>
          Verify integrity
        </button>
      )}
    </div>
  );
}
