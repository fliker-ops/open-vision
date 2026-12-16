"""Everything a tool needs, passed explicitly instead of through globals."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from openvision.config import AppConfig
from openvision.deps import DependencyManager
from openvision.safety.permissions import PermissionManager

if TYPE_CHECKING:
    from openvision.llm.base import LLMProvider
    from openvision.memory.store import MemoryStore
    from openvision.scheduler import Scheduler

EventHandler = Callable[[str, dict[str, Any]], None]


@dataclass
class ToolContext:
    config: AppConfig
    permissions: PermissionManager
    deps: DependencyManager
    memory: MemoryStore
    llm: LLMProvider | None = None
    scheduler: Scheduler | None = None
    listeners: list[EventHandler] = field(default_factory=list)
    # Tools the model switched on mid-task with find_tools (dynamic tool loading).
    activated_tools: set[str] = field(default_factory=set)

    def emit(self, event: str, **data: Any) -> None:
        for listener in self.listeners:
            listener(event, data)
