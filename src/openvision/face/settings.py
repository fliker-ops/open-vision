"""Face preferences (monitor, position, size), saved in ~/.openvision/face.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from openvision.face.monitors import Monitor

Position = Literal["center", "top-left", "top-right", "bottom-left", "bottom-right",
                   "fullscreen"]
POSITIONS: tuple[Position, ...] = ("center", "top-right", "top-left", "bottom-right",
                                   "bottom-left", "fullscreen")


@dataclass
class FaceSettings:
    enabled: bool = True
    monitor: int = 1
    position: Position = "bottom-right"
    size: int = 420
    always_on_top: bool = True
    transparent: bool = True

    @classmethod
    def path(cls, data_dir: Path) -> Path:
        return data_dir / "face.json"

    @classmethod
    def load(cls, data_dir: Path) -> FaceSettings | None:
        p = cls.path(data_dir)
        if not p.exists():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def save(self, data_dir: Path) -> Path:
        p = self.path(data_dir)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        return p

    def geometry(self, monitors: list[Monitor]) -> tuple[int, int, int, int]:
        """(x, y, width, height) of the face window on the chosen monitor."""
        mon = next((m for m in monitors if m.index == self.monitor), monitors[0])
        if self.position == "fullscreen":
            return mon.x, mon.y, mon.width, mon.height
        size = min(self.size, mon.width, mon.height)
        w, h = size, int(size * 1.15)
        margin = 24
        xs = {"left": mon.x + margin, "right": mon.x + mon.width - w - margin,
              "center": mon.x + (mon.width - w) // 2}
        ys = {"top": mon.y + margin, "bottom": mon.y + mon.height - h - margin - 40,
              "center": mon.y + (mon.height - h) // 2}
        if self.position == "center":
            return xs["center"], ys["center"], w, h
        vert, horiz = self.position.split("-")
        return xs[horiz], ys[vert], w, h
