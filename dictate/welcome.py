"""The welcome tutorial, shown the first time Dictate starts.

A frameless window with a calm, animated background. The Dictate wordmark plays a short intro
(the symbol slides in, flips into the "D", the letters appear) and then rests small in the
top-left corner. Three real steps follow, using the actual shortcut, microphone and speech model:

  1. Press  - hold your shortcut (the window waits for the real key press)
  2. Speak  - the wave follows your microphone
  3. Type   - your own words are typed into the card (not into the app behind)

Then a finish screen shows where to find Dictate (the icon near the clock, the desktop shortcut)
and a Done button. Esc or the x closes it at any time. While it is open, what you dictate goes
into the tutorial; normal typing resumes when it closes.

Everything is drawn on one Tk canvas: text fades by colour, pictures fade with Pillow alpha.
"""
from __future__ import annotations

import math
import random
import time
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable

from PIL import Image, ImageDraw, ImageFilter, ImageTk

from dictate.settings_window import AUTO_MIC, Controller
from dictate.ui import glyph, kit, theme

W, H = 620, 460
SS = 3

BG_TOP, BG_BOTTOM = "#0F1B33", "#16181D"
CARD, BORDER = "#1E2128", "#2A2F3A"
EDITOR, PILL = "#16181D", "#121419"
TEXT, TEXT2, MUTED = "#F3F4F6", "#9CA3AF", "#6B7280"
BLUE_DEEP, BLUE, BLUE_PALE = "#2563EB", "#3B82F6", "#B9DCFF"
BLUE_HOVER = "#4C8DF8"
GREEN = "#22C55E"
SLOW = 1.5  # the intro runs 1.5x slower than the design, so each part is easy to follow


def rgb(c: str) -> tuple[int, int, int]:
    return theme.rgb(c)


def mix(a: str, b: str, t: float) -> str:
    return kit.mix(a, b, max(0.0, min(1.0, t)))


def bg_at(y: float) -> str:
    """The background colour at design height y (gradient to 74%, then flat)."""
    return mix(BG_TOP, BG_BOTTOM, y / (H * 0.74))


def ease_out(t: float) -> float:
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    return 3 * t * t - 2 * t * t * t


def linear(t: float) -> float:
    return t


def spring(t: float) -> float:
    """Overshoots a little, then settles (for ticks and key presses)."""
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def with_alpha(img: Image.Image, a: float) -> Image.Image:
    if a >= 0.999:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


# --------------------------------------------------------------------------- canvas helpers
class Sprite:
    """A Pillow RGBA picture on the canvas that can fade (alpha in 5% steps, cached)."""

    def __init__(self, cv: tk.Canvas, img: Image.Image, x: float, y: float, anchor: str = "nw",
                 alpha: float = 1.0, tags=()):
        self.cv, self.img = cv, img
        self.cache: dict = {}
        self.a: float | None = None
        self.id = cv.create_image(x, y, anchor=anchor, tags=tags)
        self.set_alpha(alpha)

    def set_alpha(self, a: float):
        q = round(max(0.0, min(1.0, a)) * 20) / 20
        if q == self.a:
            return
        self.a = q
        if q not in self.cache:
            self.cache[q] = ImageTk.PhotoImage(with_alpha(self.img, q)) if q > 0 else None
        ph = self.cache[q]
        self.cv.itemconfigure(self.id, image=ph or "", state="normal" if ph else "hidden")

    def set_image(self, img: Image.Image):
        self.img, self.cache = img, {}
        a, self.a = self.a, None
        self.set_alpha(1.0 if a is None else a)


class Group:
    """Canvas items that fade and slide together. Text and shapes fade by mixing their colour
    with what is behind them (behind=None: the background gradient); sprites fade by alpha."""

    def __init__(self, cv: tk.Canvas):
        self.cv = cv
        self.items: list = []
        self.dx = self.dy = 0.0
        self.a = 1.0

    def text(self, item: int, colour: str, behind: str | None = None, attr: str = "fill") -> int:
        self.items.append(["c", item, colour, behind, attr])
        self._paint(self.items[-1])
        return item

    def sprite(self, sp: Sprite) -> Sprite:
        self.items.append(["s", sp])
        sp.set_alpha(self.a)
        return sp

    def recolour(self, item: int, colour: str, behind: str | None = "keep"):
        for it in self.items:
            if it[0] == "c" and it[1] == item:
                it[2] = colour
                if behind != "keep":
                    it[3] = behind
                self._paint(it)

    def _paint(self, it):
        if it[0] == "s":
            it[1].set_alpha(self.a)
            return
        _, item, colour, behind, attr = it
        if behind is None:
            box = self.cv.bbox(item)
            y = ((box[1] + box[3]) / 2) / self.cv.s if box else H / 2
            behind = bg_at(y)
        try:
            self.cv.itemconfigure(item, **{attr: mix(behind, colour, self.a)})
        except tk.TclError:
            pass

    def set(self, a: float | None = None, dx: float | None = None, dy: float | None = None):
        mx = (dx - self.dx) if dx is not None else 0.0
        my = (dy - self.dy) if dy is not None else 0.0
        if mx or my:
            s = self.cv.s
            for it in self.items:
                self.cv.move(it[1].id if it[0] == "s" else it[1], mx * s, my * s)
            self.dx += mx
            self.dy += my
        if a is not None and abs(a - self.a) > 0.004:
            self.a = a
            for it in self.items:
                self._paint(it)

    def delete(self):
        for it in self.items:
            self.cv.delete(it[1].id if it[0] == "s" else it[1])
        self.items = []


# --------------------------------------------------------------------------- pictures
def _font(px: float, semi: bool = False):
    return theme.pil_font(px, "semibold" if semi else "regular")


def card_image(w: float, h: float, s: float, fill=CARD, border=BORDER, radius=12.0, shadow=True) -> Image.Image:
    """A rounded card with a 1 px border and a soft shadow (the shadow adds 22 px around it)."""
    m = int(22 * s) if shadow else 0
    W2, H2 = int(w * s) + 2 * m, int(h * s) + 2 * m
    img = Image.new("RGBA", (W2 * SS, H2 * SS), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((m * SS, (m + 8 * s) * SS, (W2 - m) * SS, (H2 - m + 6 * s) * SS),
                                             radius=radius * s * SS, fill=(0, 0, 0, 120))
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(12 * s * SS)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((m * SS, m * SS, (W2 - m) * SS - 1, (H2 - m) * SS - 1), radius=radius * s * SS,
                        fill=rgb(border) + (255,))
    b = max(1.0, s) * SS
    d.rounded_rectangle((m * SS + b, m * SS + b, (W2 - m) * SS - 1 - b, (H2 - m) * SS - 1 - b),
                        radius=max(0.0, radius * s * SS - b), fill=rgb(fill) + (255,))
    return img.resize((W2, H2), Image.LANCZOS)


def keycap_image(label: str, w: float, h: float, s: float, pressed: float = 0.0, ring: float = 0.0,
                 win_logo: bool = False) -> Image.Image:
    """A large key cap with a bottom edge, (w + 8) x (h + 10) design px. pressed 0..1 pushes it
    down 3 px and turns it green (the key is held); ring 0..1 is the inviting blue outline."""
    W2, H2 = int((w + 8) * s), int((h + 10) * s)
    k = s * SS
    img = Image.new("RGBA", (W2 * SS, H2 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ox, oy, r = 4 * k, 3 * k, 10 * k
    p = max(0.0, min(1.2, pressed))
    d.rounded_rectangle((ox, oy + 4 * k, ox + w * k, oy + (h + 4) * k), radius=r, fill=(13, 15, 19, 255))
    top = (ox, oy + 3 * p * k, ox + w * k, oy + (h + 3 * p) * k)
    pc = min(1.0, p)
    d.rounded_rectangle(top, radius=r, fill=rgb(mix("#3A404C", GREEN, pc)) + (255,))
    d.rounded_rectangle((top[0] + 1.5 * k, top[1] + 1.5 * k, top[2] - 1.5 * k, top[3] - 1.5 * k), radius=r - 1.5 * k,
                        fill=rgb(mix("#272B34", "#173A27", pc)) + (255,))
    if ring > 0:
        d.rounded_rectangle((top[0] - 2.5 * k, top[1] - 2.5 * k, top[2] + 2.5 * k, top[3] + 2.5 * k),
                            radius=r + 2.5 * k, outline=rgb(mix(BLUE, GREEN, pc)) + (int(255 * min(1.0, ring)),),
                            width=int(2 * k))
    font = _font(18 * k, True)
    tw = font.getlength(label)
    logo = 13 * k if win_logo else 0
    gap = 8 * k if win_logo else 0
    x = (top[0] + top[2]) / 2 - (tw + logo + gap) / 2
    cy = (top[1] + top[3]) / 2
    colour = rgb(mix("#E5E7EB", "#FFFFFF", p)) + (255,)
    if win_logo:
        q, g = logo / 2 - 0.8 * k, 1.6 * k
        for ix in (0, 1):
            for iy in (0, 1):
                x0, y0 = x + ix * (q + g), cy - logo / 2 + iy * (q + g)
                d.rectangle((x0, y0, x0 + q, y0 + q), fill=colour)
    d.text((x + logo + gap, cy), label, font=font, fill=colour, anchor="lm")
    return img.resize((W2, H2), Image.LANCZOS)


def tick_image(n: float, s: float, scale: float = 1.0) -> Image.Image:
    """A green circle with a white check, n design px across (times scale)."""
    size = max(2, int(n * s * scale))
    big = size * SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, big - 1, big - 1), fill=rgb(GREEN) + (255,))
    pts = [(0.28, 0.52), (0.44, 0.67), (0.73, 0.36)]
    d.line([(x * big, y * big) for x, y in pts], fill=(255, 255, 255, 255), width=max(1, int(big * 0.11)),
           joint="curve")
    return img.resize((size, size), Image.LANCZOS)


def big_tick_frame(s: float, t: float, size: float = 60) -> Image.Image:
    """The finish tick: a soft green circle and a check drawn as a stroke (t 0..1)."""
    n = max(4, int(size * s))
    big = n * SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ca = min(1.0, t * 2.5)
    d.ellipse((0, 0, big - 1, big - 1), fill=rgb(GREEN) + (int(38 * ca),))
    e = 2 * s * SS
    d.ellipse((e, e, big - 1 - e, big - 1 - e), outline=rgb(GREEN) + (int(80 * ca),), width=int(1.5 * s * SS))
    pts = [(x * big, y * big) for x, y in ((0.31, 0.52), (0.45, 0.65), (0.70, 0.38))]
    seg = [math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])]
    run = max(0.0, min(1.0, (t - 0.15) / 0.85)) * sum(seg)
    line = [pts[0]]
    for i in range(2):
        if run <= 0:
            break
        u = min(1.0, run / seg[i])
        line.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u))
        run -= seg[i]
    if len(line) > 1:
        d.line(line, fill=rgb(GREEN) + (255,), width=int(4.5 * s * SS), joint="curve")
        r = 2.25 * s * SS
        for p in (line[0], line[-1]):
            d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=rgb(GREEN) + (255,))
    return img.resize((n, n), Image.LANCZOS)


