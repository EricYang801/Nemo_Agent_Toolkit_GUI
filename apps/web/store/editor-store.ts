"use client";

import { create } from "zustand";

import { api } from "@/lib/api";
import { exampleCardMeta, fallbackCatalog, fallbackExamples } from "@/lib/defaults";
import type {
  ComponentDefinition,
  GraphEdge,
  GraphNode,
  Project,
  ProjectSummary,
  RunResult,
  ServerHealthResponse,
  ToastRecord,
  ValidationIssue,
} from "@/lib/types";
import { makeId } from "@/lib/utils";
import {
  createNodeFromComponent,
  documentYaml,
  edgeSemanticForTarget,
  firstGraphNodeId,
  orderedGraphEdges,
  orderedGraphNodes,
  syncRootReferences,
  withDocumentYaml,
} from "@/lib/workflow";

type ActiveTab = "yaml" | "validation" | "run" | "logs";
const YAML_SYNC_DELAY_MS = 450;
const YAML_SYNC_FAST_DELAY_MS = 180;
const HISTORY_LIMIT = 120;
const HISTORY_MERGE_WINDOW_MS = 900;

interface HistorySnapshot {
  project: Project;
  selectedNodeId: string | null;
  yamlDraft: string;
  signature: string;
}

interface HistoryMutationMarker {
  key: string;
  at: number;
}

function deepClone<T>(value: T): T {
  if (typeof structuredClone === "function") {
    return structuredClone(value);
  }
  return JSON.parse(JSON.stringify(value)) as T;
}

function captureHistorySnapshot(state: EditorState): HistorySnapshot | null {
  if (!state.activeProject) {
    return null;
  }
  const project = deepClone(state.activeProject);
  const signature = JSON.stringify({
    project,
    selectedNodeId: state.selectedNodeId,
    yamlDraft: state.yamlDraft,
  });
  return {
    project,
    selectedNodeId: state.selectedNodeId,
    yamlDraft: state.yamlDraft,
    signature,
  };
}

function appendHistorySnapshot(
  stack: HistorySnapshot[],
  snapshot: HistorySnapshot,
): HistorySnapshot[] {
  const last = stack[stack.length - 1];
  if (last && last.signature === snapshot.signature) {
    return stack;
  }
  const next = [...stack, snapshot];
  return next.length > HISTORY_LIMIT ? next.slice(next.length - HISTORY_LIMIT) : next;
}

let yamlSyncTimer: ReturnType<typeof globalThis.setTimeout> | null = null;
let latestYamlRequestId = 0;
let yamlRequestsInFlight = 0;
let yamlSyncAbortController: AbortController | null = null;
let lastSuccessfulYamlSyncKey: string | null = null;
let lastSuccessfulYamlOutput: string | null = null;
let lastHistoryMutation: HistoryMutationMarker | null = null;

function resetHistoryMergeWindow() {
  lastHistoryMutation = null;
}

function captureHistorySnapshotForMutation(
  state: EditorState,
  actionKey: string,
): HistorySnapshot | null {
  const snapshot = captureHistorySnapshot(state);
  if (!snapshot) {
    return null;
  }

  const now = Date.now();
  if (
    lastHistoryMutation &&
    lastHistoryMutation.key === actionKey &&
    now - lastHistoryMutation.at <= HISTORY_MERGE_WINDOW_MS
  ) {
    lastHistoryMutation = {
      key: actionKey,
      at: now,
    };
    return null;
  }

  lastHistoryMutation = {
    key: actionKey,
    at: now,
  };
  return snapshot;
}

function clearScheduledYamlSync() {
  if (yamlSyncTimer) {
    globalThis.clearTimeout(yamlSyncTimer);
    yamlSyncTimer = null;
  }
}

function abortInFlightYamlSync() {
  if (yamlSyncAbortController) {
    yamlSyncAbortController.abort();
    yamlSyncAbortController = null;
  }
}

function invalidateYamlSyncState() {
  latestYamlRequestId += 1;
  clearScheduledYamlSync();
  abortInFlightYamlSync();
  lastSuccessfulYamlSyncKey = null;
  lastSuccessfulYamlOutput = null;
  resetHistoryMergeWindow();
}

