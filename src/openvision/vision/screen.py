"""Cross-platform screen capture (mss) downscaled for vision models."""

from __future__ import annotations

import io

MAX_SIDE = 1568  # keeps detail while staying within typical vision-model limits


def capture_screen(monitor: int = 1, max_side: int = MAX_SIDE) -> bytes:
    """Return a PNG of the given monitor (1 = primary, 0 = all monitors)."""
    try:
        import mss
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Screen capture needs: pip install 'open-vision-ai[screen]'") from exc
    factory = getattr(mss, "MSS", None) or mss.mss  # mss >= 10 renamed the class
    with factory() as sct:
        monitors = sct.monitors
        if monitor >= len(monitors):
            monitor = 1
        shot = sct.grab(monitors[monitor])
        img = Image.frombytes("RGB", shot.size, shot.rgb)
    return encode_png(img, max_side)


def encode_png(img: object, max_side: int = MAX_SIDE) -> bytes:
    from PIL import Image

    assert isinstance(img, Image.Image)
    scale = max_side / max(img.size)
    if scale < 1:
        img = img.resize((int(img.width * scale), int(img.height * scale)),
                         Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