def button_image(w: float, h: float, s: float, hover: bool) -> Image.Image:
    """The blue pill button with a soft glow (the glow adds 16 px around it)."""
    m = int(16 * s)
    W2, H2 = int(w * s) + 2 * m, int(h * s) + 2 * m
    img = Image.new("RGBA", (W2 * SS, H2 * SS), (0, 0, 0, 0))
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((m * SS, (m + 3 * s) * SS, (W2 - m) * SS, (H2 - m + 3 * s) * SS),
                                           radius=h / 2 * s * SS, fill=rgb(BLUE) + (150 if hover else 90,))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur((10 if hover else 8) * s * SS)))
    ImageDraw.Draw(img).rounded_rectangle((m * SS, m * SS, (W2 - m) * SS - 1, (H2 - m) * SS - 1),
                                          radius=h / 2 * s * SS, fill=rgb(BLUE_HOVER if hover else BLUE) + (255,))
    return img.resize((W2, H2), Image.LANCZOS)


def _illus_base(s: float, k: float):
    """An illustration box: 188 x 98 design px, rounded 8, thin light border."""
    w, h = 188, 98
    img = Image.new("RGBA", (int(w * k), int(h * k)), (0, 0, 0, 0))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=8 * k, fill=255)
    return img, mask, w, h


def _radial(size, centre, radius, colour, alpha):
    """A soft radial glow layer (RGBA)."""
    w, h = size
    layer = Image.new("RGBA", size, colour + (0,))
    g = Image.new("L", size, 0)
    d = ImageDraw.Draw(g)
    steps = 24
    for i in range(steps, 0, -1):
        r = radius * i / steps
        d.ellipse((centre[0] - r, centre[1] - r, centre[0] + r, centre[1] + r),
                  fill=int(255 * alpha * (1 - i / steps) ** 1.2))
    layer.putalpha(g.filter(ImageFilter.GaussianBlur(radius / 10)))
    return layer


def taskbar_image(s: float) -> Image.Image:
    """Tile 1's picture: the right end of the Windows 11 taskbar with the ^ button (the
    hidden-icons flyout is a separate picture, so it can open on its own)."""
    k = s * SS
    img, mask, w, h = _illus_base(s, k)
    bg = Image.new("RGBA", img.size, (20, 23, 30, 255))
    bg = Image.alpha_composite(bg, _radial(img.size, (0.3 * img.width, 0.25 * img.height), 0.75 * img.width,
                                           rgb(BLUE_DEEP), 0.14))
    d = ImageDraw.Draw(bg)
    ty = h - 24
    d.rectangle((0, ty * k, img.width, img.height), fill=(24, 26, 32, 255))
    d.line((0, ty * k, img.width, ty * k), fill=(48, 50, 56, 255), width=int(max(1.0, s) * SS))
    cy = ty + 12
    # ^ button (highlighted, as if just clicked)
    bx = 110
    d.rounded_rectangle(((bx - 8) * k, (cy - 8) * k, (bx + 8) * k, (cy + 8) * k), radius=4 * k, fill=(45, 47, 53, 255))
    d.line([((bx - 3.5) * k, (cy + 1.8) * k), (bx * k, (cy - 1.8) * k), ((bx + 3.5) * k, (cy + 1.8) * k)],
           fill=(229, 231, 235, 255), width=int(1.6 * k), joint="curve")
    grey = (139, 145, 158, 255)
    # wifi
    wx = 128
    for r in (2.2, 4.4):
        d.arc(((wx - r) * k, (cy + 2 - r) * k, (wx + r) * k, (cy + 2 + r) * k), 220, 320, fill=grey, width=int(1.2 * k))
    d.ellipse(((wx - 0.9) * k, (cy + 1.4) * k, (wx + 0.9) * k, (cy + 3.2) * k), fill=grey)
    # battery
    d.rounded_rectangle(((141 - 5) * k, (cy - 2.5) * k, (141 + 4) * k, (cy + 2.5) * k), radius=1.2 * k, outline=grey,
                        width=int(1.1 * k))
    d.rectangle(((141 + 4.4) * k, (cy - 1) * k, (141 + 5.6) * k, (cy + 1) * k), fill=grey)
    d.text(((w - 8) * k, cy * k), "10:56", font=_font(9 * k), fill=(209, 213, 219, 255), anchor="rm")
    img.paste(bg, (0, 0), mask)
    border = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=8 * k,
                                             outline=(255, 255, 255, 16), width=int(max(1.0, s) * SS))
    img = Image.alpha_composite(img, border)
    return img.resize((int(w * s), int(h * s)), Image.LANCZOS)


FLYOUT = (46, 2, 96, 66)  # x, y, w, h inside the taskbar picture (design px)


