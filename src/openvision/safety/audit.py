"""Append-only JSON Lines audit trail of every permission decision and tool call."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from openvision.safety.redaction import redact


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def record(self, event: str, **fields: Any) -> None:
        clean = {k: redact(v) if isinstance(v, str) else v for k, v in fields.items()}
        entry = {"ts": time.time(), "event": event, **clean}
        line = json.dumps(entry, ensure_ascii=False, default=str)
        with self._lock, self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def tail(self, n: int = 20) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        return [json.loads(line) for line in lines if line.strip()]
