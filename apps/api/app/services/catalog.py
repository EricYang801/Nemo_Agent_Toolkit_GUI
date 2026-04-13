from __future__ import annotations

from app.models import CatalogResponse, ComponentDefinition, NodeType


def get_component_catalog() -> CatalogResponse:
    return CatalogResponse(
        components=[
            ComponentDefinition(
                id="workflow-root",
                label="Simple Workflow",
                category="Workflow",
                description="A workflow root with the common NAT workflow fields.",
                node_type=NodeType.WORKFLOW_ROOT,
                defaults={
                    "_type": "react_agent",
                    "verbose": True,
                    "tool_names": [],
                },
            ),
            ComponentDefinition(
                id="simple-llm-config",
                label="Simple LLM",
                category="Models",
                description="Model definition for the `llms` section.",
                node_type=NodeType.LLM,
                defaults={
                    "_type": "nim",
                    "model_name": "meta/llama-3.1-70b-instruct",
                    "temperature": 0.2,
                    "max_tokens": 1024,
                    "timeout": 60,
                },
            ),
            ComponentDefinition(
                id="groq-llm-config",
                label="Groq LLM",
                category="Models",
                description="Groq via NAT's OpenAI-compatible provider.",
                node_type=NodeType.LLM,
                defaults={
                    "_type": "openai",
                    "model_name": "llama-3.3-70b-versatile",
                    "base_url": "https://api.groq.com/openai/v1",
                    "api_key": "<set-groq-api-key>",
                    "temperature": 0.2,
                    "max_tokens": 1024,
                    "request_timeout": 60,
                },
            ),
            ComponentDefinition(
                id="simple-tool-config",
                label="Simple Tool",
                category="Tools",
                description="Function or tool entry for the `functions` section.",
                node_type=NodeType.TOOL,
                defaults={
                    "_type": "custom_tool",
                    "description": "Tool description",
                },
            ),
            ComponentDefinition(
                id="system-prompt",
                label="System Prompt",
                category="Workflow",
                description="Prompt content connected to the workflow root.",
                node_type=NodeType.PROMPT,
                defaults={
                    "content": "You are a concise assistant.",
                },
            ),
            ComponentDefinition(
                id="optional-config",
                label="Advanced Config",
                category="Advanced / Custom",
                description="Optional config block for `general`, `eval`, or future sections.",
                node_type=NodeType.CONFIG_BLOCK,
                defaults={
                    "origin_section": "general",
                },
            ),
        ]
    )
