"""Built-in tools. ``default_registry()`` returns a fresh registry with every built-in loaded."""

from __future__ import annotations

from openvision.tools.base import Tool, ToolError, ToolRegistry


def default_registry(load_plugins: bool = True) -> ToolRegistry:
    from openvision.tools import (
        ai_tools,
        code,
        crypto_tools,
        data_tools,
        dev_tools,
        file_ops,
        files,
        knowledge,
        math_tools,
        media_tools,
        memory_tools,
        meta,
        net_tools,
        productivity,
        screen,
        sys_tools,
        system,
        text_tools,
        time_tools,
        web,
    )

    reg = ToolRegistry()
    for module in (files, code, screen, system, web, memory_tools, meta, text_tools,
                   math_tools, time_tools, crypto_tools, data_tools, file_ops, dev_tools,
                   net_tools, sys_tools, productivity, knowledge, ai_tools, media_tools):
        module.register(reg)
    if load_plugins:
        from openvision.plugins import load_plugins as _load

        _load(reg)
    return reg


__all__ = ["Tool", "ToolError", "ToolRegistry", "default_registry"]
