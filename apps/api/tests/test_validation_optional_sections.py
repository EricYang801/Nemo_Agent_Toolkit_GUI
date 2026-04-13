from app.models import GraphNode, NodeType, Position, WorkflowDocument
from app.services.validation import validate_document


def _workflow_root() -> GraphNode:
    return GraphNode(
        id="workflow-root",
        name="Workflow Root",
        type=NodeType.WORKFLOW_ROOT,
        position=Position(x=0, y=0),
        config={"_type": "react_agent", "tool_names": []},
        metadata={"origin_section": "workflow"},
    )


def test_general_section_with_phoenix_block_is_valid():
    document = WorkflowDocument(
        id="doc",
        name="Optional section validation",
        nodes=[
            _workflow_root(),
            GraphNode(
                id="config-general",
                name="general",
                type=NodeType.CONFIG_BLOCK,
                position=Position(x=0, y=0),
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
        ],
        edges=[],
    )

    issues = validate_document(document)

    assert not any(issue.path and issue.path.startswith("general.") for issue in issues)


def test_optional_sections_report_type_mismatches():
    document = WorkflowDocument(
        id="doc",
        name="Optional section type mismatch",
        nodes=[
            _workflow_root(),
            GraphNode(
                id="config-eval",
                name="eval",
                type=NodeType.CONFIG_BLOCK,
                position=Position(x=0, y=0),
                config={
                    "enabled": "yes",
                    "metrics": "faithfulness",
                    "sample_size": "20",
                },
                metadata={"origin_section": "eval"},
            ),
            GraphNode(
                id="config-retrievers",
                name="retrievers",
                type=NodeType.CONFIG_BLOCK,
                position=Position(x=0, y=0),
                config={"default": "vector"},
                metadata={"origin_section": "retrievers"},
            ),
        ],
        edges=[],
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
