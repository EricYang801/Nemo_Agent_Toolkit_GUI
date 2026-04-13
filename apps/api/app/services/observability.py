from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RunObserver(Protocol):
    def on_start(self, request_payload: dict[str, Any]) -> None: ...

    def on_log(self, message: str) -> None: ...

    def on_warning(self, message: str) -> None: ...

    def on_finish(self, response_payload: Any) -> None: ...


@dataclass
class LocalRunObserver:
    started_at: datetime = field(default_factory=utc_now)
    ended_at: datetime | None = None
    logs: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    request_payload: dict[str, Any] = field(default_factory=dict)
    response_payload: Any = None

    def on_start(self, request_payload: dict[str, Any]) -> None:
        self.request_payload = request_payload
        self.on_log("Run started.")

    def on_log(self, message: str) -> None:
        timestamp = utc_now().isoformat()
        self.logs.append(f"[{timestamp}] {message}")

    def on_warning(self, message: str) -> None:
        self.warnings.append(message)
        self.on_log(f"Warning: {message}")

    def on_finish(self, response_payload: Any) -> None:
        self.response_payload = response_payload
        self.ended_at = utc_now()
        self.on_log("Run finished.")
