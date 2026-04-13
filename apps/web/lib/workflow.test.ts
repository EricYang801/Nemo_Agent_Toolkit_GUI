import { describe, expect, it } from "vitest";

import type { ComponentDefinition, WorkflowDocument } from "@/lib/types";
import { createNodeFromComponent, syncRootReferences } from "@/lib/workflow";

describe("syncRootReferences", () => {
  it("syncs workflow llm_name and tool_names from graph edges", () => {
    const document: WorkflowDocument = {
      id: "doc",
      name: "sample",
      nodes: [
        {
          id: "workflow-root",
          name: "Workflow Root",
          type: "workflowRoot",
          position: { x: 0, y: 0 },
          config: { _type: "react_agent", tool_names: ["old_tool"], llm_name: "old_llm" },
          advanced_settings: {},
          metadata: {},
        },
        {
          id: "llm-main",
          name: "llm_main",
          type: "llm",
          position: { x: 0, y: 0 },
          config: { _type: "nim" },
          advanced_settings: {},
          metadata: {},
        },
        {
          id: "tool-search",
          name: "search_docs",
          type: "tool",
          position: { x: 0, y: 0 },
          config: { _type: "custom_tool" },
          advanced_settings: {},
          metadata: {},
        },
      ],
      edges: [
        { id: "root-llm", source: "workflow-root", target: "llm-main", label: "llm" },
        { id: "root-tool", source: "workflow-root", target: "tool-search", label: "tool" },
      ],
      raw_blocks: [],
      source_yaml: "",
      metadata: {},
    };

    const result = syncRootReferences(document);
    const root = result.nodes.find((node) => node.id === "workflow-root");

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
      defaults: { _type: "custom_tool", timeout: 30 },
    };

    const node = createNodeFromComponent(component, [], undefined, () => "tool-fixed-id");

    expect(node.id).toBe("tool-fixed-id");
    expect(node.type).toBe("tool");
    expect(node.name).toBe("tool_1");
    expect(node.metadata.origin_section).toBe("functions");
    expect(node.config._type).toBe("custom_tool");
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

    const node = createNodeFromComponent(component, [], undefined, () => "config-fixed-id");

    expect(node.id).toBe("config-fixed-id");
    expect(node.name).toBe("general");
    expect(node.metadata.origin_section).toBe("general");
  });
});
