"""Expose Open Vision's tools to Claude (Desktop, Code, or any MCP client) over stdio.

    vision mcp                        # all toolkits
    vision mcp --toolkits dev_tools,file_ops

The MCP client (e.g. Claude Desktop) asks you before each tool call, so tools at the CONFIRM
level run once Claude has called them. DANGEROUS tools (shell, killing processes) stay
blocked unless ``safety.allow_shell`` is on *and* you pass ``--allow-dangerous``.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import Any

from openvision import __version__
from openvision.config import AppConfig
from openvision.context import ToolContext
from openvision.deps import DependencyManager
from openvision.memory.store import MemoryStore
from openvision.safety.audit import AuditLog
from openvision.safety.permissions import PermissionManager, Risk
from openvision.safety.redaction import redact
from openvision.scheduler import Scheduler
from openvision.tools import default_registry
from openvision.tools.base import ToolError, ToolRegistry

log = logging.getLogger(__name__)

INSTRUCTIONS = """Open Vision gives you hands on the user's computer: files in their Vision \
workspace, code checks and runs, package installs, git, data, math, dates, network checks, \
system status, notes/tasks/habits, images, and a `screenshot` tool that returns their screen \
as an image. Write projects into the workspace with write_file, verify them with \
check_python_file, and only install or run things the user asked for."""


class MCPConfirmer:
    """The MCP client already asks the user before a tool call; only DANGEROUS is gated."""

    def __init__(self, allow_dangerous: bool) -> None:
        self.allow_dangerous = allow_dangerous

    def confirm(self, title: str, detail: str, risk: Risk) -> bool:
        return risk < Risk.DANGEROUS or self.allow_dangerous


def build_context(cfg: AppConfig, allow_dangerous: bool = False) -> ToolContext:
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    perms = PermissionManager(MCPConfirmer(allow_dangerous), AuditLog(cfg.audit_path))
    sched = Scheduler()
    sched.start()
    return ToolContext(config=cfg, permissions=perms, deps=DependencyManager(perms),
                       memory=MemoryStore(cfg.db_path), scheduler=sched)


def select_registry(toolkits: set[str] | None, allow_shell: bool) -> ToolRegistry:
    full = default_registry()
    reg = ToolRegistry()
    for tool in full.all():
        if toolkits and tool.toolkit not in toolkits:
            continue
        if "shell" in tool.tags and not allow_shell:
            continue
        if tool.name in {"look_at_screen", "find_tools", "list_toolkits"}:
            continue  # Claude sees the screen itself via `screenshot` and gets every tool
        reg.register(tool)
    return reg


def tool_list(reg: ToolRegistry) -> list[Any]:
    import mcp_types as types

    tools = [
        types.Tool(
            name=t.name,
            description=t.description,
            input_schema=t.parameters,
            annotations=types.ToolAnnotations(
                title=t.name.replace("_", " ").capitalize(),
                destructive_hint=t.risk >= Risk.CONFIRM,
            ),
        )
        for t in reg.all()
    ]
    tools.append(types.Tool(
        name="screenshot",
        description="Capture the user's screen and return it as an image so you can see what "
                    "they are looking at (errors, code, documents, apps).",
        input_schema={"type": "object", "properties": {
            "monitor": {"type": "integer", "description": "1 = primary, 0 = all monitors"}},
            "required": [], "additionalProperties": False},
        annotations=types.ToolAnnotations(title="Screenshot", read_only_hint=True),
    ))
    return tools


def call_tool(reg: ToolRegistry, ctx: ToolContext, name: str,
              arguments: dict[str, Any]) -> tuple[str | bytes, bool]:
    """Run one tool. Returns (text or PNG bytes, is_error)."""
    if name == "screenshot":
        from openvision.vision.screen import capture_screen

        try:
            return capture_screen(monitor=int(arguments.get("monitor", 1))), False
        except Exception as exc:  # no display, bad monitor index, missing mss...
            return f"Screenshot unavailable: {exc}", True
    tool = reg.get(name)
    if tool is None:
        return f"Unknown tool {name}", True
    try:
        result = tool(ctx, **arguments)
        ok = True
    except ToolError as exc:
        result, ok = f"Error: {exc}", False
    except TypeError as exc:
        result, ok = f"Bad arguments: {exc}", False
    except Exception as exc:  # report, never crash the server
        log.exception("Tool %s crashed", name)
        result, ok = f"{type(exc).__name__}: {exc}", False
    if ctx.permissions.audit:
        ctx.permissions.audit.record("mcp_tool", name=name, ok=ok)
    return redact(str(result))[:50_000], not ok


def start_eye(cfg: AppConfig) -> Any:
    """Show Vision's eye while Claude works, if the user set it up with `vision init`.

    No wizard here: stdin/stdout belong to the MCP protocol.
    """
    try:
        from openvision.face.launcher import start_face
        from openvision.face.settings import FaceSettings

        settings = FaceSettings.load(cfg.data_dir)
        return start_face(cfg.data_dir, settings, quiet=True) if settings else None
    except Exception:  # the eye is a nicety; never stop the server for it
        log.exception("Could not start Vision's eye")
        return None


def build_server(cfg: AppConfig, toolkits: set[str] | None = None,
                 allow_dangerous: bool = False, face: Any = None) -> Any:
    import mcp_types as types
    from mcp.server.lowlevel import Server

    reg = select_registry(toolkits, cfg.safety.allow_shell and allow_dangerous)
    ctx = build_context(cfg, allow_dangerous)
    tools = tool_list(reg)

    async def on_list_tools(_ctx: Any, _params: Any) -> Any:
        return types.ListToolsResult(tools=tools)

    async def on_call_tool(_ctx: Any, params: Any) -> Any:
        if face:
            face.working(params.name)
        out, is_error = await asyncio.to_thread(call_tool, reg, ctx, params.name,
                                                dict(params.arguments or {}))
        if face:
            face.done(not is_error)
        if isinstance(out, bytes):
            content: list[Any] = [types.ImageContent(
                type="image", data=base64.b64encode(out).decode(), mime_type="image/png")]
        else:
            content = [types.TextContent(type="text", text=out)]
        return types.CallToolResult(content=content, is_error=is_error)

    return Server("open-vision", version=__version__, instructions=INSTRUCTIONS,
                  on_list_tools=on_list_tools, on_call_tool=on_call_tool)


def run_stdio(cfg: AppConfig, toolkits: set[str] | None = None,
              allow_dangerous: bool = False,
              show_face: bool = True) -> None:  # pragma: no cover - needs a client
    from mcp.server.stdio import stdio_server

    face = start_eye(cfg) if show_face else None
    server = build_server(cfg, toolkits, allow_dangerous, face)

    async def main() -> None:
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    try:
        asyncio.run(main())
    finally:
        if face:
            face.close()
