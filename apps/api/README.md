# NAT Workflow Editor API

FastAPI backend for the local-first NeMo Agent Toolkit workflow editor.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

