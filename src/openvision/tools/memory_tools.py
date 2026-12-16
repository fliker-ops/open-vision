"""Long-term memory and reminders."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE)
    def remember(ctx: ToolContext, key: str, value: str, tags: list[str] | None = None) -> str:
        """Save a durable fact about the user (preferences, projects, names) to local memory.

        Args:
            key: Short identifier, e.g. "favorite_language".
            value: The fact.
            tags: Optional labels.
        """
        ctx.memory.remember(key, value, tags)
        return f"Remembered {key}."

    @reg.tool(risk=Risk.SAFE)
    def recall(ctx: ToolContext, query: str = "") -> str:
        """Search local memory for facts about the user.

        Args:
            query: Words to search for; empty returns the most recent facts.
        """
        facts = ctx.memory.search_facts(query)
        return "\n".join(f"- {f.key}: {f.value}" for f in facts) or "Nothing stored yet."

    @reg.tool(risk=Risk.SAFE)
    def forget(ctx: ToolContext, key: str) -> str:
        """Delete a fact from local memory.

        Args:
            key: The fact's identifier.
        """
        return f"Forgot {key}." if ctx.memory.forget(key) else f"No fact named {key}."

    @reg.tool(risk=Risk.SAFE)
    def set_reminder(ctx: ToolContext, message: str, minutes_from_now: float) -> str:
        """Remind the user of something after a number of minutes.

        Args:
            message: What to say when the reminder fires.
            minutes_from_now: Delay in minutes.
        """
        if ctx.scheduler is None:
            raise ToolError("Reminders need the assistant to be running (vision chat/listen).")
        if minutes_from_now <= 0:
            raise ToolError("minutes_from_now must be positive")
        due = time.time() + minutes_from_now * 60
        ctx.scheduler.at(due, lambda: ctx.emit("reminder", message=message),
                         label=f"reminder: {message}")
        ctx.memory.log_event("reminder_set", message=message, due=due)
        return f"Reminder set for {time.strftime('%H:%M', time.localtime(due))}."
