export type GraphNodeType = "workflowRoot" | "llm" | "tool" | "prompt" | "configBlock";

export type IssueSeverity = "error" | "warning" | "info";
export type RunMode = "cli" | "server";

export interface Position {
  x: number;
  y: number;
}

export interface GraphNode {
  id: string;
  name: string;
  type: GraphNodeType;
  description?: string | null;
  position: Position;
  config: Record<string, unknown>;
  advanced_settings: Record<string, unknown>;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string | null;
}

export interface RawYamlBlock {
  id: string;
  title: string;
  top_level_key: string;
  yaml: string;
  source_only: boolean;
  note?: string | null;
}

export interface WorkflowDocument {
  id: string;
  name: string;
  description?: string | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
  raw_blocks: RawYamlBlock[];
  source_yaml: string;
  metadata: Record<string, unknown>;
}

export interface Project {
  id: string;
  name: string;
  description?: string | null;
  root_path: string;
  workflow_file: string;
  document_file: string;
  document: WorkflowDocument;
  updated_at: string;
  is_example: boolean;
}

export interface ProjectSummary {
  id: string;
  name: string;
  description?: string | null;
  root_path: string;
  updated_at: string;
  is_example: boolean;
}

export interface ValidationIssue {
  severity: IssueSeverity;
  message: string;
  path?: string | null;
  node_id?: string | null;
  line?: number | null;
  column?: number | null;
  category: string;
}

export interface ComponentDefinition {
  id: string;
  label: string;
  category: string;
  description: string;
  node_type: GraphNodeType;
  defaults: Record<string, unknown>;
}

export interface CatalogResponse {
  components: ComponentDefinition[];
}

export interface RunResult {
  status: string;
  transport: string;
  output_text?: string | null;
  output_payload?: unknown;
  request_payload: Record<string, unknown>;
  response_payload?: unknown;
  logs: string[];
  started_at: string;
  ended_at: string;
  duration_ms: number;
  warnings: string[];
}

export interface RunRequestPayload {
  mode: RunMode;
  input_message: string;
  base_url?: string;
  route?: string;
  additional_payload?: Record<string, unknown>;
  headers?: Record<string, string>;
  cli_args?: string[];
}

export interface ServerHealthResponse {
  healthy: boolean;
  base_url: string;
  route: string;
  checked_url?: string | null;
  status_code?: number | null;
  route_available?: boolean | null;
  detail: string;
  hints: string[];
}

export interface ExportWorkflowResponse {
  yaml: string;
}

export interface ToastRecord {
  id: string;
  tone: "success" | "error" | "info";
  title: string;
  detail?: string;
}

export interface ExampleCardMeta {
  imageUrl: string;
}
