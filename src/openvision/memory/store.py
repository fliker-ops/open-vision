"""Local SQLite memory: conversation history, long-term facts and usage events."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY, ts REAL, session TEXT, role TEXT, content TEXT
);
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY, ts REAL, key TEXT UNIQUE, value TEXT, tags TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, ts REAL, kind TEXT, data TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY, ts REAL, suggestion TEXT, accepted INTEGER
);
"""


@dataclass
class Fact:
    key: str
    value: str
    tags: list[str]
    ts: float


class MemoryStore:
    def __init__(self, path: Path | str = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.executescript(SCHEMA)
        self._lock = threading.Lock()

    def _exec(self, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        with self._lock:
            cur = self._db.execute(sql, params)
            self._db.commit()
            return cur.fetchall()

    # conversation ------------------------------------------------------------------
    def add_turn(self, session: str, role: str, content: str) -> None:
        self._exec("INSERT INTO turns (ts, session, role, content) VALUES (?,?,?,?)",
                   (time.time(), session, role, content))

    def recent_turns(self, session: str, limit: int = 20) -> list[tuple[str, str]]:
        rows = self._exec(
            "SELECT role, content FROM turns WHERE session=? ORDER BY id DESC LIMIT ?",
            (session, limit))
        return [(r[0], r[1]) for r in reversed(rows)]

    # facts -------------------------------------------------------------------------
    def remember(self, key: str, value: str, tags: list[str] | None = None) -> None:
        self._exec(
            "INSERT INTO facts (ts, key, value, tags) VALUES (?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, tags=excluded.tags, "
            "ts=excluded.ts",
            (time.time(), key.strip().lower(), value, json.dumps(tags or [])))

    def forget(self, key: str) -> bool:
        before = self.count_facts()
        self._exec("DELETE FROM facts WHERE key=?", (key.strip().lower(),))
        return self.count_facts() < before

    def count_facts(self) -> int:
        return int(self._exec("SELECT COUNT(*) FROM facts")[0][0])

    def search_facts(self, query: str = "", limit: int = 10) -> list[Fact]:
        words = [w for w in query.lower().split() if len(w) > 2]
        rows = self._exec("SELECT key, value, tags, ts FROM facts ORDER BY ts DESC")
        facts = [Fact(r[0], r[1], json.loads(r[2]), r[3]) for r in rows]
        if not words:
            return facts[:limit]
        scored = []
        for f in facts:
            hay = f"{f.key} {f.value} {' '.join(f.tags)}".lower()
            score = sum(hay.count(w) for w in words)
            if score:
                scored.append((score, f))
        scored.sort(key=lambda s: -s[0])
        return [f for _, f in scored[:limit]]

    # events ------------------------------------------------------------------------
    def log_event(self, kind: str, **data: Any) -> None:
        self._exec("INSERT INTO events (ts, kind, data) VALUES (?,?,?)",
                   (time.time(), kind, json.dumps(data, default=str)))

    def events(self, kind: str | None = None, since: float = 0.0) -> list[dict[str, Any]]:
        if kind:
            rows = self._exec("SELECT ts, kind, data FROM events WHERE kind=? AND ts>=? "
                              "ORDER BY ts", (kind, since))
        else:
            rows = self._exec("SELECT ts, kind, data FROM events WHERE ts>=? ORDER BY ts",
                              (since,))
        return [{"ts": r[0], "kind": r[1], **json.loads(r[2])} for r in rows]

    # suggestion feedback (lets the proactive engine learn what you like) ------------
    def record_feedback(self, suggestion_id: str, accepted: bool) -> None:
        self._exec("INSERT INTO feedback (ts, suggestion, accepted) VALUES (?,?,?)",
                   (time.time(), suggestion_id, int(accepted)))

    def acceptance_rate(self, suggestion_id: str) -> float | None:
        rows = self._exec("SELECT AVG(accepted), COUNT(*) FROM feedback WHERE suggestion=?",
                          (suggestion_id,))
        avg, count = rows[0]
        return None if not count else float(avg)
