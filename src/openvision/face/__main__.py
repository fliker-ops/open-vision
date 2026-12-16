"""``python -m openvision.face <url> <data_dir>`` — the face window runs in its own process so
GUI toolkits can own the main thread while the assistant keeps working."""

from __future__ import annotations

import sys
from pathlib import Path

from openvision.face.settings import FaceSettings
from openvision.face.window import open_face_window


def main() -> None:
    url, data_dir = sys.argv[1], Path(sys.argv[2])
    settings = FaceSettings.load(data_dir) or FaceSettings()
    open_face_window(url, settings, block=True)


if __name__ == "__main__":
    main()
