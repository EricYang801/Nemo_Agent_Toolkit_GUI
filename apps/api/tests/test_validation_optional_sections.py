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
