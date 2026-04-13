"use client";

import { memo, useCallback, useMemo, useRef, type DragEvent } from "react";
import {
  Background,
  type Connection,
  Controls,
  type Edge as FlowEdge,
  Handle,
  MiniMap,
  type Node as FlowNode,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from "reactflow";
import { useShallow } from "zustand/react/shallow";

import type { GraphNode as DomainNode } from "@/lib/types";
import { nodeAccent, stringifyValue, titleForNodeType } from "@/lib/utils";
import { useEditorStore } from "@/store/editor-store";

const WorkflowNode = memo(
  function WorkflowNode({ data }: { data: { node: DomainNode; selected: boolean } }) {
    const node = data.node;
    const summaryEntries = Object.entries(node.config).slice(0, 2);

    return (
      <div
        className={`min-w-[220px] rounded-md border px-3 py-3 shadow-panel ${nodeAccent(
          node.type,
        )} ${data.selected ? "ring-2 ring-accent/60" : ""}`}
      >
        <Handle type="target" position={Position.Left} className="!border-none !bg-accentCool" />
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">{node.name}</p>
            <p className="mt-1 text-[11px] uppercase tracking-wide text-muted">
              {titleForNodeType(node.type)}
            </p>
          </div>
        </div>
        {node.description ? (
          <p className="mt-3 line-clamp-2 text-xs leading-5 text-muted">{node.description}</p>
        ) : null}
        {summaryEntries.length > 0 ? (
          <div className="mt-3 space-y-1">
            {summaryEntries.map(([key, value]) => (
              <div
                key={key}
                className="flex items-center justify-between gap-3 rounded-md bg-black/10 px-2 py-1"
              >
                <span className="text-[11px] uppercase tracking-wide text-muted">{key}</span>
                <span className="max-w-[120px] truncate text-xs">
                  {stringifyValue(value).replace(/\n/g, " ")}
                </span>
              </div>
            ))}
          </div>
        ) : null}
        <Handle type="source" position={Position.Right} className="!border-none !bg-accent" />
      </div>
    );
  },
  (previous, next) =>
    previous.data.node === next.data.node && previous.data.selected === next.data.selected,
);

const nodeTypes = {
  workflowNode: WorkflowNode,
};

const EMPTY_NODES: DomainNode[] = [];
const EMPTY_EDGES: Array<{ id: string; source: string; target: string; label?: string | null }> =
  [];

function CanvasInner() {
  const {
    domainNodes,
    domainEdges,
    selectedNodeId,
    setSelectedNodeId,
    setNodePosition,
    connectNodes,
    removeNode,
    removeEdge,
    addNodeFromComponent,
  } = useEditorStore(
    useShallow((state) => ({
      domainNodes: state.activeProject?.document.nodes ?? EMPTY_NODES,
      domainEdges: state.activeProject?.document.edges ?? EMPTY_EDGES,
      selectedNodeId: state.selectedNodeId,
      setSelectedNodeId: state.setSelectedNodeId,
      setNodePosition: state.setNodePosition,
      connectNodes: state.connectNodes,
      removeNode: state.removeNode,
      removeEdge: state.removeEdge,
      addNodeFromComponent: state.addNodeFromComponent,
    })),
  );
  const { screenToFlowPosition } = useReactFlow();
  const nodeCacheRef = useRef<Map<string, FlowNode>>(new Map());
  const edgeCacheRef = useRef<Map<string, FlowEdge>>(new Map());

  const nodes = useMemo(() => {
    const nextCache = new Map<string, FlowNode>();
    const mapped = domainNodes.map((node) => {
      const selected = node.id === selectedNodeId;
      const previous = nodeCacheRef.current.get(node.id);
      if (previous && previous.data.node === node && previous.data.selected === selected) {
        nextCache.set(node.id, previous);
        return previous;
      }
      const nextNode: FlowNode = {
        id: node.id,
        type: "workflowNode",
        position: node.position,
        data: {
          node,
          selected,
        },
      };
      nextCache.set(node.id, nextNode);
      return nextNode;
    });
    nodeCacheRef.current = nextCache;
    return mapped;
  }, [domainNodes, selectedNodeId]);

  const edges = useMemo(() => {
    const nextCache = new Map<string, FlowEdge>();
    const mapped = domainEdges.map((edge) => {
      const previous = edgeCacheRef.current.get(edge.id);
      if (
        previous &&
        previous.source === edge.source &&
        previous.target === edge.target &&
        previous.label === edge.label
      ) {
        nextCache.set(edge.id, previous);
        return previous;
      }
      const nextEdge: FlowEdge = {
        ...edge,
        animated: edge.label === "llm",
        style: {
          stroke: edge.label === "tool" ? "#ff9b54" : edge.label === "llm" ? "#4dd4c0" : "#6b746f",
          strokeWidth: 1.5,
        },
        labelStyle: { fill: "#cdd4cf", fontSize: 10 },
        labelBgStyle: { fill: "#121514" },
      };
      nextCache.set(edge.id, nextEdge);
      return nextEdge;
    });
    edgeCacheRef.current = nextCache;
    return mapped;
  }, [domainEdges]);

  const handleDrop = useCallback(
    (event: DragEvent<HTMLDivElement>) => {
      event.preventDefault();
      const componentId = event.dataTransfer.getData("application/x-nat-component");
      if (!componentId) return;
      const flowPosition = screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      });
      void addNodeFromComponent(componentId, flowPosition);
    },
    [addNodeFromComponent, screenToFlowPosition],
  );

  const handleDragOver = useCallback((event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  }, []);

  const handleNodeClick = useCallback(
    (_: unknown, node: FlowNode) => {
      setSelectedNodeId(node.id);
    },
    [setSelectedNodeId],
  );

  const handlePaneClick = useCallback(() => {
    setSelectedNodeId(null);
  }, [setSelectedNodeId]);

  const handleNodeDragStop = useCallback(
    (_: unknown, node: FlowNode) => {
      setNodePosition(node.id, node.position);
    },
    [setNodePosition],
  );

  const handleConnect = useCallback(
    (connection: Connection) => {
      void connectNodes(connection);
    },
    [connectNodes],
  );

  const handleNodesDelete = useCallback(
    (deletedNodes: FlowNode[]) => {
      deletedNodes.forEach((node) => void removeNode(node.id));
    },
    [removeNode],
  );

  const handleEdgesDelete = useCallback(
    (deletedEdges: FlowEdge[]) => {
      deletedEdges.forEach((edge) => void removeEdge(edge.id));
    },
    [removeEdge],
  );

  if (domainNodes.length === 0) return null;

  return (
    <div
      className="relative h-[620px] overflow-hidden rounded-md border border-line bg-surface"
      onDragOver={handleDragOver}
      onDrop={handleDrop}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        onNodeClick={handleNodeClick}
        onPaneClick={handlePaneClick}
        onNodeDragStop={handleNodeDragStop}
        onConnect={handleConnect}
        onNodesDelete={handleNodesDelete}
        onEdgesDelete={handleEdgesDelete}
      >
        <MiniMap
          nodeBorderRadius={4}
          pannable
          nodeStrokeColor={(node) => (node.id === selectedNodeId ? "#21b47d" : "#313735")}
          nodeColor={() => "#202524"}
        />
        <Controls />
        <Background color="#313735" gap={24} />
      </ReactFlow>
      {domainNodes.length <= 1 ? (
        <div className="pointer-events-none absolute left-4 top-4 max-w-sm rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-xs leading-5 text-warning">
          從左側拖入 LLM、Tool 或 Prompt 到畫布，再把它們接到 workflow root。
        </div>
      ) : null}
    </div>
  );
}

export function WorkflowCanvas() {
  return (
    <ReactFlowProvider>
      <CanvasInner />
    </ReactFlowProvider>
  );
}
