"""High-level facade wiring config, models, tools, memory and safety together."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from openvision.agent.loop import Agent, AgentResult
from openvision.agent.prompts import system_prompt
from openvision.config import AppConfig
from openvision.context import EventHandler, ToolContext
from openvision.deps import DependencyManager
from openvision.fastpath import match as fast_match
from openvision.llm.base import LLMProvider, Message
from openvision.llm.router import LLMRouter
from openvision.memory.store import MemoryStore
from openvision.safety.audit import AuditLog
from openvision.safety.permissions import Confirmer, PermissionManager
from openvision.scheduler import Scheduler
from openvision.tools import default_registry
from openvision.tools.base import ToolRegistry

HISTORY_TURNS = 30
GUI_MODULES = {"pygame", "tkinter", "turtle", "arcade", "pyglet", "kivy", "PyQt5", "PyQt6",
               "PySide6", "wx", "ursina", "curses", "flet", "webview"}


def is_gui_program(path: Path) -> bool:
    """Games and windowed apps are started detached instead of waited on."""
    import ast
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError):
        return False
    for node in ast.walk(tree):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
            [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        if any(n.split(".")[0] in GUI_MODULES for n in names):
            return True
    return False


@dataclass
class Reply:
    text: str
    result: AgentResult | None = None
    fast: bool = False


class Assistant:
    def __init__(self, config: AppConfig, confirmer: Confirmer,
                 llm: LLMProvider | None = None, tools: ToolRegistry | None = None,
                 memory: MemoryStore | None = None,
                 listeners: list[EventHandler] | None = None) -> None:
        self.config = config
        config.data_dir.mkdir(parents=True, exist_ok=True)
        config.workspace.expanduser().mkdir(parents=True, exist_ok=True)
        self.audit = AuditLog(config.audit_path)
        self.permissions = PermissionManager(
            confirmer, self.audit, on_prompt=lambda action: self.ctx.emit("permission",
                                                                          action=action))
        self.memory = memory or MemoryStore(config.db_path)
        self.llm = llm or LLMRouter.from_config(config.llm)
        self.tools = tools or default_registry()
        self.scheduler = Scheduler()
        self.ctx = ToolContext(
            config=config, permissions=self.permissions,
            deps=DependencyManager(self.permissions), memory=self.memory, llm=self.llm,
            scheduler=self.scheduler, listeners=list(listeners or []),
        )
        self.session = uuid.uuid4().hex[:8]
        self.history: list[Message] = []
        self.agent = Agent(self.llm, self.tools, self.ctx, system_prompt(config),
                           config.llm.max_tool_steps)

    def _fast(self, text: str) -> Reply | None:
        fast = fast_match(text, self.config.language)
        if not fast:
            return None
        if fast.action == "run_last":
            return self._run_last()
        if fast.action and fast.action in self.tools:
            self.agent._execute(fast.action, {"url": fast.argument})
        return Reply(fast.reply, fast=True)

    def _run_last(self) -> Reply:
        """Start the program Vision wrote or ran last (asks permission like any run)."""
        es = self.config.language == "es"
        program = self.ctx.recall_program()
        if program is None or "run_python" not in self.tools:
            return Reply("Todavía no he creado ningún programa. Dime cuál quieres abrir."
                         if es else "I haven't built a program yet. Tell me which one to open.",
                         fast=True)
        root = self.config.workspace.expanduser().resolve()
        try:
            rel = str(program.resolve().relative_to(root))
        except ValueError:
            return Reply(f"{program} está fuera de tu carpeta de trabajo." if es
                         else f"{program} is outside your workspace.", fast=True)
        result, ok = self.agent._execute("run_python",
                                         {"path": rel, "interactive": is_gui_program(program)})
        if ok:
            text = (f"Listo, abrí {program.name}." if es else f"Started {program.name}.")
            if not result.startswith("Launched"):
                text += "\n\n" + result
        else:
            text = (f"No pude abrir {program.name}: " if es
                    else f"Couldn't start {program.name}: ") + result.removeprefix("Error: ")
        return Reply(text, fast=True)

    def ask(self, text: str, images: list[bytes] | None = None) -> Reply:
        self.memory.add_turn(self.session, "user", text)
        self.memory.log_event("ask", chars=len(text))
        if not images and (fast := self._fast(text)):
            self.memory.add_turn(self.session, "assistant", fast.text)
            self.ctx.emit("reply", text=fast.text)
            return fast
        self.history.append(Message(role="user", content=text, images=list(images or [])))
        self.ctx.emit("thinking")
        try:
            result = self.agent.run(self.history)
        except Exception:
            self.ctx.emit("idle")
            raise
        self._trim_history()
        self.memory.add_turn(self.session, "assistant", result.text)
        self.ctx.emit("reply", text=result.text)
        return Reply(result.text, result)

    def _trim_history(self) -> None:
        """Keep the last N turns, cutting only at a plain user message so tool calls and their
        results always stay paired."""
        if len(self.history) <= HISTORY_TURNS * 3:
            return
        cut = len(self.history) - HISTORY_TURNS * 3
        while cut < len(self.history) and not (
            self.history[cut].role == "user" and not self.history[cut].tool_call_id
        ):
            cut += 1
        self.history = self.history[cut:]

    def reset(self) -> None:
        self.history.clear()
        self.session = uuid.uuid4().hex[:8]
