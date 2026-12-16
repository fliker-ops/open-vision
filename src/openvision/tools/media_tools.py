"""Image, colour and audio utilities (images need Pillow: the ``screen`` extra)."""

from __future__ import annotations

import colorsys
import wave
from typing import TYPE_CHECKING, Literal

from openvision.tools.base import ToolError, ToolRegistry
from openvision.tools.files import resolve_in_workspace

if TYPE_CHECKING:
    from openvision.context import ToolContext


def _pil():  # type: ignore[no-untyped-def]
    try:
        from PIL import Image

        return Image
    except ImportError as exc:
        raise ToolError("Image tools need Pillow: pip install 'open-vision-ai[screen]'") from exc


def register(reg: ToolRegistry) -> None:
    @reg.tool()
    def image_info(ctx: ToolContext, path: str) -> str:
        """Dimensions, format, colour mode and size of an image.

        Args:
            path: Relative image path.
        """
        p = resolve_in_workspace(ctx, path)
        with _pil().open(p) as im:
            return f"{im.width}×{im.height} {im.format} {im.mode}, " \
                   f"{p.stat().st_size / 1024:.0f} KB"

    @reg.tool()
    def resize_image(ctx: ToolContext, path: str, width: int, output: str = "") -> str:
        """Resize an image to a width, keeping the aspect ratio.

        Args:
            path: Relative image path.
            width: New width in pixels.
            output: Output path (default: <name>_<width>.<ext>).
        """
        p = resolve_in_workspace(ctx, path)
        image = _pil()
        with image.open(p) as im:
            h = round(im.height * width / im.width)
            out = resolve_in_workspace(ctx, output or f"{p.stem}_{width}{p.suffix}")
            im.resize((width, h), image.Resampling.LANCZOS).save(out)
        return f"Saved {out.name} ({width}×{h})"

    @reg.tool()
    def convert_image(ctx: ToolContext, path: str,
                      fmt: Literal["png", "jpg", "webp", "bmp", "gif"]) -> str:
        """Convert an image to another format.

        Args:
            path: Relative image path.
            fmt: Target format.
        """
        p = resolve_in_workspace(ctx, path)
        out = p.with_suffix("." + fmt)
        with _pil().open(p) as im:
            (im.convert("RGB") if fmt == "jpg" else im).save(
                out, "JPEG" if fmt == "jpg" else fmt.upper())
        return f"Saved {out.name}"

    @reg.tool()
    def grayscale_image(ctx: ToolContext, path: str) -> str:
        """Make a black-and-white copy of an image.

        Args:
            path: Relative image path.
        """
        p = resolve_in_workspace(ctx, path)
        out = p.with_name(f"{p.stem}_bw{p.suffix}")
        with _pil().open(p) as im:
            im.convert("L").save(out)
        return f"Saved {out.name}"

    @reg.tool()
    def make_thumbnail(ctx: ToolContext, path: str, size: int = 256) -> str:
        """Create a square-bounded thumbnail.

        Args:
            path: Relative image path.
            size: Maximum side in pixels.
        """
        p = resolve_in_workspace(ctx, path)
        out = p.with_name(f"{p.stem}_thumb{p.suffix}")
        with _pil().open(p) as im:
            im.thumbnail((size, size))
            im.save(out)
        return f"Saved {out.name}"

    @reg.tool()
    def image_palette(ctx: ToolContext, path: str, colors: int = 6) -> str:
        """Extract the dominant colours of an image as hex codes.

        Args:
            path: Relative image path.
            colors: How many colours.
        """
        with _pil().open(resolve_in_workspace(ctx, path)) as im:
            q = im.convert("RGB").resize((150, 150)).quantize(colors=max(2, min(colors, 16)))
            pal = q.getpalette() or []
            counts = sorted(q.getcolors() or [], reverse=True)  # (count, palette index)
        hexes = ["#{:02x}{:02x}{:02x}".format(*pal[i * 3:i * 3 + 3]) for _, i in counts]
        return " ".join(hexes[:colors])

    @reg.tool()
    def color_convert(ctx: ToolContext, color: str) -> str:
        """Convert a colour between HEX, RGB and HSL ("#1e90ff" or "30,144,255").

        Args:
            color: HEX or "r,g,b".
        """
        c = color.strip().lstrip("#")
        if "," in c:
            r, g, b = (int(x) for x in c.split(","))
        elif len(c) in (3, 6):
            c = "".join(ch * 2 for ch in c) if len(c) == 3 else c
            r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
        else:
            raise ToolError("Use #rrggbb or r,g,b")
        h, l_, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        return (f"HEX #{r:02x}{g:02x}{b:02x}\nRGB {r}, {g}, {b}\n"
                f"HSL {h * 360:.0f}°, {s * 100:.0f}%, {l_ * 100:.0f}%")

    @reg.tool()
    def audio_info(ctx: ToolContext, path: str) -> str:
        """Duration, sample rate and channels of a WAV file.

        Args:
            path: Relative .wav path.
        """
        with wave.open(str(resolve_in_workspace(ctx, path))) as w:
            secs = w.getnframes() / w.getframerate()
            return f"{secs:.2f} s, {w.getframerate()} Hz, {w.getnchannels()} channel(s)"
