"""Proactive recommendations.

Rules look at local signals (system health, what you've been doing, your workspace) and
produce suggestions. Feedback on each suggestion is stored, so ones you keep dismissing are
muted, and an optional model pass adds personalised ideas from your recent activity.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openvision.config import AppConfig
from openvision.llm.base import LLMProvider, Message
from openvision.memory.store import MemoryStore

log = logging.getLogger(__name__)
DAY = 86_400.0


@dataclass
class Suggestion:
    id: str
    title: str
    detail: str
    priority: int = 1  # 0 low, 1 normal, 2 high
    action: str | None = None  # a command the user can accept, e.g. "git init snake"


@dataclass
class Signals:
    now: dt.datetime
    system: dict[str, Any]
    events: list[dict[str, Any]]
    workspace: Path


Rule = Callable[[Signals], list[Suggestion]]


def rule_system_health(s: Signals) -> list[Suggestion]:
    out = []
    disk = s.system.get("disk_free_gb")
    if isinstance(disk, int | float) and disk < 10:
        out.append(Suggestion("low_disk", "Poco espacio en disco",
                              f"Quedan {disk} GB libres. ¿Busco archivos grandes para limpiar?", 2))
    battery = s.system.get("battery_percent")
    if isinstance(battery, int | float) and battery < 20 and not s.system.get("plugged_in"):
        out.append(Suggestion("low_battery", "Batería baja",
                              f"La batería está al {battery}%. Conecta el cargador.", 2))
    ram = s.system.get("ram_percent")
    if isinstance(ram, int | float) and ram > 90:
        out.append(Suggestion("high_ram", "Memoria casi llena",
                              "La RAM está por encima del 90%. ¿Te digo qué apps usan más?", 1))
    return out


def rule_failing_tools(s: Signals) -> list[Suggestion]:
    fails = Counter(e.get("name") for e in s.events if e["kind"] == "tool" and not e.get("ok"))
    return [
        Suggestion(f"failing_{name}", "Algo sigue fallando",
                   f"'{name}' falló {n} veces hoy. ¿Quieres que revise la causa conmigo?", 1)
        for name, n in fails.items() if n >= 3
    ]


def rule_unversioned_projects(s: Signals) -> list[Suggestion]:
    if not s.workspace.is_dir():
        return []
    out = []
    for project in sorted(p for p in s.workspace.iterdir() if p.is_dir()):
        code_files = list(project.glob("*.py"))
        if len(code_files) >= 1 and not (project / ".git").exists():
            out.append(Suggestion(f"git_{project.name}", "Protege tu proyecto con Git",
                                  f"'{project.name}' no tiene control de versiones. "
                                  "¿Lo inicializo con git?", 0, f"git init {project}"))
    return out[:2]


def rule_late_night(s: Signals) -> list[Suggestion]:
    recent = [e for e in s.events if e["ts"] > time.time() - 3600]
    if s.now.hour >= 1 and s.now.hour < 5 and len(recent) >= 5:
        return [Suggestion("late_night", "Es tarde",
                           "Llevas un buen rato trabajando de madrugada. ¿Te pongo un "
                           "recordatorio para descansar?", 0)]
    return []


def rule_morning_brief(s: Signals) -> list[Suggestion]:
    if 6 <= s.now.hour < 10:
        return [Suggestion(f"brief_{s.now:%Y%m%d}", "Buenos días",
                           "¿Quieres un resumen rápido: recordatorios, estado del equipo y en "
                           "qué proyecto ibas?", 0)]
    return []


DEFAULT_RULES: list[Rule] = [rule_system_health, rule_failing_tools, rule_unversioned_projects,
                             rule_late_night, rule_morning_brief]


class ProactiveEngine:
    def __init__(self, cfg: AppConfig, memory: MemoryStore, llm: LLMProvider | None = None,
                 rules: list[Rule] | None = None,
                 system_probe: Callable[[], dict[str, Any]] | None = None) -> None:
        self.cfg = cfg
        self.memory = memory
        self.llm = llm
        self.rules = rules if rules is not None else list(DEFAULT_RULES)
        if system_probe is None:
            from openvision.tools.system import system_snapshot

            system_probe = system_snapshot
        self.system_probe = system_probe

    def _in_quiet_hours(self, now: dt.datetime) -> bool:
        start, end = self.cfg.proactive.quiet_hours
        return now.hour >= start or now.hour < end if start > end else start <= now.hour < end

    def _muted(self, sid: str) -> bool:
        rate = self.memory.acceptance_rate(sid)
        return rate is not None and rate < 0.2 and len(
            [e for e in self.memory.events("suggested") if e.get("id") == sid]) >= 3

    def _recently_shown(self, sid: str, now_ts: float) -> bool:
        return any(e.get("id") == sid for e in self.memory.events("suggested", now_ts - DAY))

    def _llm_suggestions(self, signals: Signals) -> list[Suggestion]:
        if not (self.llm and self.cfg.proactive.use_llm):
            return []
        activity = Counter(e.get("name") or e["kind"] for e in signals.events)
        facts = [f"{f.key}: {f.value}" for f in self.memory.search_facts(limit=15)]
        prompt = (
            "Based on this user's recent activity and known preferences, propose at most two "
            "short, genuinely useful suggestions. Answer ONLY with JSON: "
            '[{"id": "...", "title": "...", "detail": "..."}].\n'
            f"Activity counts: {dict(activity)}\nPreferences: {facts}\n"
            f"Local time: {signals.now:%A %H:%M}"
        )
        try:
            text = self.llm.chat([Message(role="user", content=prompt)]).text
            data = json.loads(text[text.find("["): text.rfind("]") + 1])
            return [Suggestion("llm_" + str(d["id"])[:40], str(d["title"]), str(d["detail"]), 0)
                    for d in data[:2]]
        except Exception as exc:
            log.info("LLM suggestions skipped: %s", exc)
            return []

    def suggest(self, now: dt.datetime | None = None, include_llm: bool = True,
                limit: int = 3) -> list[Suggestion]:
        now = now or dt.datetime.now()
        now_ts = now.timestamp()
        if self._in_quiet_hours(now):
            return []
        signals = Signals(now, self.system_probe(), self.memory.events(since=now_ts - DAY),
                          self.cfg.workspace.expanduser())
        found: list[Suggestion] = []
        for rule in self.rules:
            try:
                found.extend(rule(signals))
            except Exception as exc:
                log.warning("Rule %s failed: %s", getattr(rule, "__name__", rule), exc)
        if include_llm:
            found.extend(self._llm_suggestions(signals))
        fresh = [s for s in found if not self._muted(s.id)
                 and not self._recently_shown(s.id, now_ts)]
        fresh.sort(key=lambda s: -s.priority)
        for s in fresh[:limit]:
            self.memory.log_event("suggested", id=s.id)
        return fresh[:limit]

    def feedback(self, suggestion_id: str, accepted: bool) -> None:
        self.memory.record_feedback(suggestion_id, accepted)
