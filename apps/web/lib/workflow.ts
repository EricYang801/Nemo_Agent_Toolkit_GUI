import type { ComponentDefinition, GraphNode, WorkflowDocument } from "@/lib/types";
import { makeId } from "@/lib/utils";

export function syncRootReferences(document: WorkflowDocument): WorkflowDocument {
  const root = document.nodes.find((node) => node.type === "workflowRoot");
  if (!root) {
    return document;
  }

  const nodesById = new Map(document.nodes.map((node) => [node.id, node]));
  const connectedLlm = document.edges
    .map((edge) => (edge.source === root.id ? nodesById.get(edge.target) : undefined))
    .find((node) => node?.type === "llm");

  const connectedTools = document.edges
    .map((edge) => (edge.source === root.id ? nodesById.get(edge.target) : undefined))
    .filter((node): node is GraphNode => node?.type === "tool");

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
    nodes: document.nodes.map((node) =>
      node.id === root.id
        ? {
            ...node,
            config: nextConfig,
          }
        : node,
    ),
  };
}

export function createNodeFromComponent(
  component: ComponentDefinition,
  nodes: GraphNode[],
  position?: { x: number; y: number },
  idFactory: (prefix: string) => string = makeId,
): GraphNode {
  const index = nodes.filter((node) => node.type === component.node_type).length + 1;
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
    id: idFactory(component.node_type),
    name: nameBase,
    type: component.node_type,
    description: component.description,
    position:
      position ??
      ({
        x: component.node_type === "llm" || component.node_type === "tool" ? 620 : 140,
        y: 100 + index * 120,
      } as { x: number; y: number }),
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
  };
}
