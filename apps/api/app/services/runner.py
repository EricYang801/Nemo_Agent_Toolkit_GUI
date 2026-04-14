from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

from app.models import RunMode, RunRequest, RunResult, ServerHealthRequest, ServerHealthResponse
from app.services.observability import LocalRunObserver, utc_now
from app.services.workflow_codec import document_to_yaml
from app.settings import get_settings

SETTINGS = get_settings()
SERVER_HEALTH_CACHE_TTL_SECONDS = SETTINGS.server_health_cache_ttl_seconds
_server_health_cache: dict[
    tuple[str, str, tuple[tuple[str, str], ...]], tuple[float, ServerHealthResponse]
] = {}
_ENV_REFERENCE_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_ENV_ASSIGNMENT_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$")
_NAT_ENV_FILES = (
    ".env",
    ".env.local",
    "apps/api/.env",
    "apps/api/.env.local",
    "apps/web/.env.local",
)
_NAT_ENV_KEYS = {"GROQ_API_KEY", "OPENAI_API_KEY", "NVIDIA_API_KEY"}
_NAT_CLI_FAILURE_MARKERS = (
    "api_key client option must be set",
    "invalid_api_key",
    "invalid api key",
    "error code: 401",
    "401 unauthorized",
)


def _append_unique(items: list[str], item: str) -> None:
    if item not in items:
        items.append(item)


def _health_cache_key(request: ServerHealthRequest) -> tuple[str, str, tuple[tuple[str, str], ...]]:
    route = request.route if request.route.startswith("/") else f"/{request.route}"
    base_url = request.base_url.rstrip("/")
    headers_key = tuple(sorted((request.headers or {}).items()))
    return base_url, route, headers_key


def _get_cached_server_health(request: ServerHealthRequest) -> ServerHealthResponse | None:
    key = _health_cache_key(request)
    cached = _server_health_cache.get(key)
    if cached is None:
        return None

    expires_at, result = cached
    if expires_at <= time.monotonic():
        _server_health_cache.pop(key, None)
        return None

    return result.model_copy(deep=True)


def _set_cached_server_health(request: ServerHealthRequest, result: ServerHealthResponse) -> None:
    if SERVER_HEALTH_CACHE_TTL_SECONDS <= 0:
        return
    key = _health_cache_key(request)
    _server_health_cache[key] = (
        time.monotonic() + SERVER_HEALTH_CACHE_TTL_SECONDS,
        result.model_copy(deep=True),
    )


def clear_server_health_cache_for_tests() -> None:
    _server_health_cache.clear()


async def execute_run(request: RunRequest) -> RunResult:
    if request.mode == RunMode.CLI and not request.input_message.strip():
        raise ValueError("CLI mode requires `input_message`.")
    if request.mode == RunMode.SERVER and not _has_server_input(request):
        raise ValueError("Server mode requires `input_message` or `additional_payload.messages`.")

    observer = LocalRunObserver()
    request_payload = {
        "mode": request.mode.value,
        "route": request.route,
        "input_message": request.input_message,
        **request.additional_payload,
    }
    observer.on_start(request_payload)

    if request.mode == RunMode.SERVER:
        return await _run_via_server(request, observer)
    return await _run_via_cli(request, observer)


