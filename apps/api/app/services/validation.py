from __future__ import annotations

from collections import Counter

from ruamel.yaml.error import MarkedYAMLError

from app.models import IssueSeverity, NodeType, ValidationIssue, WorkflowDocument
from app.services.workflow_codec import document_from_yaml, document_to_yaml


def validate_document(document: WorkflowDocument) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    root_nodes = [node for node in document.nodes if node.type == NodeType.WORKFLOW_ROOT]
    if not root_nodes:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Workflow root node is required.",
                path="nodes",
            )
        )
        return issues

    if len(root_nodes) > 1:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Only one workflow root node is supported in this MVP.",
                path="nodes",
            )
        )

    for node_type in (NodeType.LLM, NodeType.TOOL):
        names = [node.name for node in document.nodes if node.type == node_type]
        duplicates = [name for name, count in Counter(names).items() if count > 1]
        for duplicate in duplicates:
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.ERROR,
                    message=f"Duplicate {node_type.value} name `{duplicate}`.",
                    path="nodes",
                    category="schema",
                )
            )

    root = root_nodes[0]
    llm_nodes = {node.name: node for node in document.nodes if node.type == NodeType.LLM}
    tool_nodes = {node.name: node for node in document.nodes if node.type == NodeType.TOOL}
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

    for raw_block in document.raw_blocks:
        issues.append(
            ValidationIssue(
                severity=IssueSeverity.INFO,
                message=f"`{raw_block.top_level_key}` is preserved as a source-only raw block.",
                path=f"raw_blocks.{raw_block.top_level_key}",
                category="raw-block",
            )
        )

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
