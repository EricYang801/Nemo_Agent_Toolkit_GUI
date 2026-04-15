import { describe, expect, it } from "vitest";

import type { ComponentDefinition, WorkflowDocument } from "@/lib/types";
import {
  createEmptyWorkflowDocument,
  createNodeFromComponent,
  syncRootReferences,
} from "@/lib/workflow";

describe("syncRootReferences", () => {
  it("syncs workflow llm_name and tool_names from graph edges", () => {
    const document: WorkflowDocument = {
      schema_version: "2.0.0",
      id: "doc",
      name: "sample",
      graph: {
        nodes: {
          "workflow-root": {
            id: "workflow-root",
            name: "Workflow Root",
            kind: "workflowRoot",
            config: { _type: "react_agent", tool_names: ["old_tool"], llm_name: "old_llm" },
            advanced_settings: {},
            metadata: {},
          },
          "llm-main": {
            id: "llm-main",
            name: "llm_main",
            kind: "llm",
            config: { _type: "nim" },
            advanced_settings: {},
            metadata: {},
          },
          "tool-search": {
            id: "tool-search",
            name: "search_docs",
            kind: "tool",
            config: { _type: "code_execution" },
            advanced_settings: {},
            metadata: {},
          },
        },
        node_order: ["workflow-root", "llm-main", "tool-search"],
        edges: {
          "root-llm": {
            id: "root-llm",
            source: "workflow-root",
            target: "llm-main",
            semantic: "llm",
            metadata: {},
          },
          "root-tool": {
            id: "root-tool",
            source: "workflow-root",
            target: "tool-search",
            semantic: "tool",
            metadata: {},
          },
        },
        edge_order: ["root-llm", "root-tool"],
      },
      layout: { positions: {} },
      source: { yaml: "", raw_blocks: [] },
      metadata: {},
    };

    const result = syncRootReferences(document);
    const root = result.graph.nodes["workflow-root"];

    expect(root?.config.llm_name).toBe("llm_main");
    expect(root?.config.tool_names).toEqual(["search_docs"]);
  });
});

describe("createNodeFromComponent", () => {
  it("builds deterministic default node shape for tool component", () => {
    const component: ComponentDefinition = {
      id: "simple-tool",
      label: "Tool",
      category: "Tools",
      description: "Tool description",
      node_type: "tool",
      defaults: { _type: "code_execution", timeout: 30 },
    };

    const { node } = createNodeFromComponent(
      component,
      createEmptyWorkflowDocument("test"),
      undefined,
      () => "tool-fixed-id",
    );

    expect(node.id).toBe("tool-fixed-id");
    expect(node.kind).toBe("tool");
    expect(node.name).toBe("tool_1");
    expect(node.metadata.origin_section).toBe("functions");
    expect(node.config._type).toBe("code_execution");
  });

  it("uses origin section as config-block default name", () => {
    const component: ComponentDefinition = {
      id: "general-config",
      label: "General Settings",
      category: "Advanced / Optional",
      description: "General optional section",
      node_type: "configBlock",
      defaults: {
        origin_section: "general",
        telemetry: {
          tracing: {
            phoenix: {
              _type: "phoenix",
            },
          },
        },
      },
    };

    const { node } = createNodeFromComponent(
      component,
      createEmptyWorkflowDocument("test"),
      undefined,
      () => "config-fixed-id",
    );

    expect(node.id).toBe("config-fixed-id");
    expect(node.name).toBe("general");
    expect(node.metadata.origin_section).toBe("general");
  });
});
