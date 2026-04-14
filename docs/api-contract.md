# API Contract

## Base URL

- Web app default: `http://localhost:3000`
- API default: `http://localhost:8000`

## Endpoints

### `GET /api/catalog/components`

Returns the editor palette catalog.

### `GET /api/projects/recent`

Returns recent local projects discovered from `workspace/recent-projects.json`.

### `GET /api/projects/examples`

Returns packaged examples from `/examples`.

### `POST /api/projects`

Creates a new local project.

Request:

```json
{
  "name": "Support Agent",
  "description": "Customer support workflow"
}
```

### `POST /api/projects/import-yaml`

Creates a project from pasted YAML and immediately parses it into a `WorkflowDocument`.

### `POST /api/projects/open`

Opens a project by `project_id` or explicit filesystem `path`.

### `POST /api/projects/open-example`

Loads an example bundle by slug.

### `PUT /api/projects/{project_id}`

Persists `project.json`, `workflow.json`, and `config.yml`.

### `POST /api/workflows/import`

Parses YAML into the canonical V2 `WorkflowDocument`.

### `POST /api/workflows/export`

Serializes the `WorkflowDocument` back into YAML.

Response:

```json
{
  "yaml": "workflow:\n  _type: react_agent\n..."
}
```

`WorkflowDocument` shape:

```json
{
  "schema_version": "2.0.0",
  "id": "workflow-document",
  "name": "Sample",
  "description": null,
  "graph": {
    "nodes": {},
    "node_order": [],
    "edges": {},
    "edge_order": []
  },
  "layout": {
    "positions": {}
  },
  "source": {
    "yaml": "",
    "raw_blocks": []
  },
  "metadata": {}
}
```

### `POST /api/workflows/validate`

Validates either a `WorkflowDocument` or raw YAML.

Issue shape:

```json
{
  "severity": "warning",
  "message": "Workflow references missing tool `search_docs`.",
  "path": "workflow.tool_names",
  "node_id": "workflow-root",
  "category": "logical"
}
```

### `POST /api/workflows/run`

Runs a test invocation.

- `mode = "cli"`: backend writes a temporary config and shells out to `nat run --config_file ... --input ...`
- `mode = "server"`: backend forwards to an existing NAT API route, default `/generate`

Server mode supports both NAT request styles used in official docs:

- `POST /generate` with `input_message`
- `POST /v1/chat/completions` with OpenAI-compatible `messages` (including `system` role)

Example payload for chat completions:

```json
{
  "mode": "server",
  "base_url": "http://localhost:8100",
  "route": "/v1/chat/completions",
  "input_message": "",
  "additional_payload": {
    "model": "nvidia/llama-3.1-8b-instruct",
    "messages": [
      { "role": "system", "content": "You are concise." },
      { "role": "user", "content": "Summarize this project." }
    ],
    "stream": false,
    "temperature": 0.2,
    "max_tokens": 200
  },
  "document": {
    "schema_version": "2.0.0",
    "id": "workflow-document",
    "name": "Sample",
    "graph": {
      "nodes": {},
      "node_order": [],
      "edges": {},
      "edge_order": []
    },
    "layout": {
      "positions": {}
    },
    "source": {
      "yaml": "",
      "raw_blocks": []
    },
    "metadata": {}
  }
}
```

Important:

- this endpoint expects a separate NAT server (for example `nat serve --config_file ... --port 8100`)
- do not point `base_url` to the editor backend (`http://localhost:8000`), because that server does not expose `/generate`

### `POST /api/workflows/server-health`

Performs NAT server preflight checks before Server mode execution.

Request:

```json
{
  "base_url": "http://localhost:8100",
  "route": "/generate"
}
```

Response:

```json
{
  "healthy": true,
  "base_url": "http://localhost:8100",
  "route": "/generate",
  "checked_url": "http://localhost:8100/openapi.json",
  "status_code": 200,
  "route_available": true,
  "detail": "NAT server is reachable.",
  "hints": []
}
```

### `POST /api/tools/generate`

Generates a local custom-tool starter that follows NAT's `FunctionBaseConfig` + `@register_function` pattern.

## Type Consistency Strategy

1. FastAPI/Pydantic is the canonical wire contract.
2. The web app mirrors the payload shapes in TypeScript and validates user-entered forms with Zod.
3. `WorkflowDocument` is the shared conceptual model across save/import/export/validate/run flows.
4. Future hardening path: export OpenAPI from FastAPI and generate TS clients, but the MVP keeps the contract readable and hand-maintained.
