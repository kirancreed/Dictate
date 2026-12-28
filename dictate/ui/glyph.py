"""The Dictate logo: a half circle of sound waves meeting a text cursor.

  symbol()   the mark on a transparent background, in full colour (blue waves, white cursor)
  glyph()    the same mark in one colour (tray states, the pill, the popup), with optional badges
  app_icon() the app icon: the 1024 px tile (dictate/assets/app-icon-1024.png)

Small sizes (under 40 px) use the simplified mark from the tray design: two half circles
instead of three, so it stays clear at 16 px.
"""
from __future__ import annotations

from pathlib import Path

SS = 4  # draw 4x bigger, then shrink: smooth edges
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# The mark in the 1024 design: waves centred at (576, 512), radii 320 / 208 / 96, cursor bar
# x 632-744, y 192-832 (rounded ends). Its bounding box is x 256-744, y 192-832.
_BOX = (256, 192, 744, 832)
_WAVES = ((320, ((47, 111, 240), (29, 79, 208))), (208, ((92, 157, 255), (59, 130, 246))),
          (96, ((211, 234, 255), (147, 201, 255))))
_WAVES_SMALL = ((320, ((59, 130, 246), (59, 130, 246))), (137, ((207, 230, 255), (207, 230, 255))))


def _draw_mark(size: int, colour=None, bar=None, fill_frac: float = 0.86, simple: bool | None = None):
    """RGBA image size x size. colour=None: full colour; else every part in that colour
    (the inner waves a little lighter, so the shape still reads)."""
    from PIL import Image, ImageDraw

    big = size * SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    bw, bh = _BOX[2] - _BOX[0], _BOX[3] - _BOX[1]
    k = big * fill_frac / bh                      # design units -> pixels
    ox = (big - bw * k) / 2 - _BOX[0] * k
    oy = (big - bh * k) / 2 - _BOX[1] * k
    cx, cy = ox + 576 * k, oy + 512 * k
    if simple is None:
        simple = size < 40
    waves = _WAVES_SMALL if simple else _WAVES
    for i, (r, (c0, c1)) in enumerate(waves):
        layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        if colour is None:
            # a gentle diagonal gradient, like the design
            grad = Image.new("RGBA", (big, big))
            gd = ImageDraw.Draw(grad)
            for y in range(int(cy - r * k), int(cy + r * k) + 1, max(1, SS)):
                t = (y - (cy - r * k)) / max(1, 2 * r * k)
                gd.rectangle((0, y, big, y + SS), fill=tuple(int(c0[j] + (c1[j] - c0[j]) * t) for j in range(3)) + (255,))
            mask = Image.new("L", (big, big), 0)
            ImageDraw.Draw(mask).pieslice((cx - r * k, cy - r * k, cx + r * k, cy + r * k), 90, 270, fill=255)
            img.paste(grad, (0, 0), mask)
        else:
            c = tuple(colour) + ((255,) if len(colour) == 3 else ())
            if i:  # inner waves: mixed toward white, so the rings stay visible
                m = 0.35 * i
                c = tuple(int(c[j] + (255 - c[j]) * m) for j in range(3)) + (c[3],)
            d.pieslice((cx - r * k, cy - r * k, cx + r * k, cy + r * k), 90, 270, fill=c)
            img.alpha_composite(layer)
    bar_colour = bar if bar is not None else ((255, 255, 255) if colour is None else colour)
    bc = tuple(bar_colour) + ((255,) if len(bar_colour) == 3 else ())
    ImageDraw.Draw(img).rounded_rectangle((ox + 632 * k, oy + 192 * k, ox + 744 * k, oy + 832 * k),
                                          radius=56 * k, fill=bc)
    return img


def symbol(size: int, bar=None, simple: bool | None = None):
    """The full-colour mark on a transparent background. bar: colour of the cursor bar
    (white by default; dark on a light background)."""
    from PIL import Image

    return _draw_mark(size, None, bar, simple=simple).resize((size, size), Image.LANCZOS)


def glyph(size: int, colour=(245, 245, 247, 255), pause_badge=None, dot=None, simple: bool | None = None):
    """The mark in one colour, size x size pixels. colour=None gives the full-colour mark.
    pause_badge: colour of a small pause mark in the corner (paused state).
    dot: colour of a small round dot in the corner (e.g. recording)."""
    from PIL import Image, ImageDraw

    big = size * SS
    img = _draw_mark(size, colour, simple=simple)
    d = ImageDraw.Draw(img)
    if pause_badge is not None or dot is not None:
        # Cut a ring around the badge so it stands apart from the mark.
        bx, by, br = big * 0.79, big * 0.79, big * 0.2
        cut = Image.new("L", (big, big), 0)
        ImageDraw.Draw(cut).ellipse((bx - br - big * 0.05, by - br - big * 0.05,
                                     bx + br + big * 0.05, by + br + big * 0.05), fill=255)
        alpha = img.getchannel("A")
        alpha.paste(0, mask=cut)
        img.putalpha(alpha)
        if pause_badge is not None:
            c = tuple(pause_badge) + ((255,) if len(pause_badge) == 3 else ())
            d.ellipse((bx - br, by - br, bx + br, by + br), fill=c)
            bw, bh = br * 0.28, br * 1.0
            for off in (-br * 0.3, br * 0.3):
                d.rounded_rectangle((bx + off - bw / 2, by - bh / 2, bx + off + bw / 2, by + bh / 2),
                                    radius=bw / 2, fill=(255, 255, 255, 255) if sum(c[:3]) < 600 else (20, 20, 24, 255))
        else:
            c = tuple(dot) + ((255,) if len(dot) == 3 else ())
            d.ellipse((bx - br * 0.8, by - br * 0.8, bx + br * 0.8, by + br * 0.8), fill=c)
    return img.resize((size, size), Image.LANCZOS)


_icon_cache: dict = {}


def app_icon(size: int = 256):
    """The app icon (the tile) at any size. Falls back to the mark on a dark tile."""
    from PIL import Image, ImageDraw

    if size in _icon_cache:
        return _icon_cache[size]
    try:
        src = Image.open(ASSETS / "app-icon-1024.png").convert("RGBA")
        img = src.resize((size, size), Image.LANCZOS)
    except Exception:
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle((0, 0, size - 1, size - 1), radius=size * 0.22, fill=(30, 33, 41, 255))
        m = symbol(int(size * 0.7))
        img.alpha_composite(m, ((size - m.width) // 2, (size - m.height) // 2))
    _icon_cache[size] = img
    return img


def ensure_icon_file() -> Path | None:
    """Write the .ico used by shortcuts and windows (once)."""
    from dictate.ui.theme import ICON_FILE

    try:
        if not ICON_FILE.exists():
            ICON_FILE.parent.mkdir(parents=True, exist_ok=True)
            img = app_icon(256)
            img.save(ICON_FILE, sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48),
                                       (64, 64), (128, 128), (256, 256)])
        return ICON_FILE
    except Exception as exc:
        print(f"[icon] {exc}")
        return None
