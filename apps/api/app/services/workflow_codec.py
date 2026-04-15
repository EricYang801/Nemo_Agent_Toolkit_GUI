from __future__ import annotations

from copy import deepcopy
from io import StringIO
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from app.models import (
    DomainEdge,
    DomainNode,
    EdgeSemantic,
    LayoutState,
    NodeType,
    Position,
    RawYamlBlock,
    SourceState,
    WorkflowDocument,
    WorkflowGraph,
)

RECOGNIZED_OPTIONAL_SECTIONS = {"general", "eval", "memory", "retrievers", "embedders"}
VISUAL_TOP_LEVEL_SECTIONS = {"workflow", "llms", "functions", *RECOGNIZED_OPTIONAL_SECTIONS}
OFFICIAL_TOP_LEVEL_SECTIONS = {
    *VISUAL_TOP_LEVEL_SECTIONS,
    "function_groups",
    "middleware",
    "object_stores",
    "optimizer",
    "ttc_strategies",
    "authentication",
    "trainers",
    "trainer_adapters",
    "trajectory_builders",
    "finetuning",
}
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


def _normalize_tool_type(tool_config: dict[str, Any]) -> dict[str, Any]:
    return deepcopy(tool_config)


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


def _ordered_ids(order: list[str], mapping: dict[str, Any]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item_id in order:
        if item_id in mapping and item_id not in seen:
            ordered.append(item_id)
            seen.add(item_id)
    for item_id in mapping:
        if item_id not in seen:
            ordered.append(item_id)
            seen.add(item_id)
    return ordered


def _ordered_nodes(document: WorkflowDocument) -> list[DomainNode]:
    return [
        document.graph.nodes[node_id]
        for node_id in _ordered_ids(document.graph.node_order, document.graph.nodes)
    ]


def _ordered_edges(document: WorkflowDocument) -> list[DomainEdge]:
    return [
        document.graph.edges[edge_id]
        for edge_id in _ordered_ids(document.graph.edge_order, document.graph.edges)
    ]


def build_default_document(name: str = "Untitled Workflow") -> WorkflowDocument:
    root = DomainNode(
        id="workflow-root",
        name="Workflow Root",
        kind=NodeType.WORKFLOW_ROOT,
        description="Main NAT workflow entry.",
        config={"_type": "react_agent", "verbose": True, "tool_names": []},
    )
    document = WorkflowDocument(
        id="workflow-document",
        name=name,
        description="Local-first NAT workflow project",
        graph=WorkflowGraph(nodes={root.id: root}, node_order=[root.id]),
        layout=LayoutState(positions={root.id: Position(x=280, y=140)}),
    )
    return document.model_copy(
        update={
            "source": SourceState(
                yaml=document_to_yaml(document),
                raw_blocks=[],
            )
        }
    )


def document_from_yaml(yaml_text: str, document_name: str | None = None) -> WorkflowDocument:
    yaml = _yaml()
    data = yaml.load(yaml_text) or CommentedMap()
    if not isinstance(data, dict):
        raise ValueError("Top-level YAML content must be a mapping.")

    nodes: dict[str, DomainNode] = {}
    node_order: list[str] = []
    positions: dict[str, Position] = {}
    edges: dict[str, DomainEdge] = {}
    edge_order: list[str] = []
    raw_blocks: list[RawYamlBlock] = []

    def add_node(node: DomainNode, position: Position) -> None:
        nodes[node.id] = node
        node_order.append(node.id)
        positions[node.id] = position

    def add_edge(edge: DomainEdge) -> None:
        edges[edge.id] = edge
        edge_order.append(edge.id)

    workflow_section = _mapping(data.get("workflow", {}))
    root_config, root_advanced = _split_config(workflow_section, WORKFLOW_FIELDS | {"description"})
    for prompt_field in PROMPT_FIELDS:
        root_advanced.pop(prompt_field, None)
    root_node = DomainNode(
        id="workflow-root",
        name="Workflow Root",
        kind=NodeType.WORKFLOW_ROOT,
        description=workflow_section.get("description"),
        config=root_config,
        advanced_settings=root_advanced,
        metadata={"origin_section": "workflow"},
    )
    add_node(root_node, Position(x=320, y=160))

    prompt_text = None
    for prompt_field in ("system_prompt", "prompt", "instruction"):
        if workflow_section.get(prompt_field):
            prompt_text = str(workflow_section[prompt_field])
            break
    if prompt_text:
        prompt_node = DomainNode(
            id="prompt-node",
            name="System Prompt",
            kind=NodeType.PROMPT,
            description="Prompt content stored under workflow configuration.",
            config={"content": prompt_text},
            metadata={"origin_section": "workflow"},
        )
        add_node(prompt_node, Position(x=40, y=120))
        add_edge(
            DomainEdge(
                id="workflow-to-prompt",
                source=root_node.id,
                target=prompt_node.id,
                semantic=EdgeSemantic.PROMPT,
            )
        )

    llm_section = _mapping(data.get("llms", {}))
    llm_ids_by_name: dict[str, str] = {}
    for index, (llm_name, llm_config_raw) in enumerate(llm_section.items(), start=1):
        llm_config = _normalize_openai_api_key(_mapping(llm_config_raw))
        config, advanced = _split_config(llm_config, LLM_FIELDS | {"description"})
        llm_id = f"llm-{index}"
        llm_ids_by_name[str(llm_name)] = llm_id
        add_node(
            DomainNode(
                id=llm_id,
                name=str(llm_name),
                kind=NodeType.LLM,
                description=llm_config.get("description"),
                config=config,
                advanced_settings=advanced,
                metadata={"origin_section": "llms"},
            ),
            Position(x=640, y=80 + ((index - 1) * 180)),
        )

    tool_section = _mapping(data.get("functions", {}))
    tool_ids_by_name: dict[str, str] = {}
    for index, (tool_name, tool_config_raw) in enumerate(tool_section.items(), start=1):
        tool_config = _normalize_tool_type(_mapping(tool_config_raw))
        config, advanced = _split_config(tool_config, TOOL_FIELDS | {"description"})
        tool_id = f"tool-{index}"
        tool_ids_by_name[str(tool_name)] = tool_id
        add_node(
            DomainNode(
                id=tool_id,
                name=str(tool_name),
                kind=NodeType.TOOL,
                description=tool_config.get("description"),
                config=config,
                advanced_settings=advanced,
                metadata={"origin_section": "functions"},
            ),
            Position(x=640, y=360 + ((index - 1) * 180)),
        )

    llm_name = root_node.config.get("llm_name")
    if isinstance(llm_name, str) and llm_name in llm_ids_by_name:
        add_edge(
            DomainEdge(
                id=f"{root_node.id}-{llm_ids_by_name[llm_name]}",
                source=root_node.id,
                target=llm_ids_by_name[llm_name],
                semantic=EdgeSemantic.LLM,
            )
        )

    tool_names = root_node.config.get("tool_names") or []
    if isinstance(tool_names, list):
        for tool_name in tool_names:
            tool_id = tool_ids_by_name.get(str(tool_name))
            if tool_id:
                add_edge(
                    DomainEdge(
                        id=f"{root_node.id}-{tool_id}",
                        source=root_node.id,
                        target=tool_id,
                        semantic=EdgeSemantic.TOOL,
                    )
                )

    for index, section_name in enumerate(sorted(RECOGNIZED_OPTIONAL_SECTIONS), start=1):
        section_value = data.get(section_name)
        if not isinstance(section_value, dict) or not section_value:
            continue
        node_id = f"config-{index}"
        add_node(
            DomainNode(
                id=f"config-{index}",
                name=section_name,
                kind=NodeType.CONFIG_BLOCK,
                description=f"Optional `{section_name}` configuration block.",
                config=_mapping(section_value),
                metadata={"origin_section": section_name},
            ),
            Position(x=40, y=320 + ((index - 1) * 160)),
        )
        add_edge(
            DomainEdge(
                id=f"{root_node.id}-config-{index}",
                source=root_node.id,
                target=node_id,
                semantic=EdgeSemantic.CONFIG,
                label=section_name,
            )
        )

    for top_level_key, value in data.items():
        if top_level_key in VISUAL_TOP_LEVEL_SECTIONS:
            continue

        is_official_source_only = top_level_key in OFFICIAL_TOP_LEVEL_SECTIONS
        note = (
            "This official NAT section is preserved in source mode because the visual editor "
            "does not fully model it yet."
            if is_official_source_only
            else "This block is preserved in source mode because the visual editor does not fully model it."
        )
        raw_blocks.append(
            RawYamlBlock(
                id=f"raw-{top_level_key}",
                title=f"{top_level_key} (source only)",
                top_level_key=str(top_level_key),
                yaml=_dump_yaml(CommentedMap({top_level_key: value})),
                note=note,
            )
        )

    source_only_sections = [block.top_level_key for block in raw_blocks]
    unsupported_sections = [
        section for section in source_only_sections if section not in OFFICIAL_TOP_LEVEL_SECTIONS
    ]

    document = WorkflowDocument(
        id="workflow-document",
        name=document_name or "Imported Workflow",
        description=workflow_section.get("description"),
        graph=WorkflowGraph(
            nodes=nodes,
            node_order=node_order,
            edges=edges,
            edge_order=edge_order,
        ),
        layout=LayoutState(positions=positions),
        source=SourceState(yaml=yaml_text, raw_blocks=raw_blocks),
        metadata={
            "source_only_sections": source_only_sections,
            "unsupported_sections": unsupported_sections,
        },
    )
    return document


def document_to_yaml(document: WorkflowDocument) -> str:
    yaml = _yaml()
    if document.source.yaml:
        base = yaml.load(document.source.yaml) or CommentedMap()
        data = base if isinstance(base, dict) else CommentedMap()
    else:
        data = CommentedMap()

    for key in VISUAL_TOP_LEVEL_SECTIONS:
        data.pop(key, None)

    ordered_nodes = _ordered_nodes(document)
    ordered_edges = _ordered_edges(document)
    nodes_by_id = document.graph.nodes
    root = next((node for node in ordered_nodes if node.kind == NodeType.WORKFLOW_ROOT), None)
    if root is None:
        raise ValueError("A workflow document must contain a workflow root node.")

    workflow_section = CommentedMap()
    workflow_section.update(deepcopy(root.config))
    workflow_section.update(deepcopy(root.advanced_settings))
    if root.description:
        workflow_section["description"] = root.description

    prompt_node = next((node for node in ordered_nodes if node.kind == NodeType.PROMPT), None)
    if prompt_node:
        prompt_text = prompt_node.config.get("content")
        if prompt_text:
            workflow_section["system_prompt"] = prompt_text

    connected_llms = [
        nodes_by_id[edge.target].name
        for edge in ordered_edges
        if edge.source == root.id
        and edge.target in nodes_by_id
        and nodes_by_id[edge.target].kind == NodeType.LLM
    ]
    if connected_llms:
        workflow_section["llm_name"] = connected_llms[0]

    connected_tools = [
        nodes_by_id[edge.target].name
        for edge in ordered_edges
        if edge.source == root.id
        and edge.target in nodes_by_id
        and nodes_by_id[edge.target].kind == NodeType.TOOL
    ]
    if connected_tools:
        workflow_section["tool_names"] = connected_tools
    elif "tool_names" in workflow_section and not workflow_section["tool_names"]:
        workflow_section["tool_names"] = []

    data["workflow"] = workflow_section

    llms = CommentedMap()
    for node in ordered_nodes:
        if node.kind != NodeType.LLM:
            continue
        entry = CommentedMap()
        entry.update(_normalize_openai_api_key(deepcopy(node.config)))
        entry.update(deepcopy(node.advanced_settings))
        entry.pop("api_key_var", None)
        llms[node.name] = entry
    if llms:
        data["llms"] = llms

    functions = CommentedMap()
    for node in ordered_nodes:
        if node.kind != NodeType.TOOL:
            continue
        entry = CommentedMap()
        entry.update(_normalize_tool_type(node.config))
        entry.update(deepcopy(node.advanced_settings))
        if node.description and "description" not in entry:
            entry["description"] = node.description
        functions[node.name] = entry
    if functions:
        data["functions"] = functions

    for node in ordered_nodes:
        if node.kind != NodeType.CONFIG_BLOCK:
            continue
        origin_section = str(
            node.metadata.get("origin_section") or node.config.get("origin_section") or node.name
        )
        payload = CommentedMap()
        payload.update(deepcopy(node.config))
        payload.update(deepcopy(node.advanced_settings))
        payload.pop("origin_section", None)
        data[origin_section] = payload

    modeled_sections = {node.metadata.get("origin_section") for node in ordered_nodes}
    for block in document.source.raw_blocks:
        block_data = yaml.load(block.yaml)
        if not isinstance(block_data, dict):
            raise ValueError(f"Raw block `{block.top_level_key}` must be a top-level mapping.")
        for key, value in block_data.items():
            if key in VISUAL_TOP_LEVEL_SECTIONS and key not in modeled_sections:
                continue
            data[key] = value

    return _dump_yaml(data)
