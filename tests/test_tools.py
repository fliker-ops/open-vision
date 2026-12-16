import sys

import pytest

from openvision.safety.permissions import AutoDeny, PermissionManager, Risk
from openvision.tools import default_registry
from openvision.tools.base import ToolError, ToolRegistry


def test_schema_from_type_hints() -> None:
    reg = ToolRegistry()

    @reg.tool(risk=Risk.CONFIRM)
    def demo(ctx, name: str, count: int = 1, tags: list[str] | None = None) -> str:
        """Do a demo thing.

        Args:
            name: Who to greet.
            count: How many times.
        """
        return name * count

    spec = demo.spec
    assert spec.description == "Do a demo thing."
    assert spec.parameters["required"] == ["name"]
    assert spec.parameters["properties"]["count"] == {"type": "integer",
                                                      "description": "How many times."}
    assert spec.parameters["properties"]["tags"]["type"] == "array"
    assert demo.risk is Risk.CONFIRM


def test_default_registry_has_core_tools() -> None:
    reg = default_registry(load_plugins=False)
    for name in ("write_file", "check_python_file", "install_python_packages", "run_python",
                 "look_at_screen", "web_search", "remember", "set_reminder", "open_app"):
        assert name in reg
    assert len(reg) >= 20


def test_write_and_read_stay_in_workspace(ctx) -> None:
    reg = default_registry(load_plugins=False)
    reg.get("write_file")(ctx, path="snake/main.py", content="print('hi')")
    assert reg.get("read_file")(ctx, path="snake/main.py") == "print('hi')"
    assert "snake/main.py" in reg.get("list_files")(ctx)
    with pytest.raises(ToolError):
        reg.get("write_file")(ctx, path="../escape.txt", content="x")
    with pytest.raises(ToolError):
        reg.get("write_file")(ctx, path="snake/main.py", content="again")


def test_check_python_file_reports_missing_package(ctx) -> None:
    reg = default_registry(load_plugins=False)
    reg.get("write_file")(ctx, path="g.py", content="import pygame_not_real_xyz\nimport os\n")
    out = reg.get("check_python_file")(ctx, path="g.py")
    assert "pygame_not_real_xyz" in out and "os" not in out.split(":", 1)[1]
    reg.get("write_file")(ctx, path="bad.py", content="def x(:\n")
    assert "SyntaxError" in reg.get("check_python_file")(ctx, path="bad.py")


def test_run_python_runs_with_approval(ctx) -> None:
    reg = default_registry(load_plugins=False)
    reg.get("write_file")(ctx, path="hello.py", content="print(6 * 7)")
    out = reg.get("run_python")(ctx, path="hello.py")
    assert "exit code 0" in out and "42" in out


def test_run_python_respects_denial(ctx) -> None:
    ctx.permissions = PermissionManager(AutoDeny())
    reg = default_registry(load_plugins=False)
    reg.get("write_file")(ctx, path="hello.py", content="print(1)")
    with pytest.raises(ToolError, match="declined"):
        reg.get("run_python")(ctx, path="hello.py")


def test_shell_disabled_by_default(ctx) -> None:
    reg = default_registry(load_plugins=False)
    with pytest.raises(ToolError, match="disabled"):
        reg.get("run_shell")(ctx, command="echo hi")


def test_shell_denylist_blocks_before_asking(ctx) -> None:
    ctx.config.safety.allow_shell = True
    ctx.config.safety.shell_denylist = ["forbidden-cmd"]
    ctx.permissions = PermissionManager(AutoDeny())
    reg = default_registry(load_plugins=False)
    with pytest.raises(ToolError, match="denylist"):
        reg.get("run_shell")(ctx, command="FORBIDDEN-CMD --all")


def test_memory_tools(ctx) -> None:
    reg = default_registry(load_plugins=False)
    reg.get("remember")(ctx, key="favorite_language", value="Python")
    assert "Python" in reg.get("recall")(ctx, query="language")
    assert "Forgot" in reg.get("forget")(ctx, key="favorite_language")


def test_reminder_uses_scheduler(ctx) -> None:
    from openvision.scheduler import Scheduler

    fired: list[str] = []
    clock = [1000.0]
    ctx.scheduler = Scheduler(clock=lambda: clock[0])
    ctx.listeners.append(lambda e, d: fired.append(d["message"]) if e == "reminder" else None)
    reg = default_registry(load_plugins=False)
    reg.get("set_reminder")(ctx, message="tomar agua", minutes_from_now=1)
    job = ctx.scheduler.pending()[0]
    clock[0] = job.due + 1
    assert ctx.scheduler.run_due() == 1
    assert fired == ["tomar agua"]


def test_install_python_packages_asks_first(ctx) -> None:
    from tests.conftest import RecordingConfirmer

    confirmer = RecordingConfirmer(False)
    ctx.permissions = PermissionManager(confirmer)
    ctx.deps.permissions = ctx.permissions
    reg = default_registry(load_plugins=False)
    with pytest.raises(ToolError, match="declined"):
        reg.get("install_python_packages")(ctx, packages=["pygame"], reason="snake game")
    _title, detail, risk = confirmer.asked[0]
    assert "pygame" in detail and sys.executable in detail and risk is Risk.CONFIRM
