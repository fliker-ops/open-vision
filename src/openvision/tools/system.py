"""Desktop and system tools."""

from __future__ import annotations

import datetime as dt
import platform
import shutil
import subprocess
import sys
import webbrowser
from typing import TYPE_CHECKING

from openvision.safety.permissions import Risk
from openvision.tools.base import ToolError, ToolRegistry

if TYPE_CHECKING:
    from openvision.context import ToolContext


def system_snapshot() -> dict[str, object]:
    info: dict[str, object] = {
        "os": f"{platform.system()} {platform.release()}",
        "python": sys.version.split()[0],
        "disk_free_gb": round(shutil.disk_usage("/").free / 1e9, 1),
    }
    try:
        import psutil

        info["cpu_percent"] = psutil.cpu_percent(interval=0.2)
        info["ram_percent"] = psutil.virtual_memory().percent
        battery = psutil.sensors_battery()
        if battery:
            info["battery_percent"] = battery.percent
            info["plugged_in"] = battery.power_plugged
    except ImportError:
        pass
    return info


def register(reg: ToolRegistry) -> None:
    @reg.tool(risk=Risk.SAFE)
    def current_datetime(ctx: ToolContext) -> str:
        """Get the current local date and time."""
        return dt.datetime.now().strftime("%A %Y-%m-%d %H:%M")

    @reg.tool(risk=Risk.SAFE)
    def system_status(ctx: ToolContext) -> str:
        """Report OS, CPU, RAM, disk and battery status."""
        return "\n".join(f"{k}: {v}" for k, v in system_snapshot().items())

    @reg.tool(risk=Risk.SAFE)
    def open_url(ctx: ToolContext, url: str) -> str:
        """Open a web page in the default browser.

        Args:
            url: http(s) URL.
        """
        if not url.startswith(("http://", "https://")):
            raise ToolError("Only http(s) URLs can be opened")
        webbrowser.open(url)
        return f"Opened {url}"

    @reg.tool(risk=Risk.CONFIRM)
    def open_app(ctx: ToolContext, name: str) -> str:
        """Open a desktop application by name (asks the user first).

        Args:
            name: Application name, e.g. "notepad", "Visual Studio Code", "spotify".
        """
        if not ctx.permissions.request("Open application", name, Risk.CONFIRM,
                                       grant_key=f"app:{name.lower()}"):
            raise ToolError("User declined.")
        system = platform.system()
        if system == "Windows":
            cmd = ["cmd", "/c", "start", "", name]
        elif system == "Darwin":
            cmd = ["open", "-a", name]
        else:
            exe = shutil.which(name.lower().replace(" ", "-")) or shutil.which(name)
            if not exe:
                raise ToolError(f"Could not find '{name}'")
            cmd = [exe]
        subprocess.Popen(cmd)
        return f"Opening {name}."
