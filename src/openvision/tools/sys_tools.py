"""System monitoring and desktop helpers."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
from typing import TYPE_CHECKING

from openvision.safety.permissions import Risk
from openvision.safety.redaction import redact
from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext


def _psutil():  # type: ignore[no-untyped-def]
    try:
        import psutil

        return psutil
    except ImportError as exc:
        raise ToolError("Install system extras: pip install 'open-vision-ai[system]'") from exc


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def top_processes(ctx: ToolContext, sort_by: str = "memory", count: int = 10) -> str:
        """List the processes using the most memory or CPU.

        Args:
            sort_by: "memory" or "cpu".
            count: How many.
        """
        ps = _psutil()
        procs = []
        for p in ps.process_iter(["pid", "name", "memory_percent", "cpu_percent"]):
            procs.append(p.info)
        key = "cpu_percent" if sort_by == "cpu" else "memory_percent"
        procs.sort(key=lambda i: i.get(key) or 0, reverse=True)
        return "\n".join(f"{i['pid']:>7} {i['name'][:30]:<30} mem {i['memory_percent'] or 0:.1f}%"
                         f" cpu {i['cpu_percent'] or 0:.0f}%" for i in procs[:count])

    @reg.tool(risk=Risk.DANGEROUS)
    def kill_process(ctx: ToolContext, pid: int) -> str:
        """Terminate a process by PID (requires typed confirmation).

        Args:
            pid: Process id.
        """
        ps = _psutil()
        try:
            proc = ps.Process(pid)
            name = proc.name()
        except ps.NoSuchProcess as exc:
            raise ToolError(f"No process {pid}") from exc
        if not ctx.permissions.request("Terminate process", f"{pid} {name}", Risk.DANGEROUS):
            raise ToolError("User declined.")
        proc.terminate()
        return f"Sent terminate to {name} ({pid})"

    @reg.tool()
    def cpu_info(ctx: ToolContext) -> str:
        """CPU model, cores and current load."""
        info = f"processor: {platform.processor() or platform.machine()}\n" \
               f"logical cores: {os.cpu_count()}"
        try:
            ps = _psutil()
            info += f"\nload: {ps.cpu_percent(interval=0.5)}%"
            freq = ps.cpu_freq()
            if freq:
                info += f"\nfrequency: {freq.current:.0f} MHz"
        except ToolError:
            pass
        return info

    @reg.tool()
    def memory_info(ctx: ToolContext) -> str:
        """RAM and swap usage."""
        ps = _psutil()
        vm, sw = ps.virtual_memory(), ps.swap_memory()
        return (f"RAM: {vm.used / 1e9:.1f} / {vm.total / 1e9:.1f} GB ({vm.percent}%)\n"
                f"swap: {sw.used / 1e9:.1f} / {sw.total / 1e9:.1f} GB ({sw.percent}%)")

    @reg.tool()
    def disk_usage(ctx: ToolContext, path: str = "") -> str:
        """Free and used space of a drive (defaults to the home drive).

        Args:
            path: Any path on the drive, e.g. "C:\\\\" or "/".
        """
        target = path or os.path.expanduser("~")
        u = shutil.disk_usage(target)
        return (f"{target}: {u.free / 1e9:.1f} GB free of {u.total / 1e9:.1f} GB "
                f"({u.used / u.total * 100:.0f}% used)")

    @reg.tool()
    def battery_status(ctx: ToolContext) -> str:
        """Battery level, charging state and estimated time left."""
        b = _psutil().sensors_battery()
        if b is None:
            return "No battery detected (desktop?)."
        left = "charging" if b.power_plugged else (
            f"{b.secsleft // 3600}h {b.secsleft % 3600 // 60}m left" if b.secsleft > 0 else "")
        return f"{b.percent:.0f}% {left}"

    @reg.tool()
    def uptime(ctx: ToolContext) -> str:
        """How long the computer has been on."""
        secs = time.time() - _psutil().boot_time()
        return f"{int(secs // 86400)}d {int(secs % 86400 // 3600)}h {int(secs % 3600 // 60)}m"

    @reg.tool()
    def get_env_var(ctx: ToolContext, name: str) -> str:
        """Read an environment variable (secret-looking values are masked).

        Args:
            name: Variable name, e.g. "PATH".
        """
        value = os.environ.get(name)
        if value is None:
            return f"{name} is not set"
        if any(s in name.upper() for s in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
            return f"{name} is set ({len(value)} chars, hidden)"
        return redact(value)[:3000]

    @reg.tool()
    def python_info(ctx: ToolContext) -> str:
        """Python version, executable and platform Vision runs on."""
        return f"{sys.version}\n{sys.executable}\n{platform.platform()}"

    @reg.tool()
    def open_folder(ctx: ToolContext, path: str = ".") -> str:
        """Open a workspace folder in the system file manager.

        Args:
            path: Relative folder.
        """
        from openvision.tools.files import resolve_in_workspace

        target = resolve_in_workspace(ctx, path)
        system = platform.system()
        if system == "Windows":
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["open" if system == "Darwin" else "xdg-open", str(target)])
        return f"Opened {target}"

    @reg.tool()
    def clipboard_read(ctx: ToolContext) -> str:
        """Read the text currently in the clipboard."""
        import tkinter

        root = tkinter.Tk()
        root.withdraw()
        try:
            return redact(root.clipboard_get())[:20000]
        except tkinter.TclError:
            return "(clipboard is empty or not text)"
        finally:
            root.destroy()

    @reg.tool()
    def clipboard_write(ctx: ToolContext, text: str) -> str:
        """Copy text to the clipboard.

        Args:
            text: Text to copy.
        """
        import tkinter

        root = tkinter.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        root.after(500, root.destroy)
        root.mainloop()
        return f"Copied {len(text)} chars."

    @reg.tool()
    def notify(ctx: ToolContext, title: str, message: str) -> str:
        """Show a desktop notification.

        Args:
            title: Notification title.
            message: Body text.
        """
        system = platform.system()
        # strip quotes so text can't break out of the osascript/PowerShell string
        title = title.replace('"', "").replace("'", "")[:100]
        message = message.replace('"', "").replace("'", "")[:400]
        try:
            if system == "Darwin":
                script = f'display notification "{message}" with title "{title}"'
                subprocess.run(["osascript", "-e", script], check=True, timeout=10)
            elif system == "Linux" and shutil.which("notify-send"):
                subprocess.run(["notify-send", title, message], check=True, timeout=10)
            elif system == "Windows":
                ps = ("[reflection.assembly]::loadwithpartialname('System.Windows.Forms');"
                      "$n=New-Object System.Windows.Forms.NotifyIcon;"
                      "$n.Icon=[System.Drawing.SystemIcons]::Information;$n.Visible=$true;"
                      f"$n.ShowBalloonTip(5000,'{title}','{message}',0)")
                subprocess.run(["powershell", "-NoProfile", "-Command", ps], timeout=15)
            else:
                ctx.emit("reminder", message=f"{title}: {message}")
        except (subprocess.SubprocessError, OSError):
            ctx.emit("reminder", message=f"{title}: {message}")
        return "Notified."
