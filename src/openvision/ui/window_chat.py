"""A chat window that looks like a terminal, for people who prefer typing to talking.

``vision app`` starts a small server on 127.0.0.1 (protected by a random token) and opens
``hud.html`` in a desktop window (pywebview) or, without it, in the browser. Permission
prompts appear inside the window as Allow / Deny buttons; dangerous ones still need "si"
typed in full.
"""

from __future__ import annotations

import contextlib
import json
import logging
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from openvision.config import AppConfig
from openvision.safety.permissions import Risk

log = logging.getLogger(__name__)

PAGE = Path(__file__).with_name("hud.html")
FACE = Path(__file__).parent.parent / "face" / "face.html"
ANSWER_TIMEOUT = 300.0
FACE_STATES = {"thinking": "thinking", "tool_start": "working", "reply": "speaking",
               "permission": "alert", "idle": "idle", "reminder": "alert"}
TITLES_ES = {
    "Run generated code": "Ejecutar el programa", "Install Python packages":
    "Instalar paquetes de Python", "Install system tool": "Instalar un programa",
    "Overwrite file": "Reemplazar un archivo", "Run shell command": "Ejecutar un comando",
    "Open application": "Abrir una aplicación", "Download file": "Descargar un archivo",
    "Delete": "Borrar", "Terminate process": "Cerrar un proceso", "Run tests": "Ejecutar pruebas",
    "Create virtual environment": "Crear un entorno virtual", "git commit": "Guardar en git",
}
HELP = ("/screen <pregunta> mira tu pantalla · /reset conversación nueva · /memory lo que "
        "recuerdo · /audit últimas acciones · /suggest ideas · /help esta ayuda")


class EventLog:
    """Append-only list of UI events that the page long-polls."""

    def __init__(self) -> None:
        self._events: list[dict[str, Any]] = []
        self._cond = threading.Condition()

    def push(self, kind: str, **data: Any) -> None:
        with self._cond:
            self._events.append({"seq": len(self._events), "type": kind, **data})
            self._cond.notify_all()

    def after(self, seq: int, wait: float = 25.0) -> list[dict[str, Any]]:
        with self._cond:
            if len(self._events) <= seq:
                self._cond.wait(timeout=wait)
            return self._events[seq:]


class WebConfirmer:
    """Shows permission prompts in the window and waits for the click."""

    def __init__(self, events: EventLog, language: str = "es") -> None:
        self.events = events
        self.language = language
        self._pending: dict[str, tuple[threading.Event, list[bool]]] = {}
        self._lock = threading.Lock()

    def confirm(self, title: str, detail: str, risk: Risk) -> bool:
        pid = secrets.token_hex(4)
        done, answer = threading.Event(), [False]
        with self._lock:
            self._pending[pid] = (done, answer)
        if self.language == "es":
            title = TITLES_ES.get(title, title)
        self.events.push("permission", id=pid, title=title, detail=detail[:4000],
                         risk=risk.name.lower())
        allowed = done.wait(ANSWER_TIMEOUT) and answer[0]
        with self._lock:
            self._pending.pop(pid, None)
        self.events.push("permission_done", id=pid, allowed=bool(allowed))
        return bool(allowed)

    def answer(self, pid: str, allow: bool, typed: str = "", risk: str = "") -> bool:
        with self._lock:
            pending = self._pending.get(pid)
        if not pending:
            return False
        if allow and risk == "dangerous" and typed.strip().lower() not in {"si", "sí", "yes"}:
            allow = False
        pending[1][0] = allow
        pending[0].set()
        return True


def system_snapshot() -> dict[str, Any]:
    """CPU, memory, disk and battery for the HUD; psutil when installed, rough values without."""
    import os
    import shutil

    snap: dict[str, Any] = {"cpu": None, "ram": None, "ram_used_gb": None, "ram_total_gb": None,
                            "disk": None, "battery": None, "plugged": None}
    with contextlib.suppress(OSError):
        snap["disk"] = round(100 * (1 - shutil.disk_usage(Path.home()).free
                                    / shutil.disk_usage(Path.home()).total))
    try:
        import psutil
    except ImportError:
        if hasattr(os, "getloadavg"):
            snap["cpu"] = min(100, round(100 * os.getloadavg()[0] / (os.cpu_count() or 1)))
        return snap
    vm = psutil.virtual_memory()
    snap.update(cpu=round(psutil.cpu_percent(interval=None)), ram=round(vm.percent),
                ram_used_gb=round((vm.total - vm.available) / 2**30, 1),
                ram_total_gb=round(vm.total / 2**30, 1))
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery:
        snap.update(battery=round(battery.percent), plugged=bool(battery.power_plugged))
    return snap