async def check_server_health(
    request: ServerHealthRequest, *, use_cache: bool = False
) -> ServerHealthResponse:
    if use_cache:
        cached = _get_cached_server_health(request)
        if cached is not None:
            return cached

    base_url = request.base_url.rstrip("/")
    route = request.route if request.route.startswith("/") else f"/{request.route}"
    if not base_url:
        return ServerHealthResponse(
            healthy=False,
            base_url=request.base_url,
            route=route,
            detail="Missing base URL.",
            hints=["Set a running NAT server URL, for example http://localhost:8100"],
        )

    docs_url = f"{base_url}/docs"
    openapi_url = f"{base_url}/openapi.json"
    checked_url: str | None = None
    status_code: int | None = None
    route_available: bool | None = None
    hints: list[str] = []

    async with httpx.AsyncClient(
        timeout=SETTINGS.healthcheck_timeout_seconds,
        follow_redirects=True,
    ) as client:
        # Common misconfiguration: users pass this editor API URL instead of a NAT server URL.
        try:
            editor_health = await client.get(f"{base_url}/api/health")
            if editor_health.status_code == 200:
                hints.append(
                    "This URL looks like the editor backend, not a NAT server. "
                    "Run `nat serve --config_file <path> --port 8100` and use that URL."
                )
        except Exception:
            pass

        docs_ok = False
        try:
            docs_response = await client.get(docs_url, headers=request.headers)
            checked_url = docs_url
            status_code = docs_response.status_code
            docs_ok = docs_response.status_code < 500
        except Exception as exc:
            hints.append(f"Could not reach {docs_url}: {exc}")

        try:
            openapi_response = await client.get(openapi_url, headers=request.headers)
            checked_url = openapi_url
            status_code = openapi_response.status_code
            if openapi_response.status_code == 200:
                payload = openapi_response.json()
                paths = payload.get("paths", {}) if isinstance(payload, dict) else {}
                route_available = route in paths
                if route_available is False:
                    hints.append(
                        f"Route `{route}` was not found in OpenAPI paths. "
                        "Update the route in Test Run settings to match your NAT server workflow endpoint."
                    )
            elif docs_ok:
                hints.append(
                    "OpenAPI endpoint is not available; route availability cannot be checked."
                )
        except Exception as exc:
            if docs_ok:
                hints.append(
                    "OpenAPI endpoint is unavailable; route availability cannot be checked."
                )
            else:
                hints.append(f"Could not reach {openapi_url}: {exc}")

    reachable = bool(status_code and status_code < 500)
    healthy = reachable and route_available is not False
    detail = "NAT server is reachable."
    if not healthy:
        if not reachable:
            detail = "Unable to reach NAT server."
            _append_unique(
                hints,
                "Server mode requires a separate `nat serve` process. "
                "Use CLI mode for local runs, or start NAT with "
                "`uv run nat serve --config_file <config.yml> --port 8100`.",
            )
        elif route_available is False:
            detail = f"Server is reachable, but route `{route}` is not advertised by OpenAPI."

    result = ServerHealthResponse(
        healthy=healthy,
        base_url=base_url,
        route=route,
        checked_url=checked_url,
        status_code=status_code,
        route_available=route_available,
        detail=detail,
        hints=hints,
    )
    if use_cache:
        _set_cached_server_health(request, result)
    return result


async def _run_via_server(request: RunRequest, observer: LocalRunObserver) -> RunResult:
    route = request.route if request.route.startswith("/") else f"/{request.route}"
    base_url = (request.base_url or "").rstrip("/")
    if not base_url:
        observer.on_warning("Server mode selected without a base URL.")
        return _build_result(
            observer,
            status="failed",
            transport="server",
            output_text="Missing NAT server base URL.",
            response_payload=None,
        )

    payload = _build_server_payload(request)
    url = f"{base_url}{route}"
    observer.on_log(f"POST {url}")
    try:
        health = await check_server_health(
            ServerHealthRequest(
                base_url=base_url,
                route=route,
                headers=request.headers,
            ),
            use_cache=True,
        )
        for hint in health.hints:
            observer.on_warning(hint)

        async with httpx.AsyncClient(timeout=SETTINGS.server_request_timeout_seconds) as client:
            response = await client.post(url, json=payload, headers=request.headers)
        response.raise_for_status()
        response_payload = (
            response.json()
            if "application/json" in response.headers.get("content-type", "")
            else response.text
        )
        observer.on_finish(response_payload)
        output_text = _extract_output_text(response_payload)
        return _build_result(
            observer,
            status="completed",
            transport="server",
            output_text=output_text,
            response_payload=response_payload,
        )
    except Exception as exc:
        message = str(exc)
        if "404" in message and route == "/generate":
            observer.on_warning(
                "`/generate` returned 404. Verify your NAT server URL/route. "
                "If you used http://localhost:8000, that is often this editor API instead of `nat serve`."
            )
        observer.on_warning(message)
        observer.on_finish({"error": message})
        return _build_result(
            observer,
            status="failed",
            transport="server",
            output_text=message,
            response_payload={"error": message},
        )


def _build_server_payload(request: RunRequest) -> dict[str, object]:
    payload = dict(request.additional_payload)
    route = request.route if request.route.startswith("/") else f"/{request.route}"

    # Chat-completions style endpoints require messages; convert plain input automatically.
    if _is_messages_route(route) and "messages" not in payload:
        message_text = ""
        payload_input = payload.pop("input_message", None)
        if isinstance(payload_input, str) and payload_input.strip():
            message_text = payload_input
        elif request.input_message.strip():
            message_text = request.input_message

        if message_text:
            payload["messages"] = [{"role": "user", "content": message_text}]
        return payload

    # OpenAI-compatible chat routes require messages and do not need input_message.
    if (
        "messages" not in payload
        and "input_message" not in payload
        and request.input_message.strip()
    ):
        payload["input_message"] = request.input_message

    return payload


