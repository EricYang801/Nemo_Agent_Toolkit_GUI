"use client";

import { useEffect } from "react";
import { Download, Home, Redo2, Save, ShieldCheck, Undo2 } from "lucide-react";
import { useShallow } from "zustand/react/shallow";

import { BottomTabs } from "@/components/editor/bottom-tabs";
import { HomeView } from "@/components/editor/home-view";
import { InspectorPanel } from "@/components/editor/inspector-panel";
import { PalettePanel } from "@/components/editor/palette-panel";
import { Toaster } from "@/components/editor/toaster";
import { WorkflowCanvas } from "@/components/editor/workflow-canvas";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useEditorStore } from "@/store/editor-store";

export function WorkspaceShell() {
  const {
    booting,
    activeProject,
    saving,
    syncingYaml,
    loadBootstrap,
    closeProject,
    saveProject,
    validateActive,
    refreshYaml,
    undo,
    redo,
    undoCount,
    redoCount,
  } = useEditorStore(
    useShallow((state) => ({
      booting: state.booting,
      activeProject: state.activeProject,
      saving: state.saving,
      syncingYaml: state.syncingYaml,
      loadBootstrap: state.loadBootstrap,
      closeProject: state.closeProject,
      saveProject: state.saveProject,
      validateActive: state.validateActive,
      refreshYaml: state.refreshYaml,
      undo: state.undo,
      redo: state.redo,
      undoCount: state.undoStack.length,
      redoCount: state.redoStack.length,
    })),
  );

  useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const isEditable =
        target?.tagName === "INPUT" || target?.tagName === "TEXTAREA" || target?.isContentEditable;
      if (isEditable) {
        return;
      }

      const isModifierPressed = event.metaKey || event.ctrlKey;
      if (!isModifierPressed) {
        return;
      }

      const key = event.key.toLowerCase();
      if (key === "z" && !event.shiftKey) {
        event.preventDefault();
        undo();
        return;
      }

      if (key === "y" || (key === "z" && event.shiftKey)) {
        event.preventDefault();
        redo();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [redo, undo]);

  if (booting && !activeProject) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#121514]">
        <div className="rounded-md border border-line bg-surface px-5 py-4 text-sm text-muted">
          Booting editor workspace...
        </div>
      </div>
    );
  }

  if (!activeProject) {
    return (
      <>
        <HomeView />
        <Toaster />
      </>
    );
  }

  return (
    <>
      <main className="min-h-screen bg-[#121514] px-4 py-4 md:px-6">
        <div className="mx-auto max-w-[1700px]">
          <header className="mb-3 rounded-md border border-line bg-surface px-4 py-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-xl font-semibold">{activeProject.name}</h1>
                  {activeProject.is_example ? <Badge>example</Badge> : null}
                  {syncingYaml ? <Badge tone="warning">syncing yaml</Badge> : null}
                </div>
                <p className="mt-2 text-sm leading-6 text-muted">
                  {activeProject.description ??
                    "Low-code authoring for NeMo Agent Toolkit workflow documents."}
                </p>
                <p className="mt-2 text-xs text-muted">{activeProject.root_path}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => closeProject()}>
                  <Home className="mr-2 h-4 w-4" />
                  Home
                </Button>
                <Button variant="secondary" onClick={() => void refreshYaml(true)}>
                  <Download className="mr-2 h-4 w-4" />
                  Refresh YAML
                </Button>
                <Button variant="secondary" onClick={() => void validateActive()}>
                  <ShieldCheck className="mr-2 h-4 w-4" />
                  Validate
                </Button>
                <Button variant="secondary" onClick={() => undo()} disabled={undoCount === 0}>
                  <Undo2 className="mr-2 h-4 w-4" />
                  Undo
                </Button>
                <Button variant="secondary" onClick={() => redo()} disabled={redoCount === 0}>
                  <Redo2 className="mr-2 h-4 w-4" />
                  Redo
                </Button>
                <Button onClick={() => void saveProject()} disabled={saving}>
                  <Save className="mr-2 h-4 w-4" />
                  {saving ? "Saving..." : "Save Project"}
                </Button>
              </div>
            </div>
          </header>

          <div className="editor-grid">
            <PalettePanel />
            <section className="space-y-3">
              <div className="rounded-md border border-line bg-surface px-4 py-3 text-sm text-muted">
                Connect the workflow root to one llm and any number of tools. Unsupported YAML stays
                attached as raw source blocks instead of being dropped.
              </div>
              <WorkflowCanvas />
            </section>
            <InspectorPanel />
          </div>

          <BottomTabs />
        </div>
      </main>
      <Toaster />
    </>
  );
}
