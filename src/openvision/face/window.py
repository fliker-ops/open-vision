"""Show the face in a frameless, always-on-top window on the chosen monitor.

Uses pywebview (``pip install 'open-vision-ai[face]'``) for a borderless transparent window;
falls back to opening the face in the default browser.
"""

from __future__ import annotations

import logging
import webbrowser

from openvision.face.monitors import list_monitors
from openvision.face.settings import FaceSettings

log = logging.getLogger(__name__)


def open_face_window(url: str, settings: FaceSettings, block: bool = True) -> str:
    """Open the face. Returns the backend used ("webview" or "browser")."""
    x, y, w, h = settings.geometry(list_monitors())
    query = "?transparent=1" if settings.transparent else ""
    try:
        import webview
    except ImportError:
        log.info("pywebview not installed; opening the face in the browser")
        webbrowser.open(url)
        return "browser"
    webview.create_window(
        "Vision", url + query, x=x, y=y, width=w, height=h, frameless=True,
        easy_drag=True, on_top=settings.always_on_top, transparent=settings.transparent,
        background_color="#020206", fullscreen=settings.position == "fullscreen",
    )
    if block:
        webview.start()
    return "webview"