class ChatSession:
    def __init__(self, cfg: AppConfig, assistant: Any | None = None) -> None:
        import time

        self.started = time.time()
        self.activity = "En espera"
        self.cfg = cfg
        self.events = EventLog()
        self.confirmer = WebConfirmer(self.events, cfg.language)
        self.face_state = {"state": "idle", "level": 0.0}
        self.busy = threading.Lock()
        if assistant is None:
            from openvision.assistant import Assistant
            assistant = Assistant(cfg, self.confirmer, listeners=[self.on_event])
        else:
            assistant.permissions.confirmer = self.confirmer
            assistant.ctx.listeners.append(self.on_event)
        self.assistant = assistant

    # ------------------------------------------------------------------ events
    def on_event(self, event: str, data: dict[str, Any]) -> None:
        if event in FACE_STATES:
            self.face_state = {"state": FACE_STATES[event], "level": 0.0}
        if event == "tool_start":
            self.activity = f"Usando {data['name']}"
            args = data.get("arguments") or {}
            hint = next((str(v) for k, v in args.items() if k in {"path", "url", "name",
                                                                   "query", "packages"}), "")
            self.events.push("tool", name=data["name"], hint=hint[:120])
        elif event == "tool_end" and not data.get("ok"):
            self.events.push("tool_error", name=data["name"], result=str(data["result"])[:300])
        elif event == "file_written":
            self.events.push("file", path=data["path"])
        elif event == "reminder":
            self.events.push("notice", text=data.get("message", ""))

    # ------------------------------------------------------------------ requests
    def ask(self, text: str) -> bool:
        if not self.busy.acquire(blocking=False):
            return False
        self.events.push("user", text=text)
        threading.Thread(target=self._run, args=(text,), daemon=True, name="vision-ask").start()
        return True

    def _run(self, text: str) -> None:
        try:
            handled = self._command(text)
            if handled is not None:
                self.events.push("system", text=handled)
                return
            if text.startswith("/screen"):
                text = "Mira mi pantalla y responde: " + (text[7:].strip() or "¿qué ves?")
            self.events.push("thinking")
            self.activity = "Pensando"
            reply = self.assistant.ask(text)
            self.events.push("reply", text=reply.text or "(sin respuesta)")
        except Exception as exc:  # show the problem in the window instead of crashing
            log.exception("ask failed")
            self.events.push("error", text=f"{type(exc).__name__}: {exc}")
        finally:
            self.activity = "En espera"
            self.face_state = {"state": "idle", "level": 0.0}
            self.events.push("idle")
            self.busy.release()

    def info(self) -> dict[str, Any]:
        import time

        llm = self.cfg.llm
        providers = [p for p in getattr(llm, "providers", [])]
        first = providers[0] if providers else None
        model = getattr(first, "model", None) or getattr(first, "kind", None) or "—"
        return {
            "name": self.cfg.assistant_name, "language": self.cfg.language,
            "model": str(model), "mode": str(getattr(llm, "privacy_mode", "")) or "—",
            "tools": len(self.assistant.tools), "uptime": int(time.time() - self.started),
            "activity": self.activity, "state": self.face_state["state"],
            "system": system_snapshot(),
        }

    def _command(self, text: str) -> str | None:
        a = self.assistant
        if text in {"/help", "/ayuda"}:
            return HELP
        if text == "/reset":
            a.reset()
            return "Conversación nueva."
        if text == "/memory":
            facts = a.memory.search_facts(limit=50)
            return "\n".join(f"• {f.key}: {f.value}" for f in facts) or "Aún no recuerdo nada."
        if text == "/audit":
            return "\n".join(json.dumps(e, ensure_ascii=False, default=str)
                             for e in a.audit.tail(15)) or "Sin acciones todavía."
        if text == "/suggest":
            from openvision.proactive.engine import ProactiveEngine
            tips = ProactiveEngine(self.cfg, a.memory, a.llm).suggest(include_llm=False)
            return "\n".join(f"💡 {s.title}: {s.detail}" for s in tips) or "Todo en orden."
        return None


def make_server(session: ChatSession, token: str, port: int = 0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def _authorized(self, query: dict[str, list[str]]) -> bool:
            given = self.headers.get("X-Vision-Token") or (query.get("token") or [""])[0]
            return secrets.compare_digest(given, token)

        def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, data: Any, code: int = 200) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False).encode())

        def do_GET(self) -> None:
            url = urlparse(self.path)
            query = parse_qs(url.query)
            if not self._authorized(query):
                self._send(403, b"forbidden", "text/plain")
                return
            if url.path in {"/", "/index.html"}:
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/face":
                self._send(200, FACE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/state":
                self._json(session.face_state)
            elif url.path == "/api/events":
                after = int((query.get("after") or ["0"])[0])
                self._json({"events": session.events.after(after)})
            elif url.path == "/api/info":
                self._json(session.info())
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self) -> None:
            url = urlparse(self.path)
            if not self._authorized(parse_qs(url.query)):
                self._send(403, b"forbidden", "text/plain")
                return
            length = min(int(self.headers.get("Content-Length") or 0), 200_000)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._json({"ok": False, "error": "bad json"}, 400)
                return
            if url.path == "/api/ask":
                text = str(body.get("text", "")).strip()
                ok = bool(text) and session.ask(text)
                self._json({"ok": ok, "busy": not ok and bool(text)})
            elif url.path == "/api/answer":
                ok = session.confirmer.answer(str(body.get("id", "")), bool(body.get("allow")),
                                              str(body.get("typed", "")),
                                              str(body.get("risk", "")))
                self._json({"ok": ok})
            else:
                self._send(404, b"not found", "text/plain")

        def log_message(self, *args: Any) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def run_window(cfg: AppConfig, browser: bool = False) -> None:
    token = secrets.token_urlsafe(18)
    session = ChatSession(cfg)
    session.assistant.scheduler.start()
    server = make_server(session, token)
    threading.Thread(target=server.serve_forever, daemon=True, name="vision-app").start()
    host, port = server.server_address[:2]
    url = f"http://{host}:{port}/?token={token}"
    try:
        if browser:
            raise ImportError
        import webview
    except ImportError:
        webbrowser.open(url)
        print(f"Open Vision está abierto en tu navegador: {url}\nCtrl+C para salir.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
        return
    webview.create_window("Open Vision", url, width=1280, height=780, min_size=(640, 480),
                          background_color="#04050a")
    webview.start()
    server.shutdown()
