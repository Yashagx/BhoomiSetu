import { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Download,
  GitBranch,
  List,
  Maximize2,
  Network,
  RefreshCw,
  Route as RouteIcon,
  Search,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { KnowledgeGraphCanvasHandle } from "../components/KnowledgeGraphCanvas";
import { listCasesForEntities, type CaseListItem } from "../services/entities";
import {
  findGraphPath,
  getCaseGraph,
  getGraphExportUrl,
  getGraphNeighbourhood,
  type GraphEdge,
  type GraphNode,
  type GraphPayload,
  type PathResult,
} from "../services/graph";

const LazyCanvas = lazy(() =>
  import("../components/KnowledgeGraphCanvas").then((m) => ({ default: m.KnowledgeGraphCanvas })),
);

const LEGEND: [string, string][] = [
  ["PERSON", "#2563EB"],
  ["LAND_PARCEL", "#15803D"],
  ["DOCUMENT", "#D97706"],
  ["ORGANIZATION", "#7C3AED"],
  ["GOV AUTHORITY", "#1E3A5F"],
  ["TRANSACTION", "#0F766E"],
  ["POSSIBLE MATCH", "#EA580C"],
];

export function KnowledgeGraphPage() {
  const canvasRef = useRef<KnowledgeGraphCanvasHandle | null>(null);
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseId, setCaseId] = useState("");
  const [payload, setPayload] = useState<GraphPayload | null>(null);
  const [viewMode, setViewMode] = useState<"graph" | "list">("graph");
  const [layoutName, setLayoutName] = useState<"cose" | "breadthfirst" | "circle">("cose");
  const [includeCandidates, setIncludeCandidates] = useState(false);
  const [showEdgeLabels, setShowEdgeLabels] = useState(true);
  const [nodeTypeFilter, setNodeTypeFilter] = useState("");
  const [search, setSearch] = useState("");
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [pathSrc, setPathSrc] = useState("");
  const [pathTgt, setPathTgt] = useState("");
  const [pathResult, setPathResult] = useState<PathResult | null>(null);
  const [focusedLabel, setFocusedLabel] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void listCasesForEntities()
      .then((res) => {
        const list = Array.isArray(res?.items) ? res.items : [];
        setCases(list);
        if (list[0]) setCaseId(list[0].id);
      })
      .catch(() => setCases([]));
  }, []);

  const loadGraph = async (cid = caseId) => {
    if (!cid) return;
    setBusy(true);
    setError(null);
    setSelectedNode(null);
    setSelectedEdge(null);
    setPathResult(null);
    setFocusedLabel(null);
    try {
      const data = await getCaseGraph(cid, {
        include_candidates: includeCandidates,
        node_types: nodeTypeFilter ? [nodeTypeFilter] : undefined,
        search: search || undefined,
      });
      setPayload(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load knowledge graph.");
      setPayload(null);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (caseId) void loadGraph(caseId);
  }, [caseId, includeCandidates, nodeTypeFilter]);

  const handleFocusNode = async (depth: number) => {
    if (!caseId || !selectedNode) return;
    setBusy(true);
    try {
      const sub = await getGraphNeighbourhood(caseId, selectedNode.node_id, depth, includeCandidates);
      setPayload(sub);
      setFocusedLabel(`${selectedNode.display_label} (${depth}-hop)`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load neighbourhood.");
    } finally {
      setBusy(false);
    }
  };

  const handleFindPath = async () => {
    if (!caseId || !pathSrc || !pathTgt) return;
    setBusy(true);
    try {
      const res = await findGraphPath(caseId, pathSrc, pathTgt, 4, includeCandidates);
      setPathResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Path search failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleExportPng = () => {
    const uri = canvasRef.current?.exportPng();
    if (!uri) return;
    const a = document.createElement("a");
    a.href = uri;
    a.download = `bhoomisetu-graph-${caseId.slice(0, 8)}.png`;
    a.click();
  };

  const highlightedEdgeIds = useMemo(
    () => new Set((pathResult?.steps ?? []).map((s) => s.edge_id)),
    [pathResult],
  );

  const nodeLabelMap = useMemo(
    () => new Map((payload?.nodes ?? []).map((n) => [n.node_id, n.display_label])),
    [payload?.nodes],
  );

  return (
    <div className="space-y-3">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-navy flex items-center gap-2">
            <Network className="h-5 w-5 text-tealbrand" /> Knowledge Graph
          </h1>
          <p className="text-xs text-muted">
            Evidence-grounded NetworkX projection · Cytoscape.js interactive canvas (claims only, not legal ownership).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <select
            value={caseId}
            onChange={(e) => setCaseId(e.target.value)}
            className="rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
            aria-label="Select investigation"
          >
            <option value="">Select investigation…</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title} ({c.state})
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setViewMode((v) => (v === "graph" ? "list" : "graph"))}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs hover:bg-slate-50"
          >
            {viewMode === "graph" ? <List className="h-3.5 w-3.5" /> : <GitBranch className="h-3.5 w-3.5" />}
            {viewMode === "graph" ? "List View" : "Graph View"}
          </button>
          <button
            type="button"
            onClick={() => void loadGraph(caseId)}
            className="inline-flex items-center gap-1 rounded bg-navy px-2.5 py-1.5 text-xs text-white hover:bg-navy-light"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} /> Refresh
          </button>
          {caseId && (
            <>
              <a
                href={getGraphExportUrl(caseId, "json", includeCandidates)}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1.5 text-xs hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" /> JSON
              </a>
              <a
                href={getGraphExportUrl(caseId, "csv", includeCandidates)}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1.5 text-xs hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" /> CSV
              </a>
              {viewMode === "graph" && (
                <button
                  type="button"
                  onClick={handleExportPng}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1.5 text-xs hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" /> PNG
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {/* Controls & Filters */}
      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
        <div className="flex items-center gap-1 rounded border border-slate-300 px-2 py-1">
          <Search className="h-3.5 w-3.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && void loadGraph(caseId)}
            placeholder="Search node…"
            className="w-32 outline-none text-xs"
          />
        </div>
        <select value={nodeTypeFilter} onChange={(e) => setNodeTypeFilter(e.target.value)} className="rounded border border-slate-300 px-2 py-1">
          <option value="">All types</option>
          <option value="PERSON">PERSON</option>
          <option value="LAND_PARCEL">LAND_PARCEL</option>
          <option value="DOCUMENT">DOCUMENT</option>
          <option value="TRANSACTION">TRANSACTION</option>
        </select>
        <select value={layoutName} onChange={(e) => setLayoutName(e.target.value as any)} className="rounded border border-slate-300 px-2 py-1">
          <option value="cose">Force-directed</option>
          <option value="breadthfirst">Hierarchical</option>
          <option value="circle">Circular</option>
        </select>
        <label className="inline-flex items-center gap-1">
          <input type="checkbox" checked={showEdgeLabels} onChange={(e) => setShowEdgeLabels(e.target.checked)} />
          Edge labels
        </label>
        <label className="inline-flex items-center gap-1">
          <input type="checkbox" checked={includeCandidates} onChange={(e) => setIncludeCandidates(e.target.checked)} />
          Possible matches
        </label>
        {focusedLabel && (
          <button type="button" onClick={() => void loadGraph(caseId)} className="rounded bg-amber-100 px-2 py-0.5 text-amber-900">
            Reset focus ({focusedLabel})
          </button>
        )}
        {payload && (
          <span className="ml-auto text-[11px] text-slate-500">
            {payload.statistics.total_nodes} nodes · {payload.statistics.total_relationships} edges ·{" "}
            {payload.statistics.weakly_connected_components} comp
          </span>
        )}
      </div>

      {error && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>}

      {!payload || payload.nodes.length === 0 ? (
        <div className="rounded-lg border border-slate-200 bg-white p-10 text-center text-xs text-slate-600">
          No graph entities available for this investigation yet. Run Document Intelligence and{" "}
          <Link to="/entities" className="text-teal-700 font-medium underline">Discover Entities</Link> first.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-3">
          {/* Main Canvas or Accessible List View */}
          <div className="lg:col-span-3 rounded-lg border border-slate-200 bg-white overflow-hidden">
            {viewMode === "graph" ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px]">
                  <div className="flex flex-wrap items-center gap-2">
                    {LEGEND.map(([lbl, col]) => (
                      <span key={lbl} className="inline-flex items-center gap-1 text-slate-600">
                        <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: col }} />
                        {lbl}
                      </span>
                    ))}
                  </div>
                  <div className="flex items-center gap-1">
                    <button type="button" onClick={() => canvasRef.current?.zoomOut()} className="p-1 rounded hover:bg-slate-200" aria-label="Zoom out"><ZoomOut className="h-3.5 w-3.5" /></button>
                    <button type="button" onClick={() => canvasRef.current?.zoomIn()} className="p-1 rounded hover:bg-slate-200" aria-label="Zoom in"><ZoomIn className="h-3.5 w-3.5" /></button>
                    <button type="button" onClick={() => canvasRef.current?.fit()} className="p-1 rounded hover:bg-slate-200" aria-label="Fit graph"><Maximize2 className="h-3.5 w-3.5" /></button>
                  </div>
                </div>
                <Suspense fallback={<div className="p-10 text-center text-xs text-slate-500">Loading interactive graph canvas…</div>}>
                  <LazyCanvas
                    ref={canvasRef}
                    nodes={payload.nodes}
                    edges={payload.edges}
                    layoutName={layoutName}
                    showEdgeLabels={showEdgeLabels}
                    selectedNodeId={selectedNode?.node_id ?? null}
                    selectedEdgeId={selectedEdge?.edge_id ?? null}
                    highlightedEdgeIds={highlightedEdgeIds}
                    onSelectNode={setSelectedNode}
                    onSelectEdge={setSelectedEdge}
                  />
                </Suspense>
              </>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">Source</th>
                      <th className="px-4 py-2.5">Relationship</th>
                      <th className="px-4 py-2.5">Target</th>
                      <th className="px-4 py-2.5">Evidence</th>
                      <th className="px-4 py-2.5">Review</th>
                      <th className="px-4 py-2.5">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {payload.edges.map((e) => (
                      <tr key={e.edge_id}>
                        <td className="px-4 py-2 font-medium">{nodeLabelMap.get(e.source_node_id) ?? e.source_node_id}</td>
                        <td className="px-4 py-2">{e.relationship_type}</td>
                        <td className="px-4 py-2 font-medium">{nodeLabelMap.get(e.target_node_id) ?? e.target_node_id}</td>
                        <td className="px-4 py-2">{e.evidence_match_status}</td>
                        <td className="px-4 py-2">{e.review_status}</td>
                        <td className="px-4 py-2">
                          {e.source_document_id ? (
                            <Link to={`/cases/${caseId}/documents/${e.source_document_id}/ocr`} className="text-teal-700 hover:underline">
                              Open Evidence
                            </Link>
                          ) : (
                            "—"
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Right / Bottom Inspector + Path Finder */}
          <div className="space-y-3 text-xs">
            <section className="rounded-lg border border-slate-200 bg-white p-3 space-y-2">
              <h2 className="font-semibold text-navy flex items-center gap-1.5">
                <RouteIcon className="h-4 w-4 text-tealbrand" /> Relationship Path Finder
              </h2>
              <select value={pathSrc} onChange={(e) => setPathSrc(e.target.value)} className="w-full rounded border border-slate-300 px-2 py-1">
                <option value="">Source entity…</option>
                {payload.nodes.map((n) => (
                  <option key={n.node_id} value={n.node_id}>{n.display_label} ({n.node_type})</option>
                ))}
              </select>
              <select value={pathTgt} onChange={(e) => setPathTgt(e.target.value)} className="w-full rounded border border-slate-300 px-2 py-1">
                <option value="">Target entity…</option>
                {payload.nodes.map((n) => (
                  <option key={n.node_id} value={n.node_id}>{n.display_label} ({n.node_type})</option>
                ))}
              </select>
              <div className="flex gap-1.5">
                <button type="button" onClick={() => void handleFindPath()} className="flex-1 rounded bg-navy px-2 py-1 text-white">Find Path</button>
                <button type="button" onClick={() => setPathResult(null)} className="rounded border border-slate-300 px-2 py-1">Clear</button>
              </div>
              {pathResult && (
                <div className={`rounded p-2 text-[11px] ${pathResult.found ? "bg-amber-50 border border-amber-200 text-amber-950" : "bg-slate-50 border border-slate-200 text-slate-600"}`}>
                  {pathResult.explanation}
                  {pathResult.warning && <div className="mt-1 font-semibold text-orange-800">{pathResult.warning}</div>}
                </div>
              )}
            </section>

            <section className="rounded-lg border border-slate-200 bg-white p-3 space-y-2">
              <h2 className="font-semibold text-navy">Inspector</h2>
              {selectedNode ? (
                <div className="space-y-1.5">
                  <div className="font-semibold text-slate-900">{selectedNode.display_label}</div>
                  <div className="text-[11px] text-slate-600">Type: {selectedNode.node_type} · Roles: {selectedNode.roles.join(", ") || "—"}</div>
                  <div className="text-[11px] text-slate-600">Mentions: {selectedNode.mention_count} · Docs: {selectedNode.supporting_document_count}</div>
                  <div className="flex flex-wrap gap-1 pt-1">
                    <button type="button" onClick={() => void handleFocusNode(1)} className="rounded border border-slate-300 px-2 py-1 text-[11px]">1-hop</button>
                    <button type="button" onClick={() => void handleFocusNode(2)} className="rounded border border-slate-300 px-2 py-1 text-[11px]">2-hop</button>
                    {selectedNode.source_entity_id && (
                      <Link to={`/cases/${caseId}/entities/${selectedNode.source_entity_id}`} className="rounded bg-teal-700 px-2 py-1 text-[11px] text-white">
                        Profile
                      </Link>
                    )}
                  </div>
                </div>
              ) : selectedEdge ? (
                <div className="space-y-1.5">
                  <div className="font-semibold text-slate-900">{selectedEdge.relationship_type}</div>
                  <div className="text-[11px] text-slate-600">
                    {nodeLabelMap.get(selectedEdge.source_node_id)} → {nodeLabelMap.get(selectedEdge.target_node_id)}
                  </div>
                  <div className="text-[11px] text-slate-600">Evidence: {selectedEdge.evidence_match_status} · {selectedEdge.review_status}</div>
                  {selectedEdge.uncertainty_reason && (
                    <div className="rounded bg-amber-50 border border-amber-200 p-1.5 text-[11px] text-amber-900">
                      {selectedEdge.uncertainty_reason}
                    </div>
                  )}
                  {selectedEdge.source_document_id && (
                    <Link
                      to={`/cases/${caseId}/documents/${selectedEdge.source_document_id}/ocr`}
                      className="inline-block rounded bg-navy px-2 py-1 text-[11px] text-white"
                    >
                      Open Evidence
                    </Link>
                  )}
                </div>
              ) : (
                <div className="text-[11px] text-slate-500">Click any node or relationship edge to inspect details and evidence.</div>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
