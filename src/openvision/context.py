"""Everything a tool needs, passed explicitly instead of through globals."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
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
    # The program Vision wrote or ran most recently, so "ábrelo" / "run it" can start it.
    last_program: Path | None = None

    def remember_program(self, path: Path) -> None:
        self.last_program = path
        try:
            self.config.data_dir.mkdir(parents=True, exist_ok=True)
            (self.config.data_dir / "last_program").write_text(str(path), encoding="utf-8")
        except OSError:
            pass

    def recall_program(self) -> Path | None:
        if self.last_program is None:
            saved = self.config.data_dir / "last_program"
            if saved.is_file():
                path = Path(saved.read_text(encoding="utf-8").strip())
                self.last_program = path if path.is_file() else None
        return self.last_program

    def emit(self, event: str, **data: Any) -> None:
        for listener in self.listeners:
            listener(event, data)
