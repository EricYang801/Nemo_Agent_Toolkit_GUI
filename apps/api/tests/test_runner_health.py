import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import ServerHealthRequest
from app.services.runner import check_server_health, clear_server_health_cache_for_tests

client = TestClient(app)


class _HealthStubHandler(BaseHTTPRequestHandler):
    docs_calls = 0
    openapi_calls = 0

    def _write_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/docs":
            type(self).docs_calls += 1
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/openapi.json":
            type(self).openapi_calls += 1
            self._write_json(
                200,
                {
                    "openapi": "3.1.0",
                    "paths": {
                        "/generate": {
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

    def log_message(self, format, *args):  # noqa: A003
        return


def test_server_health_unreachable_url_returns_unhealthy():
    response = client.post(
        "/api/workflows/server-health",
        json={
            "base_url": "http://127.0.0.1:9",
            "route": "/generate",
            "headers": {},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["healthy"] is False
    assert payload["detail"] == "Unable to reach NAT server."
    assert isinstance(payload["hints"], list)
    assert any(
        "Server mode requires a separate `nat serve` process" in hint for hint in payload["hints"]
    )


@pytest.mark.anyio
async def test_server_health_cache_reuses_recent_result():
    clear_server_health_cache_for_tests()
    _HealthStubHandler.docs_calls = 0
    _HealthStubHandler.openapi_calls = 0

    server = ThreadingHTTPServer(("127.0.0.1", 0), _HealthStubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    request = ServerHealthRequest(base_url=base_url, route="/generate", headers={})

    try:
        first = await check_server_health(request, use_cache=True)
        second = await check_server_health(request, use_cache=True)

        assert first.healthy is True
        assert second.healthy is True
        assert _HealthStubHandler.docs_calls == 1
        assert _HealthStubHandler.openapi_calls == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
