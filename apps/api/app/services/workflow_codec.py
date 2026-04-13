from __future__ import annotations

from copy import deepcopy
from io import StringIO
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from app.models import GraphEdge, GraphNode, NodeType, Position, RawYamlBlock, WorkflowDocument

RECOGNIZED_OPTIONAL_SECTIONS = {"general", "eval", "memory", "retrievers", "embedders"}
RECOGNIZED_TOP_LEVEL = {"workflow", "llms", "functions", *RECOGNIZED_OPTIONAL_SECTIONS}
WORKFLOW_FIELDS = {
    "_type",
    "llm_name",
    "tool_names",
    "timeout",
    "verbose",
    "max_tokens",
    "temperature",
    "parse_agent_response_max_retries",
    "route",
}
PROMPT_FIELDS = {"system_prompt", "prompt", "instruction"}
LLM_FIELDS = {
    "_type",
    "model_name",
    "temperature",
    "max_tokens",
    "timeout",
    "request_timeout",
    "api_key",
    "base_url",
    "max_retries",
    "seed",
    "top_p",
}
TOOL_FIELDS = {"_type", "description", "timeout", "module_path", "enabled", "route", "method"}


def _normalize_openai_api_key(llm_config: dict[str, Any]) -> dict[str, Any]:
    normalized = deepcopy(llm_config)
    if str(normalized.get("_type", "")).lower() != "openai":
        return normalized

    api_key_var = normalized.get("api_key_var")
    api_key = normalized.get("api_key")
    if isinstance(api_key_var, str) and api_key_var.strip() and not api_key:
        normalized["api_key"] = f"${{{api_key_var.strip()}}}"

    normalized.pop("api_key_var", None)
    return normalized


def _yaml() -> YAML:
    yaml = YAML(typ="rt")
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    return yaml


def _dump_yaml(data: Any) -> str:
    stream = StringIO()
    yaml = _yaml()
    yaml.dump(data, stream)
    return stream.getvalue()


def _mapping(value: Any) -> dict[str, Any]:
    return deepcopy(dict(value)) if isinstance(value, dict) else {}