def _is_messages_route(route: str) -> bool:
    normalized = route.rstrip("/")
    return normalized in {
        "/v1/chat/completions",
        "/chat/completions",
        "/v1/chat",
        "/chat",
        "/v1/chat/stream",
        "/chat/stream",
    }


def _has_server_input(request: RunRequest) -> bool:
    payload = request.additional_payload
    if isinstance(payload.get("messages"), list) and len(payload["messages"]) > 0:
        return True

    payload_input = payload.get("input_message")
    if isinstance(payload_input, str) and payload_input.strip():
        return True

    return bool(request.input_message.strip())


def _extract_chat_choices_text(choices: object) -> str | None:
    if not isinstance(choices, list):
        return None

    parts: list[str] = []
    for choice in choices:
        if not isinstance(choice, dict):
            continue

        message = choice.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str) and content:
                parts.append(content)
                continue

        delta = choice.get("delta")
        if isinstance(delta, dict):
            content = delta.get("content")
            if isinstance(content, str) and content:
                parts.append(content)

    return "\n".join(parts) if parts else None


def _extract_output_text(response_payload: object) -> str:
    if isinstance(response_payload, str):
        return response_payload

    if isinstance(response_payload, dict):
        value = response_payload.get("value")
        if isinstance(value, str):
            return value

        if isinstance(value, dict):
            nested_chat_text = _extract_chat_choices_text(value.get("choices"))
            if nested_chat_text:
                return nested_chat_text

        if isinstance(value, list):
            value_lines = "\n".join(item for item in value if isinstance(item, str)).strip()
            if value_lines:
                return value_lines

        output = response_payload.get("output")
        if isinstance(output, str):
            return output

        chat_text = _extract_chat_choices_text(response_payload.get("choices"))
        if chat_text:
            return chat_text

        if value is not None:
            return str(value)

    return str(response_payload)


def _resolve_nat_binary() -> str | None:
    if SETTINGS.nat_binary:
        configured = SETTINGS.nat_binary.strip()
        if configured:
            configured_binary = shutil.which(configured)
            if configured_binary:
                return configured_binary

            configured_path = Path(configured).expanduser().resolve()
            if configured_path.exists() and configured_path.is_file():
                return str(configured_path)

    nat_binary = shutil.which("nat")
    if nat_binary:
        return nat_binary

    # Fallback to the active Python environment bin directory when PATH is incomplete.
    bin_dir = Path(sys.executable).resolve().parent
    for name in ("nat", "nat.exe"):
        candidate = bin_dir / name
        if candidate.exists() and candidate.is_file():
            return str(candidate)

    return None


