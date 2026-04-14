from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def _resolve_path(value: str | None, *, default: Path) -> Path:
    if not value:
        return default.resolve()

    candidate = Path(value).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (REPO_ROOT / candidate).resolve()


def _csv_list(value: str | None, *, default: tuple[str, ...]) -> tuple[str, ...]:
    if not value:
        return default

    values = tuple(item.strip() for item in value.split(",") if item.strip())
    return values or default


def _float_env(name: str, *, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        parsed = float(raw)
    except ValueError:
        return default
    return parsed if parsed >= 0 else default


@dataclass(frozen=True)
class RuntimeSettings:
    repo_root: Path
    workspace_root: Path
    examples_root: Path
    recents_file: Path
    default_nat_server: str
    allowed_origins: tuple[str, ...]
    nat_binary: str | None
    nat_run_timeout_seconds: float
    server_health_cache_ttl_seconds: float
    healthcheck_timeout_seconds: float
    server_request_timeout_seconds: float

    @property
    def cors_allow_credentials(self) -> bool:
        return "*" not in self.allowed_origins


@lru_cache(maxsize=1)
def get_settings() -> RuntimeSettings:
    workspace_root = _resolve_path(
        os.getenv("NAT_EDITOR_WORKSPACE_DIR"),
        default=REPO_ROOT / "workspace" / "projects",
    )
    examples_root = _resolve_path(
        os.getenv("NAT_EDITOR_EXAMPLES_DIR"),
        default=REPO_ROOT / "examples",
    )
    recents_file = _resolve_path(
        os.getenv("NAT_EDITOR_RECENTS_FILE"),
        default=REPO_ROOT / "workspace" / "recent-projects.json",
    )

    return RuntimeSettings(
        repo_root=REPO_ROOT,
        workspace_root=workspace_root,
        examples_root=examples_root,
        recents_file=recents_file,
        default_nat_server=os.getenv("NAT_EDITOR_DEFAULT_NAT_SERVER", "http://localhost:8100"),
        allowed_origins=_csv_list(
            os.getenv("NAT_EDITOR_ALLOWED_ORIGINS"),
            default=("http://localhost:3000",),
        ),
        nat_binary=os.getenv("NAT_EDITOR_NAT_BINARY") or None,
        nat_run_timeout_seconds=_float_env(
            "NAT_EDITOR_NAT_RUN_TIMEOUT_SECONDS",
            default=300.0,
        ),
        server_health_cache_ttl_seconds=_float_env(
            "NAT_EDITOR_SERVER_HEALTH_CACHE_TTL_SECONDS",
            default=8.0,
        ),
        healthcheck_timeout_seconds=_float_env(
            "NAT_EDITOR_HEALTHCHECK_TIMEOUT_SECONDS",
            default=15.0,
        ),
        server_request_timeout_seconds=_float_env(
            "NAT_EDITOR_SERVER_REQUEST_TIMEOUT_SECONDS",
            default=60.0,
        ),
    )
