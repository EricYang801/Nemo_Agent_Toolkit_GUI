from app.models import DomainNode, LayoutState, NodeType, Position, WorkflowDocument, WorkflowGraph
from app.services.validation import validate_document


def _workflow_root() -> DomainNode:
    return DomainNode(
        id="workflow-root",
        name="Workflow Root",
        kind=NodeType.WORKFLOW_ROOT,
        config={"_type": "react_agent", "tool_names": []},
        metadata={"origin_section": "workflow"},
    )


def _document(nodes: list[DomainNode]) -> WorkflowDocument:
    return WorkflowDocument(
        id="doc",
        name="Optional section validation",
        graph=WorkflowGraph(
            nodes={node.id: node for node in nodes},
            node_order=[node.id for node in nodes],
        ),
        layout=LayoutState(
            positions={node.id: Position(x=0, y=0) for node in nodes},
        ),
    )


def test_general_section_with_phoenix_block_is_valid():
    document = _document(
        [
            _workflow_root(),
            DomainNode(
                id="config-general",
                name="general",
                kind=NodeType.CONFIG_BLOCK,
                config={
                    "telemetry": {
                        "tracing": {
                            "phoenix": {
                                "_type": "phoenix",
                                "endpoint": "http://localhost:6006/v1/traces",
                                "project": "nat_workflow_editor",
                            }
                        }
                    }
                },
                metadata={"origin_section": "general"},
            ),
        ]
    )

    issues = validate_document(document)

    assert not any(issue.path and issue.path.startswith("general.") for issue in issues)


def test_optional_sections_report_type_mismatches():
    document = _document(
        [
            _workflow_root(),
            DomainNode(
                id="config-eval",
                name="eval",
                kind=NodeType.CONFIG_BLOCK,
                config={
                    "enabled": "yes",
                    "metrics": "faithfulness",
                    "sample_size": "20",
                },
                metadata={"origin_section": "eval"},
            ),
            DomainNode(
                id="config-retrievers",
                name="retrievers",
                kind=NodeType.CONFIG_BLOCK,
                config={"default": "vector"},
                metadata={"origin_section": "retrievers"},
            ),
        ]
    )

    issues = validate_document(document)
    issue_paths = {issue.path for issue in issues}
    expected_paths = {
        "eval.enabled",
        "eval.metrics",
        "eval.sample_size",
        "retrievers.default",
    }

    assert expected_paths.issubset(issue_paths)
    assert all(issue.severity == "warning" for issue in issues if issue.path in expected_paths)


def test_general_section_reports_nested_type_mismatches():
    document = _document(
        [
            _workflow_root(),
            DomainNode(
                id="config-general",
                name="general",
                kind=NodeType.CONFIG_BLOCK,
                config={
                    "telemetry": {
                        "tracing": {
                            "phoenix": {
                                "_type": None,
                                "endpoint": 123,
                                "project": False,
                            }
                        }
                    }
                },
                metadata={"origin_section": "general"},
            ),
        ]
    )

    issues = validate_document(document)
    issue_paths = {issue.path for issue in issues}
    expected_paths = {
        "general.telemetry.tracing.phoenix._type",
        "general.telemetry.tracing.phoenix.endpoint",
        "general.telemetry.tracing.phoenix.project",
    }

    assert expected_paths.issubset(issue_paths)
    assert all(issue.severity == "warning" for issue in issues if issue.path in expected_paths)


def test_memory_and_embedders_sections_report_type_mismatches():
    document = _document(
        [
            _workflow_root(),
            DomainNode(
                id="config-memory",
                name="memory",
                kind=NodeType.CONFIG_BLOCK,
                config={
                    "enabled": "true",
                    "provider": 123,
                    "max_turns": "40",
                },
                metadata={"origin_section": "memory"},
            ),
            DomainNode(
                id="config-embedders",
                name="embedders",
                kind=NodeType.CONFIG_BLOCK,
                config={
                    "default": {
                        "_type": None,
                        "dimensions": "1536",
                    }
                },
                metadata={"origin_section": "embedders"},
            ),
        ]
    )

    issues = validate_document(document)
    issue_paths = {issue.path for issue in issues}
    expected_paths = {
        "memory.enabled",
        "memory.provider",
        "memory.max_turns",
        "embedders.default._type",
        "embedders.default.dimensions",
    }

    assert expected_paths.issubset(issue_paths)
    assert all(issue.severity == "warning" for issue in issues if issue.path in expected_paths)