def _strip_process_output(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").strip()
    return value.strip()


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        match = _ENV_ASSIGNMENT_RE.match(stripped)
        if not match:
            continue

        key, raw_value = match.groups()
        if key not in _NAT_ENV_KEYS:
            continue

        value = raw_value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value

    return values


def _build_nat_subprocess_env() -> dict[str, str]:
    env = dict(os.environ)
    for relative_path in _NAT_ENV_FILES:
        for key, value in _parse_env_file(SETTINGS.repo_root / relative_path).items():
            if value and not env.get(key):
                env[key] = value
    return env


def _missing_referenced_env_vars(yaml_text: str, env: dict[str, str]) -> list[str]:
    return sorted({name for name in _ENV_REFERENCE_RE.findall(yaml_text) if not env.get(name)})


def _nat_cli_hints(
    stdout: str,
    stderr: str,
    *,
    missing_env_vars: list[str] | None = None,
) -> list[str]:
    hints: list[str] = []
    for key in missing_env_vars or []:
        _append_unique(
            hints,
            f"Workflow config references `${{{key}}}`, but `{key}` is not set. "
            "Add it to `.env.local`/`.env` or export it before running NAT.",
        )

    combined = f"{stdout}\n{stderr}".lower()
    if (
        "no module named 'langchain_core'" in combined
        or 'no module named "langchain_core"' in combined
        or "no registered conversion" in combined
        or "invalid llm config and wrapper" in combined
    ):
        _append_unique(
            hints,
            "NAT's LangChain plugin is missing or not registered. "
            "Run `npm run setup:api` to sync the backend uv environment.",
        )

    if "api_key client option must be set" in combined:
        _append_unique(
            hints,
            "The Groq examples need `GROQ_API_KEY`. "
            "The Test Run input reached the backend; NAT failed while building the LLM client.",
        )

    if (
        "invalid_api_key" in combined
        or "invalid api key" in combined
        or "error code: 401" in combined
        or "401 unauthorized" in combined
    ):
        _append_unique(
            hints,
            "The model server rejected the API key. Check `GROQ_API_KEY`, then rerun the workflow.",
        )

    return hints


def _nat_cli_failed(returncode: int, stdout: str, stderr: str) -> bool:
    if returncode != 0:
        return True
    combined = f"{stdout}\n{stderr}".lower()
    return any(marker in combined for marker in _NAT_CLI_FAILURE_MARKERS)


async def _run_via_cli(request: RunRequest, observer: LocalRunObserver) -> RunResult:
    nat_binary = _resolve_nat_binary()
    if not nat_binary:
        observer.on_warning(
            "`nat` CLI is not installed in the current environment. "
            "Install `nvidia-nat` or set NAT_EDITOR_NAT_BINARY to an executable path."
        )
        observer.on_finish({"error": "`nat` CLI is not installed."})
        return _build_result(
            observer,
            status="failed",
            transport="cli",
            output_text="`nat` CLI is not installed in the current environment.",
            response_payload={"error": "`nat` CLI is not installed."},
        )

    yaml_text = document_to_yaml(request.document)
    nat_env = _build_nat_subprocess_env()
    missing_env_vars = _missing_referenced_env_vars(yaml_text, nat_env)
    for hint in _nat_cli_hints("", "", missing_env_vars=missing_env_vars):
        observer.on_warning(hint)

    temp_dir = Path(request.document.metadata.get("project_root", Path.cwd()))
    temp_dir.mkdir(parents=True, exist_ok=True)
    config_path = temp_dir / ".nat-editor-run.yml"
    config_path.write_text(yaml_text, encoding="utf-8")

    command = [
        nat_binary,
        "run",
        "--config_file",
        str(config_path),
        "--input",
        request.input_message,
        *request.cli_args,
    ]
    observer.on_log(" ".join(command))
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=SETTINGS.nat_run_timeout_seconds,
            env=nat_env,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = _strip_process_output(exc.stdout)
        stderr = _strip_process_output(exc.stderr)
        message = (
            "`nat run` timed out "
            f"after {SETTINGS.nat_run_timeout_seconds:.0f}s. "
            "Increase NAT_EDITOR_NAT_RUN_TIMEOUT_SECONDS if this workflow is expected to run longer."
        )
        if stdout:
            observer.on_log(stdout)
        if stderr:
            observer.on_warning(stderr)
        observer.on_warning(message)
        payload = {
            "returncode": None,
            "stdout": stdout,
            "stderr": stderr,
            "error": "timeout",
            "timeout_seconds": SETTINGS.nat_run_timeout_seconds,
        }
        observer.on_finish(payload)
        return _build_result(
            observer,
            status="failed",
            transport="cli",
            output_text=message,
            response_payload=payload,
        )

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    if stdout:
        observer.on_log(stdout)
    if stderr:
        observer.on_warning(stderr)
    for hint in _nat_cli_hints(stdout, stderr):
        observer.on_warning(hint)

    payload = {
        "returncode": completed.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "missing_env_vars": missing_env_vars,
    }
    observer.on_finish(payload)
    return _build_result(
        observer,
        status="failed" if _nat_cli_failed(completed.returncode, stdout, stderr) else "completed",
        transport="cli",
        output_text=stdout or stderr,
        response_payload=payload,
    )


def _build_result(
    observer: LocalRunObserver,
    *,
    status: str,
    transport: str,
    output_text: str | None,
    response_payload: object,
) -> RunResult:
    ended_at = observer.ended_at or utc_now()
    duration_ms = int((ended_at - observer.started_at).total_seconds() * 1000)
    return RunResult(
        status=status,
        transport=transport,
        output_text=output_text,
        output_payload=response_payload,
        request_payload=observer.request_payload,
        response_payload=response_payload,
        logs=observer.logs,
        started_at=observer.started_at.isoformat(),
        ended_at=ended_at.isoformat(),
        duration_ms=duration_ms,
        warnings=observer.warnings,
    )
