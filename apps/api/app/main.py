from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.models import (
    CatalogResponse,
    CreateProjectRequest,
    CustomToolTemplate,
    ExportWorkflowRequest,
    ExportWorkflowResponse,
    ImportYamlProjectRequest,
    ImportYamlRequest,
    OpenExampleRequest,
    OpenProjectRequest,
    Project,
    ProjectSummary,
    RunRequest,
    RunResult,
    ServerHealthRequest,
    ServerHealthResponse,
    ToolGenerateResult,
    ValidateWorkflowRequest,
    ValidationIssue,
    WorkflowDocument,
)
from app.services.catalog import get_component_catalog
from app.services.projects import (
    create_project,
    import_yaml_project,
    list_example_projects,
    list_recent_projects,
    open_example,
    open_project,
    save_project,
)
from app.services.runner import check_server_health, execute_run
from app.services.tool_generator import generate_tool_skeleton
from app.services.validation import validate_document, validate_yaml
from app.services.workflow_codec import document_from_yaml, document_to_yaml
from app.settings import get_settings

app = FastAPI(
    title="NAT Workflow Editor API",
    version="0.1.0",
    description="Local-first backend for a NeMo Agent Toolkit workflow editor.",
)

settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/catalog/components", response_model=CatalogResponse)
def catalog_components() -> CatalogResponse:
    return get_component_catalog()


@app.get("/api/projects/recent", response_model=list[ProjectSummary])
def recent_projects() -> list[ProjectSummary]:
    return list_recent_projects()


@app.get("/api/projects/examples", response_model=list[ProjectSummary])
def example_projects() -> list[ProjectSummary]:
    return list_example_projects()


@app.post("/api/projects", response_model=Project)
def create_project_endpoint(request: CreateProjectRequest) -> Project:
    return create_project(request)


@app.post("/api/projects/import-yaml", response_model=Project)
def import_yaml_project_endpoint(request: ImportYamlProjectRequest) -> Project:
    try:
        return import_yaml_project(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/projects/open", response_model=Project)
def open_project_endpoint(request: OpenProjectRequest) -> Project:
    try:
        return open_project(request)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/projects/open-example", response_model=Project)
def open_example_endpoint(request: OpenExampleRequest) -> Project:
    try:
        return open_example(request.slug)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.put("/api/projects/{project_id}", response_model=Project)
def save_project_endpoint(project_id: str, project: Project) -> Project:
    if project.id != project_id:
        raise HTTPException(status_code=400, detail="Project id mismatch.")
    try:
        return save_project(project)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/workflows/import", response_model=WorkflowDocument)
def import_workflow_endpoint(request: ImportYamlRequest) -> WorkflowDocument:
    try:
        return document_from_yaml(request.yaml, request.document_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/workflows/export", response_model=ExportWorkflowResponse)
def export_workflow_endpoint(request: ExportWorkflowRequest) -> ExportWorkflowResponse:
    try:
        return ExportWorkflowResponse(yaml=document_to_yaml(request.document))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/workflows/validate", response_model=list[ValidationIssue])
def validate_workflow_endpoint(request: ValidateWorkflowRequest) -> list[ValidationIssue]:
    if request.yaml:
        _, issues = validate_yaml(request.yaml)
        return issues
    if request.document:
        return validate_document(request.document)
    raise HTTPException(status_code=400, detail="Either `yaml` or `document` is required.")


@app.post("/api/workflows/run", response_model=RunResult)
async def run_workflow_endpoint(request: RunRequest) -> RunResult:
    try:
        return await execute_run(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/workflows/server-health", response_model=ServerHealthResponse)
async def server_health_endpoint(request: ServerHealthRequest) -> ServerHealthResponse:
    try:
        return await check_server_health(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/generate", response_model=ToolGenerateResult)
def generate_tool_endpoint(request: CustomToolTemplate) -> ToolGenerateResult:
    try:
        return generate_tool_skeleton(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