function scheduleYamlSync(get: () => EditorState, delay = YAML_SYNC_DELAY_MS) {
  clearScheduledYamlSync();
  yamlSyncTimer = globalThis.setTimeout(() => {
    yamlSyncTimer = null;
    void get().refreshYaml(true);
  }, delay);
}

interface EditorState {
  booting: boolean;
  saving: boolean;
  syncingYaml: boolean;
  running: boolean;
  checkingServerHealth: boolean;
  apiAvailable: boolean;
  catalog: ComponentDefinition[];
  recentProjects: ProjectSummary[];
  exampleProjects: ProjectSummary[];
  activeProject: Project | null;
  yamlDraft: string;
  selectedNodeId: string | null;
  validationIssues: ValidationIssue[];
  runResult: RunResult | null;
  serverHealth: ServerHealthResponse | null;
  activeTab: ActiveTab;
  toasts: ToastRecord[];
  undoStack: HistorySnapshot[];
  redoStack: HistorySnapshot[];
  loadBootstrap: () => Promise<void>;
  createProject: (payload: { name: string; description?: string }) => Promise<void>;
  importYamlProject: (payload: {
    name: string;
    description?: string;
    yaml: string;
  }) => Promise<void>;
  openExample: (slug: string) => Promise<void>;
  openProjectById: (projectId: string) => Promise<void>;
  openProjectByPath: (path: string) => Promise<void>;
  closeProject: () => void;
  saveProject: () => Promise<void>;
  setSelectedNodeId: (nodeId: string | null) => void;
  setActiveTab: (tab: ActiveTab) => void;
  setYamlDraft: (yaml: string) => void;
  refreshYaml: (silent?: boolean) => Promise<void>;
  applyYamlDraft: () => Promise<void>;
  validateActive: () => Promise<void>;
  validateYamlDraft: () => Promise<void>;
  addNodeFromComponent: (componentId: string, position?: { x: number; y: number }) => Promise<void>;
  updateNode: (nodeId: string, updater: (node: GraphNode) => GraphNode) => Promise<void>;
  removeNode: (nodeId: string) => Promise<void>;
  setNodePosition: (nodeId: string, position: { x: number; y: number }) => void;
  connectNodes: (connection: { source?: string | null; target?: string | null }) => Promise<void>;
  removeEdge: (edgeId: string) => Promise<void>;
  runWorkflow: (payload: {
    mode: "cli" | "server";
    input_message: string;
    base_url?: string;
    route?: string;
    additional_payload?: Record<string, unknown>;
  }) => Promise<void>;
  checkServerHealth: (payload: { base_url: string; route: string }) => Promise<void>;
  generateTool: (payload: {
    tool_name: string;
    description: string;
    input_schema: Record<string, unknown>;
    output_schema: Record<string, unknown>;
    module_path: string;
  }) => Promise<void>;
  undo: () => void;
  redo: () => void;
  pushToast: (toast: Omit<ToastRecord, "id">) => void;
  dismissToast: (id: string) => void;
}

function attachProjectRoot(project: Project): Project {
  return {
    ...project,
    document: {
      ...project.document,
      metadata: {
        ...project.document.metadata,
        project_root: project.root_path,
      },
    },
  };
}

