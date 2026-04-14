import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fastapi.testclient import TestClient

from app.main import app


class _StubNatHandler(BaseHTTPRequestHandler):
    last_post_payload: dict | None = None

    def _write_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/docs":
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/openapi.json":
            self._write_json(
                200,
                {
                    "openapi": "3.1.0",
                    "paths": {
                        "/v1/chat/completions": {
                            "post": {
                                "responses": {
                                    "200": {
                                        "description": "ok",
                                    }
                                }
                            }
                        }
                    },
                },
            )
            return

        self.send_response(404)
        self.end_headers()

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("content-length", "0"))
        payload_text = self.rfile.read(length).decode("utf-8")
        payload = json.loads(payload_text) if payload_text else {}
        type(self).last_post_payload = payload

        if self.path == "/v1/chat/completions":
            self._write_json(
                200,
                {
                    "id": "chatcmpl-test",
                    "object": "chat.completion",
                    "model": "stub-model",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "stub assistant reply",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 10,
                        "completion_tokens": 3,
                        "total_tokens": 13,
                    },
                },
            )
            return

        self._write_json(404, {"detail": "not found"})

    def log_message(self, format, *args):  # noqa: A003
        return


def _document_payload() -> dict:
    return {
        "schema_version": "2.0.0",
        "id": "workflow-document",
        "name": "Integration",
        "graph": {"nodes": {}, "node_order": [], "edges": {}, "edge_order": []},
        "layout": {"positions": {}},
        "source": {"yaml": "", "raw_blocks": []},
        "metadata": {},
    }


def test_run_server_mode_supports_openai_chat_completions_messages_payload():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StubNatHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    client = TestClient(app)

    try:
        response = client.post(
            "/api/workflows/run",
            json={
                "mode": "server",
                "document": _document_payload(),
                "base_url": base_url,
                "route": "/v1/chat/completions",
                "input_message": "",
                "additional_payload": {
                    "model": "nvidia/llama-3.1-8b-instruct",
                    "messages": [
                        {"role": "system", "content": "You are concise."},
                        {"role": "user", "content": "Say hello."},
                    ],
                    "stream": False,
                    "temperature": 0.2,
                },
            },
        )

        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["transport"] == "server"
        assert payload["output_text"] == "stub assistant reply"

        sent_payload = _StubNatHandler.last_post_payload
        assert isinstance(sent_payload, dict)
        assert "messages" in sent_payload
        assert "input_message" not in sent_payload
        assert sent_payload["messages"][0]["role"] == "system"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