def flyout_image(s: float) -> tuple[Image.Image, tuple[float, float]]:
    """The open hidden-icons flyout: a 3 x 2 grid, the Dictate icon first (highlighted).
    Returns the picture (with a 10 px shadow margin) and the Dictate icon's centre in it."""
    k = s * SS
    m = 10
    _, _, fw, fh = FLYOUT
    W2, H2 = fw + 2 * m, fh + 2 * m
    img = Image.new("RGBA", (int(W2 * k), int(H2 * k)), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((m * k, (m + 5) * k, (m + fw) * k, (m + fh + 3) * k), radius=8 * k,
                                         fill=(0, 0, 0, 140))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(6 * k)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((m * k, m * k, (m + fw) * k, (m + fh) * k), radius=8 * k, fill=(43, 45, 51, 255),
                        outline=(62, 66, 77, 255), width=int(max(1.0, s) * SS))
    col_w = (fw - 16 - 12) / 3
    centres = [(m + 8 + c * (col_w + 6) + col_w / 2, m + 8 + r * 28 + 11) for r in range(2) for c in range(3)]
    grey = (139, 145, 158, 255)
    lw = int(1.3 * k)
    for i, (cx, cy) in enumerate(centres):
        if i == 0:
            d.rounded_rectangle(((cx - 11) * k, (cy - 11) * k, (cx + 11) * k, (cy + 11) * k), radius=5 * k,
                                fill=(46, 58, 82, 255))
            sym = glyph.symbol(int(19 * k), simple=False)
            img.alpha_composite(sym, (int((cx - 9.5) * k), int((cy - 9.5) * k)))
            d = ImageDraw.Draw(img)
        elif i == 1:
            d.ellipse(((cx - 4.5) * k, (cy - 4.5) * k, (cx + 4.5) * k, (cy + 4.5) * k), outline=grey, width=lw)
        elif i == 2:
            d.rounded_rectangle(((cx - 4.5) * k, (cy - 4.5) * k, (cx + 4.5) * k, (cy + 4.5) * k), radius=1.8 * k,
                                outline=grey, width=lw)
        elif i == 3:
            d.polygon([(cx * k, (cy - 4.5) * k), ((cx + 5) * k, (cy + 4) * k), ((cx - 5) * k, (cy + 4) * k)],
                      outline=grey, width=lw)
        elif i == 4:
            d.ellipse(((cx - 2.5) * k, (cy - 2.5) * k, (cx + 2.5) * k, (cy + 2.5) * k), fill=grey)
        else:
            d.rounded_rectangle(((cx - 5) * k, (cy - 2.8) * k, (cx + 5) * k, (cy + 2.8) * k), radius=2 * k,
                                outline=grey, width=lw)
    return img.resize((int(W2 * s), int(H2 * s)), Image.LANCZOS), (centres[0][0], centres[0][1])


def desktop_image(s: float) -> Image.Image:
    """Tile 2's picture: a bit of desktop with the Dictate shortcut on it (selected)."""
    k = s * SS
    img, mask, w, h = _illus_base(s, k)
    bg = Image.new("RGBA", img.size)
    top, mid, end = rgb("#101B31"), rgb("#15213A"), rgb("#121722")
    gd = ImageDraw.Draw(bg)
    for x in range(0, img.width + img.height, max(1, SS)):  # a 150-degree linear gradient
        t = x / (img.width + img.height)
        c = tuple(int(top[j] + (mid[j] - top[j]) * t / 0.55) if t < 0.55 else
                  int(mid[j] + (end[j] - mid[j]) * (t - 0.55) / 0.45) for j in range(3))
        gd.line((x, 0, x - img.height * 0.6, img.height), fill=c + (255,), width=SS * 2)
    bg = Image.alpha_composite(bg, _radial(img.size, (0.75 * img.width, 0.25 * img.height), 0.55 * img.width,
                                           rgb(BLUE), 0.22))
    bg = Image.alpha_composite(bg, _radial(img.size, (0.22 * img.width, 0.8 * img.height), 0.6 * img.width,
                                           rgb(BLUE_DEEP), 0.16))
    d = ImageDraw.Draw(bg)
    bw, bh = 64, 66
    x0, y0 = (w - bw) / 2, (h - bh) / 2
    d.rounded_rectangle((x0 * k, y0 * k, (x0 + bw) * k, (y0 + bh) * k), radius=7 * k, fill=(255, 255, 255, 26),
                        outline=(255, 255, 255, 36), width=int(max(1.0, s) * SS))
    icon = glyph.app_icon(int(36 * k)).convert("RGBA")
    bg.alpha_composite(icon, (int((w / 2 - 18) * k), int((y0 + 7) * k)))
    d = ImageDraw.Draw(bg)
    d.text((w / 2 * k + k * 0.6, (y0 + 54) * k + k * 0.8), "Dictate", font=_font(11 * k), fill=(0, 0, 0, 140),
           anchor="mm")
    d.text((w / 2 * k, (y0 + 54) * k), "Dictate", font=_font(11 * k), fill=(255, 255, 255, 255), anchor="mm")
    img.paste(bg, (0, 0), mask)
    border = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=8 * k,
                                             outline=(255, 255, 255, 16), width=int(max(1.0, s) * SS))
    img = Image.alpha_composite(img, border)
    return img.resize((int(w * s), int(h * s)), Image.LANCZOS)


