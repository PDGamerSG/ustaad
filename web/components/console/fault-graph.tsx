"use client";

import "@xyflow/react/dist/style.css";

import {
  type Edge,
  MarkerType,
  type Node,
  Position,
  ReactFlow,
  useReactFlow,
  useViewportStore,
} from "@xyflow/react";
import { useEffect, useMemo } from "react";
import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { Skeleton } from "@/components/ui/skeleton";
import { get, type Graph, type NodeKind } from "@/lib/api";

const ROW = 78;
const WIDTH = 250;
const columns: Record<NodeKind, number> = {
  symptom: 0,
  dtc: 0,
  fault: 1,
  check: 2,
  component: 2,
  part: 2,
};
const kindName: Record<NodeKind, string> = {
  symptom: "Symptom",
  dtc: "Fault code",
  fault: "Fault",
  check: "Confirmed by",
  component: "Affects",
  part: "Part",
};

function layout(graph: Graph): { nodes: Node[]; edges: Edge[] } {
  const perColumn = [0, 1, 2].map((c) => graph.nodes.filter((n) => columns[n.kind] === c));
  const height = Math.max(...perColumn.map((c) => c.length)) * ROW;
  const nodes = perColumn.flatMap((column, c) =>
    column.map((n, i): Node => ({
      id: n.id,
      position: { x: c * (WIDTH + 110), y: (height - column.length * ROW) / 2 + i * ROW },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      data: {
        label: (
          <span className="block text-left leading-tight">
            <span className="block text-xs opacity-75">{kindName[n.kind]}</span>
            <span className="line-clamp-2" title={n.label}>
              {n.label}
            </span>
          </span>
        ),
      },
      style: {
        width: WIDTH,
        padding: "6px 10px",
        fontSize: 14,
        fontFamily: "inherit",
        borderRadius: 6,
        border: "1px solid var(--input)",
        background: n.kind === "fault" ? "var(--dado)" : "var(--card)",
        color: n.kind === "fault" ? "#fff" : "var(--ink)",
      },
    })),
  );
  const edges = graph.edges.map((e): Edge => ({
    id: `${e.source}-${e.target}`,
    source: e.source,
    target: e.target,
    label: e.weight === null ? undefined : `${Math.round(e.weight * 100)}%`,
    labelStyle: { fontSize: 12, fill: "var(--ink)" },
    labelBgStyle: { fill: "var(--wall)" },
    style: { stroke: "var(--dado)", strokeWidth: 1 + 2.5 * (e.weight ?? 0), opacity: 0.55 },
    markerEnd: { type: MarkerType.ArrowClosed, color: "var(--dado)" },
  }));
  return { nodes, edges };
}

function RefitOnResize() {
  const { fitView } = useReactFlow();
  const width = useViewportStore((s) => s.width);
  useEffect(() => {
    void fitView();
  }, [width, fitView]);
  return null;
}

export function FaultGraph({ faultId }: { faultId: string }) {
  const { data, error, mutate } = useSWR<Graph>(`/graph/${faultId}`, get, {
    revalidateOnFocus: false,
  });
  const flow = useMemo(() => (data ? layout(data) : null), [data]);
  if (error && !data) return <ApiProblem onRetry={() => mutate()} />;
  if (!flow) return <Skeleton className="h-[30rem] w-full" />;
  return (
    <div className="h-[30rem] rounded-lg ring-1 ring-border">
      <ReactFlow
        key={faultId}
        {...flow}
        fitView
        forceColorMode="light"
        style={{ background: "transparent" }}
        minZoom={0.2}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        zoomOnScroll={false}
        preventScrolling={false}
        aria-label="Knowledge graph around the chosen fault"
      >
        <RefitOnResize />
      </ReactFlow>
    </div>
  );
}
