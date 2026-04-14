import { describe, expect, it } from "vitest";

import type { Project } from "@/lib/types";
import { useEditorStore } from "@/store/editor-store";

function sampleProject(): Project {
  return {
    id: "project-1",
    name: "Sample Project",
    description: "sample",
    root_path: "/tmp/sample",
    workflow_file: "config.yml",
    document_file: "workflow.json",
    updated_at: "2026-01-01T00:00:00Z",
    is_example: false,
    document: {
      schema_version: "2.0.0",
      id: "doc-1",
      name: "Doc",
      description: "doc",
      graph: {
        nodes: {
          "workflow-root": {
            id: "workflow-root",
            name: "Workflow Root",
            kind: "workflowRoot",
            description: "entry",
            config: { _type: "react_agent", tool_names: [] },
            advanced_settings: {},
            metadata: {},
          },
        },
        node_order: ["workflow-root"],
        edges: {},
        edge_order: [],
      },
      layout: { positions: { "workflow-root": { x: 0, y: 0 } } },
      source: { yaml: "workflow:\n  _type: react_agent\n", raw_blocks: [] },
      metadata: { project_root: "/tmp/sample" },
    },
  };
}

describe("editor store state", () => {
  it("updates active tab and selected node id", () => {
    useEditorStore.setState({ activeTab: "yaml", selectedNodeId: null });

    useEditorStore.getState().setActiveTab("logs");
    useEditorStore.getState().setSelectedNodeId("node-1");

    const state = useEditorStore.getState();
    expect(state.activeTab).toBe("logs");
    expect(state.selectedNodeId).toBe("node-1");
  });

  it("supports undo and redo for position changes", () => {
    useEditorStore.setState({
      activeProject: sampleProject(),
      selectedNodeId: "workflow-root",
      yamlDraft: "workflow:\n  _type: react_agent\n",
      undoStack: [],
      redoStack: [],
    });

    useEditorStore.getState().setNodePosition("workflow-root", { x: 80, y: 40 });

    expect(
      useEditorStore.getState().activeProject?.document.layout.positions["workflow-root"],
    ).toEqual({
      x: 80,
      y: 40,
    });
    expect(useEditorStore.getState().undoStack.length).toBe(1);
    expect(useEditorStore.getState().redoStack.length).toBe(0);

    useEditorStore.getState().undo();

    expect(
      useEditorStore.getState().activeProject?.document.layout.positions["workflow-root"],
    ).toEqual({
      x: 0,
      y: 0,
    });
    expect(useEditorStore.getState().redoStack.length).toBe(1);

    useEditorStore.getState().redo();

    expect(
      useEditorStore.getState().activeProject?.document.layout.positions["workflow-root"],
    ).toEqual({
      x: 80,
      y: 40,
    });
  });

  it("coalesces rapid position updates into one history entry", () => {
    useEditorStore.setState({
      activeProject: sampleProject(),
      selectedNodeId: "workflow-root",
      yamlDraft: "workflow:\n  _type: react_agent\n",
      undoStack: [],
      redoStack: [],
    });

    useEditorStore.getState().setNodePosition("workflow-root", { x: 10, y: 10 });
    useEditorStore.getState().setNodePosition("workflow-root", { x: 20, y: 20 });
    useEditorStore.getState().setNodePosition("workflow-root", { x: 30, y: 30 });

    expect(useEditorStore.getState().undoStack.length).toBe(1);
    expect(
      useEditorStore.getState().activeProject?.document.layout.positions["workflow-root"],
    ).toEqual({
      x: 30,
      y: 30,
    });

    useEditorStore.getState().undo();

    expect(
      useEditorStore.getState().activeProject?.document.layout.positions["workflow-root"],
    ).toEqual({
      x: 0,
      y: 0,
    });
  });

  it("ignores no-op edge removal without creating history", async () => {
    useEditorStore.setState({
      activeProject: sampleProject(),
      selectedNodeId: "workflow-root",
      yamlDraft: "workflow:\n  _type: react_agent\n",
      undoStack: [],
      redoStack: [],
    });

    await useEditorStore.getState().removeEdge("missing-edge");

    expect(useEditorStore.getState().undoStack.length).toBe(0);
    expect(useEditorStore.getState().redoStack.length).toBe(0);
  });
});