# --------------------------------------------------------------------------- the window
class WelcomeWindow:
    def __init__(self, root: tk.Tk, ctl: Controller, on_close: Callable[[], None] | None = None):
        self.root, self.ctl, self.on_close = root, ctl, on_close
        kit.pick_fonts(root)
        self.s = s = theme.ui_scale(root)
        self.closed = False
        self.hotkey = ctl.settings.get("hotkey", "ctrl+win")
        self.keys = kit.key_names(self.hotkey)
        from dictate.hotkey import ALIASES

        self.raw_keys = [ALIASES.get(k, k) for k in self.hotkey.lower().replace(" ", "").split("+") if k]
        self.keys_text = " + ".join(self.keys)
        self.toggle_mode = ctl.settings.get("mode") == "toggle"
        self.t0 = time.perf_counter()
        self.hooks: dict[str, Callable[[float], None]] = {}
        self.mouse = (0.0, 0.0)
        self.par = [0.0, 0.0]
        self._drag = None
        # tutorial state
        self.step = -1          # -1 intro, 0 getting ready, 1 press, 2 speak, 3 type, 4 finished
        self.phase = "idle"     # what the recorder is doing: idle | rec | writing
        self.result: str | None = None
        self.retry = False
        self.handsfree = False
        self.busy_step = False  # a step change is animating
        self._pressed = self._spoke = self._typing = self._typed_done = False
        self.body: Group | None = None

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.title("Welcome to Dictate")
        win.configure(bg=BG_BOTTOM)
        theme.set_window_icon(win)
        win.overrideredirect(True)
        cv = self.cv = tk.Canvas(win, width=int(W * s), height=int(H * s), highlightthickness=0, bd=0, bg=BG_BOTTOM)
        cv.s = s
        cv.pack()

        self._build_background()
        self._build_wordmark()
        self._build_tutorial()
        self._build_close()

        win.bind("<Escape>", lambda e: self.close())
        cv.bind("<Motion>", self._on_motion)
        cv.bind("<Leave>", lambda e: setattr(self, "mouse", (0.0, 0.0)))
        cv.bind("<ButtonPress-1>", self._drag_start)
        cv.bind("<B1-Motion>", self._drag_move)

        # the middle of the screen, then fade in
        left, top, right, bottom = theme.work_area(root)
        w, h = int(W * s), int(H * s)
        x, y = left + (right - left - w) // 2, top + max(0, (bottom - top - h) // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")
        self._alpha(0.0)
        theme.frameless(win, BORDER)
        win.deiconify()
        win.lift()
        win.focus_force()
        self.tween(400, self._alpha)
        self._tick()
        self._intro()

    # ------------------------------------------------------------------ timing
    def after(self, ms: float, fn: Callable[[], None]):
        def run():
            if not self.closed:
                fn()
        self.win.after(int(ms), run)

    def tween(self, ms: float, step: Callable[[float], None], done: Callable[[], None] | None = None,
              ease: Callable[[float], float] = ease_out, delay: float = 0):
        """Calls step(eased t) with t going 0..1 over ms, then done()."""
        def begin():
            start = time.perf_counter()

            def frame():
                if self.closed:
                    return
                t = min(1.0, (time.perf_counter() - start) * 1000 / ms) if ms > 0 else 1.0
                try:
                    step(ease(t))
                except tk.TclError:
                    return
                if t < 1.0:
                    self.win.after(15, frame)
                elif done:
                    done()
            frame()
        if delay:
            self.after(delay, begin)
        else:
            begin()

    def _alpha(self, a: float):
        try:
            self.win.attributes("-alpha", a)
        except tk.TclError:
            pass

    def _tick(self):
        """The ambient loop: particles, rings, parallax and every running hook (~33 fps)."""
        if self.closed:
            return
        t = time.perf_counter() - self.t0
        tx, ty = -6 * self.mouse[0], -6 * self.mouse[1]
        self.par[0] += (tx - self.par[0]) * 0.12
        self.par[1] += (ty - self.par[1]) * 0.12
        try:
            self._draw_rings(t)
            self._draw_particles(t)
            for fn in list(self.hooks.values()):
                fn(t)
        except tk.TclError:
            return
        self.win.after(30, self._tick)

    # ------------------------------------------------------------------ background
    def _build_background(self):
        s, cv = self.s, self.cv
        w, h = int(W * s), int(H * s)
        grad = Image.new("RGB", (1, h))
        for y in range(h):
            grad.putpixel((0, y), rgb(bg_at(y / s)))
        self._bg = ImageTk.PhotoImage(grad.resize((w, h)))
        cv.create_image(0, 0, image=self._bg, anchor="nw")
        # faint rings behind the centre, pulsing outward
        self.rings = []
        for i, (d, a) in enumerate(((210, 0.10), (330, 0.08), (460, 0.07), (600, 0.06))):
            ring = cv.create_oval(0, 0, 1, 1, outline=bg_at(H / 2), width=max(1, int(s)))
            self.rings.append((ring, d, a, i))
        # tiny pixel particles along the bottom: sound turning into text
        self.band_h = 98
        self.band = Image.new("RGB", (int((W + 32) * s), int(self.band_h * s)), rgb(BG_BOTTOM))
        self._band_photo = ImageTk.PhotoImage(self.band)
        self.band_id = cv.create_image(-16 * s, (H - self.band_h + 8) * s, image=self._band_photo, anchor="nw")
        rnd = random.Random(7)
        colours = [rgb(BLUE_DEEP), rgb(BLUE), rgb(BLUE_PALE)]
        self.particles = []
        for _ in range(170):
            yb = (rnd.random() ** 2.2) * 88  # height above the bottom: most of them low down
            self.particles.append({
                "x": rnd.random() * (W + 32), "y": yb, "size": rnd.choice((2, 2, 3)), "c": rnd.choice(colours),
                "a": (0.2 + rnd.random() * 0.4) * (1 - yb / 95) ** 0.8, "vx": rnd.choice((-1, 1)) * rnd.uniform(2, 8),
                "ph": rnd.random() * 6.3, "w": rnd.uniform(0.6, 1.8), "bob": rnd.uniform(0.5, 1.8)})
        self._last_t = 0.0

    def _draw_rings(self, t: float):
        s, cv = self.s, self.cv
        cx, cy = (W / 2 + self.par[0]) * s, (H / 2 + self.par[1]) * s
        behind = bg_at(H / 2)
        for ring, d, a, i in self.rings:
            u = ((t - i) % 4.0) / 4.0
            if u < 0.5:
                sc, op = 0.94 + 0.09 * (u / 0.5), 0.5 + 0.5 * (u / 0.5)
            else:
                sc, op = 1.03 + 0.05 * ((u - 0.5) / 0.5), 1.0 - 0.65 * ((u - 0.5) / 0.5)
            r = d / 2 * sc * s
            cv.coords(ring, cx - r, cy - r, cx + r, cy + r)
            cv.itemconfigure(ring, outline=mix(behind, BLUE, a * op))

    def _draw_particles(self, t: float):
        dt = min(0.1, t - self._last_t)
        self._last_t = t
        s, img = self.s, self.band
        bgc = rgb(BG_BOTTOM)
        img.paste(bgc, (0, 0, img.width, img.height))
        d = ImageDraw.Draw(img)
        span = W + 32
        for p in self.particles:
            p["x"] = (p["x"] + p["vx"] * dt) % span
            a = p["a"] * (0.55 + 0.45 * math.sin(t * p["w"] * 2 + p["ph"]))
            c = tuple(int(bgc[j] + (p["c"][j] - bgc[j]) * a) for j in range(3))
            x = p["x"] * s
            y = (self.band_h - 10 - p["y"] + math.sin(t * 0.8 + p["ph"]) * p["bob"]) * s
            z = p["size"] * s
            d.rectangle((x, y, x + z - 1, y + z - 1), fill=c)
        self._band_photo.paste(img)
        self.cv.coords(self.band_id, (-16 + self.par[0]) * s, (H - self.band_h + 8 + self.par[1] * 0.6) * s)

    # ------------------------------------------------------------------ close button, dragging, parallax
    def _build_close(self):
        s, cv = self.s, self.cv
        cx, cy, r = (W - 28) * s, 28 * s, 14 * s
        self.close_bg = cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=bg_at(28), outline="",
                                       tags=("btn", "close"))
        k = 5 * s
        self.close_x = [cv.create_line(cx - k, cy - k, cx + k, cy + k, fill=TEXT2, width=1.6 * s, capstyle="round",
                                       tags=("btn", "close")),
                        cv.create_line(cx - k, cy + k, cx + k, cy - k, fill=TEXT2, width=1.6 * s, capstyle="round",
                                       tags=("btn", "close"))]

        def hover(on: bool):
            cv.itemconfigure(self.close_bg, fill=mix(bg_at(28), "#FFFFFF", 0.08) if on else bg_at(28))
            for line in self.close_x:
                cv.itemconfigure(line, fill="#FFFFFF" if on else TEXT2)
            cv.configure(cursor="hand2" if on else "")
        cv.tag_bind("close", "<Enter>", lambda e: hover(True))
        cv.tag_bind("close", "<Leave>", lambda e: hover(False))
        cv.tag_bind("close", "<ButtonRelease-1>", lambda e: self.close())

    def _on_motion(self, e):
        s = self.s
        self.mouse = (max(-1.0, min(1.0, (e.x / s - W / 2) / (W / 2))), max(-1.0, min(1.0, (e.y / s - H / 2) / (H / 2))))

    def _drag_start(self, e):
        if "btn" in self.cv.gettags("current"):
            self._drag = None
            return
        self._drag = (e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y())

    def _drag_move(self, e):
        if self._drag:
            self.win.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    # ------------------------------------------------------------------ the wordmark intro
    def _build_wordmark(self):
        s, cv = self.s, self.cv
        self.sym_h = 38.0       # design px: the symbol's height in the big wordmark
        letter_px = 44.0
        word = "ictate"
        sym_full = glyph.symbol(int(self.sym_h / 0.86 * s * 2) + 4)
        sym2x = sym_full.crop(sym_full.getbbox())
        sym_h2 = int(self.sym_h * s * 2)
        sym_w2 = int(sym2x.width * sym_h2 / sym2x.height)
        self.sym_w = sym_w2 / (2 * s)
        font2 = _font(letter_px * s * 2, True)
        gap2 = 5 * s * 2
        asc2, desc2 = font2.getmetrics()
        total2 = sym_w2 + gap2 + font2.getlength(word)
        # one picture of the whole wordmark at 2x: [symbol]ictate, sharing a baseline
        pad2 = int(8 * s * 2)
        base2 = pad2 + max(sym_h2, asc2)
        comp = Image.new("RGBA", (int(total2) + 2 * pad2, base2 + desc2 + pad2), (0, 0, 0, 0))
        comp.alpha_composite(sym2x.resize((sym_w2, sym_h2), Image.LANCZOS), (pad2, base2 - sym_h2))
        ImageDraw.Draw(comp).text((pad2 + sym_w2 + gap2, base2), word, font=font2, fill=rgb(TEXT) + (255,), anchor="ls")
        self.comp2x, self.base2x, self.pad2x = comp, base2, pad2
        # where it sits in the middle (design px)
        total = total2 / (2 * s)
        self.word_x = W / 2 - total / 2
        self.baseline = H / 2 - 8 + self.sym_h / 2
        # intro pieces: the symbol (and its trail), the letters, the glow
        self.sym_img = sym2x.resize((max(1, int(self.sym_w * s)), int(self.sym_h * s)), Image.LANCZOS)
        self.glow = None
        self.trail = [Sprite(cv, with_alpha(self.sym_img, a), -200, 0, anchor="sw", alpha=0.0)
                      for a in (0.07, 0.16, 0.30)]
        self.sym_sprite = Sprite(cv, self.sym_img, -200, 0, anchor="sw", alpha=0.0)
        dimg = Image.new("RGBA", (int(sym_h2 * 1.5), sym_h2), (0, 0, 0, 0))
        ImageDraw.Draw(dimg).text((dimg.width / 2, dimg.height), "D", font=font2, fill=(255, 255, 255, 255), anchor="ms")
        bb = dimg.getbbox()
        dimg = dimg.crop((bb[0], 0, bb[2], dimg.height)) if bb else dimg
        self.d_img = dimg.resize((max(1, dimg.width // 2), int(self.sym_h * s)), Image.LANCZOS)
        font1 = _font(letter_px * s, True)
        a1, d1 = font1.getmetrics()
        self.letters = []
        for i, ch in enumerate(word):
            lx = self.word_x + (sym_w2 + gap2 + font2.getlength(word[:i])) / (2 * s)
            p1 = int(4 * s)
            im = Image.new("RGBA", (int(font1.getlength(ch)) + 2 * p1, a1 + d1 + 2 * p1), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((p1, p1 + a1), ch, font=font1, fill=rgb(TEXT) + (255,), anchor="ls")
            y0 = self.baseline * s - a1 - p1
            sp = Sprite(cv, im, lx * s - p1, y0, alpha=0.0)
            self.letters.append((sp, y0))
        # the soft blue glow, below the wordmark
        g2 = int(40 * s * 2)
        mask = Image.new("L", (comp.width + 2 * g2, comp.height + 2 * g2), 0)
        mask.paste(comp.getchannel("A"), (g2, g2))
        glow = Image.new("RGBA", mask.size, rgb(BLUE) + (0,))
        glow.putalpha(mask.filter(ImageFilter.GaussianBlur(14 * s * 2)).point(lambda v: min(255, int(v * 1.6))))
        glow = glow.resize((glow.width // 2, glow.height // 2), Image.LANCZOS)
        gx = self.word_x * s - pad2 / 2 - g2 / 2
        gy = self.baseline * s - base2 / 2 - g2 / 2
        self.glow = Sprite(cv, glow, gx, gy, alpha=0.0)
        cv.tag_lower(self.glow.id, self.trail[0].id)
        self.word_sprite: Sprite | None = None
        self.dock_k = 18.0 / self.sym_h
        self.corner: tuple[float, float] | None = None  # centre of the docked symbol (design px)

    def _place_symbol(self, x: float, img: Image.Image | None = None):
        """The symbol's bottom-left at (x, baseline), design px."""
        if img is not None:
            self.sym_sprite.set_image(img)
        self.cv.coords(self.sym_sprite.id, x * self.s, self.baseline * self.s)

    def _intro(self):
        s = self.s
        sym_x = self.word_x
        start_x = -self.sym_w - 10
        hist: list[float] = []

        # b. the symbol slides in from the left edge, with a faint trail
        def slide(t):
            x = start_x + (sym_x - start_x) * t
            hist.append(x)
            self.sym_sprite.set_alpha(min(1.0, t * 4))
            self._place_symbol(x)
            for i, tr in enumerate(reversed(self.trail)):
                j = len(hist) - 1 - (i + 1) * 2
                tr.set_alpha(0.0 if t > 0.97 else 1.0)
                self.cv.coords(tr.id, (hist[j] if j >= 0 else start_x) * s, self.baseline * s)

        def slide_done():
            for tr in self.trail:
                tr.set_alpha(0.0)
        self.tween(600 * SLOW, slide, slide_done, delay=300 * SLOW)

        # c. a flip on the vertical axis: symbol -> white "D" -> back to the symbol
        sym_wpx, hpx = self.sym_img.width, self.sym_img.height
        d_w = self.d_img.width
        centre = sym_x + self.sym_w / 2

        def flip(t):
            q = min(3.999, t * 4)
            part, u = int(q), q - int(q)
            scale = math.sin(u * math.pi / 2) if part in (1, 3) else math.cos(u * math.pi / 2)
            src, w0 = (self.d_img, d_w) if part in (1, 2) else (self.sym_img, sym_wpx)
            w = max(1, int(w0 * max(0.03, scale)))
            self._place_symbol(centre - w / (2 * s), src.resize((w, hpx), Image.BILINEAR))
        self.tween(500 * SLOW, flip, lambda: self._place_symbol(sym_x, self.sym_img), ease=linear,
                   delay=1000 * SLOW)

        # d. the letters appear one by one, rising a little
        for i, (sp, y0) in enumerate(self.letters):
            def letter(t, sp=sp, y0=y0):
                sp.set_alpha(t)
                self.cv.coords(sp.id, self.cv.coords(sp.id)[0], y0 + 6 * s * (1 - t))
            self.tween(220 * SLOW, letter, delay=(1600 + 70 * i) * SLOW)

        # e. one soft glow
        self.tween(400 * SLOW, lambda t: self.glow.set_alpha(0.9 * math.sin(t * math.pi)), ease=linear,
                   delay=2300 * SLOW)
        # f. then it glides to the top-left corner and rests there, small
        self.after(2900 * SLOW, self._dock)

    def _dock(self):
        s, comp = self.s, self.comp2x
        x0 = self.word_x - self.pad2x / (2 * s)
        y0 = self.baseline - self.base2x / (2 * s)
        k1 = self.dock_k
        tx = 16 - self.pad2x / (2 * s) * k1
        ty = 16 - (self.base2x / (2 * s) - self.sym_h) * k1
        self.word_sprite = Sprite(self.cv, comp.resize((comp.width // 2, comp.height // 2), Image.LANCZOS), x0 * s, y0 * s)
        for sp, _ in self.letters:
            sp.set_alpha(0.0)
        self.sym_sprite.set_alpha(0.0)
        self.glow.set_alpha(0.0)
        end_a = 0.8

        def glide(t):
            k = 1 + (k1 - 1) * t
            w, h = max(1, int(comp.width / 2 * k)), max(1, int(comp.height / 2 * k))
            self.word_sprite.set_image(with_alpha(comp.resize((w, h), Image.BILINEAR), 1 - (1 - end_a) * t))
            self.cv.coords(self.word_sprite.id, (x0 + (tx - x0) * t) * s, (y0 + (ty - y0) * t) * s)

        def docked():
            w, h = max(1, int(comp.width / 2 * k1)), max(1, int(comp.height / 2 * k1))
            self.word_sprite.set_image(with_alpha(comp.resize((w, h), Image.LANCZOS), end_a))
            self.corner = (16 + self.sym_w * k1 * 0.6, 16 + self.sym_h * k1 / 2)
        self.tween(600 * SLOW, glide, docked, ease=ease_in_out)
        self.after(600 * SLOW + 250, self._begin_tutorial)

    def _ripple(self, count: int = 1, gap_ms: int = 160, strength: float = 0.55):
        """Rings spreading from the corner symbol (while listening, and once at the end)."""
        if self.corner is None:
            return
        s, cv = self.s, self.cv
        cx, cy = self.corner
        behind = bg_at(cy)

        def one():
            ring = cv.create_oval(0, 0, 1, 1, outline=behind, width=max(1.0, 1.4 * s))

            def grow(t):
                r = (8 + 24 * t) * s
                cv.coords(ring, cx * s - r, cy * s - r, cx * s + r, cy * s + r)
                cv.itemconfigure(ring, outline=mix(behind, BLUE, strength * (1 - t)))
            self.tween(1000, grow, lambda: cv.delete(ring))
        for i in range(count):
            self.after(i * gap_ms, one)

    # ------------------------------------------------------------------ the tutorial frame
    def _build_tutorial(self):
        s, cv = self.s, self.cv
        self.head = Group(cv)
        self.title_id = self.head.text(cv.create_text(W / 2 * s, 112 * s, text="", font=kit.f(15, semi=True),
                                                      anchor="center"), TEXT)
        self.hint_id = self.head.text(cv.create_text(W / 2 * s, 137 * s, text="", font=kit.f(9.75), anchor="center",
                                                     width=480 * s, justify="center"), TEXT2)
        self.head.set(a=0.0)
        self.card_group = Group(cv)
        self.card_group.sprite(Sprite(cv, card_image(440, 170, s), (90 - 22) * s, (160 - 22) * s))
        self.card_group.set(a=0.0)
        self.prog = Group(cv)
        seg = (440 - 12) / 3
        self.segs = []
        for i, name in enumerate(("Press", "Speak", "Type")):
            x0 = 90 + i * (seg + 6)
            self.prog.text(cv.create_line((x0 + 2) * s, 352 * s, (x0 + seg - 2) * s, 352 * s, width=4 * s,
                                          capstyle="round"), BORDER)
            fill = cv.create_line(0, 0, 1, 1, width=4 * s, capstyle="round", fill=BLUE, state="hidden")
            shine = cv.create_line(0, 0, 1, 1, width=4 * s, capstyle="round", fill=BLUE, state="hidden")
            label = self.prog.text(cv.create_text((x0 + seg / 2) * s, 370 * s, text=name, font=kit.f(9),
                                                  anchor="center"), MUTED)
            tick = self.prog.text(cv.create_text(0, 370 * s, text="✓", font=("Segoe UI Symbol", 9, "bold"), anchor="e",
                                                 state="hidden"), GREEN)
            self.segs.append({"x0": x0, "w": seg, "fill": fill, "shine": shine, "label": label, "tick": tick, "v": 0.0})
        self.prog.set(a=0.0)

    def _seg_value(self, i: int, v: float):
        sg = self.segs[i]
        sg["v"] = v
        s, cv = self.s, self.cv
        if v <= 0.01:
            cv.itemconfigure(sg["fill"], state="hidden")
            return
        x0 = sg["x0"] + 2
        cv.coords(sg["fill"], x0 * s, 352 * s, (x0 + (sg["w"] - 4) * v) * s, 352 * s)
        cv.itemconfigure(sg["fill"], state="normal")

    def _seg_state(self, active: int):
        """Labels: done (green tick), active (white), upcoming (muted)."""
        cv, s = self.cv, self.s
        font = tkfont.Font(font=kit.f(9))
        for i, sg in enumerate(self.segs):
            done = i < active
            self.prog.recolour(sg["label"], TEXT if i == active else TEXT2 if done else MUTED)
            if done:
                lw = font.measure(cv.itemcget(sg["label"], "text"))
                cv.coords(sg["tick"], (sg["x0"] + sg["w"] / 2) * s - lw / 2 - 3 * s, 370 * s)
                cv.itemconfigure(sg["tick"], state="normal")
            else:
                cv.itemconfigure(sg["tick"], state="hidden")

    def _shimmer(self, t: float):
        """A soft light moving along the active segment."""
        cv, s = self.cv, self.s
        for i, sg in enumerate(self.segs):
            span = (sg["w"] - 4) * sg["v"]
            if i != self.step - 1 or span < 6:
                cv.itemconfigure(sg["shine"], state="hidden")
                continue
            x0 = sg["x0"] + 2
            c = x0 + span * ((t * 0.55) % 1.4)
            a, b = max(x0, c - 10), min(x0 + span, c + 10)
            if b - a < 2:
                cv.itemconfigure(sg["shine"], state="hidden")
                continue
            cv.coords(sg["shine"], a * s, 352 * s, b * s, 352 * s)
            cv.itemconfigure(sg["shine"], state="normal", fill=mix(BLUE, BLUE_PALE, 0.45))

    def _begin_tutorial(self):
        self.hooks["shimmer"] = self._shimmer
        for g, delay in ((self.card_group, 0), (self.prog, 120)):
            g.set(a=0.0, dy=8)
            self.tween(400, lambda t, g=g: g.set(a=t, dy=8 * (1 - t)), delay=delay)
        self._enter(1 if self._model()[0] == "ready" else 0, first=True)

    def _model(self) -> tuple[str, float]:
        try:
            return self.ctl.model_state() if self.ctl.model_state else ("ready", 1.0)
        except Exception:
            return "ready", 1.0

    # ------------------------------------------------------------------ steps
    def _enter(self, step: int, first: bool = False):
        """Change step: the old title, hint and card content slide left and fade, the new ones come in."""
        self.step = step
        old = self.body
        self.busy_step = True

        def build():
            if old is not None:
                old.delete()
            self.body = Group(self.cv)
            self.hooks.pop("step", None)
            getattr(self, f"_step{step}")()
            self.body.set(a=0.0, dx=24)
            self.head.set(a=0.0, dx=24)
            self.tween(280, lambda t: (self.body.set(a=t, dx=24 * (1 - t)), self.head.set(a=t, dx=24 * (1 - t))),
                       self._entered)

        if first or old is None:
            build()
            return
        self.tween(220, lambda t: (old.set(a=1 - t, dx=-24 * t), self.head.set(a=1 - t, dx=-24 * t)), build)

    def _entered(self):
        self.busy_step = False
        if self.step == 1 and self.phase in ("rec", "writing"):
            self._press_done()
        elif self.step == 2:
            self._speak_refresh()
        elif self.step == 3 and self.result is not None:
            self._type_out(self.result)
        elif self.step == 3 and self.phase == "idle":  # nothing was heard while this step came in
            self._enter(2)

    def _set_head(self, title: str, hint: str):
        self.cv.itemconfigure(self.title_id, text=title)
        self.cv.itemconfigure(self.hint_id, text=hint)
        self.head.set(a=self.head.a + 0.01)
        self.head.set(a=self.head.a - 0.01)

    def _tick_pop(self):
        """A small green tick pops in at the card's top-right."""
        s = self.s
        sp = self.body.sprite(Sprite(self.cv, tick_image(22, s, 0.6), 508 * s, 182 * s, anchor="center"))
        self.tween(380, lambda t: sp.set_image(tick_image(22, s, 0.6 + 0.4 * t)), ease=spring)

    # step 0: the speech model is still downloading or loading
    def _step0(self):
        s, cv, b = self.s, self.cv, self.body
        self._set_head("Getting Dictate ready", "The speech model downloads once. This can take a few minutes.")
        self._seg_state(-1)
        self.m_text = b.text(cv.create_text(W / 2 * s, 222 * s, text="Getting the speech model ready…",
                                            font=kit.f(10.5), anchor="center"), TEXT, CARD)
        b.text(cv.create_line(170 * s, 252 * s, 450 * s, 252 * s, width=6 * s, capstyle="round"), BORDER, CARD)
        self.m_fill = b.text(cv.create_line(170 * s, 252 * s, 172 * s, 252 * s, width=6 * s, capstyle="round"),
                             BLUE, CARD)
        self.m_pct = b.text(cv.create_text(W / 2 * s, 278 * s, text="", font=kit.f(9), anchor="center"), MUTED, CARD)
        self._model_poll()

    def _model_poll(self):
        if self.closed or self.step != 0:
            return
        state, frac = self._model()
        s, cv = self.s, self.cv
        if state == "ready":
            cv.coords(self.m_fill, 170 * s, 252 * s, 450 * s, 252 * s)
            cv.itemconfigure(self.m_pct, text="Ready")
            self.after(400, lambda: self._enter(1))
            return
        if state == "error":
            cv.itemconfigure(self.m_text, text="The speech model couldn't be loaded.")
            cv.itemconfigure(self.m_fill, state="hidden")
            cv.itemconfigure(self.m_pct, text="Check your internet connection, then restart Dictate.")
            return
        if state == "downloading":
            cv.itemconfigure(self.m_text, text="Getting the speech model ready…")
            cv.coords(self.m_fill, 170 * s, 252 * s, (170 + 280 * max(0.01, frac)) * s, 252 * s)
            cv.itemconfigure(self.m_pct, text=f"{int(frac * 100)}%")
        else:
            cv.itemconfigure(self.m_text, text="Loading the speech model…")
            cv.itemconfigure(self.m_pct, text="")
            u = (time.perf_counter() * 0.8) % 1.0
            a, b = 170 + 280 * max(0.0, u - 0.25), 170 + 280 * min(1.0, u + 0.05)
            cv.coords(self.m_fill, a * s, 252 * s, max(a + 2, b) * s, 252 * s)
        self.after(120 if state != "downloading" else 400, self._model_poll)

    # step 1: press
    def _step1(self):
        s, cv, b = self.s, self.cv, self.body
        try:  # from now on, what you dictate goes into the tutorial (before this, it types as usual)
            self.ctl.set_watch(self._event)
        except Exception:
            pass
        many = len(self.keys)
        if self.toggle_mode:
            self._set_head(f"Press {self.keys_text}", "Press the keys together once to start.")
        else:
            hint = {1: "Press and hold the key.", 2: "Press and hold both keys together."}.get(
                many, "Press and hold the keys together.")
            self._set_head(f"Hold {self.keys_text}", hint)
        self._seg_state(0)
        self.tween(500, lambda t: self._seg_value(0, 0.35 * t))
        self._pressed = False
        font = _font(18 * s, True)
        h = 58
        widths = [max(92.0, font.getlength(k) / s + (62 if k == "Win" else 44)) for k in self.keys]
        plus_w = 28.0
        total = sum(widths) + plus_w * (many - 1)
        if total > 400:
            f = 400 / total
            widths, plus_w, total = [w * f for w in widths], plus_w * f, 400
        x = W / 2 - total / 2
        self.caps = []
        for i, (name, w) in enumerate(zip(self.keys, widths)):
            img = keycap_image(name, w, h, s, win_logo=(name == "Win"))
            sp = b.sprite(Sprite(cv, img, (x - 4) * s, (243 - h / 2 - 3) * s))
            raw = self.raw_keys[i] if i < len(self.raw_keys) else name.lower()
            self.caps.append({"sp": sp, "name": name, "raw": raw, "w": w, "h": h, "lvl": -1, "p": 0.0, "tok": None})
            x += w
            if i < many - 1:
                b.text(cv.create_text((x + plus_w / 2) * s, 245 * s, text="+", font=kit.f(13), anchor="center"),
                       MUTED, CARD)
                x += plus_w
        cache: dict = {}

        def pulse(t):
            if self._pressed:
                return
            lvl = round((0.5 - 0.5 * math.cos(t * 2 * math.pi / 1.8)) * 8) / 8
            for c in self.caps:
                if c["lvl"] == lvl or c["p"] > 0.01 or c["tok"] is not None:
                    continue
                key = (c["name"], lvl)
                if key not in cache:
                    cache[key] = keycap_image(c["name"], c["w"], c["h"], s, ring=0.6 * lvl, win_logo=c["name"] == "Win")
                c["lvl"] = lvl
                c["sp"].set_image(cache[key])
        self.hooks["step"] = pulse

    def _cap_draw(self, c: dict, p: float):
        c["p"] = p
        key = (c["name"], round(p * 12) / 12)
        cache = self.__dict__.setdefault("_cap_cache", {})
        if key not in cache:
            q = key[1]
            cache[key] = keycap_image(c["name"], c["w"], c["h"], self.s, pressed=q, ring=0.9 * min(1.0, q),
                                      win_logo=c["name"] == "Win")
        c["lvl"] = -1
        c["sp"].set_image(cache[key])

    def _cap_to(self, c: dict, down: bool):
        """One key cap goes down (green) or comes back up, following the real key."""
        start, target = c["p"], 1.0 if down else 0.0
        if c.get("target") == target:
            return
        c["target"] = target
        tok = c["tok"] = object()

        def step(t):
            if c["tok"] is tok:
                self._cap_draw(c, start + (target - start) * t)

        def done():
            if c["tok"] is tok:
                c["tok"] = None
        self.tween(140 if down else 180, step, done, ease=spring if down else ease_out)

    def _key(self, name: str, down: bool):
        if self.step != 1 or self.busy_step or not getattr(self, "caps", None):
            return
        for c in self.caps:
            if c["raw"] == name:
                self._cap_to(c, down)

    def _press_done(self):
        if self.step != 1 or self._pressed or self.busy_step:
            return
        self._pressed = True
        self.hooks.pop("step", None)
        for c in self.caps:  # e.g. started from the tray: show every key pressed
            if c.get("target") != 1.0:
                self._cap_to(c, True)
        self._tick_pop()
        self.tween(300, lambda t: self._seg_value(0, 0.35 + 0.65 * t))
        self.after(500, lambda: self._enter(2))

    # step 2: speak
    def _step2(self):
        s, cv, b = self.s, self.cv, self.body
        self._spoke = False
        self._seg_state(1)
        self._seg_value(2, 0.0)
        self.tween(500, lambda t: self._seg_value(1, 0.3 * t))
        pw, ph = 156, 46
        px, py = W / 2 - pw / 2, 230 - ph / 2
        b.sprite(Sprite(cv, card_image(pw, ph, s, fill=PILL, border=BORDER, radius=ph / 2, shadow=False), px * s, py * s))
        self.dot = b.text(cv.create_oval(0, 0, 1, 1, outline=""), "#4B5263", PILL)
        self.dot_x = px + 26
        self.bars = []
        for i in range(7):
            x = px + 50 + i * 13
            self.bars.append(b.text(cv.create_line(x * s, 228 * s, x * s, 232 * s, width=4 * s, capstyle="round"),
                                    mix(BLUE, BLUE_PALE, i / 12), PILL))
        self.bar_h = [0.0] * 7
        self.listen_label = b.text(cv.create_text(W / 2 * s, 284 * s, text="", font=kit.f(9.5), anchor="center"),
                                   TEXT2, CARD)
        self._rip = -1
        self.hooks["step"] = self._wave
        self._speak_refresh()

    def _speak_refresh(self):
        if self.step != 2:
            return
        keys = self.keys_text
        if self.phase == "writing":
            self._speak_done()
            return
        if self.phase == "rec":
            if self.handsfree:
                hint = f"Hands-free is on. Speak, then press {keys} to finish."
            elif self.toggle_mode:
                hint = f"Speak naturally, then press {keys} again."
            else:
                hint = "Keep holding and speak naturally."
            self._set_head("Now say something", hint)
        else:
            what = "Press" if self.toggle_mode else "Hold"
            if self.retry:
                self._set_head("Let's try that again", f"Didn't catch that. {what} {keys} and speak.")
            else:
                self._set_head("Now say something", f"{what} {keys} and speak naturally.")

    def _wave(self, t: float):
        """The dot pulses and the bars follow the microphone while recording."""
        s, cv = self.s, self.cv
        listening = self.phase == "rec"
        lvl = 0.0
        if listening:
            try:
                from dictate.indicator import level_to_height

                lvl = level_to_height(self.ctl.level())
            except Exception:
                lvl = 0.0
        shape = (0.45, 0.7, 0.9, 1.0, 0.9, 0.7, 0.45)
        for i, item in enumerate(self.bars):
            jitter = 0.65 + 0.35 * math.sin(t * (7 + i * 1.7) + i * 1.3)
            target = lvl * shape[i] * jitter
            self.bar_h[i] += (target - self.bar_h[i]) * 0.35
            hh = 3 + 17 * self.bar_h[i]
            x = (self.dot_x + 24 + i * 13) * s
            cv.coords(item, x, (230 - hh / 2) * s, x, (230 + hh / 2) * s)
        pulse = 0.5 + 0.5 * math.sin(t * 4.2) if listening else 0.0
        r = (4 + 1.3 * pulse) * s
        cv.coords(self.dot, self.dot_x * s - r, 230 * s - r, self.dot_x * s + r, 230 * s + r)
        self.body.recolour(self.dot, BLUE if listening else "#4B5263")
        if listening:
            cv.itemconfigure(self.listen_label, text="Listening" + "." * (1 + int(t * 2.5) % 3))
            beat = int(t / 1.3)
            if beat != self._rip:
                self._rip = beat
                self._ripple(1, strength=0.45)
        elif not self._spoke:
            cv.itemconfigure(self.listen_label, text="Ready when you are")

    def _speak_done(self):
        if self.step != 2 or self.busy_step or self._spoke:
            return
        self._spoke = True
        self.cv.itemconfigure(self.listen_label, text="Got it")
        self._tick_pop()
        self.tween(300, lambda t: self._seg_value(1, 0.3 + 0.7 * t))
        self.after(600, lambda: self._enter(3) if self._spoke and self.step == 2 else None)

    # step 3: type
    def _step3(self):
        s, cv, b = self.s, self.cv, self.body
        self._typing = self._typed_done = False
        self._set_head("Watch it type", "Your words appear wherever your cursor is.")
        self._seg_state(2)
        self.tween(500, lambda t: self._seg_value(2, 0.3 * t))
        bw, bh = 392, 100
        bx, by = W / 2 - bw / 2, 238 - bh / 2
        b.sprite(Sprite(cv, card_image(bw, bh, s, fill=EDITOR, border=BORDER, radius=10, shadow=False), bx * s, by * s))
        self.ed_x, self.ed_y, self.ed_w = bx + 20, by + 28, bw - 44
        self.ed_font = tkfont.Font(font=kit.f(11))
        self.cursor = b.text(cv.create_rectangle(0, 0, 1, 1, outline=""), "#FFFFFF", EDITOR)
        self._cursor_at("")
        self.writing_label = b.text(cv.create_text(W / 2 * s, 307 * s, text="Writing…", font=kit.f(9),
                                                   anchor="center"), MUTED, CARD)

        def blink(t):
            on = self._typing or (t % 1.0) < 0.55
            cv.itemconfigure(self.cursor, state="normal" if on else "hidden")
        self.hooks["step"] = blink

    def _wrap(self, text: str) -> list[str]:
        """Up to three lines that fit the little editor (the rest becomes …)."""
        limit = self.ed_w * self.s
        lines, cur = [], ""
        for w in text.split():
            trial = f"{cur} {w}".strip()
            if self.ed_font.measure(trial) <= limit or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) > 3:
            lines = lines[:3]
            while lines[2] and self.ed_font.measure(lines[2] + "…") > limit:
                lines[2] = lines[2][:-1]
            lines[2] = lines[2].rstrip() + "…"
        return lines

    def _cursor_at(self, line: str, row: int = 0):
        s = self.s
        x = self.ed_x * s + self.ed_font.measure(line) + 2 * s
        y = (self.ed_y + row * 22) * s
        self.cv.coords(self.cursor, x, y - 9 * s, x + 2 * s, y + 10 * s)

    def _type_out(self, text: str):
        if self._typing or self._typed_done or self.step != 3:
            return
        self._typing = True
        s, cv = self.s, self.cv
        lines = self._wrap(text.strip())
        full = "\n".join(lines)
        cv.itemconfigure(self.writing_label, text="")
        items = [self.body.text(cv.create_text(self.ed_x * s, (self.ed_y + i * 22) * s, text="", font=kit.f(11),
                                               anchor="w"), TEXT, EDITOR) for i in range(len(lines))]
        pos = {"n": 0}
        rnd = random.Random()
        pace = min(1.0, 2600 / max(1, len(full) * 45))  # long text types faster (about 3 s at most)

        def next_char():
            if self.step != 3:
                return
            pos["n"] += 1
            shown = full[:pos["n"]].split("\n")
            for i, item in enumerate(items):
                cv.itemconfigure(item, text=shown[i] if i < len(shown) else "")
            self._cursor_at(shown[-1], len(shown) - 1)
            if pos["n"] < len(full):
                ch = full[pos["n"] - 1]
                self.after((rnd.uniform(26, 52) + (150 if ch in ".,!?" else 0)) * pace, next_char)
            else:
                self._typing = False
                self._typed_done = True
                self._tick_pop()
                self.tween(300, lambda t: self._seg_value(2, 0.3 + 0.7 * t))
                self.after(900, self._finish_screen)
        self.after(250, next_char)

    # ------------------------------------------------------------------ what the app tells us
    def _event(self, event: str, *args):
        if self.closed or self.step >= 4:
            return
        if event == "key":
            self._key(*args)
        elif event == "problem":  # e.g. no microphone, or dictation is paused
            if self.step in (1, 2) and args:
                step, before = self.step, self.cv.itemcget(self.hint_id, "text")
                if before != args[0]:
                    self._hint_before = before
                self.cv.itemconfigure(self.hint_id, text=args[0])
                self.head.recolour(self.hint_id, "#F59E0B")

                def restore():
                    if self.step == step and self.cv.itemcget(self.hint_id, "text") == args[0]:
                        self.cv.itemconfigure(self.hint_id, text=self._hint_before)
                    self.head.recolour(self.hint_id, TEXT2)
                self.after(4000, restore)
        elif event == "start":
            self.phase, self.handsfree, self.result = "rec", False, None
            if self.step == 1:
                self._press_done()
            elif self.step == 2:
                self._speak_refresh()
        elif event == "lock":
            self.handsfree = True
            if self.step == 2:
                self._speak_refresh()
        elif event == "writing":
            self.phase = "writing"
            if self.step == 2:
                self._speak_done()
        elif event == "nothing":
            self.phase, self.retry, self.result = "idle", True, None
            if self.step == 3 and not self._typing and not self._typed_done and not self.busy_step:
                self._enter(2)
            elif self.step == 2:
                self._spoke = False
                self._speak_refresh()
        elif event == "text":
            self.phase = "idle"
            self.result = (args[0] if args else "") or ""
            if self.step == 3 and not self.busy_step:
                self._type_out(self.result)

    # ------------------------------------------------------------------ finish
    def _finish_screen(self):
        if self.step == 4:
            return
        self.step = 4
        self._release_dictation()
        self.hooks.pop("step", None)
        self.hooks.pop("shimmer", None)
        old = [g for g in (self.body, self.card_group, self.prog) if g is not None]
        for sg in self.segs:
            self.prog.items.append(["c", sg["fill"], BLUE, None, "fill"])
            self.cv.itemconfigure(sg["shine"], state="hidden")
        self.tween(320, lambda t: [g.set(a=1 - t) for g in old + [self.head]],
                   lambda: [g.delete() for g in old])
        self._ripple(3, 170, 0.75)
        self.after(340, self._build_finish)

    def _build_finish(self):
        """The finish screen (from the design): tick, title, one line, two tiles, Done."""
        s, cv = self.s, self.cv
        cv.itemconfigure(self.title_id, text="")
        cv.itemconfigure(self.hint_id, text="")

        def reveal(g: Group, delay: float):
            g.set(a=0.0, dy=8)
            self.tween(420, lambda t: g.set(a=t, dy=8 * (1 - t)), delay=delay)

        # a. the success mark: pops in, then its check draws itself
        frames: dict = {}
        mark = Group(cv)
        tick = mark.sprite(Sprite(cv, big_tick_frame(s, 0.0, 56), W / 2 * s, 59 * s, anchor="center"))

        def draw_tick(t):
            q = round(t * 24) / 24
            if q not in frames:
                frames[q] = big_tick_frame(s, q, 56 * (0.8 + 0.2 * min(1.0, t * 2.5)))
            tick.set_image(frames[q])
        mark.set(a=0.0)
        self.tween(300, lambda t: mark.set(a=t), delay=60)
        self.tween(700, draw_tick, delay=60)
        # b, c. title and one line
        g = Group(cv)
        g.text(cv.create_text(W / 2 * s, 114 * s, text="You're all set.", font=kit.f(18, semi=True), anchor="center"),
               TEXT)
        reveal(g, 180)
        g = Group(cv)
        g.text(cv.create_text(W / 2 * s, 141 * s, text="Dictate is ready to use in any app.", font=kit.f(10.5),
                              anchor="center"), TEXT2)
        reveal(g, 280)
        # d. where to find Dictate
        g = Group(cv)
        g.text(cv.create_text(W / 2 * s, 175 * s, text="W H E R E   T O   F I N D   D I C T A T E",
                              font=kit.f(7, semi=True), anchor="center"), MUTED)
        reveal(g, 380)
        tiles = []
        for i, (x, pic, caption) in enumerate(((90, taskbar_image(s), "Find Dictate on the taskbar, under ^."),
                                               (318, desktop_image(s), "Or open it from your desktop."))):
            t = Group(cv)
            tag = f"tile{i}"
            t.sprite(Sprite(cv, card_image(212, 150, s), (x - 22) * s, (192 - 22) * s, tags=(tag,)))
            t.sprite(Sprite(cv, pic, (x + 12) * s, (205) * s, tags=(tag,)))
            t.text(cv.create_text((x + 106) * s, 322 * s, text=caption, font=kit.f(9), anchor="center",
                                  width=188 * s, justify="center", tags=(tag,)), TEXT2, CARD)
            reveal(t, 480 + 100 * i)
            tiles.append((t, tag))
        # the flyout opens upward from ^, then a ring pulses around the Dictate icon
        fx, fy, fw, fh = FLYOUT
        fly_img, (icx, icy) = flyout_image(s)
        t1 = tiles[0][0]
        fly = t1.sprite(Sprite(cv, fly_img, (90 + 12 + fx - 10) * s, (205 + fy - 10) * s, alpha=0.0, tags=("tile0",)))
        fly_x, fly_y = (90 + 12 + fx - 10), (205 + fy - 10)
        ring = cv.create_oval(0, 0, 1, 1, outline="#2B2D33", width=max(1.0, 1.5 * s), state="hidden", tags=("tile0",))
        ring_c = (fly_x + icx, fly_y + icy)
        opened = {"t": 0.0}

        def open_fly(t):
            opened["t"] = t
            sc = 0.9 + 0.1 * t
            fly.set_image(fly_img.resize((max(1, int(fly_img.width * sc)), max(1, int(fly_img.height * sc))),
                                         Image.BILINEAR))
            cx = (fly_x + (fw + 20) / 2) * s
            bottom = (fly_y + fh + 20) * s
            cv.coords(fly.id, cx - fly_img.width * sc / 2, bottom - fly_img.height * sc + 6 * s * (1 - t) + t1.dy * s)
            fly.set_alpha(t * t1.a)

        def opened_done():
            fly.set_image(fly_img)
            cv.coords(fly.id, fly_x * s, (fly_y + t1.dy) * s)
            fly.set_alpha(t1.a)
            self.hooks["ring"] = pulse
        self.tween(300, open_fly, opened_done, delay=780)
        t0 = time.perf_counter() + 1.08

        def pulse(t):
            u = ((time.perf_counter() - t0) % 2.0) / 2.0
            k = 0.88 + 0.30 * (0.5 - 0.5 * math.cos(u * 2 * math.pi))
            op = 0.9 - 0.65 * (0.5 - 0.5 * math.cos(u * 2 * math.pi))
            r = 13 * k * s
            x, y = ring_c[0] * s, (ring_c[1] + t1.dy) * s
            cv.coords(ring, x - r, y - r, x + r, y + r)
            cv.itemconfigure(ring, state="normal", outline=mix("#2B2D33", BLUE, op))
            cv.tag_raise(ring)

        # tiles lift 2 px on hover
        for t, tag in tiles:
            def lift(on: bool, t=t):
                self.tween(200, lambda u, start=t.dy, end=(-2.0 if on else 0.0): t.set(dy=start + (end - start) * u))
            cv.tag_bind(tag, "<Enter>", lambda e, f=lift: f(True))
            cv.tag_bind(tag, "<Leave>", lambda e, f=lift: f(False))
        # e. Done
        bw, bh, m, by = 128, 38, 16, 381
        normal, hover = button_image(bw, bh, s, False), button_image(bw, bh, s, True)
        btn = Group(cv)
        b_sp = btn.sprite(Sprite(cv, normal, (W / 2 - bw / 2 - m) * s, (by - bh / 2 - m) * s, tags=("btn", "done")))
        label = btn.text(cv.create_text(W / 2 * s, by * s, text="Done", font=kit.f(10.5, semi=True), anchor="center",
                                        tags=("btn", "done")), "#FFFFFF", BLUE)
        reveal(btn, 680)

        def over(on: bool):
            b_sp.set_image(hover if on else normal)
            btn.set(dy=-2 if on else 0)
            btn.recolour(label, "#FFFFFF", BLUE_HOVER if on else BLUE)
            cv.configure(cursor="hand2" if on else "")
        cv.tag_bind("done", "<Enter>", lambda e: over(True))
        cv.tag_bind("done", "<Leave>", lambda e: over(False))
        cv.tag_bind("done", "<ButtonRelease-1>", lambda e: self.close())
        self.win.bind("<Return>", lambda e: self.close())

    # ------------------------------------------------------------------ closing
    def _release_dictation(self):
        try:
            self.ctl.set_watch(None)
        except Exception:
            pass

    def finish(self):
        self.close()

    def close(self):
        if getattr(self, "_closing", False) or self.closed:
            return
        self._closing = True
        self._release_dictation()
        try:
            self.ctl.save({"welcome": False})
        except Exception as exc:
            print(f"[welcome] Could not save: {exc}")
        win = self.win
        self.hooks.clear()

        def gone():
            self.closed = True
            try:
                win.destroy()
            except tk.TclError:
                pass
            if self.on_close:
                self.on_close()
        try:
            a0 = float(win.attributes("-alpha"))
        except (tk.TclError, ValueError):
            a0 = 1.0
        self.tween(200, lambda t: self._alpha(a0 * (1 - t)), gone)


__all__ = ["WelcomeWindow", "AUTO_MIC"]
