from __future__ import annotations

from collections import Counter
from typing import Any

from ruamel.yaml.error import MarkedYAMLError

from app.models import IssueSeverity, NodeType, ValidationIssue, WorkflowDocument
from app.services.workflow_codec import document_from_yaml, document_to_yaml

RECOGNIZED_OPTIONAL_SECTIONS = {"general", "eval", "memory", "retrievers", "embedders"}


def _is_mapping(value: Any) -> bool:
    return isinstance(value, dict)


def _add_optional_type_issue(
    issues: list[ValidationIssue],
    *,
    section: str,
    key: str,
    expected: str,
    node_id: str,
) -> None:
    issues.append(
        ValidationIssue(
            severity=IssueSeverity.WARNING,
            message=f"`{section}.{key}` should be {expected}.",
            path=f"{section}.{key}",
            node_id=node_id,
            category="schema",
        )
    )


def _validate_optional_config_block(
    section: str, payload: dict[str, Any], node_id: str
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if section == "general":
        telemetry = payload.get("telemetry")
        if telemetry is not None and not _is_mapping(telemetry):
            _add_optional_type_issue(
                issues,
                section=section,
                key="telemetry",
                expected="an object",
                node_id=node_id,
            )
            return issues

        tracing = telemetry.get("tracing") if _is_mapping(telemetry) else None
        if tracing is not None and not _is_mapping(tracing):
            _add_optional_type_issue(
                issues,
                section=section,
                key="telemetry.tracing",
                expected="an object",
                node_id=node_id,
            )
            return issues

        phoenix = tracing.get("phoenix") if _is_mapping(tracing) else None
        if phoenix is not None and not _is_mapping(phoenix):
            _add_optional_type_issue(
                issues,
                section=section,
                key="telemetry.tracing.phoenix",
                expected="an object",
                node_id=node_id,
            )
            return issues

        if _is_mapping(phoenix):
            if "_type" in phoenix and not isinstance(phoenix.get("_type"), str):
                _add_optional_type_issue(
                    issues,
                    section=section,
                    key="telemetry.tracing.phoenix._type",
                    expected="a string",
                    node_id=node_id,
                )
            if "endpoint" in phoenix and not isinstance(phoenix.get("endpoint"), str):
                _add_optional_type_issue(
                    issues,
                    section=section,
                    key="telemetry.tracing.phoenix.endpoint",
                    expected="a string",
                    node_id=node_id,
                )
            if "project" in phoenix and not isinstance(phoenix.get("project"), str):
                _add_optional_type_issue(
                    issues,
                    section=section,
                    key="telemetry.tracing.phoenix.project",
                    expected="a string",
                    node_id=node_id,
                )

        return issues

    if section == "eval":
        enabled = payload.get("enabled")
        if enabled is not None and not isinstance(enabled, bool):
            _add_optional_type_issue(
                issues,
                section=section,
                key="enabled",
                expected="a boolean",
                node_id=node_id,
            )

        metrics = payload.get("metrics")
        if metrics is not None:
            if not isinstance(metrics, list) or not all(isinstance(item, str) for item in metrics):
                _add_optional_type_issue(
                    issues,
                    section=section,
                    key="metrics",
                    expected="a list of strings",
                    node_id=node_id,
                )

        sample_size = payload.get("sample_size")
        if sample_size is not None and not isinstance(sample_size, (int, float)):
            _add_optional_type_issue(
                issues,
                section=section,
                key="sample_size",
                expected="a number",
                node_id=node_id,
            )

        return issues

    if section == "memory":
        enabled = payload.get("enabled")
        if enabled is not None and not isinstance(enabled, bool):
            _add_optional_type_issue(
                issues,
                section=section,
                key="enabled",
                expected="a boolean",
                node_id=node_id,
            )

        provider = payload.get("provider")
        if provider is not None and not isinstance(provider, str):
            _add_optional_type_issue(
                issues,
                section=section,
                key="provider",
                expected="a string",
                node_id=node_id,
            )

        max_turns = payload.get("max_turns")
        if max_turns is not None and not isinstance(max_turns, (int, float)):
            _add_optional_type_issue(
                issues,
                section=section,
                key="max_turns",
                expected="a number",
                node_id=node_id,
            )

        return issues

    if section in {"retrievers", "embedders"}:
        default = payload.get("default")
        if default is not None and not _is_mapping(default):
            _add_optional_type_issue(
                issues,
                section=section,
                key="default",
                expected="an object",
                node_id=node_id,
            )
            return issues

        if _is_mapping(default):
            if "_type" in default and not isinstance(default.get("_type"), str):
                _add_optional_type_issue(
                    issues,
                    section=section,
                    key="default._type",
                    expected="a string",
                    node_id=node_id,
                )

            numeric_key = "top_k" if section == "retrievers" else "dimensions"
            numeric_value = default.get(numeric_key)
            if numeric_value is not None and not isinstance(numeric_value, (int, float)):
                _add_optional_type_issue(
                    issues,
                    section=section,
                    key=f"default.{numeric_key}",
                    expected="a number",
                    node_id=node_id,
                )

        return issues

    return issues


def validate_document(document: WorkflowDocument) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    nodes = list(document.graph.nodes.values())
    root_nodes = [node for node in nodes if node.kind == NodeType.WORKFLOW_ROOT]
    if not root_nodes:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Workflow root node is required.",
                path="graph.nodes",
            )
        )
        return issues

    if len(root_nodes) > 1:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Only one workflow root node is supported in this MVP.",
                path="graph.nodes",
            )
        )

    for node_type in (NodeType.LLM, NodeType.TOOL):
        names = [node.name for node in nodes if node.kind == node_type]
        duplicates = [name for name, count in Counter(names).items() if count > 1]
        for duplicate in duplicates:
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.ERROR,
                    message=f"Duplicate {node_type.value} name `{duplicate}`.",
                    path="graph.nodes",
                    category="schema",
                )
            )

    root = root_nodes[0]
    llm_nodes = {node.name: node for node in nodes if node.kind == NodeType.LLM}
    tool_nodes = {node.name: node for node in nodes if node.kind == NodeType.TOOL}
    llm_name = root.config.get("llm_name")
    if isinstance(llm_name, str) and llm_name and llm_name not in llm_nodes:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message=f"Workflow references missing llm `{llm_name}`.",
                path="workflow.llm_name",
                node_id=root.id,
                category="logical",
            )
        )

    tool_names = root.config.get("tool_names") or []
    if isinstance(tool_names, list):
        missing = [tool_name for tool_name in tool_names if tool_name not in tool_nodes]
        for tool_name in missing:
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    message=f"Workflow references missing tool `{tool_name}`.",
                    path="workflow.tool_names",
                    node_id=root.id,
                    category="logical",
                )
            )
    elif tool_names:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="`tool_names` must be a list.",
                path="workflow.tool_names",
                node_id=root.id,
                category="schema",
            )
        )

    for raw_block in document.source.raw_blocks:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.INFO,
                message=f"`{raw_block.top_level_key}` is preserved as a source-only raw block.",
                path=f"source.raw_blocks.{raw_block.top_level_key}",
                category="raw-block",
            )
        )

    for node in nodes:
        if node.kind != NodeType.CONFIG_BLOCK:
            continue

        section = str(node.metadata.get("origin_section") or node.name).strip().lower()
        if section not in RECOGNIZED_OPTIONAL_SECTIONS:
            continue

        issues.extend(_validate_optional_config_block(section, node.config, node.id))

    try:
        document_to_yaml(document)
    except Exception as exc:  # pragma: no cover - defensive path
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message=str(exc),
                path="document",
                category="export",
            )
        )

    return issues


def validate_yaml(yaml_text: str) -> tuple[WorkflowDocument | None, list[ValidationIssue]]:
    try:
        document = document_from_yaml(yaml_text)
    except MarkedYAMLError as exc:
        mark = exc.problem_mark
        return None, [
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message=exc.problem or "Invalid YAML syntax.",
                line=mark.line + 1 if mark else None,
                column=mark.column + 1 if mark else None,
                category="syntax",
            )
        ]
    except Exception as exc:
        return None, [
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message=str(exc),
                category="syntax",
            )
        ]

    return document, validate_document(document)
