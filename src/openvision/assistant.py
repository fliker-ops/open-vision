"""High-level facade wiring config, models, tools, memory and safety together."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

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
        if fast.action and fast.action in self.tools:
            self.agent._execute(fast.action, {"url": fast.argument})
        return Reply(fast.reply, fast=True)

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
