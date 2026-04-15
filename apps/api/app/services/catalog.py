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
                    "_type": "code_execution",
                    "description": "Execute Python snippets in a sandboxed runtime.",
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
            ComponentDefinition(
                id="general-config",
                label="General Settings",
                category="Advanced / Optional",
                description="Structured template for the `general` section.",
                node_type=NodeType.CONFIG_BLOCK,
                defaults={
                    "origin_section": "general",
                    "telemetry": {
                        "tracing": {
                            "phoenix": {
                                "_type": "phoenix",
                                "endpoint": "http://localhost:6006/v1/traces",
                                "project": "nat_workflow_editor",
                            }
                        }
                    },
                },
            ),
            ComponentDefinition(
                id="eval-config",
                label="Eval Settings",
                category="Advanced / Optional",
                description="Structured template for the `eval` section.",
                node_type=NodeType.CONFIG_BLOCK,
                defaults={
                    "origin_section": "eval",
                    "enabled": True,
                    "metrics": ["faithfulness", "answer_relevance"],
                    "sample_size": 20,
                },
            ),
            ComponentDefinition(
                id="memory-config",
                label="Memory Settings",
                category="Advanced / Optional",
                description="Structured template for the `memory` section.",
                node_type=NodeType.CONFIG_BLOCK,
                defaults={
                    "origin_section": "memory",
                    "enabled": True,
                    "provider": "in_memory",
                    "max_turns": 8,
                },
            ),
            ComponentDefinition(
                id="retrievers-config",
                label="Retriever Settings",
                category="Advanced / Optional",
                description="Structured template for the `retrievers` section.",
                node_type=NodeType.CONFIG_BLOCK,
                defaults={
                    "origin_section": "retrievers",
                    "default": {
                        "_type": "vector",
                        "top_k": 5,
                    },
                },
            ),
            ComponentDefinition(
                id="embedders-config",
                label="Embedder Settings",
                category="Advanced / Optional",
                description="Structured template for the `embedders` section.",
                node_type=NodeType.CONFIG_BLOCK,
                defaults={
                    "origin_section": "embedders",
                    "default": {
                        "_type": "nim_embedder",
                        "model_name": "nvidia/nv-embedqa-e5-v5",
                    },
                },
            ),
        ]
    )
