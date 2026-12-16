"""The MCP bridge that lets Claude use Open Vision's tools."""

from __future__ import annotations

import pytest

from openvision.mcp_server import MCPConfirmer, call_tool, select_registry
from openvision.safety.permissions import Risk


def test_confirmer_blocks_only_dangerous() -> None:
    gate = MCPConfirmer(allow_dangerous=False)
    assert gate.confirm("t", "d", Risk.SAFE)
    assert gate.confirm("t", "d", Risk.CONFIRM)
    assert not gate.confirm("t", "d", Risk.DANGEROUS)
    assert MCPConfirmer(allow_dangerous=True).confirm("t", "d", Risk.DANGEROUS)


def test_registry_hides_shell_and_meta_tools() -> None:
    names = {t.name for t in select_registry(None, allow_shell=False).all()}
    assert len(names) > 150
    assert "run_shell" not in names
    assert {"find_tools", "list_toolkits", "look_at_screen"}.isdisjoint(names)
    assert "run_shell" in {t.name for t in select_registry(None, allow_shell=True).all()}


def test_registry_filters_toolkits() -> None:
    reg = select_registry({"math_tools"}, allow_shell=False)
    assert reg.all() and all(t.toolkit == "math_tools" for t in reg.all())


def test_call_tool_ok_error_and_unknown(ctx) -> None:
    reg = select_registry(None, allow_shell=False)
    out, err = call_tool(reg, ctx, "calculate", {"expression": "2**10"})
    assert not err and "1024" in out
    out, err = call_tool(reg, ctx, "calculate", {"nope": 1})
    assert err and "Bad arguments" in out
    out, err = call_tool(reg, ctx, "does_not_exist", {})
    assert err and "Unknown tool" in out


def test_call_tool_writes_into_workspace(ctx) -> None:
    reg = select_registry({"files"}, allow_shell=False)
    out, err = call_tool(reg, ctx, "write_file", {"path": "snake.py", "content": "print(1)\n"})
    assert not err, out
    assert (ctx.config.workspace / "snake.py").read_text() == "print(1)\n"


def test_screenshot_failure_is_a_tool_error(ctx, monkeypatch) -> None:
    import openvision.vision.screen as screen

    def boom(monitor: int = 1) -> bytes:
        raise RuntimeError("no display")

    monkeypatch.setattr(screen, "capture_screen", boom)
    out, err = call_tool(select_registry(set(), False), ctx, "screenshot", {})
    assert err and "no display" in out


def test_server_lists_tools_with_annotations(cfg) -> None:
    pytest.importorskip("mcp")
    types = pytest.importorskip("mcp_types")
    from openvision.mcp_server import build_server, tool_list

    tools = {t.name: t for t in tool_list(select_registry(None, allow_shell=False))}
    assert "screenshot" in tools and tools["screenshot"].annotations.read_only_hint
    assert tools["install_python_packages"].annotations.destructive_hint
    assert not tools["calculate"].annotations.destructive_hint
    assert tools["calculate"].input_schema["type"] == "object"

    assert build_server(cfg, {"math_tools"}) is not None
    assert types.TextContent(type="text", text="x").text == "x"


def test_face_handle_follows_tool_calls() -> None:
    from openvision.face.launcher import FaceHandle
    from openvision.face.server import FaceServer

    server = FaceServer()
    handle = FaceHandle(server, None)
    handle.working("calculate")
    assert server.state == "working"
    handle.working("screenshot")
    assert server.state == "listening"
    handle.done(ok=False)
    assert server.state == "alert"
    handle._idle_timer.cancel()


def test_eye_skipped_without_settings(cfg) -> None:
    from openvision.mcp_server import start_eye

    assert start_eye(cfg) is None
