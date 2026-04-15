from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Callable

from ruamel.yaml.error import MarkedYAMLError

from app.models import IssueSeverity, NodeType, ValidationIssue, WorkflowDocument
from app.services.workflow_codec import document_from_yaml, document_to_yaml


def _is_mapping(value: Any) -> bool:
    return isinstance(value, dict)


def _is_string(value: Any) -> bool:
    return isinstance(value, str)


def _is_boolean(value: Any) -> bool:
    return isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float))


def _is_list_of_strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


@dataclass(frozen=True)
class _OptionalFieldRule:
    expected: str
    validator: Callable[[Any], bool]
    children: dict[str, "_OptionalFieldRule"] | None = None
    validate_on_none: bool = False


OPTIONAL_SECTION_RULES: dict[str, dict[str, _OptionalFieldRule]] = {
    "general": {
        "telemetry": _OptionalFieldRule(
            expected="an object",
            validator=_is_mapping,
            children={
                "tracing": _OptionalFieldRule(
                    expected="an object",
                    validator=_is_mapping,
                    children={
                        "phoenix": _OptionalFieldRule(
                            expected="an object",
                            validator=_is_mapping,
                            children={
                                "_type": _OptionalFieldRule(
                                    expected="a string",
                                    validator=_is_string,
                                    validate_on_none=True,
                                ),
                                "endpoint": _OptionalFieldRule(
                                    expected="a string",
                                    validator=_is_string,
                                    validate_on_none=True,
                                ),
                                "project": _OptionalFieldRule(
                                    expected="a string",
                                    validator=_is_string,
                                    validate_on_none=True,
                                ),
                            },
                        )
                    },
                )
            },
        )
    },
    "eval": {
        "enabled": _OptionalFieldRule(expected="a boolean", validator=_is_boolean),
        "metrics": _OptionalFieldRule(expected="a list of strings", validator=_is_list_of_strings),
        "sample_size": _OptionalFieldRule(expected="a number", validator=_is_number),
    },
    "memory": {
        "enabled": _OptionalFieldRule(expected="a boolean", validator=_is_boolean),
        "provider": _OptionalFieldRule(expected="a string", validator=_is_string),
        "max_turns": _OptionalFieldRule(expected="a number", validator=_is_number),
    },
    "retrievers": {
        "default": _OptionalFieldRule(
            expected="an object",
            validator=_is_mapping,
            children={
                "_type": _OptionalFieldRule(
                    expected="a string",
                    validator=_is_string,
                    validate_on_none=True,
                ),
                "top_k": _OptionalFieldRule(expected="a number", validator=_is_number),
            },
        )
    },
    "embedders": {
        "default": _OptionalFieldRule(
            expected="an object",
            validator=_is_mapping,
            children={
                "_type": _OptionalFieldRule(
                    expected="a string",
                    validator=_is_string,
                    validate_on_none=True,
                ),
                "dimensions": _OptionalFieldRule(expected="a number", validator=_is_number),
            },
        )
    },
}

RECOGNIZED_OPTIONAL_SECTIONS = set(OPTIONAL_SECTION_RULES)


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


def _validate_optional_field_rule(
    issues: list[ValidationIssue],
    *,
    section: str,
    field_name: str,
    field_path: str,
    payload: dict[str, Any],
    rule: _OptionalFieldRule,
    node_id: str,
) -> None:
    if field_name not in payload:
        return

    value = payload[field_name]
    if value is None and not rule.validate_on_none:
        return

    if not rule.validator(value):
        _add_optional_type_issue(
            issues,
            section=section,
            key=field_path,
            expected=rule.expected,
            node_id=node_id,
        )
        return

    if not rule.children or not _is_mapping(value):
        return

    for child_name, child_rule in rule.children.items():
        _validate_optional_field_rule(
            issues,
            section=section,
            field_name=child_name,
            field_path=f"{field_path}.{child_name}",
            payload=value,
            rule=child_rule,
            node_id=node_id,
        )


def _validate_optional_config_block(
    section: str, payload: dict[str, Any], node_id: str
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    section_rules = OPTIONAL_SECTION_RULES.get(section)
    if section_rules is None:
        return issues

    for field_name, field_rule in section_rules.items():
        _validate_optional_field_rule(
            issues,
            section=section,
            field_name=field_name,
            field_path=field_name,
            payload=payload,
            rule=field_rule,
            node_id=node_id,
        )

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
