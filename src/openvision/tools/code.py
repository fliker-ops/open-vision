"""Code tools: check dependencies, install them with consent, run generated programs."""

from __future__ import annotations

import shutil
import subprocess
import sys
from typing import TYPE_CHECKING

from openvision.deps import analyze_python
from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE)
    def check_python_file(ctx: ToolContext, path: str) -> str:
        """Check a Python file for syntax errors and imports that are not installed.

        Args:
            path: Relative path of the .py file inside the workspace.
        """
        target = resolve_in_workspace(ctx, path)
        report = analyze_python(target)
        if report.syntax_error:
            return f"SyntaxError {report.syntax_error}"
        if report.missing_modules:
            return ("Missing packages: " + ", ".join(report.pip_packages)
                    + ". Call install_python_packages to ask the user for permission.")
        return "OK: syntax valid and all imports available."

    @reg.tool(risk=Risk.CONFIRM)
    def install_python_packages(ctx: ToolContext, packages: list[str], reason: str) -> str:
        """Ask the user for permission, then pip-install packages into Vision's environment.

        Args:
            packages: PyPI package names, e.g. ["pygame"].
            reason: One sentence telling the user why they are needed.
        """
        ok, log = ctx.deps.install_python(packages, reason)
        if not ok:
            raise ToolError(log)
        return f"Installed {', '.join(packages)}."

    @reg.tool(risk=Risk.CONFIRM)
    def install_system_tool(ctx: ToolContext, executable: str) -> str:
        """Ask permission, then install a program (git, node, ffmpeg, ollama...) with the OS
        package manager (winget, Homebrew or apt).

        Args:
            executable: Command name, e.g. "git".
        """
        ok, log = ctx.deps.install_system(executable)
        if not ok:
            raise ToolError(log)
        return log or f"{executable} installed."

    @reg.tool(risk=Risk.SAFE)
    def which(ctx: ToolContext, executable: str) -> str:
        """Tell whether a command-line program is installed and where.

        Args:
            executable: Command name, e.g. "node".
        """
        found = shutil.which(executable)
        return found or f"{executable} is not installed."

    @reg.tool(risk=Risk.CONFIRM)
    def run_python(ctx: ToolContext, path: str, args: list[str] | None = None,
                   interactive: bool = False) -> str:
        """Run a Python file from the workspace after the user approves it. Missing imports are
        detected first and the user is asked whether to install them.

        Args:
            path: Relative path of the .py file inside the workspace.
            args: Command-line arguments.
            interactive: True for programs with a window or game loop (launched detached).
        """
        target = resolve_in_workspace(ctx, path)
        report = analyze_python(target)
        if report.syntax_error:
            raise ToolError(f"Fix the syntax error first: {report.syntax_error}")
        if report.missing_modules:
            ok, log = ctx.deps.install_python(
                report.pip_packages, f"{target.name} needs: {', '.join(report.pip_packages)}")
            if not ok:
                raise ToolError(f"Cannot run without {', '.join(report.pip_packages)}. {log}")
        cmd = [sys.executable, str(target), *(args or [])]
        if ctx.config.safety.confirm_code_execution and not ctx.permissions.request(
            "Run generated code", "$ " + " ".join(cmd), Risk.CONFIRM,
            grant_key=f"run:{target}",
        ):
            raise ToolError("User declined running the program.")
        ctx.remember_program(target)
        if interactive:
            subprocess.Popen(cmd, cwd=target.parent)
            return f"Launched {target.name} in its own window."
        try:
            proc = subprocess.run(cmd, cwd=target.parent, capture_output=True, text=True,
                                  timeout=ctx.config.safety.run_timeout_seconds)
        except subprocess.TimeoutExpired as exc:
            raise ToolError(
                "Program timed out; if it is a game or GUI use interactive=true") from exc
        out = (proc.stdout + ("\n[stderr]\n" + proc.stderr if proc.stderr else ""))[-4000:]
        return f"exit code {proc.returncode}\n{out}"

    @reg.tool(risk=Risk.DANGEROUS, tags={"shell"})
    def run_shell(ctx: ToolContext, command: str) -> str:
        """Run a shell command. Disabled unless safety.allow_shell is true; every call needs
        explicit approval.

        Args:
            command: The exact command line.
        """
        safety = ctx.config.safety
        if not safety.allow_shell:
            raise ToolError("Shell access is disabled in the configuration (safety.allow_shell).")
        lowered = command.lower()
        if any(bad in lowered for bad in safety.shell_denylist):
            raise ToolError("This command is blocked by the safety denylist.")
        if not ctx.permissions.request("Run shell command", command, Risk.DANGEROUS):
            raise ToolError("User declined.")
        proc = subprocess.run(command, shell=True, capture_output=True, text=True,
                              cwd=ctx.config.workspace, timeout=safety.run_timeout_seconds)
        return f"exit code {proc.returncode}\n{(proc.stdout + proc.stderr)[-4000:]}"
