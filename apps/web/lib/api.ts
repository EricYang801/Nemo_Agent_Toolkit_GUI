import type {
  CatalogResponse,
  ExportWorkflowResponse,
  Project,
  ProjectSummary,
  RunRequestPayload,
  RunResult,
  ServerHealthResponse,
  ValidationIssue,
  WorkflowDocument,
} from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const DEFAULT_NAT_SERVER_URL =
  process.env.NEXT_PUBLIC_DEFAULT_NAT_SERVER_URL ?? "http://localhost:8100";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    try {
      const payload = await response.json();
      throw new Error(payload.detail ?? `Request failed with status ${response.status}`);
    } catch (error) {
      if (error instanceof Error) {
        throw error;
      }
      throw new Error(`Request failed with status ${response.status}`);
    }
  }

  return (await response.json()) as T;
}

export const api = {
  async health() {
    return request<{ status: string }>("/api/health");
  },
  async getCatalog() {
    return request<CatalogResponse>("/api/catalog/components");
  },
  async getRecentProjects() {
    return request<ProjectSummary[]>("/api/projects/recent");
  },
  async getExamples() {
    return request<ProjectSummary[]>("/api/projects/examples");
  },
  async createProject(payload: { name: string; description?: string }) {
    return request<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async importYamlProject(payload: { name: string; description?: string; yaml: string }) {
    return request<Project>("/api/projects/import-yaml", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async openProject(payload: { path?: string; project_id?: string }) {
    return request<Project>("/api/projects/open", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async openExample(slug: string) {
    return request<Project>("/api/projects/open-example", {
      method: "POST",
      body: JSON.stringify({ slug }),
    });
  },
  async saveProject(project: Project) {
    return request<Project>(`/api/projects/${project.id}`, {
      method: "PUT",
      body: JSON.stringify(project),
    });
  },
  async importWorkflow(payload: { yaml: string; document_name?: string }) {
    return request<WorkflowDocument>("/api/workflows/import", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async exportWorkflow(document: WorkflowDocument, signal?: AbortSignal) {
    return request<ExportWorkflowResponse>("/api/workflows/export", {
      method: "POST",
      body: JSON.stringify({ document }),
      signal,
    });
  },
  async validateWorkflow(payload: { document?: WorkflowDocument; yaml?: string }) {
    return request<ValidationIssue[]>("/api/workflows/validate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async runWorkflow(payload: RunRequestPayload & { document: WorkflowDocument }) {
    return request<RunResult>("/api/workflows/run", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async checkServerHealth(payload: { base_url: string; route: string }) {
    return request<ServerHealthResponse>("/api/workflows/server-health", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  async generateTool(payload: Record<string, unknown>) {
    return request<{
      project_id: string;
      module_path: string;
      files_written: string[];
      readme_path: string;
      message: string;
    }>("/api/tools/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
