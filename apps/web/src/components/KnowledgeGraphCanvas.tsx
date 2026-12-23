import { useEffect, useImperativeHandle, useRef, forwardRef } from "react";
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import type { GraphEdge, GraphNode } from "../services/graph";

export interface KnowledgeGraphCanvasHandle {
  fit: () => void;
  zoomIn: () => void;
  zoomOut: () => void;
  exportPng: () => string | null;
}

interface Props {
  nodes: GraphNode[];
  edges: GraphEdge[];
  layoutName: "cose" | "breadthfirst" | "circle";
  showEdgeLabels: boolean;
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  highlightedEdgeIds: Set<string>;
  onSelectNode: (node: GraphNode | null) => void;
  onSelectEdge: (edge: GraphEdge | null) => void;
}

const NODE_COLORS: Record<string, string> = {
  PERSON: "#2563EB",
  LAND_PARCEL: "#15803D",
  DOCUMENT: "#D97706",
  ORGANIZATION: "#7C3AED",
  GOVERNMENT_AUTHORITY: "#1E3A5F",
  TRANSACTION: "#0F766E",
  EVENT: "#4F46E5",
};

const NODE_SHAPES: Record<string, string> = {
  PERSON: "ellipse",
  LAND_PARCEL: "round-rectangle",
  DOCUMENT: "rectangle",
  ORGANIZATION: "hexagon",
  GOVERNMENT_AUTHORITY: "octagon",
  TRANSACTION: "diamond",
};

