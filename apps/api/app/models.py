from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class NodeType(str, Enum):
    WORKFLOW_ROOT = "workflowRoot"
    LLM = "llm"
    TOOL = "tool"
    PROMPT = "prompt"
    CONFIG_BLOCK = "configBlock"


class IssueSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class RunMode(str, Enum):
    CLI = "cli"
    SERVER = "server"


class Position(BaseModel):
    x: float = 0
    y: float = 0


class RawYamlBlock(BaseModel):
    id: str
    title: str
    top_level_key: str
    yaml: str
    source_only: bool = True
    note: str | None = None


class WorkflowSchemaVersion(str, Enum):
    V2 = "2.0.0"


class EdgeSemantic(str, Enum):
    LLM = "llm"
    TOOL = "tool"
    PROMPT = "prompt"
    CONFIG = "config"
    CUSTOM = "custom"


class DomainNode(BaseModel):
    id: str
    kind: NodeType
    name: str
    description: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    advanced_settings: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DomainEdge(BaseModel):
    id: str
    source: str
    target: str
    semantic: EdgeSemantic | None = None
    label: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowGraph(BaseModel):
    nodes: dict[str, DomainNode] = Field(default_factory=dict)
    node_order: list[str] = Field(default_factory=list)
    edges: dict[str, DomainEdge] = Field(default_factory=dict)
    edge_order: list[str] = Field(default_factory=list)


class LayoutState(BaseModel):
    positions: dict[str, Position] = Field(default_factory=dict)


class SourceState(BaseModel):
    yaml: str = ""
    raw_blocks: list[RawYamlBlock] = Field(default_factory=list)


class WorkflowDocument(BaseModel):
    schema_version: WorkflowSchemaVersion = WorkflowSchemaVersion.V2
    id: str
    name: str
    description: str | None = None
    graph: WorkflowGraph = Field(default_factory=WorkflowGraph)
    layout: LayoutState = Field(default_factory=LayoutState)
    source: SourceState = Field(default_factory=SourceState)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Project(BaseModel):
    id: str
    name: str
    description: str | None = None
    root_path: str
    workflow_file: str = "config.yml"
    document_file: str = "workflow.json"
    document: WorkflowDocument
    updated_at: str
    is_example: bool = False


class ProjectSummary(BaseModel):
    id: str
    name: str
    description: str | None = None
    root_path: str
    updated_at: str
    is_example: bool = False


class CreateProjectRequest(BaseModel):
    name: str = Field(min_length=2)
    description: str | None = None


class OpenProjectRequest(BaseModel):
    path: str | None = None
    project_id: str | None = None


class OpenExampleRequest(BaseModel):
    slug: str


class ImportYamlProjectRequest(BaseModel):
    name: str = Field(min_length=2)
    description: str | None = None
    yaml: str


class ImportYamlRequest(BaseModel):
    yaml: str
    document_name: str | None = None


class ExportWorkflowRequest(BaseModel):
    document: WorkflowDocument


class ExportWorkflowResponse(BaseModel):
    yaml: str


class ValidateWorkflowRequest(BaseModel):
    document: WorkflowDocument | None = None
    yaml: str | None = None


class ValidationIssue(BaseModel):
    severity: IssueSeverity
    message: str
    path: str | None = None
    node_id: str | None = None
    line: int | None = None
    column: int | None = None
    category: str = "schema"


class ComponentDefinition(BaseModel):
    id: str
    label: str
    category: str
    description: str
    node_type: NodeType
    defaults: dict[str, Any] = Field(default_factory=dict)


class CatalogResponse(BaseModel):
    components: list[ComponentDefinition]


class RunRequest(BaseModel):
    mode: RunMode = RunMode.CLI
    document: WorkflowDocument
    input_message: str = ""
    base_url: str | None = None
    route: str = "/generate"
    additional_payload: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    cli_args: list[str] = Field(default_factory=list)


class ServerHealthRequest(BaseModel):
    base_url: str = Field(min_length=1)
    route: str = "/generate"
    headers: dict[str, str] = Field(default_factory=dict)


class ServerHealthResponse(BaseModel):
    healthy: bool
    base_url: str
    route: str
    checked_url: str | None = None
    status_code: int | None = None
    route_available: bool | None = None
    detail: str
    hints: list[str] = Field(default_factory=list)


class RunResult(BaseModel):
    status: str
    transport: str
    output_text: str | None = None
    output_payload: Any = None
    request_payload: dict[str, Any] = Field(default_factory=dict)
    response_payload: Any = None
    logs: list[str] = Field(default_factory=list)
    started_at: str
    ended_at: str
    duration_ms: int
    warnings: list[str] = Field(default_factory=list)


class CustomToolTemplate(BaseModel):
    project_id: str
    tool_name: str = Field(min_length=2)
    description: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    module_path: str = Field(min_length=1)


class ToolGenerateResult(BaseModel):
    project_id: str
    module_path: str
    files_written: list[str]
    readme_path: str
    message: str
