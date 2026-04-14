from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.models import (
    CreateProjectRequest,
    ImportYamlProjectRequest,
    OpenProjectRequest,
    Project,
    ProjectSummary,
)
from app.services.workflow_codec import build_default_document, document_from_yaml, document_to_yaml
from app.settings import get_settings

SETTINGS = get_settings()
WORKSPACE_ROOT = SETTINGS.workspace_root
EXAMPLES_ROOT = SETTINGS.examples_root
RECENTS_FILE = SETTINGS.recents_file


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_workspace() -> None:
    WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)
    RECENTS_FILE.parent.mkdir(parents=True, exist_ok=True)


def _slugify(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return normalized or "nat-project"


def _unique_project_dir(slug: str) -> Path:
    candidate = WORKSPACE_ROOT / slug
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = WORKSPACE_ROOT / f"{slug}-{counter}"
    return candidate


def _project_summary(project: Project) -> ProjectSummary:
    return ProjectSummary(
        id=project.id,
        name=project.name,
        description=project.description,
        root_path=project.root_path,
        updated_at=project.updated_at,
        is_example=project.is_example,
    )


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")


def _load_project_from_dir(project_dir: Path, is_example: bool = False) -> Project:
    metadata_path = project_dir / "project.json"
    workflow_path = project_dir / "workflow.json"
    yaml_path = project_dir / "config.yml"

    if not metadata_path.exists():
        raise FileNotFoundError(f"Missing project metadata: {metadata_path}")

    metadata = _read_json(metadata_path)
    if workflow_path.exists():
        workflow_payload = _read_json(workflow_path)
        source_payload = workflow_payload.get("source")
        if not isinstance(source_payload, dict):
            raise ValueError(f"Workflow document must use the v2 source shape: {workflow_path}")
        source_payload["yaml"] = yaml_path.read_text(encoding="utf-8") if yaml_path.exists() else ""
        workflow_payload["source"] = source_payload
    elif yaml_path.exists():
        workflow_document = document_from_yaml(
            yaml_path.read_text(encoding="utf-8"), metadata.get("name")
        )
        workflow_payload = workflow_document.model_dump()
    else:
        raise FileNotFoundError(f"Missing workflow definition in {project_dir}")

    return Project(
        id=metadata["id"],
        name=metadata["name"],
        description=metadata.get("description"),
        root_path=str(project_dir),
        workflow_file=metadata.get("workflow_file", "config.yml"),
        document_file=metadata.get("document_file", "workflow.json"),
        document=workflow_payload,
        updated_at=metadata.get("updated_at", _utc_now_iso()),
        is_example=is_example or metadata.get("is_example", False),
    )


def _record_recent(project: Project) -> None:
    _ensure_workspace()
    recent: list[dict] = []
    if RECENTS_FILE.exists():
        try:
            payload = json.loads(RECENTS_FILE.read_text(encoding="utf-8"))
            recent = payload if isinstance(payload, list) else []
        except json.JSONDecodeError:
            recent = []
    filtered = [item for item in recent if item.get("id") != project.id]
    filtered.insert(0, _project_summary(project).model_dump())
    RECENTS_FILE.write_text(json.dumps(filtered[:8], ensure_ascii=True, indent=2), encoding="utf-8")


def save_project(project: Project) -> Project:
    _ensure_workspace()
    project_dir = Path(project.root_path)
    project_dir.mkdir(parents=True, exist_ok=True)
    workflow_yaml = document_to_yaml(project.document)
    document = project.document.model_copy(
        update={
            "source": project.document.source.model_copy(update={"yaml": workflow_yaml}),
        }
    )
    persisted = project.model_copy(
        update={
            "document": document,
            "updated_at": _utc_now_iso(),
        }
    )

    _write_json(
        project_dir / "project.json",
        {
            "id": persisted.id,
            "name": persisted.name,
            "description": persisted.description,
            "workflow_file": persisted.workflow_file,
            "document_file": persisted.document_file,
            "updated_at": persisted.updated_at,
            "is_example": persisted.is_example,
        },
    )
    _write_json(project_dir / persisted.document_file, persisted.document.model_dump())
    (project_dir / persisted.workflow_file).write_text(workflow_yaml, encoding="utf-8")
    _record_recent(persisted)
    return persisted


def create_project(request: CreateProjectRequest) -> Project:
    _ensure_workspace()
    project_dir = _unique_project_dir(_slugify(request.name))
    document = build_default_document(request.name)
    project = Project(
        id=project_dir.name,
        name=request.name,
        description=request.description,
        root_path=str(project_dir),
        document=document,
        updated_at=_utc_now_iso(),
    )
    return save_project(project)


def import_yaml_project(request: ImportYamlProjectRequest) -> Project:
    project_dir = _unique_project_dir(_slugify(request.name))
    document = document_from_yaml(request.yaml, request.name)
    project = Project(
        id=project_dir.name,
        name=request.name,
        description=request.description,
        root_path=str(project_dir),
        document=document,
        updated_at=_utc_now_iso(),
    )
    return save_project(project)


def list_recent_projects() -> list[ProjectSummary]:
    _ensure_workspace()
    if not RECENTS_FILE.exists():
        return []
    payload = json.loads(RECENTS_FILE.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        return []

    kept = [
        item
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get("root_path"), str)
        and Path(item["root_path"]).exists()
    ]

    if len(kept) != len(payload):
        RECENTS_FILE.write_text(json.dumps(kept[:8], ensure_ascii=True, indent=2), encoding="utf-8")

    return [ProjectSummary(**item) for item in kept[:8]]


def list_example_projects() -> list[ProjectSummary]:
    if not EXAMPLES_ROOT.exists():
        return []
    projects: list[ProjectSummary] = []
    for project_dir in sorted(path for path in EXAMPLES_ROOT.iterdir() if path.is_dir()):
        try:
            project = _load_project_from_dir(project_dir, is_example=True)
        except FileNotFoundError:
            continue
        projects.append(_project_summary(project))
    return projects


def open_example(slug: str) -> Project:
    source_dir = EXAMPLES_ROOT / slug
    if not source_dir.exists():
        raise FileNotFoundError(f"Example `{slug}` not found.")

    project_dir = _unique_project_dir(slug)
    shutil.copytree(source_dir, project_dir)
    copied_project = _load_project_from_dir(project_dir)
    copied_project = copied_project.model_copy(
        update={
            "id": project_dir.name,
            "root_path": str(project_dir),
            "is_example": False,
            "updated_at": _utc_now_iso(),
        }
    )
    return save_project(copied_project)


def open_project(request: OpenProjectRequest) -> Project:
    if request.path:
        project = _load_project_from_dir(Path(request.path).resolve())
        _record_recent(project)
        return project

    if request.project_id:
        workspace_path = WORKSPACE_ROOT / request.project_id
        if workspace_path.exists():
            project = _load_project_from_dir(workspace_path)
            _record_recent(project)
            return project
        example_path = EXAMPLES_ROOT / request.project_id
        if example_path.exists():
            return open_example(request.project_id)

    raise FileNotFoundError("Project not found.")
