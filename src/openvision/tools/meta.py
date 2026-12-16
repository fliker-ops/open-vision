"""Meta tools: let the model discover and switch on any of Vision's tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolRegistry
from openvision.tools.selection import search_tools

if TYPE_CHECKING:
    from openvision.context import ToolContext


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE)
    def find_tools(ctx: ToolContext, query: str) -> str:
        """Search Vision's full toolbox (150+ tools: git, math, dates, files, network, images,
        notes, weather, translation...) and enable the matching tools for this task. Call this
        whenever you need a capability you don't currently see.

        Args:
            query: What you need, in English, e.g. "convert currency" or "git commit".
        """
        names = search_tools(reg, query)
        ctx.activated_tools.update(names)
        if not names:
            return "No matching tools."
        return "Enabled: " + ", ".join(
            f"{n} ({reg.get(n).description[:60]})" for n in names if reg.get(n))

    @reg.tool(risk=Risk.SAFE)
    def list_toolkits(ctx: ToolContext) -> str:
        """List every toolkit and how many tools it has."""
        return "\n".join(f"{kit}: {len(tools)} tools ({', '.join(t.name for t in tools[:6])}…)"
                         for kit, tools in sorted(reg.toolkits().items()))
