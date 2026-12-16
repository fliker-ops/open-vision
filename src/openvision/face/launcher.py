"""Start the face (server + window process) and run the first-time monitor wizard."""

from __future__ import annotations

import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from openvision.face.monitors import Monitor, list_monitors
from openvision.face.server import FaceServer
from openvision.face.settings import POSITIONS, FaceSettings

Ask = Callable[[str, list[str], str], str]


def run_wizard(data_dir: Path, ask: Ask, monitors: list[Monitor] | None = None) -> FaceSettings:
    """Ask where Vision's face should appear and save the answer."""
    monitors = monitors or list_monitors()
    current = FaceSettings.load(data_dir) or FaceSettings()
    choices = [str(m.index) for m in monitors]
    prompt = "¿En qué monitor aparecerá Visión?\n" + "\n".join(
        f"  {m.label()}" for m in monitors)
    default_mon = str(current.monitor if str(current.monitor) in choices else choices[0])
    current.monitor = int(ask(prompt, choices, default_mon))
    current.position = ask("¿En qué posición?", list(POSITIONS), current.position)  # type: ignore[assignment]
    if current.position != "fullscreen":
        current.size = int(ask("Tamaño en píxeles", ["300", "420", "560", "720"],
                               str(current.size) if str(current.size) in
                               {"300", "420", "560", "720"} else "420"))
    current.enabled = True
    current.save(data_dir)
    return current


class FaceHandle:
    def __init__(self, server: FaceServer, process: subprocess.Popen[bytes] | None) -> None:
        self.server = server
        self.process = process
        self._idle_timer: threading.Timer | None = None

    def on_event(self, event: str, data: dict[str, object]) -> None:
        self.server.on_event(event, data)
        if event == "reply":
            # speak for roughly as long as reading the reply takes, then rest
            seconds = min(12.0, 1.5 + len(str(data.get("text", ""))) / 18)
            self._schedule_idle(seconds)
        elif event == "reminder":
            self._schedule_idle(4.0)

    def _schedule_idle(self, seconds: float) -> None:
        if self._idle_timer:
            self._idle_timer.cancel()
        self._idle_timer = threading.Timer(seconds, lambda: self.server.set_state("idle"))
        self._idle_timer.daemon = True
        self._idle_timer.start()

    def working(self, tool_name: str) -> None:
        """Glow while a tool runs, then rest a few seconds after the last one."""
        if self._idle_timer:
            self._idle_timer.cancel()
        self.server.set_state("listening" if tool_name == "screenshot" else "working")

    def done(self, ok: bool) -> None:
        if not ok:
            self.server.set_state("alert")
        self._schedule_idle(3.0 if ok else 2.0)

    def close(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
        self.server.stop()


def start_face(data_dir: Path, settings: FaceSettings,
               quiet: bool = False) -> FaceHandle | None:
    """Open the eye window. ``quiet`` keeps the window process off stdout (MCP uses it)."""
    if not settings.enabled:
        return None
    server = FaceServer().start()
    out = subprocess.DEVNULL if quiet else None
    proc = subprocess.Popen([sys.executable, "-m", "openvision.face", server.url,
                             str(data_dir)], stdout=out, stdin=out)
    return FaceHandle(server, proc)
