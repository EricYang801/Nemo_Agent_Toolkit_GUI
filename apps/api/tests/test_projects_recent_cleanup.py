from __future__ import annotations

import json

from app.services import projects as projects_module


def test_list_recent_projects_prunes_stale_entries(monkeypatch, tmp_path):
    workspace_root = tmp_path / "workspace" / "projects"
    workspace_root.mkdir(parents=True, exist_ok=True)
    valid_project = workspace_root / "existing-project"
    valid_project.mkdir(parents=True, exist_ok=True)

    recents_file = tmp_path / "workspace" / "recent-projects.json"
    recents_file.parent.mkdir(parents=True, exist_ok=True)
    recents_file.write_text(
        json.dumps(
            [
                {
                    "id": "existing-project",
                    "name": "Existing",
                    "description": None,
                    "root_path": str(valid_project),
                    "updated_at": "2026-04-14T00:00:00+00:00",
                    "is_example": False,
                },
                {
                    "id": "missing-project",
                    "name": "Missing",
                    "description": None,
                    "root_path": str(workspace_root / "missing-project"),
                    "updated_at": "2026-04-14T00:00:00+00:00",
                    "is_example": False,
                },
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(projects_module, "WORKSPACE_ROOT", workspace_root)
    monkeypatch.setattr(projects_module, "RECENTS_FILE", recents_file)

    recents = projects_module.list_recent_projects()

    assert len(recents) == 1
    assert recents[0].id == "existing-project"

    saved = json.loads(recents_file.read_text(encoding="utf-8"))
    assert len(saved) == 1
    assert saved[0]["id"] == "existing-project"
