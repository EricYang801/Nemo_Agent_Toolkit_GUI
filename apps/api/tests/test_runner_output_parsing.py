from pathlib import Path

import app.services.runner as runner_module
from app.models import RunMode, RunRequest, WorkflowDocument
from app.services.runner import _build_server_payload, _extract_output_text, _resolve_nat_binary


def _document() -> WorkflowDocument:
    return WorkflowDocument(
        id="doc-1",
        name="doc",
        nodes=[],
        edges=[],
        raw_blocks=[],
        source_yaml="",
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