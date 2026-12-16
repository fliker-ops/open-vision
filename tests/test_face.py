import json
import urllib.request

import pytest

from openvision.face.launcher import run_wizard
from openvision.face.monitors import Monitor
from openvision.face.server import FaceServer
from openvision.face.settings import FaceSettings

MONITORS = [Monitor(1, 0, 0, 1920, 1080, True), Monitor(2, 1920, 0, 2560, 1440)]


def test_wizard_asks_for_monitor_and_saves(tmp_path) -> None:
    asked = []

    def ask(prompt, choices, default):
        asked.append((prompt, choices))
        return {"¿En qué posición?": "center"}.get(prompt, "2" if "monitor" in prompt else
                                                    "560")

    s = run_wizard(tmp_path, ask, MONITORS)
    assert s.monitor == 2 and s.position == "center" and s.size == 560
    assert "Monitor 2: 2560×1440" in asked[0][0] and asked[0][1] == ["1", "2"]
    assert FaceSettings.load(tmp_path) == s


def test_geometry_lands_on_chosen_monitor() -> None:
    s = FaceSettings(monitor=2, position="bottom-right", size=400)
    x, y, w, h = s.geometry(MONITORS)
    assert x >= 1920 and x + w <= 1920 + 2560 and y + h <= 1440
    full = FaceSettings(monitor=2, position="fullscreen").geometry(MONITORS)
    assert full == (1920, 0, 2560, 1440)
    # unknown monitor (unplugged) falls back to the first one
    assert FaceSettings(monitor=9, position="center").geometry(MONITORS)[0] < 1920


def test_server_serves_page_and_state() -> None:
    server = FaceServer().start()
    try:
        html = urllib.request.urlopen(server.url).read().decode()
        assert "renderAt" in html
        server.on_event("tool_start", {})
        state = json.loads(urllib.request.urlopen(server.url + "state").read())
        assert state["state"] == "working"
        with pytest.raises(ValueError):
            server.set_state("dancing")
    finally:
        server.stop()