export const useEditorStore = create<EditorState>((set, get) => ({
  booting: true,
  saving: false,
  syncingYaml: false,
  running: false,
  checkingServerHealth: false,
  apiAvailable: true,
  catalog: fallbackCatalog,
  recentProjects: [],
  exampleProjects: fallbackExamples,
  activeProject: null,
  yamlDraft: "",
  selectedNodeId: null,
  validationIssues: [],
  runResult: null,
  serverHealth: null,
  activeTab: "yaml",
  toasts: [],
  undoStack: [],
  redoStack: [],
  async loadBootstrap() {
    set({ booting: true });
    try {
      await api.health();
      const [catalog, recentProjects, exampleProjects] = await Promise.all([
        api.getCatalog(),
        api.getRecentProjects(),
        api.getExamples(),
      ]);
      set({
        apiAvailable: true,
        catalog: catalog.components,
        recentProjects,
        exampleProjects,
      });
    } catch (error) {
      set({
        apiAvailable: false,
        catalog: fallbackCatalog,
        exampleProjects: fallbackExamples,
      });
      get().pushToast({
        tone: "error",
        title: "API unavailable",
        detail:
          error instanceof Error
            ? error.message
            : "Start the FastAPI backend to enable project persistence.",
      });
    } finally {
      set({ booting: false });
    }
  },
  async createProject(payload) {
    invalidateYamlSyncState();
    try {
      const project = attachProjectRoot(await api.createProject(payload));
      set({
        activeProject: project,
        yamlDraft: documentYaml(project.document),
        selectedNodeId: firstGraphNodeId(project.document),
        validationIssues: [],
        serverHealth: null,
        undoStack: [],
        redoStack: [],
        activeTab: "yaml",
      });
      get().pushToast({ tone: "success", title: "Project created" });
      await get().loadBootstrap();
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Create project failed",
        detail: error instanceof Error ? error.message : "Unable to create project.",
      });
    }
  },
  async importYamlProject(payload) {
    invalidateYamlSyncState();
    try {
      const project = attachProjectRoot(await api.importYamlProject(payload));
      set({
        activeProject: project,
        yamlDraft: documentYaml(project.document),
        selectedNodeId: firstGraphNodeId(project.document),
        validationIssues: [],
        serverHealth: null,
        undoStack: [],
        redoStack: [],
        activeTab: "yaml",
      });
      get().pushToast({ tone: "success", title: "YAML imported" });
      await get().loadBootstrap();
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Import failed",
        detail: error instanceof Error ? error.message : "Unable to import YAML.",
      });
    }
  },
  async openExample(slug) {
    invalidateYamlSyncState();
    try {
      const project = attachProjectRoot(await api.openExample(slug));
      set({
        activeProject: project,
        yamlDraft: documentYaml(project.document),
        selectedNodeId: firstGraphNodeId(project.document),
        validationIssues: [],
        serverHealth: null,
        undoStack: [],
        redoStack: [],
        activeTab: "yaml",
      });
      await get().loadBootstrap();
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Open example failed",
        detail: error instanceof Error ? error.message : "Unable to load example.",
      });
    }
  },
  async openProjectById(projectId) {
    invalidateYamlSyncState();
    try {
      const project = attachProjectRoot(await api.openProject({ project_id: projectId }));
      set({
        activeProject: project,
        yamlDraft: documentYaml(project.document),
        selectedNodeId: firstGraphNodeId(project.document),
        validationIssues: [],
        serverHealth: null,
        undoStack: [],
        redoStack: [],
        activeTab: "yaml",
      });
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Open project failed",
        detail: error instanceof Error ? error.message : "Unable to open project.",
      });
    }
  },
  async openProjectByPath(path) {
    invalidateYamlSyncState();
    try {
      const project = attachProjectRoot(await api.openProject({ path }));
      set({
        activeProject: project,
        yamlDraft: documentYaml(project.document),
        selectedNodeId: firstGraphNodeId(project.document),
        validationIssues: [],
        serverHealth: null,
        undoStack: [],
        redoStack: [],
        activeTab: "yaml",
      });
      await get().loadBootstrap();
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Open by path failed",
        detail: error instanceof Error ? error.message : "Unable to open project path.",
      });
    }
  },
  closeProject() {
    invalidateYamlSyncState();
    set({
      activeProject: null,
      selectedNodeId: null,
      yamlDraft: "",
      validationIssues: [],
      runResult: null,
      serverHealth: null,
      undoStack: [],
      redoStack: [],
      activeTab: "yaml",
    });
  },
  async saveProject() {
    const project = get().activeProject;
    if (!project) return;
    set({ saving: true });
    try {
      await get().refreshYaml(true);
      const current = get().activeProject;
      if (!current) return;
      const saved = attachProjectRoot(await api.saveProject(current));
      set({ activeProject: saved, yamlDraft: documentYaml(saved.document) });
      get().pushToast({ tone: "success", title: "Project saved" });
      await get().loadBootstrap();
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Save failed",
        detail: error instanceof Error ? error.message : "Unable to persist project.",
      });
    } finally {
      set({ saving: false });
    }
  },
  setSelectedNodeId(nodeId) {
    set({ selectedNodeId: nodeId });
  },
  setActiveTab(tab) {
    set({ activeTab: tab });
  },
  setYamlDraft(yaml) {
    invalidateYamlSyncState();
    set({ yamlDraft: yaml });
  },
  async refreshYaml(silent = false) {
    const project = get().activeProject;
    if (!project) return;
    clearScheduledYamlSync();
    abortInFlightYamlSync();
    const controller = new AbortController();
    yamlSyncAbortController = controller;
    const requestId = ++latestYamlRequestId;
    yamlRequestsInFlight += 1;
    set({ syncingYaml: true });
    try {
      const currentProject = get().activeProject;
      if (!currentProject) return;
      const syncedDocument = syncRootReferences(currentProject.document);
      const syncKey = JSON.stringify(syncedDocument);
      if (syncKey === lastSuccessfulYamlSyncKey && lastSuccessfulYamlOutput !== null) {
        const latestProject = get().activeProject;
        if (!latestProject) return;
        set({
          activeProject: {
            ...latestProject,
            document: withDocumentYaml(syncedDocument, lastSuccessfulYamlOutput),
          },
          yamlDraft: lastSuccessfulYamlOutput,
        });
        return;
      }
      const exported = await api.exportWorkflow(syncedDocument, controller.signal);
      if (requestId !== latestYamlRequestId) {
        return;
      }
      lastSuccessfulYamlSyncKey = syncKey;
      lastSuccessfulYamlOutput = exported.yaml;
      const latestProject = get().activeProject;
      if (!latestProject) return;
      const nextProject = {
        ...latestProject,
        document: withDocumentYaml(syncRootReferences(latestProject.document), exported.yaml),
      };
      set({ activeProject: nextProject, yamlDraft: exported.yaml });
      if (!silent) {
        get().pushToast({ tone: "info", title: "YAML preview updated" });
      }
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") {
        return;
      }
      get().pushToast({
        tone: "error",
        title: "YAML export failed",
        detail: error instanceof Error ? error.message : "Unable to export YAML.",
      });
    } finally {
      if (yamlSyncAbortController === controller) {
        yamlSyncAbortController = null;
      }
      yamlRequestsInFlight = Math.max(0, yamlRequestsInFlight - 1);
      if (yamlRequestsInFlight === 0) {
        set({ syncingYaml: false });
      }
    }
  },
  async applyYamlDraft() {
    const project = get().activeProject;
    if (!project) return;
    const historySnapshot = captureHistorySnapshotForMutation(get(), "apply-yaml");
    invalidateYamlSyncState();
    try {
      const document = await api.importWorkflow({
        yaml: get().yamlDraft,
        document_name: project.name,
      });
      const nextProject = attachProjectRoot({
        ...project,
        document,
      });
      set((state) => ({
        activeProject: nextProject,
        selectedNodeId: firstGraphNodeId(nextProject.document),
        undoStack: historySnapshot
          ? appendHistorySnapshot(state.undoStack, historySnapshot)
          : state.undoStack,
        redoStack: historySnapshot ? [] : state.redoStack,
      }));
      get().pushToast({ tone: "success", title: "Canvas updated from YAML" });
      await get().validateActive();
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "YAML import failed",
        detail: error instanceof Error ? error.message : "Unable to parse YAML.",
      });
    }
  },
  async validateActive() {
    const project = get().activeProject;
    if (!project) return;
    try {
      const issues = await api.validateWorkflow({ document: syncRootReferences(project.document) });
      set({ validationIssues: issues, activeTab: "validation" });
      get().pushToast({
        tone: issues.some((issue) => issue.severity === "error") ? "error" : "success",
        title:
          issues.length === 0
            ? "Validation passed"
            : `${issues.length} validation issue${issues.length > 1 ? "s" : ""}`,
      });
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Validation failed",
        detail: error instanceof Error ? error.message : "Unable to validate document.",
      });
    }
  },
  async validateYamlDraft() {
    const project = get().activeProject;
    if (!project) return;
    try {
      const issues = await api.validateWorkflow({ yaml: get().yamlDraft });
      set({ validationIssues: issues, activeTab: "validation" });
      get().pushToast({
        tone: issues.some((issue) => issue.severity === "error") ? "error" : "success",
        title:
          issues.length === 0
            ? "YAML validation passed"
            : `${issues.length} YAML issue${issues.length > 1 ? "s" : ""}`,
      });
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "YAML validation failed",
        detail: error instanceof Error ? error.message : "Unable to validate YAML.",
      });
    }
  },
  async addNodeFromComponent(componentId, position) {
    const project = get().activeProject;
    if (!project) return;
    const historySnapshot = captureHistorySnapshot(get());
    const component = get().catalog.find((entry) => entry.id === componentId);
    if (!component) return;

    if (
      component.node_type === "workflowRoot" &&
      orderedGraphNodes(project.document).some((node) => node.kind === "workflowRoot")
    ) {
      get().pushToast({
        tone: "info",
        title: "Workflow root already exists",
      });
      return;
    }

    const created = createNodeFromComponent(component, project.document, position);
    const nextDocument = syncRootReferences({
      ...project.document,
      graph: {
        ...project.document.graph,
        nodes: {
          ...project.document.graph.nodes,
          [created.node.id]: created.node,
        },
        node_order: [...project.document.graph.node_order, created.node.id],
      },
      layout: {
        ...project.document.layout,
        positions: {
          ...project.document.layout.positions,
          [created.node.id]: created.position,
        },
      },
    });
    set((state) => ({
      activeProject: {
        ...project,
        document: nextDocument,
      },
      undoStack: historySnapshot
        ? appendHistorySnapshot(state.undoStack, historySnapshot)
        : state.undoStack,
      redoStack: historySnapshot ? [] : state.redoStack,
    }));
    scheduleYamlSync(get, YAML_SYNC_FAST_DELAY_MS);
  },
  async updateNode(nodeId, updater) {
    const project = get().activeProject;
    if (!project) return;
    const currentNode = project.document.graph.nodes[nodeId];
    if (!currentNode) return;
    const nextNode = updater(currentNode);
    if (nextNode === currentNode) {
      return;
    }
    const currentSerialized = JSON.stringify(currentNode);
    const nextSerialized = JSON.stringify(nextNode);
    if (currentSerialized === nextSerialized) {
      return;
    }
    const historySnapshot = captureHistorySnapshotForMutation(get(), `update-node:${nodeId}`);
    const nextDocument = syncRootReferences({
      ...project.document,
      graph: {
        ...project.document.graph,
        nodes: {
          ...project.document.graph.nodes,
          [nodeId]: nextNode,
        },
      },
    });
    set((state) => ({
      activeProject: {
        ...project,
        document: nextDocument,
      },
      undoStack: historySnapshot
        ? appendHistorySnapshot(state.undoStack, historySnapshot)
        : state.undoStack,
      redoStack: historySnapshot ? [] : state.redoStack,
    }));
    scheduleYamlSync(get);
  },
  async removeNode(nodeId) {
    const project = get().activeProject;
    if (!project) return;
    const target = project.document.graph.nodes[nodeId];
    if (!target) return;
    if (target.kind === "workflowRoot") {
      get().pushToast({
        tone: "error",
        title: "Workflow root cannot be removed",
      });
      return;
    }
    const historySnapshot = captureHistorySnapshotForMutation(get(), "remove-node");
    const nextNodes = { ...project.document.graph.nodes };
    delete nextNodes[nodeId];
    const nextEdges = { ...project.document.graph.edges };
    for (const edge of Object.values(project.document.graph.edges)) {
      if (edge.source === nodeId || edge.target === nodeId) {
        delete nextEdges[edge.id];
      }
    }
    const nextPositions = { ...project.document.layout.positions };
    delete nextPositions[nodeId];
    const nextDocument = syncRootReferences({
      ...project.document,
      graph: {
        ...project.document.graph,
        nodes: nextNodes,
        node_order: project.document.graph.node_order.filter((itemId) => itemId !== nodeId),
        edges: nextEdges,
        edge_order: project.document.graph.edge_order.filter((edgeId) => nextEdges[edgeId]),
      },
      layout: {
        ...project.document.layout,
        positions: nextPositions,
      },
    });
    set((state) => ({
      activeProject: {
        ...project,
        document: nextDocument,
      },
      selectedNodeId:
        state.selectedNodeId === nodeId ? firstGraphNodeId(nextDocument) : state.selectedNodeId,
      undoStack: historySnapshot
        ? appendHistorySnapshot(state.undoStack, historySnapshot)
        : state.undoStack,
      redoStack: historySnapshot ? [] : state.redoStack,
    }));
    scheduleYamlSync(get, YAML_SYNC_FAST_DELAY_MS);
  },
  setNodePosition(nodeId, position) {
    const project = get().activeProject;
    if (!project) return;
    const currentPosition = project.document.layout.positions[nodeId];
    if (currentPosition && currentPosition.x === position.x && currentPosition.y === position.y) {
      return;
    }
    const historySnapshot = captureHistorySnapshotForMutation(get(), `move-node:${nodeId}`);
    set((state) => ({
      activeProject: {
        ...project,
        document: {
          ...project.document,
          layout: {
            ...project.document.layout,
            positions: {
              ...project.document.layout.positions,
              [nodeId]: position,
            },
          },
        },
      },
      undoStack: historySnapshot
        ? appendHistorySnapshot(state.undoStack, historySnapshot)
        : state.undoStack,
      redoStack: historySnapshot ? [] : state.redoStack,
    }));
  },
  async connectNodes(connection) {
    const project = get().activeProject;
    if (!project || !connection.source || !connection.target) return;
    if (connection.source === connection.target) {
      return;
    }
    const edgeExists = orderedGraphEdges(project.document).some(
      (edge) => edge.source === connection.source && edge.target === connection.target,
    );
    if (edgeExists) return;
    const historySnapshot = captureHistorySnapshotForMutation(
      get(),
      `connect:${connection.source}:${connection.target}`,
    );
    const sourceNode = project.document.graph.nodes[connection.source];
    const targetNode = project.document.graph.nodes[connection.target];
    const semantic = edgeSemanticForTarget(targetNode);
    const label =
      semantic === "config" ? String(targetNode?.metadata.origin_section ?? "config") : null;
    const edgeId = makeId("edge");

    const nextDocument = syncRootReferences({
      ...project.document,
      graph: {
        ...project.document.graph,
        edges: {
          ...project.document.graph.edges,
          [edgeId]: {
            id: edgeId,
            source: connection.source,
            target: connection.target,
            semantic,
            label,
            metadata: {},
          } satisfies GraphEdge,
        },
        edge_order: [...project.document.graph.edge_order, edgeId],
      },
    });

    set((state) => ({
      activeProject: {
        ...project,
        document: nextDocument,
      },
      selectedNodeId: targetNode?.id ?? sourceNode?.id ?? null,
      undoStack: historySnapshot
        ? appendHistorySnapshot(state.undoStack, historySnapshot)
        : state.undoStack,
      redoStack: historySnapshot ? [] : state.redoStack,
    }));
    scheduleYamlSync(get, YAML_SYNC_FAST_DELAY_MS);
  },
  async removeEdge(edgeId) {
    const project = get().activeProject;
    if (!project) return;
    if (!project.document.graph.edges[edgeId]) return;
    const historySnapshot = captureHistorySnapshotForMutation(get(), "remove-edge");
    const nextEdges = { ...project.document.graph.edges };
    delete nextEdges[edgeId];
    const nextDocument = syncRootReferences({
      ...project.document,
      graph: {
        ...project.document.graph,
        edges: nextEdges,
        edge_order: project.document.graph.edge_order.filter((itemId) => itemId !== edgeId),
      },
    });
    set((state) => ({
      activeProject: {
        ...project,
        document: nextDocument,
      },
      undoStack: historySnapshot
        ? appendHistorySnapshot(state.undoStack, historySnapshot)
        : state.undoStack,
      redoStack: historySnapshot ? [] : state.redoStack,
    }));
    scheduleYamlSync(get, YAML_SYNC_FAST_DELAY_MS);
  },
  async runWorkflow(payload) {
    const project = get().activeProject;
    if (!project) return;
    if (payload.mode === "server" && !(payload.base_url ?? "").trim()) {
      get().pushToast({
        tone: "error",
        title: "NAT server URL required",
        detail: "Set NAT server base URL before running in server mode.",
      });
      return;
    }
    set({ running: true, activeTab: "run" });
    try {
      const result = await api.runWorkflow({
        ...payload,
        route: payload.route || "/generate",
        document: syncRootReferences(project.document),
      });
      set({ runResult: result, activeTab: "logs" });
      get().pushToast({
        tone: result.status === "completed" ? "success" : "error",
        title: `Run ${result.status}`,
      });
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Run failed",
        detail: error instanceof Error ? error.message : "Unable to execute test run.",
      });
    } finally {
      set({ running: false });
    }
  },
  async checkServerHealth(payload) {
    set({ checkingServerHealth: true });
    try {
      const result = await api.checkServerHealth(payload);
      set({ serverHealth: result, activeTab: "run" });
      get().pushToast({
        tone: result.healthy ? "success" : "error",
        title: result.healthy ? "NAT server reachable" : "NAT server check failed",
        detail: result.detail,
      });
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "NAT server check failed",
        detail: error instanceof Error ? error.message : "Unable to verify NAT server health.",
      });
    } finally {
      set({ checkingServerHealth: false });
    }
  },
  async generateTool(payload) {
    const project = get().activeProject;
    if (!project) return;
    try {
      const result = await api.generateTool({
        ...payload,
        project_id: project.id,
      });
      get().pushToast({
        tone: "success",
        title: "Tool skeleton generated",
        detail: result.module_path,
      });
    } catch (error) {
      get().pushToast({
        tone: "error",
        title: "Tool generation failed",
        detail: error instanceof Error ? error.message : "Unable to generate tool starter.",
      });
    }
  },
  undo() {
    const state = get();
    if (!state.activeProject || state.undoStack.length === 0) return;

    invalidateYamlSyncState();
    const previous = state.undoStack[state.undoStack.length - 1];
    const currentSnapshot = captureHistorySnapshot(state);

    set({
      activeProject: deepClone(previous.project),
      selectedNodeId: previous.selectedNodeId,
      yamlDraft: previous.yamlDraft,
      validationIssues: [],
      undoStack: state.undoStack.slice(0, -1),
      redoStack: currentSnapshot
        ? appendHistorySnapshot(state.redoStack, currentSnapshot)
        : state.redoStack,
    });
    resetHistoryMergeWindow();
  },
  redo() {
    const state = get();
    if (!state.activeProject || state.redoStack.length === 0) return;

    invalidateYamlSyncState();
    const next = state.redoStack[state.redoStack.length - 1];
    const currentSnapshot = captureHistorySnapshot(state);

    set({
      activeProject: deepClone(next.project),
      selectedNodeId: next.selectedNodeId,
      yamlDraft: next.yamlDraft,
      validationIssues: [],
      redoStack: state.redoStack.slice(0, -1),
      undoStack: currentSnapshot
        ? appendHistorySnapshot(state.undoStack, currentSnapshot)
        : state.undoStack,
    });
    resetHistoryMergeWindow();
  },
  pushToast(toast) {
    set((state) => ({
      toasts: [...state.toasts, { ...toast, id: makeId("toast") }],
    }));
  },
  dismissToast(id) {
    set((state) => ({
      toasts: state.toasts.filter((toast) => toast.id !== id),
    }));
  },
}));

export function getExampleImage(projectId: string) {
  return exampleCardMeta[projectId]?.imageUrl;
}
