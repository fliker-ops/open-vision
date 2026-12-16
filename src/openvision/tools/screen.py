"""Screen understanding tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from openvision.llm.base import Message
from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry
from openvision.vision.screen import capture_screen

if TYPE_CHECKING:
    from openvision.context import ToolContext

SCREEN_PROMPT = (
    "You are looking at a screenshot of the user's computer. Answer the question precisely. "
    "Mention app names, visible errors, and exact text when relevant. Never repeat passwords "
    "or secrets you might see."
)


def describe_screen(ctx: ToolContext, question: str, monitor: int = 1) -> str:
    if ctx.llm is None or not ctx.llm.supports_vision:
        raise ToolError("No vision-capable model configured (see llm.vision_providers).")
    png = capture_screen(monitor=monitor)
    ctx.memory.log_event("screen_viewed", question=question)
    resp = ctx.llm.chat([Message(role="user", content=question, images=[png])],
                        system=SCREEN_PROMPT)
    return resp.text


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE, name="look_at_screen")
    def look_at_screen(ctx: ToolContext, question: str, monitor: int = 1) -> str:
        """Take a screenshot of the user's screen and answer a question about what is visible
        (errors, code, documents, apps). Use whenever the user says "look at my screen", "what
        is this", or refers to something they are seeing.

        Args:
            question: What to find out from the screen.
            monitor: Monitor number, 1 = primary.
        """
        return describe_screen(ctx, question, monitor)

    @reg.tool(risk=Risk.SAFE)
    def save_screenshot(ctx: ToolContext, filename: str = "screenshot.png") -> str:
        """Save a screenshot of the primary screen into the workspace.

        Args:
            filename: File name inside the workspace.
        """
        from openvision.tools.files import resolve_in_workspace

        target = resolve_in_workspace(ctx, filename)
        target.write_bytes(capture_screen())
        return f"Saved {target}"
