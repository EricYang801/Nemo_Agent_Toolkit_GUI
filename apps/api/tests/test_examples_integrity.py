import json

from app.services.projects import EXAMPLES_ROOT
from app.services.workflow_codec import document_from_yaml

REQUIRED_EXAMPLE_FILES = ("config.yml", "project.json", "workflow.json")


def test_example_directories_include_required_files():
    example_dirs = [path for path in EXAMPLES_ROOT.iterdir() if path.is_dir()]
    assert example_dirs

    for example_dir in example_dirs:
        for filename in REQUIRED_EXAMPLE_FILES:
            assert (example_dir / filename).exists(), f"Missing `{filename}` in {example_dir.name}"


def test_example_project_metadata_matches_directory():
    for example_dir in (path for path in EXAMPLES_ROOT.iterdir() if path.is_dir()):
        metadata = json.loads((example_dir / "project.json").read_text(encoding="utf-8"))
        assert metadata["id"] == example_dir.name
        assert metadata["is_example"] is True


def test_example_configs_are_parseable_into_workflow_document():
    for example_dir in (path for path in EXAMPLES_ROOT.iterdir() if path.is_dir()):
        yaml_text = (example_dir / "config.yml").read_text(encoding="utf-8")
        document = document_from_yaml(yaml_text, document_name=example_dir.name)
        assert document.graph.nodes
        assert document.name == example_dir.name
