"""Detect connected monitors on Windows, macOS and Linux."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Monitor:
    index: int  # 1-based, as shown to the user
    x: int
    y: int
    width: int
    height: int
    primary: bool = False

    def label(self) -> str:
        star = " (principal)" if self.primary else ""
        return f"Monitor {self.index}: {self.width}×{self.height} en ({self.x}, {self.y}){star}"


def list_monitors() -> list[Monitor]:
    """Every monitor, primary first if it can be detected. Never raises."""
    try:
        import mss

        factory = getattr(mss, "MSS", None) or mss.mss  # mss >= 10 renamed the class
        with factory() as sct:
            mons = sct.monitors[1:]  # [0] is the virtual union of all screens
        return [Monitor(i + 1, m["left"], m["top"], m["width"], m["height"],
                        bool(m.get("is_primary", m["left"] == 0 and m["top"] == 0)))
                for i, m in enumerate(mons)]
    except Exception:
        pass
    try:
        import tkinter

        root = tkinter.Tk()
        root.withdraw()
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.destroy()
        return [Monitor(1, 0, 0, w, h, True)]
    except Exception:
        return [Monitor(1, 0, 0, 1920, 1080, True)]
