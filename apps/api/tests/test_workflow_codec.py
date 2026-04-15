from app.models import DomainNode, LayoutState, NodeType, Position, WorkflowDocument, WorkflowGraph
from app.services.validation import validate_document, validate_yaml
from app.services.workflow_codec import document_from_yaml, document_to_yaml

SAMPLE_YAML = """
workflow:
  _type: react_agent
  llm_name: support_llm
  tool_names:
    - calculator
  system_prompt: |
    You are a concise assistant.
llms:
  support_llm:
    _type: nim
    model_name: meta/llama-3.1-70b-instruct
    temperature: 0.2
functions:
  calculator:
    _type: code_execution
    description: Basic arithmetic helper
custom_security:
  sandbox_profile:
    enabled: true
"""

OFFICIAL_SOURCE_ONLY_YAML = """
workflow:
  _type: react_agent
  llm_name: support_llm
llms:
  support_llm:
    _type: nim
    model_name: meta/llama-3.1-70b-instruct
middleware:
  timeout_guard:
    _type: timeout
    timeout_seconds: 8
"""


def test_import_preserves_raw_block():
    document = document_from_yaml(SAMPLE_YAML, "Sample")
    assert len(document.source.raw_blocks) == 1
    assert document.source.raw_blocks[0].top_level_key == "custom_security"


def test_export_contains_sections():
    document = document_from_yaml(SAMPLE_YAML, "Sample")
    rendered = document_to_yaml(document)
    assert "workflow:" in rendered
    assert "llms:" in rendered
    assert "functions:" in rendered


def test_official_source_only_section_is_preserved_through_roundtrip():
    document = document_from_yaml(OFFICIAL_SOURCE_ONLY_YAML, "Source Only")

    assert "middleware" in [block.top_level_key for block in document.source.raw_blocks]
    assert "middleware" in document.metadata.get("source_only_sections", [])
    assert "middleware" not in document.metadata.get("unsupported_sections", [])

    rendered = document_to_yaml(document)
    assert "middleware:" in rendered
    assert "_type: timeout" in rendered


def test_groq_openai_fields_stay_in_llm_config():
    document = document_from_yaml(
        """
workflow:
  _type: react_agent
  llm_name: groq_main
llms:
  groq_main:
    _type: openai
    model_name: llama-3.3-70b-versatile
    base_url: https://api.groq.com/openai/v1
    api_key: <set-groq-api-key>
    request_timeout: 60
""",
        "Groq Sample",
    )
    llm_node = next(node for node in document.graph.nodes.values() if node.kind == NodeType.LLM)
    assert llm_node.config["base_url"] == "https://api.groq.com/openai/v1"
    assert llm_node.config["api_key"] == "<set-groq-api-key>"
    assert llm_node.config["request_timeout"] == 60


def test_openai_api_key_var_is_migrated_to_api_key_placeholder():
    document = document_from_yaml(
        """
workflow:
  _type: chat_completion
  llm_name: groq_main
llms:
  groq_main:
    _type: openai
    model_name: llama-3.3-70b-versatile
    api_key_var: GROQ_API_KEY
""",
        "Groq Sample",
    )
    llm_node = next(node for node in document.graph.nodes.values() if node.kind == NodeType.LLM)
    assert llm_node.config["api_key"] == "${GROQ_API_KEY}"
    assert "api_key_var" not in llm_node.config

    rendered = document_to_yaml(document)
    assert "api_key: ${GROQ_API_KEY}" in rendered
    assert "api_key_var" not in rendered


def test_export_does_not_write_llm_description_field():
    document = document_from_yaml(
        """
workflow:
  _type: react_agent
  llm_name: support_llm
llms:
  support_llm:
    _type: openai
    model_name: llama-3.3-70b-versatile
""",
        "Desc Test",
    )
    llm_node = next(node for node in document.graph.nodes.values() if node.kind == NodeType.LLM)
    llm_node.description = "Display-only LLM note"

    rendered = document_to_yaml(document)

    assert "Display-only LLM note" not in rendered
    assert "description:" not in rendered


def test_validation_catches_missing_tool_reference():
    document = WorkflowDocument(
        id="doc",
        name="Broken Workflow",
        graph=WorkflowGraph(
            nodes={
                "workflow-root": DomainNode(
                    id="workflow-root",
                    name="Workflow Root",
                    kind=NodeType.WORKFLOW_ROOT,
                    config={"_type": "react_agent", "tool_names": ["missing_tool"]},
                )
            },
            node_order=["workflow-root"],
        ),
        layout=LayoutState(positions={"workflow-root": Position(x=0, y=0)}),
    )
    issues = validate_document(document)
    assert any(issue.path == "workflow.tool_names" for issue in issues)


def test_validate_yaml_reports_syntax_errors():
    _, issues = validate_yaml("workflow: [")
    assert issues
    assert issues[0].category == "syntax"