def _split_config(
    section: dict[str, Any], known_fields: set[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    config: dict[str, Any] = {}
    advanced: dict[str, Any] = {}
    for key, value in section.items():
        if key in known_fields:
            config[key] = deepcopy(value)
        else:
            advanced[key] = deepcopy(value)
    return config, advanced


def build_default_document(name: str = "Untitled Workflow") -> WorkflowDocument:
    root = GraphNode(
        id="workflow-root",
        name="Workflow Root",
        type=NodeType.WORKFLOW_ROOT,
        description="Main NAT workflow entry.",
        position=Position(x=280, y=140),
        config={"_type": "react_agent", "verbose": True, "tool_names": []},
    )
    return WorkflowDocument(
        id="workflow-document",
        name=name,
        description="Local-first NAT workflow project",
        nodes=[root],
        edges=[],
        raw_blocks=[],
        source_yaml=document_to_yaml(
            WorkflowDocument(
                id="workflow-document",
                name=name,
                description="Local-first NAT workflow project",
                nodes=[root],
            )
        ),
    )


def document_from_yaml(yaml_text: str, document_name: str | None = None) -> WorkflowDocument:
    yaml = _yaml()
    data = yaml.load(yaml_text) or CommentedMap()
    if not isinstance(data, dict):
        raise ValueError("Top-level YAML content must be a mapping.")

    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
    raw_blocks: list[RawYamlBlock] = []

    workflow_section = _mapping(data.get("workflow", {}))
    root_config, root_advanced = _split_config(workflow_section, WORKFLOW_FIELDS | {"description"})
    for prompt_field in PROMPT_FIELDS:
        root_advanced.pop(prompt_field, None)
    root_node = GraphNode(
        id="workflow-root",
        name="Workflow Root",
        type=NodeType.WORKFLOW_ROOT,
        description=workflow_section.get("description"),
        position=Position(x=320, y=160),
        config=root_config,
        advanced_settings=root_advanced,
        metadata={"origin_section": "workflow"},
    )
    nodes.append(root_node)

    prompt_text = None
    for prompt_field in ("system_prompt", "prompt", "instruction"):
        if workflow_section.get(prompt_field):
            prompt_text = str(workflow_section[prompt_field])
            break
    if prompt_text:
        prompt_node = GraphNode(
            id="prompt-node",
            name="System Prompt",
            type=NodeType.PROMPT,
            description="Prompt content stored under workflow configuration.",
            position=Position(x=40, y=120),
            config={"content": prompt_text},
            metadata={"origin_section": "workflow"},
        )
        nodes.append(prompt_node)
        edges.append(
            GraphEdge(
                id="workflow-to-prompt", source=root_node.id, target=prompt_node.id, label="prompt"
            )
        )

    llm_section = _mapping(data.get("llms", {}))
    llm_ids_by_name: dict[str, str] = {}
    for index, (llm_name, llm_config_raw) in enumerate(llm_section.items(), start=1):
        llm_config = _normalize_openai_api_key(_mapping(llm_config_raw))
        config, advanced = _split_config(llm_config, LLM_FIELDS | {"description"})
        llm_id = f"llm-{index}"
        llm_ids_by_name[str(llm_name)] = llm_id
        nodes.append(
            GraphNode(
                id=llm_id,
                name=str(llm_name),
                type=NodeType.LLM,
                description=llm_config.get("description"),
                position=Position(x=640, y=80 + ((index - 1) * 180)),
                config=config,
                advanced_settings=advanced,
                metadata={"origin_section": "llms"},
            )
        )

    tool_section = _mapping(data.get("functions", {}))
    tool_ids_by_name: dict[str, str] = {}
    for index, (tool_name, tool_config_raw) in enumerate(tool_section.items(), start=1):
        tool_config = _mapping(tool_config_raw)
        config, advanced = _split_config(tool_config, TOOL_FIELDS | {"description"})
        tool_id = f"tool-{index}"
        tool_ids_by_name[str(tool_name)] = tool_id
        nodes.append(
            GraphNode(
                id=tool_id,
                name=str(tool_name),
                type=NodeType.TOOL,
                description=tool_config.get("description"),
                position=Position(x=640, y=360 + ((index - 1) * 180)),
                config=config,
                advanced_settings=advanced,
                metadata={"origin_section": "functions"},
            )
        )

    llm_name = root_node.config.get("llm_name")
    if isinstance(llm_name, str) and llm_name in llm_ids_by_name:
        edges.append(
            GraphEdge(
                id=f"{root_node.id}-{llm_ids_by_name[llm_name]}",
                source=root_node.id,
                target=llm_ids_by_name[llm_name],
                label="llm",
            )
        )

    tool_names = root_node.config.get("tool_names") or []
    if isinstance(tool_names, list):
        for tool_name in tool_names:
            tool_id = tool_ids_by_name.get(str(tool_name))
            if tool_id:
                edges.append(
                    GraphEdge(
                        id=f"{root_node.id}-{tool_id}",
                        source=root_node.id,
                        target=tool_id,
                        label="tool",
                    )
                )

    for index, section_name in enumerate(sorted(RECOGNIZED_OPTIONAL_SECTIONS), start=1):
        section_value = data.get(section_name)
        if not isinstance(section_value, dict) or not section_value:
            continue
        nodes.append(
            GraphNode(
                id=f"config-{index}",
                name=section_name,
                type=NodeType.CONFIG_BLOCK,
                description=f"Optional `{section_name}` configuration block.",
                position=Position(x=40, y=320 + ((index - 1) * 160)),
                config=_mapping(section_value),
                metadata={"origin_section": section_name},
            )
        )
        edges.append(
            GraphEdge(
                id=f"{root_node.id}-config-{index}",
                source=root_node.id,
                target=f"config-{index}",
                label=section_name,
            )
        )

    for top_level_key, value in data.items():
        if top_level_key in RECOGNIZED_TOP_LEVEL:
            continue
        raw_blocks.append(
            RawYamlBlock(
                id=f"raw-{top_level_key}",
                title=f"{top_level_key} (source only)",
                top_level_key=str(top_level_key),
                yaml=_dump_yaml(CommentedMap({top_level_key: value})),
                note="This block is preserved in source mode because the visual editor does not fully model it.",
            )
        )

    document = WorkflowDocument(
        id="workflow-document",
        name=document_name or "Imported Workflow",
        description=workflow_section.get("description"),
        nodes=nodes,
        edges=edges,
        raw_blocks=raw_blocks,
        source_yaml=yaml_text,
        metadata={
            "unsupported_sections": [block.top_level_key for block in raw_blocks],
        },
    )
    return document


def document_to_yaml(document: WorkflowDocument) -> str:
    yaml = _yaml()
    if document.source_yaml:
        base = yaml.load(document.source_yaml) or CommentedMap()
        data = base if isinstance(base, dict) else CommentedMap()
    else:
        data = CommentedMap()

    for key in RECOGNIZED_TOP_LEVEL:
        data.pop(key, None)

    nodes_by_id = {node.id: node for node in document.nodes}
    root = next((node for node in document.nodes if node.type == NodeType.WORKFLOW_ROOT), None)
    if root is None:
        raise ValueError("A workflow document must contain a workflow root node.")

    workflow_section = CommentedMap()
    workflow_section.update(deepcopy(root.config))
    workflow_section.update(deepcopy(root.advanced_settings))
    if root.description:
        workflow_section["description"] = root.description

    prompt_node = next((node for node in document.nodes if node.type == NodeType.PROMPT), None)
    if prompt_node:
        prompt_text = prompt_node.config.get("content")
        if prompt_text:
            workflow_section["system_prompt"] = prompt_text

    connected_llms = [
        nodes_by_id[edge.target].name
        for edge in document.edges
        if edge.source == root.id
        and edge.target in nodes_by_id
        and nodes_by_id[edge.target].type == NodeType.LLM
    ]
    if connected_llms:
        workflow_section["llm_name"] = connected_llms[0]

    connected_tools = [
        nodes_by_id[edge.target].name
        for edge in document.edges
        if edge.source == root.id
        and edge.target in nodes_by_id
        and nodes_by_id[edge.target].type == NodeType.TOOL
    ]
    if connected_tools:
        workflow_section["tool_names"] = connected_tools
    elif "tool_names" in workflow_section and not workflow_section["tool_names"]:
        workflow_section["tool_names"] = []

    data["workflow"] = workflow_section

    llms = CommentedMap()
    for node in document.nodes:
        if node.type != NodeType.LLM:
            continue
        entry = CommentedMap()
        entry.update(_normalize_openai_api_key(deepcopy(node.config)))
        entry.update(deepcopy(node.advanced_settings))
        entry.pop("api_key_var", None)
        llms[node.name] = entry
    if llms:
        data["llms"] = llms

    functions = CommentedMap()
    for node in document.nodes:
        if node.type != NodeType.TOOL:
            continue
        entry = CommentedMap()
        entry.update(deepcopy(node.config))
        entry.update(deepcopy(node.advanced_settings))
        if node.description and "description" not in entry:
            entry["description"] = node.description
        functions[node.name] = entry
    if functions:
        data["functions"] = functions

    for node in document.nodes:
        if node.type != NodeType.CONFIG_BLOCK:
            continue
        origin_section = str(
            node.metadata.get("origin_section") or node.config.get("origin_section") or node.name
        )
        payload = CommentedMap()
        payload.update(deepcopy(node.config))
        payload.update(deepcopy(node.advanced_settings))
        payload.pop("origin_section", None)
        data[origin_section] = payload

    for block in document.raw_blocks:
        block_data = yaml.load(block.yaml)
        if not isinstance(block_data, dict):
            raise ValueError(f"Raw block `{block.top_level_key}` must be a top-level mapping.")
        for key, value in block_data.items():
            if key in RECOGNIZED_TOP_LEVEL and key not in {
                node.metadata.get("origin_section") for node in document.nodes
            }:
                continue
            data[key] = value

    return _dump_yaml(data)