export const KnowledgeGraphCanvas = forwardRef<KnowledgeGraphCanvasHandle, Props>(
  function KnowledgeGraphCanvas(
    {
      nodes,
      edges,
      layoutName,
      showEdgeLabels,
      selectedNodeId,
      selectedEdgeId,
      highlightedEdgeIds,
      onSelectNode,
      onSelectEdge,
    },
    ref,
  ) {
    const containerRef = useRef<HTMLDivElement | null>(null);
    const cyRef = useRef<Core | null>(null);
    const prevLayoutRef = useRef<string>(layoutName);
    const nodeMapRef = useRef<Map<string, GraphNode>>(new Map());
    const edgeMapRef = useRef<Map<string, GraphEdge>>(new Map());
    const onSelectNodeRef = useRef(onSelectNode);
    const onSelectEdgeRef = useRef(onSelectEdge);
    onSelectNodeRef.current = onSelectNode;
    onSelectEdgeRef.current = onSelectEdge;

    useImperativeHandle(ref, () => ({
      fit: () => cyRef.current?.fit(undefined, 36),
      zoomIn: () => {
        const cy = cyRef.current;
        if (cy) cy.zoom(cy.zoom() * 1.25);
      },
      zoomOut: () => {
        const cy = cyRef.current;
        if (cy) cy.zoom(cy.zoom() * 0.8);
      },
      exportPng: () => cyRef.current?.png({ full: true, bg: "#ffffff", scale: 2 }) ?? null,
    }));

    // Initialize Cytoscape strictly once on an empty React-unmanaged DOM div
    useEffect(() => {
      if (!containerRef.current) return;
      const cy = cytoscape({
        container: containerRef.current,
        elements: [],
        style: [
          {
            selector: "node",
            style: {
              label: "data(shortLabel)",
              "background-color": "data(color)",
              shape: "data(shape)" as any,
              color: "#0f172a",
              "font-size": "11px",
              "font-family": "Inter, 'Noto Sans', system-ui, sans-serif",
              "text-valign": "bottom",
              "text-margin-y": 5,
              "text-wrap": "ellipsis",
              "text-max-width": "110px",
              width: 34,
              height: 34,
              "border-width": 2,
              "border-color": "#ffffff",
            },
          },
          {
            selector: "node.selected-node",
            style: {
              "border-color": "#EAB308",
              "border-width": 4,
            },
          },
          {
            selector: "edge",
            style: {
              width: 2,
              "line-color": "#64748b",
              "target-arrow-color": "#64748b",
              "target-arrow-shape": "triangle",
              "curve-style": "bezier",
              "font-size": "9px",
              color: "#334155",
              "text-background-color": "#ffffff",
              "text-background-opacity": 0.85,
              "text-background-padding": "2px",
            },
          },
          {
            selector: "edge.candidate-edge",
            style: {
              "line-style": "dashed",
              "line-color": "#EA580C",
              "target-arrow-shape": "none",
              width: 1.5,
            },
          },
          {
            selector: "edge.highlighted-edge",
            style: {
              "line-color": "#EAB308",
              "target-arrow-color": "#EAB308",
              width: 3.5,
            },
          },
          {
            selector: "edge.show-label",
            style: {
              label: "data(label)",
            },
          },
        ],
        wheelSensitivity: 0.25,
      });

      cy.on("tap", "node", (evt) => {
        const nid = evt.target.id();
        onSelectNodeRef.current(nodeMapRef.current.get(nid) ?? null);
        onSelectEdgeRef.current(null);
      });
      cy.on("tap", "edge", (evt) => {
        const eid = evt.target.id();
        onSelectEdgeRef.current(edgeMapRef.current.get(eid) ?? null);
        onSelectNodeRef.current(null);
      });
      cy.on("tap", (evt) => {
        if (evt.target === cy) {
          onSelectNodeRef.current(null);
          onSelectEdgeRef.current(null);
        }
      });

      const ro = new ResizeObserver(() => {
        cy.resize();
      });
      ro.observe(containerRef.current);
      cyRef.current = cy;

      return () => {
        ro.disconnect();
        cy.destroy();
        cyRef.current = null;
      };
    }, []);

    // Update elements without destroying user-dragged positions unless layout or node set changes
    useEffect(() => {
      const cy = cyRef.current;
      if (!cy) return;

      const existingPos = new Map<string, { x: number; y: number }>();
      cy.nodes().forEach((n) => {
        existingPos.set(n.id(), { ...n.position() });
      });

      nodeMapRef.current = new Map(nodes.map((n) => [n.node_id, n]));
      edgeMapRef.current = new Map(edges.map((e) => [e.edge_id, e]));

      const elems: ElementDefinition[] = [
        ...nodes.map((n) => ({
          data: {
            id: n.node_id,
            shortLabel: n.display_label.length > 22 ? `${n.display_label.slice(0, 20)}…` : n.display_label,
            color: NODE_COLORS[n.node_type] ?? "#475569",
            shape: NODE_SHAPES[n.node_type] ?? "ellipse",
          },
          position: existingPos.get(n.node_id),
        })),
        ...edges.map((e) => ({
          data: {
            id: e.edge_id,
            source: e.source_node_id,
            target: e.target_node_id,
            label: e.relationship_type,
          },
          classes: [
            e.is_candidate_overlay ? "candidate-edge" : "",
            showEdgeLabels ? "show-label" : "",
          ]
            .filter(Boolean)
            .join(" "),
        })),
      ];

      const needsLayout =
        prevLayoutRef.current !== layoutName ||
        nodes.some((n) => !existingPos.has(n.node_id)) ||
        existingPos.size === 0;
      prevLayoutRef.current = layoutName;

      cy.batch(() => {
        cy.elements().remove();
        cy.add(elems);
      });

      if (needsLayout && nodes.length > 0) {
        cy.layout({
          name: layoutName,
          animate: false,
          padding: 40,
        } as any).run();
        cy.fit(undefined, 36);
      }
    }, [nodes, edges, layoutName, showEdgeLabels]);

    // Lightweight selection & path highlight styling without touching layout
    useEffect(() => {
      const cy = cyRef.current;
      if (!cy) return;
      cy.batch(() => {
        cy.nodes().removeClass("selected-node");
        if (selectedNodeId) cy.getElementById(selectedNodeId).addClass("selected-node");
        cy.edges().removeClass("highlighted-edge");
        if (selectedEdgeId) cy.getElementById(selectedEdgeId).addClass("highlighted-edge");
        highlightedEdgeIds.forEach((eid) => cy.getElementById(eid).addClass("highlighted-edge"));
      });
    }, [selectedNodeId, selectedEdgeId, highlightedEdgeIds]);

    return (
      <div
        ref={containerRef}
        aria-label="Interactive Knowledge Graph Canvas"
        className="w-full h-[520px] md:h-[600px] bg-white"
      />
    );
  },
);
