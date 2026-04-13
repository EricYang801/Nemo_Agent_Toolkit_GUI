from __future__ import annotations

from pathlib import Path

from app.models import CustomToolTemplate, OpenProjectRequest, ToolGenerateResult
from app.services.projects import open_project, save_project


def _class_name(value: str) -> str:
    return "".join(part.capitalize() for part in value.replace("_", "-").split("-"))


def _python_type(schema_type: str | None) -> str:
    mapping = {
        "string": "str",
        "integer": "int",
        "number": "float",
        "boolean": "bool",
        "array": "list",
        "object": "dict[str, object]",
    }
    return mapping.get(schema_type or "string", "str")


def _build_model_fields(schema: dict, fallback_name: str) -> str:
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))
    if not properties:
        return f'    {fallback_name}: str = Field(..., description="Replace with your real schema")'

    lines: list[str] = []
    for key, value in properties.items():
        field_type = _python_type(value.get("type"))
        description = value.get("description", f"{key} field")
        default = "..." if key in required else "None"
        lines.append(
            f"    {key}: {field_type} | None = Field({default}, description={description!r})"
        )
    return "\n".join(lines)


def generate_tool_skeleton(request: CustomToolTemplate) -> ToolGenerateResult:
    project = open_project(OpenProjectRequest(project_id=request.project_id))
    project_dir = Path(project.root_path)
    package_root = project_dir / "custom_tools"
    module_dir = package_root / Path(request.module_path).parent
    module_dir.mkdir(parents=True, exist_ok=True)
    package_root.mkdir(parents=True, exist_ok=True)

    module_file = package_root / f"{request.module_path}.py"
    register_file = package_root / "register.py"
    init_file = package_root / "__init__.py"
    pyproject_file = project_dir / "pyproject.toml"
    readme_file = project_dir / f"README-tool-{request.tool_name}.md"

    class_base = _class_name(request.tool_name)
    config_class = f"{class_base}Config"
    input_class = f"{class_base}Input"
    output_class = f"{class_base}Output"
    function_name = request.tool_name.replace("-", "_")

    module_source = f"""from __future__ import annotations

from pydantic import BaseModel, Field

from nat.builder import Builder
from nat.cli.register_workflow import register_function
from nat.data_models.function import FunctionBaseConfig


class {config_class}(FunctionBaseConfig, name="{function_name}"):
    \"\"\"{request.description}\"\"\"

    description: str = Field(default={request.description!r}, description="Displayed in NAT component discovery")


class {input_class}(BaseModel):
{_build_model_fields(request.input_schema, "input_message")}


class {output_class}(BaseModel):
{_build_model_fields(request.output_schema, "value")}


@register_function(config_type={config_class})
async def {function_name}(config: {config_class}, builder: Builder):
    \"\"\"Register the generated NAT tool.\"\"\"

    async def _run(payload: {input_class}) -> {output_class}:
        # TODO: replace this placeholder implementation with your real side effects.
        raise NotImplementedError("Implement the `{function_name}` tool body.")

    yield _run
"""

    register_source = f"""from .{request.module_path.replace("/", ".")} import {function_name}

__all__ = ["{function_name}"]
"""

    pyproject_source = f"""[project]
name = "{project.id}-nat-plugin"
version = "0.1.0"
requires-python = ">=3.11"

[project.entry-points.'nat.plugins']
{project.id}_plugin = "custom_tools.register"
"""

    readme_source = f"""# {request.tool_name}

This skeleton follows the NeMo Agent Toolkit custom function pattern:

1. The config class inherits from `FunctionBaseConfig`.
2. The tool is registered with `@register_function`.
3. The project exposes a `nat.plugins` entry point in `pyproject.toml`.

Manual follow-up:

- Implement the `_run()` body in `{module_file.relative_to(project_dir)}`.
- Tighten the generated input/output schemas if the placeholder fields are too broad.
- Install this project into the same Python environment as `nvidia-nat` so the plugin entry point is discoverable.
- Add tests for side effects, auth, and error handling before using it in a shared environment.
"""

    module_file.write_text(module_source, encoding="utf-8")
    register_file.write_text(register_source, encoding="utf-8")
    init_file.write_text("", encoding="utf-8")
    pyproject_file.write_text(pyproject_source, encoding="utf-8")
    readme_file.write_text(readme_source, encoding="utf-8")

    persisted = save_project(project)
    _ = persisted  # Explicitly keep save_project side effect.

    return ToolGenerateResult(
        project_id=request.project_id,
        module_path=str(module_file),
        files_written=[str(module_file), str(register_file), str(pyproject_file), str(readme_file)],
        readme_path=str(readme_file),
        message="Custom tool skeleton generated. Fill in the implementation body before using it in NAT.",
    )
