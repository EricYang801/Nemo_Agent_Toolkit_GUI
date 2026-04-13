# Architecture

## Product Shape

This repository is a local-first authoring environment for NeMo Agent Toolkit workflows.

- `apps/web`: Next.js authoring UI
- `apps/api`: FastAPI project/file/YAML service
- `examples`: packaged starter projects
- `workspace/projects`: mutable local working copies

## Core Domain Models

The editor keeps UI concerns separate from workflow data:

- `Project`: local workspace container and filesystem metadata
- `WorkflowDocument`: canonical workflow representation
- `GraphNode` / `GraphEdge`: visual graph model
- `RawYamlBlock`: source-only sections that the visual editor cannot fully model
- `ValidationIssue`: syntax/schema/logical diagnostics
- `RunRequest` / `RunResult`: test-run transport contract
- `CustomToolTemplate`: input for skeleton generation

## YAML Strategy

The backend uses `ruamel.yaml` round-trip mode so existing YAML can be loaded and rewritten without flattening the entire document into plain Python dicts too early.

- Recognized sections: `workflow`, `llms`, `functions`, `general`, `eval`, `memory`, `retrievers`, `embedders`
- Unknown top-level blocks are preserved as `RawYamlBlock`
- Visual edits regenerate modeled sections
- Source-only blocks stay attached to the document so import/export does not silently discard them

## Run Strategy

The test-run panel intentionally supports two execution modes:

1. CLI mode for direct `nat run` execution.
2. Server mode for forwarding requests to a NAT API server such as the one exposed by `nat serve`.

The API backend also exposes a thin observability abstraction so timestamps, raw logs, warnings, request payloads, and response payloads are captured in a consistent shape now, while leaving room for future Phoenix/LangSmith/Weave adapters.

