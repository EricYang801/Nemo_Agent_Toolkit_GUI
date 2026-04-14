from pathlib import Path
from types import SimpleNamespace

import pytest

import app.services.runner as runner_module
from app.models import (
    DomainNode,
    LayoutState,
    NodeType,
    Position,
    RunMode,
    RunRequest,
    WorkflowDocument,
    WorkflowGraph,
)
from app.services.runner import _build_server_payload, _extract_output_text, _resolve_nat_binary


def _document() -> WorkflowDocument:
    return WorkflowDocument(
        id="doc-1",
        name="doc",
        metadata={},
    )


def test_build_server_payload_uses_input_message_for_generate_shape():
    request = RunRequest(
        mode=RunMode.SERVER,
        document=_document(),
        input_message="hello",
        route="/generate",
        additional_payload={"temperature": 0.2},
    )

    payload = _build_server_payload(request)

    assert payload["input_message"] == "hello"
    assert payload["temperature"] == 0.2


def test_build_server_payload_keeps_openai_messages_without_input_message():
    request = RunRequest(
        mode=RunMode.SERVER,
        document=_document(),
        input_message="ignored",
        route="/v1/chat/completions",
        additional_payload={
            "messages": [
                {"role": "system", "content": "You are concise."},
                {"role": "user", "content": "Say hello"},
            ]
        },
    )

    payload = _build_server_payload(request)

    assert "input_message" not in payload
    assert len(payload["messages"]) == 2


def test_build_server_payload_chat_route_converts_form_input_to_messages():
    request = RunRequest(
        mode=RunMode.SERVER,
        document=_document(),
        input_message="hello from form",
        route="/v1/chat/completions",
        additional_payload={"stream": False},
    )

    payload = _build_server_payload(request)

    assert "input_message" not in payload
    assert payload["messages"] == [{"role": "user", "content": "hello from form"}]
    assert payload["stream"] is False


def test_build_server_payload_chat_route_converts_payload_input_message_to_messages():
    request = RunRequest(
        mode=RunMode.SERVER,
        document=_document(),
        input_message="",
        route="/v1/chat/completions",
        additional_payload={"input_message": "hello from payload", "temperature": 0.3},
    )

    payload = _build_server_payload(request)

    assert "input_message" not in payload
    assert payload["messages"] == [{"role": "user", "content": "hello from payload"}]
    assert payload["temperature"] == 0.3


def test_extract_output_text_from_openai_chat_response():
    payload = {
        "id": "chatcmpl-1",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello from NAT"},
                "finish_reason": "stop",
            }
        ],
    }

    assert _extract_output_text(payload) == "Hello from NAT"


def test_extract_output_text_from_nested_value_choices():
    payload = {
        "value": {
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "Nested response"},
                }
            ]
        }
    }

    assert _extract_output_text(payload) == "Nested response"


def test_resolve_nat_binary_prefers_shutil_which(monkeypatch):
    monkeypatch.setattr(runner_module.shutil, "which", lambda _: "/tmp/nat")
    assert _resolve_nat_binary() == "/tmp/nat"


def test_resolve_nat_binary_falls_back_to_python_bin(monkeypatch, tmp_path):
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir(parents=True)
    fake_python = fake_bin / "python"
    fake_python.write_text("", encoding="utf-8")
    fake_nat = fake_bin / "nat"
    fake_nat.write_text("#!/bin/sh\n", encoding="utf-8")

    monkeypatch.setattr(runner_module.shutil, "which", lambda _: None)
    monkeypatch.setattr(runner_module.sys, "executable", str(fake_python))

    assert _resolve_nat_binary() == str(Path(fake_nat))


def test_missing_referenced_env_vars_detects_unset_keys():
    yaml_text = "llms:\n  groq_chat_llm:\n    api_key: ${GROQ_API_KEY}\n"

    assert runner_module._missing_referenced_env_vars(yaml_text, {}) == ["GROQ_API_KEY"]
    assert (
        runner_module._missing_referenced_env_vars(
            yaml_text,
            {"GROQ_API_KEY": "set"},
        )
        == []
    )


@pytest.mark.anyio
async def test_run_via_cli_returns_timeout_result(monkeypatch, tmp_path):
    def _fake_timeout(*args, **kwargs):
        raise runner_module.subprocess.TimeoutExpired(
            cmd=args[0], timeout=1, output="partial output", stderr="still running"
        )

    document = WorkflowDocument(
        id="doc-timeout",
        name="Timeout Test",
        graph=WorkflowGraph(
            nodes={
                "workflow-root": DomainNode(
                    id="workflow-root",
                    name="Workflow Root",
                    kind=NodeType.WORKFLOW_ROOT,
                    config={"_type": "react_agent"},
                )
            },
            node_order=["workflow-root"],
        ),
        layout=LayoutState(positions={"workflow-root": Position(x=0, y=0)}),
        metadata={"project_root": str(tmp_path)},
    )

    monkeypatch.setattr(runner_module, "_resolve_nat_binary", lambda: "/tmp/nat")
    monkeypatch.setattr(runner_module.subprocess, "run", _fake_timeout)
    monkeypatch.setattr(
        runner_module,
        "SETTINGS",
        SimpleNamespace(
            repo_root=tmp_path,
            nat_run_timeout_seconds=1,
            server_health_cache_ttl_seconds=8,
            healthcheck_timeout_seconds=15,
            server_request_timeout_seconds=60,
            nat_binary=None,
        ),
    )

    result = await runner_module.execute_run(
        RunRequest(
            mode=RunMode.CLI,
            document=document,
            input_message="hello",
        )
    )

    assert result.status == "failed"
    assert "timed out" in (result.output_text or "")
    assert result.response_payload["error"] == "timeout"


@pytest.mark.anyio
async def test_run_via_cli_marks_invalid_api_key_output_failed(monkeypatch, tmp_path):
    def _fake_run(*args, **kwargs):
        return runner_module.subprocess.CompletedProcess(
            args=args[0],
            returncode=0,
            stdout=(
                "HTTP Request: POST https://api.groq.com/openai/v1/chat/completions "
                '"HTTP/1.1 401 Unauthorized"\n'
                "Error code: 401 - {'error': {'code': 'invalid_api_key'}}"
            ),
            stderr="",
        )

    document = WorkflowDocument(
        id="doc-invalid-key",
        name="Invalid Key Test",
        graph=WorkflowGraph(
            nodes={
                "workflow-root": DomainNode(
                    id="workflow-root",
                    name="Workflow Root",
                    kind=NodeType.WORKFLOW_ROOT,
                    config={"_type": "chat_completion"},
                )
            },
            node_order=["workflow-root"],
        ),
        metadata={"project_root": str(tmp_path)},
    )

    monkeypatch.setattr(runner_module, "_resolve_nat_binary", lambda: "/tmp/nat")
    monkeypatch.setattr(runner_module.subprocess, "run", _fake_run)
    monkeypatch.setattr(runner_module, "_build_nat_subprocess_env", lambda: {})
    monkeypatch.setattr(
        runner_module,
        "SETTINGS",
        SimpleNamespace(
            repo_root=tmp_path,
            nat_run_timeout_seconds=1,
            server_health_cache_ttl_seconds=8,
            healthcheck_timeout_seconds=15,
            server_request_timeout_seconds=60,
            nat_binary=None,
        ),
    )

    result = await runner_module.execute_run(
        RunRequest(
            mode=RunMode.CLI,
            document=document,
            input_message="hello",
        )
    )

    assert result.status == "failed"
    assert result.response_payload["returncode"] == 0
    assert any("rejected the API key" in warning for warning in result.warnings)
