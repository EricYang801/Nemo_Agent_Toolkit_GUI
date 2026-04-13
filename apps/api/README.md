# NAT Workflow Editor API

FastAPI backend for the local-first NeMo Agent Toolkit workflow editor.

## Run

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
uv pip install "nvidia-nat"
uvicorn app.main:app --reload --port 8000
```

