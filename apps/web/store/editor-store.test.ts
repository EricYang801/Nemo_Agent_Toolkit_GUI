import { describe, expect, it } from "vitest";

import { useEditorStore } from "@/store/editor-store";

describe("editor store state", () => {
  it("updates active tab and selected node id", () => {
    useEditorStore.setState({ activeTab: "yaml", selectedNodeId: null });

    useEditorStore.getState().setActiveTab("logs");
    useEditorStore.getState().setSelectedNodeId("node-1");

    const state = useEditorStore.getState();
    expect(state.activeTab).toBe("logs");
    expect(state.selectedNodeId).toBe("node-1");
  });
});
