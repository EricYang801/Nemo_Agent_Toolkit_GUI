import type {
  ComponentDefinition,
  EdgeSemantic,
  GraphEdge,
  GraphNode,
  Position,
  WorkflowDocument,
} from "@/lib/types";
import { makeId } from "@/lib/utils";

const SCHEMA_VERSION = "2.0.0" as const;

function orderedIds<T>(order: string[], mapping: Record<string, T>): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const itemId of order) {
    if (itemId in mapping && !seen.has(itemId)) {
      result.push(itemId);
      seen.add(itemId);
    }
  }
  for (const itemId of Object.keys(mapping)) {
    if (!seen.has(itemId)) {
      result.push(itemId);
      seen.add(itemId);
    }
  }
  return result;
}

export function orderedGraphNodes(document: WorkflowDocument): GraphNode[] {
  return orderedIds(document.graph.node_order, document.graph.nodes).map(
    (nodeId) => document.graph.nodes[nodeId],
  );
}

export function orderedGraphEdges(document: WorkflowDocument): GraphEdge[] {
  return orderedIds(document.graph.edge_order, document.graph.edges).map(
    (edgeId) => document.graph.edges[edgeId],
  );
}

export function firstGraphNodeId(document: WorkflowDocument): string | null {
  return orderedIds(document.graph.node_order, document.graph.nodes)[0] ?? null;
}

export function documentYaml(document: WorkflowDocument): string {
  return document.source.yaml;
}

export function withDocumentYaml(document: WorkflowDocument, yaml: string): WorkflowDocument {
  return {
    ...document,
    source: {
      ...document.source,
      yaml,
    },
  };
}

export function edgeDisplayLabel(edge: GraphEdge): string | null {
  return edge.label ?? edge.semantic ?? null;
}

export function edgeSemanticForTarget(node: GraphNode | undefined): EdgeSemantic {
  if (node?.kind === "llm" || node?.kind === "tool" || node?.kind === "prompt") {
    return node.kind;
  }
  if (node?.kind === "configBlock") {
    return "config";
  }
  return "custom";
}

export function syncRootReferences(document: WorkflowDocument): WorkflowDocument {
  const nodes = orderedGraphNodes(document);
  const root = nodes.find((node) => node.kind === "workflowRoot");
  if (!root) {
    return document;
  }

  const connectedLlm = orderedGraphEdges(document)
    .map((edge) => (edge.source === root.id ? document.graph.nodes[edge.target] : undefined))
    .find((node) => node?.kind === "llm");

  const connectedTools = orderedGraphEdges(document)
    .map((edge) => (edge.source === root.id ? document.graph.nodes[edge.target] : undefined))
    .filter((node): node is GraphNode => node?.kind === "tool");

  const nextConfig: Record<string, unknown> = {
    ...root.config,
    tool_names: connectedTools.map((node) => node.name),
  };
  if (connectedLlm) {
    nextConfig.llm_name = connectedLlm.name;
  } else {
    delete nextConfig.llm_name;
  }

  return {
    ...document,
    graph: {
      ...document.graph,
      nodes: {
        ...document.graph.nodes,
        [root.id]: {
          ...root,
          config: nextConfig,
        },
      },
    },
  };
}

export function createEmptyWorkflowDocument(name: string): WorkflowDocument {
  return {
    schema_version: SCHEMA_VERSION,
    id: "workflow-document",
    name,
    graph: {
      nodes: {},
      node_order: [],
      edges: {},
      edge_order: [],
    },
    layout: {
      positions: {},
    },
    source: {
      yaml: "",
      raw_blocks: [],
    },
    metadata: {},
  };
}

export function createNodeFromComponent(
  component: ComponentDefinition,
  document: WorkflowDocument,
  position?: Position,
  idFactory: (prefix: string) => string = makeId,
): { node: GraphNode; position: Position } {
  const nodes = orderedGraphNodes(document);
  const index = nodes.filter((node) => node.kind === component.node_type).length + 1;
  const nameBase =
    component.node_type === "workflowRoot"
      ? "Workflow Root"
      : component.node_type === "llm"
        ? `llm_${index}`
        : component.node_type === "tool"
          ? `tool_${index}`
          : component.node_type === "prompt"
            ? "System Prompt"
            : String(component.defaults.origin_section ?? `config_${index}`);

  return {
    node: {
      id: idFactory(component.node_type),
      name: nameBase,
      kind: component.node_type,
      description: component.description,
      config: { ...component.defaults },
      advanced_settings: {},
      metadata: {
        origin_section:
          component.node_type === "llm"
            ? "llms"
            : component.node_type === "tool"
              ? "functions"
              : component.node_type === "configBlock"
                ? String(component.defaults.origin_section ?? "general")
                : "workflow",
      },
    },
    position:
      position ??
      ({
        x: component.node_type === "llm" || component.node_type === "tool" ? 620 : 140,
        y: 100 + index * 120,
      } satisfies Position),
  };
}
