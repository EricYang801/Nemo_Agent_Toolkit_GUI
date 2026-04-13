from __future__ import annotations

from app.settings import REPO_ROOT, get_settings


def _reset_settings_cache() -> None:
    get_settings.cache_clear()


def test_settings_defaults(monkeypatch):
    keys = [
        "NAT_EDITOR_WORKSPACE_DIR",
        "NAT_EDITOR_EXAMPLES_DIR",
        "NAT_EDITOR_RECENTS_FILE",
        "NAT_EDITOR_DEFAULT_NAT_SERVER",
        "NAT_EDITOR_ALLOWED_ORIGINS",
        "NAT_EDITOR_NAT_BINARY",
        "NAT_EDITOR_NAT_RUN_TIMEOUT_SECONDS",
        "NAT_EDITOR_SERVER_HEALTH_CACHE_TTL_SECONDS",
        "NAT_EDITOR_HEALTHCHECK_TIMEOUT_SECONDS",
        "NAT_EDITOR_SERVER_REQUEST_TIMEOUT_SECONDS",
    ]
    for key in keys:
        monkeypatch.delenv(key, raising=False)

    _reset_settings_cache()
    settings = get_settings()

    assert settings.repo_root == REPO_ROOT
    assert settings.workspace_root == (REPO_ROOT / "workspace" / "projects").resolve()
    assert settings.examples_root == (REPO_ROOT / "examples").resolve()
    assert settings.recents_file == (REPO_ROOT / "workspace" / "recent-projects.json").resolve()
    assert settings.default_nat_server == "http://localhost:8100"
    assert settings.allowed_origins == ("http://localhost:3000",)
    assert settings.nat_run_timeout_seconds == 300.0
    assert settings.server_health_cache_ttl_seconds == 8.0

    _reset_settings_cache()


def test_settings_env_overrides(monkeypatch, tmp_path):
    workspace_root = tmp_path / "custom-workspace"
    examples_root = tmp_path / "custom-examples"
    recents_file = tmp_path / "state" / "recent.json"

    monkeypatch.setenv("NAT_EDITOR_WORKSPACE_DIR", str(workspace_root))
    monkeypatch.setenv("NAT_EDITOR_EXAMPLES_DIR", str(examples_root))
    monkeypatch.setenv("NAT_EDITOR_RECENTS_FILE", str(recents_file))
    monkeypatch.setenv("NAT_EDITOR_DEFAULT_NAT_SERVER", "http://localhost:9000")
    monkeypatch.setenv(
        "NAT_EDITOR_ALLOWED_ORIGINS",
        "http://localhost:3000, http://127.0.0.1:3000",
    )
    monkeypatch.setenv("NAT_EDITOR_NAT_BINARY", "/tmp/custom-nat")
    monkeypatch.setenv("NAT_EDITOR_NAT_RUN_TIMEOUT_SECONDS", "120")
    monkeypatch.setenv("NAT_EDITOR_SERVER_HEALTH_CACHE_TTL_SECONDS", "4")
    monkeypatch.setenv("NAT_EDITOR_HEALTHCHECK_TIMEOUT_SECONDS", "10")
    monkeypatch.setenv("NAT_EDITOR_SERVER_REQUEST_TIMEOUT_SECONDS", "22")

    _reset_settings_cache()
    settings = get_settings()

    assert settings.workspace_root == workspace_root.resolve()
    assert settings.examples_root == examples_root.resolve()
    assert settings.recents_file == recents_file.resolve()
    assert settings.default_nat_server == "http://localhost:9000"
    assert settings.allowed_origins == ("http://localhost:3000", "http://127.0.0.1:3000")
    assert settings.nat_binary == "/tmp/custom-nat"
    assert settings.nat_run_timeout_seconds == 120.0
    assert settings.server_health_cache_ttl_seconds == 4.0
    assert settings.healthcheck_timeout_seconds == 10.0
    assert settings.server_request_timeout_seconds == 22.0

    _reset_settings_cache()
