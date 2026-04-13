# NAT Workflow Editor MVP

Local-first monorepo for building, validating, previewing, testing, importing, and exporting NVIDIA NeMo Agent Toolkit workflows with a graphical editor.

## What This Project Does

This repository builds an MVP for a low-code NAT authoring environment:

- visual workflow editing with nodes and edges
- YAML import/export and source mode
- validation with syntax/schema/logical issues
- test runs through either `nat` CLI or an existing NAT API server
- custom Python tool skeleton generation
- packaged examples and local project persistence

It now includes a Groq-ready LLM preset that uses NAT's `openai` provider against `https://api.groq.com/openai/v1`.

## Why This Shape Fits NAT

The implementation is based on NVIDIA's published NAT documentation:

- NAT workflows are YAML-driven and organize runtime configuration around sections like `workflow`, `llms`, and `functions`.
- `nat serve` exposes an API server, and NVIDIA's quick start shows the default `POST /generate` interaction pattern.
- custom tools are built from `FunctionBaseConfig` and registered with `@register_function`.
- plugin discovery uses Python entry points under `nat.plugins`.
- Phoenix tracing is configured under workflow telemetry settings, which is why the editor keeps observability hooks and raw advanced blocks.

## Monorepo Structure

```text
.
├── apps
│   ├── api          FastAPI backend for projects, YAML, validation, runs, tool generation
│   └── web          Next.js + Tailwind + React Flow editor
├── docs             architecture and API contract notes
├── examples         packaged starter projects
└── workspace        mutable local projects and recents registry
```

## Install

### 1. Backend

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pip install "nvidia-nat"
```

### 2. Frontend

```bash
cd apps/web
npm install
```

### 3. Environment

Copy `.env.example` into `.env.local` for the web app or export the variables in your shell.
If you plan to run the Groq example, set `GROQ_API_KEY` before launching NAT. The example configs reference it as `api_key: ${GROQ_API_KEY}`.

## Run

### Backend

```bash
cd apps/api
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd apps/web
npm run dev
```

Open `http://localhost:3000`.

### Optional: NAT Server For Server Mode

Server mode in the editor expects a separate NeMo Agent Toolkit server process.

```bash
export GROQ_API_KEY=<your-groq-api-key>
nat serve --config_file examples/simple-llm-tool/config.yml --port 8100
```

Then set the Test Run panel to:

- base URL: `http://localhost:8100`
- route: `/generate`

The `nat` command used by both CLI mode and Server mode is provided by the `nvidia-nat` package.

If you keep the editor backend on `:8000`, do not use `http://localhost:8000` as the NAT server URL.

## Why `/generate` Returned 404

NVIDIA docs show `POST /generate` on a process started by `nat serve`. In this monorepo:

- `apps/api` runs the editor backend (`/api/...`) on `:8000`
- NAT server mode should run on another port (default in this repo: `:8100`)

The Test Run panel now defaults to `CLI mode` to avoid this pitfall and includes a `Check NAT Server` button that calls `/api/workflows/server-health`.

## Example Projects

- `examples/simple-llm-tool`
- `examples/direct-chat-system-prompt`
- `examples/advanced-raw-block`

`examples/simple-llm-tool` is preconfigured for Groq's OpenAI-compatible endpoint. The second example intentionally includes a source-only top-level block so the raw-block handling path is visible immediately.
`examples/direct-chat-system-prompt` is a direct LLM conversation setup with workflow-level `system_prompt` and no tools.

An additional sample export produced by the editor is included at:

- `examples/gui-exported-from-editor.yml`

## Main Design Decisions

1. `WorkflowDocument` is the canonical in-memory model.
2. The backend is authoritative for YAML import/export/validation and project persistence.
3. The web editor keeps graph layout state separate from project metadata and run/test state.
4. Unknown YAML is preserved as `RawYamlBlock` instead of being silently dropped.
5. Test execution supports both direct CLI invocation and proxying to a running NAT server.
6. Custom-tool generation follows NAT's documented `FunctionBaseConfig` + `@register_function` + `nat.plugins` entry-point pattern.
7. Groq support is configured through NAT's OpenAI-compatible backend instead of a custom provider fork.

## YAML Round-Trip Coverage

Fully round-trippable (graph <-> YAML):

- `workflow` core fields (`_type`, `llm_name`, `tool_names`, `timeout`, `verbose`, token/temperature fields)
- `workflow.system_prompt` via Prompt node
- `llms` entries
- `functions` entries
- optional modeled sections represented as config-block nodes (`general`, `eval`, `memory`, `retrievers`, `embedders`)

Pass-through (source-preserved, not fully visualized):

- unknown top-level YAML blocks are preserved as `raw_blocks`
- these sections are surfaced in UI and remain editable in Source mode
- they are retained on export to minimize data loss

## Testing And Quality

Frontend:

```bash
cd apps/web
npm run typecheck
npm run test
npm run lint
```

Backend:

```bash
cd apps/api
source .venv/bin/activate
pytest
ruff check .
ruff format --check .
```

Monorepo shortcuts:

```bash
npm run test:web
npm run lint:web
npm run test:api
```

## GUI Smoke Flow

1. Start API and web servers.
2. Open `http://localhost:3000` and click `Open Example` -> `Groq LLM + Tool`.
3. Confirm graph nodes appear and YAML tab shows `workflow/llms/functions`.
4. Edit a node field in inspector and click `Refresh from Canvas`; verify YAML changes.
5. Edit YAML directly and click `Apply YAML to Canvas`; verify graph updates.
6. Click `Validate Config`; verify issue cards/toasts render.
7. In `Test Run`, run `CLI mode` with a prompt.
8. Optionally open `Direct Chat + System Prompt`, click `Load Chat-Completions Example`, set base URL to your `nat serve` server, and run `Server mode` with route `/v1/chat/completions`.
9. Use Custom Tool form and generate skeleton files in the project directory.

## Known Limitations

- The visual editor models a focused subset of NAT concepts rather than every component type.
- Multi-workflow projects are not implemented in this MVP.
- Comments inside sections that are regenerated from the graph can still move during export.
- The custom tool generator emits a clear starter, not a finished production plugin.
- CLI execution requires `nat` to already be installed in the backend Python environment.

## Future Expansion

- catalog discovery from live backend component metadata
- richer schema-driven editors per component type
- OpenAPI-driven TS client generation
- remote project stores and team collaboration
- deeper observability adapters for Phoenix, LangSmith, and Weave

## Included Documentation

- `docs/architecture.md`
- `docs/api-contract.md`
