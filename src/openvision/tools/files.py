"""Workspace-scoped file tools. Paths can never escape the configured workspace."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext

MAX_READ = 200_000


def resolve_in_workspace(ctx: ToolContext, path: str) -> Path:
    root = ctx.config.workspace.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ToolError(f"Path '{path}' is outside the workspace {root}")
    return target


def _looks_like_entry_point(target: Path, content: str, current: Path | None) -> bool:
    """A new .py file becomes "the program" unless it is a helper module next to it."""
    if target.suffix != ".py":
        return False
    if "__main__" in content or target.stem in {"main", "app", target.parent.name}:
        return True
    return current is None or current.parent != target.parent


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE)
    def write_file(ctx: ToolContext, path: str, content: str, overwrite: bool = False) -> str:
        """Create a file in the user's workspace with the given content.

        Args:
            path: Relative path inside the workspace, e.g. "snake/snake.py".
            content: Full file content.
            overwrite: Replace an existing file. Requires user confirmation.
        """
        target = resolve_in_workspace(ctx, path)
        if target.exists() and not overwrite:
            raise ToolError(f"{path} already exists; call again with overwrite=true to replace it")
        if target.exists() and not ctx.permissions.request(
            "Overwrite file", str(target), Risk.CONFIRM
        ):
            raise ToolError("User declined to overwrite the file")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        if _looks_like_entry_point(target, content, ctx.last_program):
            ctx.remember_program(target)
        ctx.emit("file_written", path=str(target))
        return f"Wrote {len(content)} chars to {target}"

    @reg.tool(risk=Risk.SAFE)
    def read_file(ctx: ToolContext, path: str) -> str:
        """Read a text file from the workspace.

        Args:
            path: Relative path inside the workspace.
        """
        target = resolve_in_workspace(ctx, path)
        if not target.is_file():
            raise ToolError(f"No such file: {path}")
        return target.read_text(encoding="utf-8", errors="replace")[:MAX_READ]

    @reg.tool(risk=Risk.SAFE)
    def list_files(ctx: ToolContext, path: str = ".") -> str:
        """List files and folders inside a workspace directory.

        Args:
            path: Relative directory inside the workspace.
        """
        target = resolve_in_workspace(ctx, path)
        if not target.is_dir():
            raise ToolError(f"Not a directory: {path}")
        root = ctx.config.workspace.expanduser().resolve()
        entries = sorted(target.rglob("*"))[:300]
        lines = [p.relative_to(root).as_posix() + ("/" if p.is_dir() else "") for p in entries]
        return "\n".join(lines) or "(empty)"
