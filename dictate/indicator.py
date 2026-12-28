"""The floating status pill. It sits at the bottom centre of the screen the mouse is on,
just above the taskbar, and follows the app's design (dark mode):

  listening   pulsing red dot, live waveform, timer
  handsfree   Cancel (x) button, live waveform, Finish (check) button, with tooltips
  writing     a narrow pill with three glowing dots while speech becomes text, then it fades out
  nospeech    the waveform goes flat and dims, then the pill fades out (nothing is typed)
  notice      microphone icon with an amber slash, e.g. "No microphone detected"
  note        the Dictate glyph and a short message, e.g. "Microphone: Rockerz 550"
  error       a red mark and a short message

It never takes the keyboard focus. Clicks pass through it, except on the hands-free
buttons. On Windows it is drawn with smooth edges and a soft shadow (a per-pixel-alpha
"layered" window); if that fails, or pill_effects = false, a simpler version is used.
All methods must be called on the Tk main thread.
"""
from __future__ import annotations

import math
import sys
import time
import tkinter as tk
from collections import OrderedDict
from typing import Callable

from dictate.ui import theme
from dictate.ui.glyph import glyph

IS_WIN = sys.platform == "win32"
BASE_W, H = 220, 44         # pill size in points (multiplied by the Windows scale factor)
WRITING_W = 120
DOT_W = 22                  # hands-free entry/exit: the pill grows from / shrinks into a dot
MAX_W = 460
PAD = 18                    # room around the pill for its shadow
TIP_H = 34                  # room above the pill for the button tooltips
BARS = 10
FRAME_MS = 16
SS = 3                      # supersampling for smooth edges
BAR_ALPHA = (0.45, 0.68, 0.90, 1.0, 0.95, 1.0, 0.92, 0.85, 0.65, 0.45)
SWAY = ((1.00, 5.6), (0.86, 4.0), (1.15, 1.1), (0.82, 5.7), (1.05, 2.1),
        (0.92, 0.7), (1.18, 3.5), (0.88, 2.1), (1.08, 4.9), (0.95, 3.0))  # (seconds, phase)

# Colours from the design.
SURFACE = (26, 28, 34, 236)
BORDER = (255, 255, 255, 28)
HIGHLIGHT = (255, 255, 255, 20)
TEXT = (245, 245, 247)
RED = (239, 68, 68)
AMBER = (245, 158, 11)
CONFIRM_BG = (245, 245, 247)
CONFIRM_FG = (17, 19, 24)

APPEAR = 0.28        # seconds
MORPH = 0.32         # listening -> writing
FADE = 0.26
HF_ENTRY = 0.26
CANCEL_EXIT = 0.26
CONFIRM_PULSE = 0.22
NOSPEECH = 1.5       # dim, then fade
NOTICE = 3.6


def level_to_height(rms: float) -> float:
    """Microphone loudness (RMS) -> 0..1. Quiet room ~0, normal speech ~0.6-1."""
    if rms <= 0:
        return 0.0
    db = 20 * math.log10(max(rms, 1e-6))
    return max(0.0, min(1.0, (db + 58) / 38))  # -58 dB -> 0, -20 dB -> 1


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def ease_out(x: float) -> float:
    """Close to the design's cubic-bezier(0.22, 1, 0.36, 1)."""
    x = clamp(x)
    return 1 - (1 - x) ** 4


def ease_in_out(x: float) -> float:
    x = clamp(x)
    return 0.5 - 0.5 * math.cos(math.pi * x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def phase(t0: float, now: float, length: float, delay: float = 0.0) -> float:
    """0..1 progress of an animation that started at t0 (+delay) and lasts `length` seconds."""
    return clamp((now - t0 - delay) / length) if length > 0 else 1.0


class Look:
    """Everything that decides how one frame looks."""

    def __init__(self, **kw):
        self.kind = "listening"
        self.w, self.h = float(BASE_W), float(H)
        self.opacity, self.dy, self.scale, self.dx = 1.0, 0.0, 1.0, 0.0
        self.meta = 1.0          # red dot + timer (listening)
        self.wave = 1.0          # waveform alpha
        self.wave_sx, self.wave_sy = 1.0, 1.0
        self.flat = 0.0          # 0 = live waveform, 1 = flat line (no speech)
        self.dim = 1.0           # waveform brightness for the no-speech fade
        self.dots = 0.0          # writing dots alpha
        self.dots_scale = 1.0
        self.shimmer = 0.0       # alpha of the light sweep
        self.cancel_btn = 0.0    # hands-free buttons: alpha
        self.cancel_dx, self.cancel_sc, self.cancel_rot, self.cancel_hover, self.cancel_down = 0.0, 1.0, 0.0, 0.0, 0.0
        self.confirm_btn = 0.0
        self.confirm_dx, self.confirm_sc, self.confirm_hover, self.confirm_down = 0.0, 1.0, 0.0, 0.0
        self.confirm_glow = 0.0
        self.tip, self.tip_alpha, self.tip_x = "", 0.0, 0.0
        self.text, self.text_alpha, self.text_dx = "", 1.0, 0.0
        self.slash = 1.0         # notice: how much of the amber slash is drawn
        self.glow = 0.0          # notice: amber glow
        self.elapsed = 0.0
        self.__dict__.update(kw)


class PillRenderer:
    """Draws one frame of the pill as an RGBA Pillow image (shadow included)."""

    def __init__(self, pal: theme.Palette, scale: float, shadow: bool = True):
        self.pal, self.scale, self.shadow = pal, scale, shadow
        self._bg_cache: OrderedDict = OrderedDict()
        self._glyph_cache: dict = {}

    def text_width(self, text: str, size: float = 12.5, weight: str = "regular") -> float:
        return theme.pil_font(size * self.scale * SS, weight).getlength(text) / (self.scale * SS)

    def width_for(self, kind: str, text: str) -> float:
        if kind in ("listening", "handsfree", "nospeech"):
            return BASE_W
        if kind == "writing":
            return WRITING_W
        icon = 16 + 9
        need = self.text_width(text, 12.5) + icon + 2 * 18 + 4
        return float(max(BASE_W, min(MAX_W, need)))

    # -- pieces --------------------------------------------------------------------------
    def _background(self, w: int, h: int):
        """Pill shape + border + top highlight + soft shadow, cached per size."""
        from PIL import Image, ImageDraw, ImageFilter

        key = (w, h)
        if key in self._bg_cache:
            self._bg_cache.move_to_end(key)
            return self._bg_cache[key]
        s = self.scale
        W, Hh, pad = max(1, int(w * s)), max(1, int(h * s)), int(PAD * s)
        full = (W + 2 * pad, Hh + 2 * pad)
        img = Image.new("RGBA", full, (0, 0, 0, 0))
        if self.shadow:
            sh = Image.new("L", full, 0)
            d = ImageDraw.Draw(sh)
            d.rounded_rectangle((pad + 2 * s, pad + 8 * s, pad + W - 2 * s, pad + Hh + 6 * s),
                                radius=Hh / 2, fill=int(self.pal.shadow * 0.9))
            sh = sh.filter(ImageFilter.GaussianBlur(9 * s))
            sh2 = Image.new("L", full, 0)
            ImageDraw.Draw(sh2).rounded_rectangle((pad + 1 * s, pad + 3 * s, pad + W - 1 * s, pad + Hh + 2 * s),
                                                  radius=Hh / 2, fill=int(self.pal.shadow * 0.7))
            sh2 = sh2.filter(ImageFilter.GaussianBlur(3 * s))
            from PIL import ImageChops

            img.putalpha(ImageChops.lighter(sh, sh2))
        big = Image.new("RGBA", (W * SS, Hh * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        r = Hh * SS / 2
        d.rounded_rectangle((0, 0, W * SS - 1, Hh * SS - 1), radius=r, fill=SURFACE, outline=BORDER,
                            width=max(1, int(SS * s)))
        # inset top highlight (inset 0 1px 0 rgba(255,255,255,0.08))
        if Hh * SS > 4 * SS:
            hl = Image.new("RGBA", big.size, (0, 0, 0, 0))
            hd = ImageDraw.Draw(hl)
            bw = max(1, int(SS * s))
            hd.rounded_rectangle((bw, bw, W * SS - 1 - bw, Hh * SS - 1 - bw), radius=r - bw, outline=HIGHLIGHT,
                                 width=bw)
            mask = Image.new("L", big.size, 0)
            ImageDraw.Draw(mask).rectangle((0, 0, W * SS, Hh * SS * 0.45), fill=255)
            big.alpha_composite(Image.composite(hl, Image.new("RGBA", big.size, (0, 0, 0, 0)), mask))
        pill = big.resize((W, Hh), Image.LANCZOS)
        img.alpha_composite(pill, (pad, pad))
        mask = pill.getchannel("A")
        self._bg_cache[key] = (img, pad, mask)
        if len(self._bg_cache) > 48:
            self._bg_cache.popitem(last=False)
        return img, pad, mask

    def _glyph(self, size: int, colour):
        key = (size, colour)
        if key not in self._glyph_cache:
            self._glyph_cache[key] = glyph(size, colour)
        return self._glyph_cache[key]

    # -- one frame -------------------------------------------------------------------------
    def render(self, look: Look, t: float, bars: list[float]):
        """Returns (pill image with shadow, pad in pixels)."""
        from PIL import Image, ImageDraw

        s = self.scale
        w, h = max(DOT_W * 0.5, look.w), max(DOT_W * 0.5, look.h)
        wi, hi = int(round(w)), int(round(h))
        bg, pad, mask = self._background(wi, hi)
        W, Hh = max(1, int(wi * s)), max(1, int(hi * s))
        layer = Image.new("RGBA", (W * SS, Hh * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        k = s * SS                      # pixels (supersampled) per point
        cy = Hh * SS / 2
        cx = W * SS / 2

        def col(c, a=1.0):
            return tuple(c[:3]) + (int(255 * clamp(a)),)

        def circle(x, y, r, fill):
            d.ellipse((x - r, y - r, x + r, y + r), fill=fill)

        def soft_glow(x, y, r, c, a):
            """A radial glow: a few rings of falling alpha."""
            for i in range(6, 0, -1):
                rr = r * i / 6
                circle(x, y, rr, col(c, a * (1 - i / 7) * 0.5))

        def waveform(x0, x1, alpha, sx, sy):
            if alpha <= 0.01:
                return
            gap, bw = 2.5 * k * sx, 2 * k * sx
            span = BARS * bw + (BARS - 1) * gap
            bx = x0 + (x1 - x0 - span) / 2
            for i in range(BARS):
                # each bar also sways on its own rhythm (as in the design), scaled by your voice
                sway = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(2 * math.pi * t / SWAY[i][0] + SWAY[i][1]))
                live = 0.24 + 0.71 * bars[i] * sway
                flat = 0.14
                frac = lerp(live, flat, look.flat)
                bh = max(bw, 15 * k * frac * sy)
                x = bx + i * (bw + gap)
                a = BAR_ALPHA[i] * 0.88 * alpha * look.dim
                d.rounded_rectangle((x, cy - bh / 2, x + bw, cy + bh / 2), radius=bw / 2, fill=col(TEXT, a))

        def writing_dots(alpha, sc):
            if alpha <= 0.01:
                return
            for i in range(3):
                p = ((t - i * 0.18) % 1.2) / 1.2
                wave = 0.5 - 0.5 * math.cos(2 * math.pi * clamp(p / 0.9))  # peak near 45 %
                dsc = lerp(0.72, 1.15, wave) * sc
                a = lerp(0.38, 1.0, wave) * alpha
                x = cx + (i - 1) * 13 * k * sc
                soft_glow(x, cy, 3 * k * dsc * 2.6, TEXT, a * lerp(0.25, 0.75, wave))
                circle(x, cy, 3 * k * dsc, col(TEXT, 0.92 * a))

        if look.kind in ("listening", "nospeech", "writing", "handsfree"):
            if look.kind != "handsfree":
                # red dot with its pulsing ring, and the timer
                if look.meta > 0.01:
                    x0 = 15 * k + 7 * k
                    p = (t % 1.7) / 1.7
                    ring = 0.5 - 0.5 * math.cos(2 * math.pi * p)          # 0 -> 1 -> 0
                    rr = 7 * k * lerp(0.75, 1.3, ring) * look.meta
                    circle(x0, cy, rr, col(RED, 0.35 * lerp(0.75, 0.15, ring) * look.meta))
                    soft_glow(x0, cy, 8 * k, RED, 0.55 * look.meta)
                    circle(x0, cy, 3.5 * k * lerp(0.75, 1, look.meta), col(RED, look.meta))
                    f = theme.pil_font(12 * k, "regular")
                    mins = f"{int(look.elapsed) // 60}:{int(look.elapsed) % 60:02d}"
                    d.text((W * SS - 15 * k, cy), mins, font=f, fill=col(TEXT, 0.72 * look.meta), anchor="rm")
                waveform(15 * k + 14 * k + 8 * k, W * SS - 15 * k - 30 * k - 8 * k, look.wave, look.wave_sx,
                         look.wave_sy)
            else:
                waveform(9 * k + 26 * k + 8 * k, W * SS - 9 * k - 26 * k - 8 * k, look.wave, look.wave_sx,
                         look.wave_sy)
                self._buttons(layer, d, look, k, W, cy, t)
            writing_dots(look.dots, look.dots_scale)
        elif look.kind == "notice":
            self._notice(layer, d, look, k, W, cy, t)
        else:  # note / error
            f = theme.pil_font(12.5 * k, "regular")
            label = look.text
            max_text = W * SS - (36 + 25) * k
            if f.getlength(label) > max_text:
                while label and f.getlength(label + "…") > max_text:
                    label = label[:-1]
                label = label.rstrip() + "…"
            tw = f.getlength(label)
            total = 16 * k + 9 * k + tw
            x = (W * SS - total) / 2
            ix = x + 8 * k
            if look.kind == "error":
                circle(ix, cy, 8.5 * k, col(RED, 0.18))
                d.rounded_rectangle((ix - 0.8 * k, cy - 4.2 * k, ix + 0.8 * k, cy + 1.0 * k), radius=0.8 * k,
                                    fill=col(RED))
                circle(ix, cy + 3.3 * k, 0.95 * k, col(RED))
            else:
                gsize = int(17 * k)
                gl = self._glyph(gsize, col(TEXT, 0.86))
                layer.alpha_composite(gl, (int(ix - gsize / 2), int(cy - gsize / 2)))
            d.text((x + 25 * k, cy), label, font=f, fill=col(TEXT, 0.92), anchor="lm")

        if look.shimmer > 0.01:
            self._shimmer(layer, look, t, W, Hh)

        small = layer.resize((W, Hh), Image.LANCZOS)
        # keep everything inside the pill's rounded shape
        from PIL import ImageChops

        small.putalpha(ImageChops.multiply(small.getchannel("A"), mask))
        frame = bg.copy()
        frame.alpha_composite(small, (pad, pad))
        return frame, pad

    def _shimmer(self, layer, look: Look, t: float, W: int, Hh: int):
        from PIL import Image, ImageDraw

        period = 2.0
        p = ((t % period) / period) / 0.65
        if p > 1:
            return
        x_pos = lerp(-1.2, 1.2, ease_in_out(p)) * W * SS
        band = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        width = W * SS * 0.6
        steps = 14
        for i in range(steps):
            u = i / (steps - 1)
            a = math.sin(math.pi * u) ** 2 * (0.14 if 0.4 < u < 0.6 else 0.09)
            x = x_pos + (u - 0.5) * width
            skew = Hh * SS * 0.27  # 105deg gradient: a slight slant
            bd.polygon([(x - skew, 0), (x + width / steps - skew, 0), (x + width / steps + skew, Hh * SS),
                        (x + skew, Hh * SS)], fill=(255, 255, 255, int(255 * a * look.shimmer)))
        layer.alpha_composite(band)

    def _buttons(self, layer, d, look: Look, k: float, W: int, cy: float, t: float):
        def col(c, a=1.0):
            return tuple(c[:3]) + (int(255 * clamp(a)),)

        r = 13 * k
        # Cancel (x), dark grey
        if look.cancel_btn > 0.01:
            x = 9 * k + r + look.cancel_dx * k
            sc = look.cancel_sc * (1 + 0.08 * look.cancel_hover) * (1 - 0.08 * look.cancel_down)
            bg_a = lerp(0.11, 0.20, look.cancel_hover) * look.cancel_btn
            rr = r * sc
            d.ellipse((x - rr, cy - rr, x + rr, cy + rr), fill=col(TEXT, bg_a), outline=col(TEXT, 0.07 * look.cancel_btn),
                      width=max(1, int(k)))
            ang = math.radians(look.cancel_rot)
            arm = 3.4 * k * sc
            fg = col(TEXT, lerp(0.84, 1.0, look.cancel_hover) * look.cancel_btn)
            for base in (45, 135):
                a = math.radians(base) + ang
                dx, dy = math.cos(a) * arm, math.sin(a) * arm
                d.line(((x - dx, cy - dy), (x + dx, cy + dy)), fill=fg, width=max(1, int(1.6 * k * sc)))
                for px, py in ((x - dx, cy - dy), (x + dx, cy + dy)):
                    cr = 0.8 * k * sc
                    d.ellipse((px - cr, py - cr, px + cr, py + cr), fill=fg)
        # Finish (check), white with a breathing glow
        if look.confirm_btn > 0.01:
            x = W * SS - 9 * k - r + look.confirm_dx * k
            sc = look.confirm_sc * (1 + 0.08 * look.confirm_hover) * (1 - 0.08 * look.confirm_down)
            rr = r * sc
            glow = clamp(look.confirm_glow + 0.25 * look.confirm_hover)
            for i in range(5, 0, -1):
                gr = rr + i * 1.6 * k * (0.6 + glow)
                d.ellipse((x - gr, cy - gr, x + gr, cy + gr),
                          fill=col(TEXT, 0.06 * glow * (1 - i / 6) * look.confirm_btn * 2))
            d.ellipse((x - rr, cy - rr, x + rr, cy + rr),
                      fill=col(CONFIRM_BG if not look.confirm_hover else (255, 255, 255), look.confirm_btn))
            pts = [(-3.7, 0.3), (-1.1, 2.8), (3.7, -2.5)]
            pts = [(x + px * k * sc, cy + py * k * sc) for px, py in pts]
            d.line(pts, fill=col(CONFIRM_FG, look.confirm_btn), width=max(1, int(1.75 * k * sc)), joint="curve")
            for px, py in (pts[0], pts[-1]):
                cr = 0.85 * k * sc
                d.ellipse((px - cr, py - cr, px + cr, py + cr), fill=col(CONFIRM_FG, look.confirm_btn))

    def _notice(self, layer, d, look: Look, k: float, W: int, cy: float, t: float):
        def col(c, a=1.0):
            return tuple(c[:3]) + (int(255 * clamp(a)),)

        f = theme.pil_font(12.5 * k, "regular")
        tw = f.getlength(look.text)
        total = 16 * k + 9 * k + tw
        x = (W * SS - total) / 2
        ix, iy = x + 8 * k, cy
        if look.glow > 0.01:
            for i in range(8, 0, -1):
                rr = (8 + 4) * k * (0.75 + 0.5 * look.glow) * i / 8
                d.ellipse((ix - rr, iy - rr, ix + rr, iy + rr), fill=col(AMBER, 0.45 * look.glow * (1 - i / 9) * 0.45))
        # the microphone, drawn on the 16-unit grid of the design's SVG
        u = k
        ox, oy = ix - 8 * u, iy - 8 * u
        fg = col(TEXT, 0.88)
        lw = max(1, int(1.35 * u))

        def P(px, py):
            return ox + px * u, oy + py * u

        d.rounded_rectangle((*P(6, 2.2), *P(10, 8.8)), radius=2 * u, outline=fg, width=lw)
        d.arc((*P(4.2, 3.7), *P(11.8, 11.3)), start=0, end=180, fill=fg, width=lw)
        d.line((P(8, 11.3), P(8, 13.6)), fill=fg, width=lw)
        d.line((P(5.8, 13.6), P(10.2, 13.6)), fill=fg, width=lw)
        # the slash: drawn from bottom-left to top-right as look.slash goes 0 -> 1
        if look.slash > 0.01:
            a, b = P(2.8, 13.2), P(13.2, 2.8)
            e = (lerp(a[0], b[0], look.slash), lerp(a[1], b[1], look.slash))
            d.line((a, e), fill=SURFACE[:3] + (240,), width=max(1, int(2.8 * u)))
            d.line((a, e), fill=col(AMBER), width=max(1, int(1.55 * u)))
            for px, py in (a, e):
                cr = 0.78 * u
                d.ellipse((px - cr, py - cr, px + cr, py + cr), fill=col(AMBER))
        d.text((x + 25 * k + look.text_dx * k, cy), look.text, font=f, fill=col(TEXT, 0.92 * look.text_alpha),
               anchor="lm")

    def tooltip(self, text: str):
        """A small tooltip image (RGBA) and its size in pixels."""
        from PIL import Image, ImageDraw

        s = self.scale
        f = theme.pil_font(11 * s * SS, "semibold")
        tw = f.getlength(text)
        W, Hh = int(tw + 16 * s * SS), int(22 * s * SS)
        big = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        d.rounded_rectangle((0, 0, W - 1, Hh - 1), radius=6 * s * SS, fill=(18, 20, 26, 240),
                            outline=(255, 255, 255, 31), width=max(1, int(s * SS)))
        d.text((W / 2, Hh / 2), text, font=f, fill=TEXT + (240,), anchor="mm")
        return big.resize((W // SS, Hh // SS), Image.LANCZOS)


class _LayeredWindow:
    """Windows only: shows an RGBA image with real per-pixel transparency, never takes focus,
    and lets clicks pass through (except while the hands-free buttons are shown)."""

    def __init__(self, win: tk.Toplevel):
        import ctypes
        from ctypes import wintypes

        self.ct, self.wt = ctypes, wintypes
        u, g = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32")  # private copies
        self.u, self.g = u, g
        win.deiconify()
        win.update_idletasks()
        self.hwnd = theme.hwnd_of(win)
        u.GetWindowLongW.restype = ctypes.c_long
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        style = u.GetWindowLongW(self.hwnd, -20)
        style |= 0x08000000 | 0x00000080 | 0x00000008 | 0x00080000 | 0x00000020
        #        NOACTIVATE   TOOLWINDOW   TOPMOST      LAYERED      TRANSPARENT (click-through)
        u.SetWindowLongW(self.hwnd, -20, style)
        u.ShowWindow(self.hwnd, 0)

        class BLEND(ctypes.Structure):
            _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                        ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]

        class BIH(ctypes.Structure):
            _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                        ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                        ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

        self.BLEND, self.BIH = BLEND, BIH
        vp = ctypes.c_void_p
        u.GetDC.restype = vp
        u.GetDC.argtypes = [vp]
        u.ReleaseDC.argtypes = [vp, vp]
        g.CreateCompatibleDC.restype = vp
        g.CreateCompatibleDC.argtypes = [vp]
        g.CreateDIBSection.restype = vp
        g.CreateDIBSection.argtypes = [vp, ctypes.POINTER(BIH), ctypes.c_uint, ctypes.POINTER(vp), vp, wintypes.DWORD]
        g.SelectObject.restype = vp
        g.SelectObject.argtypes = [vp, vp]
        g.DeleteObject.argtypes = [vp]
        g.DeleteDC.argtypes = [vp]
        u.UpdateLayeredWindow.argtypes = [vp, vp, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
                                          vp, ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
                                          ctypes.POINTER(BLEND), wintypes.DWORD]
        u.UpdateLayeredWindow.restype = wintypes.BOOL
        self.visible = False

    def update(self, img, x: int, y: int) -> None:
        import numpy as np

        ct, wt, u, g = self.ct, self.wt, self.u, self.g
        w, h = img.size
        a = np.asarray(img, dtype=np.uint16)
        alpha = a[:, :, 3:4]
        bgra = np.empty((h, w, 4), dtype=np.uint8)
        bgra[:, :, 0:3] = ((a[:, :, 2::-1] * alpha + 127) // 255).astype(np.uint8)  # premultiplied BGR
        bgra[:, :, 3] = a[:, :, 3]
        data = bgra.tobytes()
        screen = u.GetDC(None)
        mem = g.CreateCompatibleDC(screen)
        bih = self.BIH(ct.sizeof(self.BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ct.c_void_p()
        bmp = g.CreateDIBSection(screen, ct.byref(bih), 0, ct.byref(bits), None, 0)
        try:
            ct.memmove(bits, data, len(data))
            old = g.SelectObject(mem, bmp)
            blend = self.BLEND(0, 0, 255, 1)  # AC_SRC_OVER, use per-pixel alpha
            ok = u.UpdateLayeredWindow(self.hwnd, screen, ct.byref(wt.POINT(x, y)), ct.byref(wt.SIZE(w, h)),
                                       mem, ct.byref(wt.POINT(0, 0)), 0, ct.byref(blend), 2)  # ULW_ALPHA
            g.SelectObject(mem, old)
            if not ok:
                raise OSError(f"UpdateLayeredWindow failed ({ct.get_last_error()})")
        finally:
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, screen)
        if not self.visible:
            theme.show_no_activate(self.hwnd)
            self.visible = True

    def hide(self) -> None:
        self.u.ShowWindow(self.hwnd, 0)
        self.visible = False

    def set_clickable(self, on: bool) -> None:
        """Clickable: the pill catches clicks (without taking the focus). Otherwise they pass through."""
        style = self.u.GetWindowLongW(self.hwnd, -20)
        style = (style & ~0x00000020) if on else (style | 0x00000020)  # WS_EX_TRANSPARENT
        self.u.SetWindowLongW(self.hwnd, -20, style)


class _SimpleWindow:
    """Fallback: a Tk window showing the image; on Windows a key colour gives round ends."""

    KEY = "#ff00fe"

    def __init__(self, win: tk.Toplevel, pal: theme.Palette):
        from PIL import ImageTk  # noqa: F401  (fail early if missing)

        self.win, self.pal = win, pal
        self.key = self.KEY if IS_WIN else pal.window
        win.configure(bg=self.key)
        if IS_WIN:
            win.attributes("-transparentcolor", self.KEY)
        self.label = tk.Label(win, bd=0, bg=self.key, highlightthickness=0)
        self.label.pack()
        self._photo = None
        self.hwnd = None
        if IS_WIN:
            try:
                import ctypes

                win.deiconify()
                win.update_idletasks()
                self.hwnd = theme.hwnd_of(win)
                u = ctypes.windll.user32
                style = u.GetWindowLongW(self.hwnd, -20) | 0x08000000 | 0x00000080 | 0x00000008 | 0x00000020
                u.SetWindowLongW(self.hwnd, -20, style)
                u.ShowWindow(self.hwnd, 0)
            except Exception as exc:
                print(f"[indicator] {exc}")
        self.visible = False

    def update(self, img, x: int, y: int) -> None:
        from PIL import Image, ImageTk

        # No real transparency here: put the pill on a solid colour, drop faint pixels.
        base = Image.new("RGBA", img.size, theme.rgb(self.pal.window) + (255,))
        solid = Image.alpha_composite(base, img)
        if IS_WIN:
            alpha = img.getchannel("A").point(lambda v: 255 if v >= 200 else 0)
            keyed = Image.new("RGBA", img.size, theme.rgb(self.KEY) + (255,))
            keyed.paste(solid, (0, 0), alpha)
            solid = keyed
        self._photo = ImageTk.PhotoImage(solid.convert("RGB"))
        self.label.configure(image=self._photo)
        self.win.geometry(f"{img.width}x{img.height}+{x}+{y}")
        if not self.visible:
            if self.hwnd:
                theme.show_no_activate(self.hwnd)
            else:
                self.win.deiconify()
                self.win.lift()
            self.visible = True

    def hide(self) -> None:
        if self.hwnd:
            import ctypes

            ctypes.windll.user32.ShowWindow(self.hwnd, 0)
        else:
            self.win.withdraw()
        self.visible = False

    def set_clickable(self, on: bool) -> None:
        if self.hwnd:
            import ctypes

            u = ctypes.windll.user32
            style = u.GetWindowLongW(self.hwnd, -20)
            u.SetWindowLongW(self.hwnd, -20, (style & ~0x00000020) if on else (style | 0x00000020))


class Indicator:
    def __init__(self, root: tk.Tk, level: Callable[[], float], position: str = "bottom",
                 theme_name: str = "dark", effects: bool = True,
                 on_button: Callable[[str], None] | None = None):
        self.root = root
        self.level = level
        self.position = position
        self.on_button = on_button or (lambda name: None)
        self.pal = theme.palette(theme_name)
        self.scale = theme.ui_scale(root)
        self.kind = "hidden"
        self.prev = "hidden"
        self.text = ""
        self.t_kind = 0.0
        self.appear_t = 0.0
        self.appear_style = "pop"      # pop | dot | none
        self.exit: tuple[str, float] | None = None
        self.nospeech_t: float | None = None
        self.confirm_t: float | None = None
        self._hide_job = None
        self._tick_job = None
        self._levels = [0.0] * BARS
        self._shown_bars = [0.0] * BARS
        self._started = 0.0
        self._t0 = time.monotonic()
        self._area = None
        self._last_sample = 0.0
        self._flash: tuple[str, float] | None = None
        self._canvas_w = 0
        self._pos = (0, 0)
        self._hover = {"cancel": 0.0, "confirm": 0.0}
        self._down = {"cancel": 0.0, "confirm": 0.0}
        self._tip_alpha = 0.0
        self._tip_name = ""
        self._tips: dict = {}
        self._pressed: str | None = None
        self._mouse_was_down = False
        self._tk_down = False
        self._clickable = False

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        self.surface = None
        if IS_WIN and effects:
            try:
                self.surface = _LayeredWindow(win)
                self.renderer = PillRenderer(self.pal, self.scale, shadow=True)
                # Draw one frame now, so a problem shows up at start-up, not mid-dictation.
                img, _ = self.renderer.render(Look(kind="note", text="Dictate"), 0, [0] * BARS)
                self.surface.update(img, -10000, -10000)
                self.surface.hide()
            except Exception as exc:
                print(f"[indicator] smooth pill not available ({exc}); using the simple one")
                self.surface = None
        if self.surface is None:
            self.surface = _SimpleWindow(win, self.pal)
            self.renderer = PillRenderer(self.pal, self.scale, shadow=False)
            self.surface.label.bind("<ButtonPress-1>", lambda e: self._set_tk_down(True))
            self.surface.label.bind("<ButtonRelease-1>", lambda e: self._set_tk_down(False))

    # -- public -------------------------------------------------------------------------
    def show(self, kind: str, text: str = "", seconds: float = 0) -> None:
        """kind: listening | handsfree | writing | notice | note | error | hidden (at once) |
        fade (fade out now) | cancel (the hands-free cancel animation, then hidden)."""
        now = time.monotonic()
        if self._hide_job:
            self.root.after_cancel(self._hide_job)
            self._hide_job = None
        if kind == "hidden":
            self._hide_now()
            return
        if kind in ("fade", "cancel"):
            if self.kind != "hidden" and self.exit is None:
                self.exit = (kind, now)
                self._kick()
            return
        was = self.kind if self.exit is None else "hidden"
        if kind in ("listening", "handsfree") and was not in ("listening", "handsfree"):
            self._started = now
            self._levels = [0.0] * BARS
            self.nospeech_t = None
        if was == "hidden":
            self._area = theme.work_area(self.root)  # the screen the mouse is on right now
            self.appear_t = now
            self.appear_style = "dot" if kind == "handsfree" else "pop"
        elif kind == "handsfree" and was == "listening":
            self.appear_style = "none"
        self.exit = None
        self.prev, self.kind, self.text, self.t_kind = was, kind, text, now
        if kind == "writing" and was == "handsfree" and self.confirm_t is None:
            self.confirm_t = now  # finished with the hotkey: still show the tick pulse briefly
        if kind != "writing":
            self.confirm_t = None
        self._flash = None
        self._canvas_w = 0
        self._draw()
        if kind == "notice" and not seconds:
            seconds = NOTICE
        if seconds:
            self._hide_job = self.root.after(int(seconds * 1000), lambda: self.show("fade"))
        self._kick()

    def no_speech(self) -> None:
        """Nothing was heard: flatten and dim the waveform, then fade out."""
        if self.kind in ("listening", "handsfree") and self.nospeech_t is None:
            self.nospeech_t = time.monotonic()
            self._hide_job = self.root.after(int((NOSPEECH - FADE) * 1000), lambda: self.show("fade"))
            self._kick()

    def flash(self, text: str, seconds: float = 2.2) -> None:
        """Show a short message for a moment without stopping the timer (e.g. a new microphone)."""
        if self.kind == "hidden" or self.exit is not None:
            self.show("note", text, seconds)
            return
        self._flash = (text, time.monotonic() + seconds)
        self._canvas_w = 0
        self._draw()

    # -- mouse (hands-free buttons) ------------------------------------------------------
    def _set_tk_down(self, down: bool) -> None:
        self._tk_down = down

    def _mouse_down(self) -> bool:
        if IS_WIN and isinstance(self.surface, _LayeredWindow):
            try:
                import ctypes

                return bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
            except Exception:
                return False
        return self._tk_down

    def _button_centres(self):
        """Screen positions of the two hands-free buttons: {name: (x, y, radius)}."""
        s = self.scale
        x0, y0 = self._pos
        cx = x0 + self._canvas_w / 2
        top = y0 + (TIP_H + PAD) * s
        cy = top + H * s / 2
        r = 15 * s
        return {"cancel": (cx - BASE_W * s / 2 + (9 + 13) * s, cy, r),
                "confirm": (cx + BASE_W * s / 2 - (9 + 13) * s, cy, r)}

    def _track_mouse(self, now: float) -> None:
        interactive = self.kind == "handsfree" and self.exit is None and self.nospeech_t is None \
            and now - self.t_kind > 0.15
        if interactive != self._clickable:
            self._clickable = interactive
            try:
                self.surface.set_clickable(interactive)
            except Exception as exc:
                print(f"[indicator] {exc}")
        over = None
        if interactive:
            try:
                px, py = self.root.winfo_pointerxy()
            except Exception:
                px, py = -1, -1
            for name, (bx, by, r) in self._button_centres().items():
                if (px - bx) ** 2 + (py - by) ** 2 <= r * r:
                    over = name
        down = self._mouse_down() if interactive else False
        if down and not self._mouse_was_down:
            self._pressed = over
        if not down and self._mouse_was_down:
            fire = self._pressed if self._pressed == over else None
            self._pressed = None
            if fire:
                self._clicked(fire, now)
        self._mouse_was_down = down
        for name in ("cancel", "confirm"):
            target = 1.0 if over == name else 0.0
            self._hover[name] += (target - self._hover[name]) * 0.35
            pressed = 1.0 if (down and self._pressed == name and over == name) else 0.0
            self._down[name] += (pressed - self._down[name]) * 0.5
        if over:
            self._tip_name = over
        self._tip_alpha += ((1.0 if over else 0.0) - self._tip_alpha) * 0.3

    def _clicked(self, name: str, now: float) -> None:
        if name == "confirm":
            self.confirm_t = now
        self.on_button(name)

    # -- internals ----------------------------------------------------------------------
    def _kick(self) -> None:
        if self._tick_job is None:
            self._tick_job = self.root.after(FRAME_MS, self._tick)

    def _hide_now(self) -> None:
        self.kind = "hidden"
        self.exit = None
        self.nospeech_t = None
        self.confirm_t = None
        if self._clickable:
            self._clickable = False
            try:
                self.surface.set_clickable(False)
            except Exception:
                pass
        self.surface.hide()

    def _look(self, now: float) -> Look | None:
        kind, text = self.kind, self.text
        if self._flash is not None:
            if now < self._flash[1] and self.exit is None:
                kind, text = "note", self._flash[0]
            else:
                self._flash = None
                self._canvas_w = 0
        L = Look(kind=kind, text=text, elapsed=max(0.0, now - self._started))
        L.w = self.renderer.width_for(kind, text)
        tk_ = self.t_kind
        breathe = 0.5 - 0.5 * math.cos(2 * math.pi * ((now - tk_) % 2.6) / 2.6)

        if kind == "handsfree":
            L.meta = 0.0
            b = ease_out(phase(tk_, now, HF_ENTRY, 0.08))
            L.cancel_btn = L.confirm_btn = b
            L.cancel_dx, L.confirm_dx = lerp(42, 0, b), lerp(-42, 0, b)
            L.cancel_sc = L.confirm_sc = lerp(0.65, 1, b)
            L.confirm_glow = breathe
            L.cancel_hover, L.confirm_hover = self._hover["cancel"], self._hover["confirm"]
            L.cancel_down, L.confirm_down = self._down["cancel"], self._down["confirm"]
            if self._tip_alpha > 0.02:
                L.tip, L.tip_alpha = self._tip_name, self._tip_alpha
        elif kind == "writing":
            m = ease_out(phase(tk_, now, MORPH, 0.16 if self.prev == "handsfree" else 0))
            start_w = BASE_W if self.prev in ("listening", "handsfree") else WRITING_W
            L.w = lerp(start_w, WRITING_W, m)
            out = ease_out(phase(tk_, now, 0.2))
            L.meta = 1 - out if self.prev == "listening" else 0.0
            L.wave = 1 - out if self.prev in ("listening", "handsfree") else 0.0
            L.wave_sx, L.wave_sy = lerp(1, 0.22, out), lerp(1, 0.35, out)
            if self.prev == "handsfree":
                L.kind = "handsfree"  # keep drawing the buttons while they leave
                L.cancel_btn = 1 - out
                L.cancel_sc = lerp(1, 0.75, out)
                cp = phase(self.confirm_t or tk_, now, CONFIRM_PULSE)
                if cp < 0.45:  # soft check pulse: press, swell with a glow...
                    L.confirm_sc = lerp(0.92, 1.16, ease_out(cp / 0.45))
                    L.confirm_glow = 1.0
                else:          # ...then shrink away
                    L.confirm_sc = lerp(1.16, 0.5, (cp - 0.45) / 0.55)
                    L.confirm_glow = 1 - (cp - 0.45) / 0.55
                L.confirm_btn = 1 - clamp((cp - 0.45) / 0.55)
                L.cancel_dx = (BASE_W - L.w) / 2  # rides inwards with the shrinking pill
            d = ease_out(phase(tk_, now, 0.26, 0.12 if self.prev in ("listening", "handsfree") else 0))
            L.dots, L.dots_scale = d, lerp(0.6, 1.0, d)
            L.shimmer = d
        elif kind == "notice":
            e = now - tk_
            keys = [(0.0, 0), (0.07, -4), (0.14, 4), (0.21, -2.5), (0.27, 2), (0.33, 0)]
            for (t1, v1), (t2, v2) in zip(keys, keys[1:]):
                if t1 <= e - 0.05 < t2:
                    L.dx = lerp(v1, v2, (e - 0.05 - t1) / (t2 - t1))
            L.slash = ease_out(phase(tk_, now, 0.48, 0.35))
            L.text_alpha = ease_out(phase(tk_, now, 0.5, 0.35))
            L.text_dx = lerp(-3, 0, L.text_alpha)
            g = e - 0.6
            L.glow = clamp(1 - abs(g) / 0.45) if -0.45 < g < 0.45 else 0.0

        if self.nospeech_t is not None and kind in ("listening", "handsfree"):
            n = phase(self.nospeech_t, now, 1.0)
            L.flat = ease_out(clamp(n * 4))
            L.dim = lerp(0.48, 0.12, ease_in_out(n))
            L.cancel_btn *= 1 - ease_out(n)
            L.confirm_btn *= 1 - ease_out(n)

        # appearing
        if self.appear_style == "dot" and kind in ("handsfree",):
            p = ease_out(phase(self.appear_t, now, HF_ENTRY))
            L.w, L.h = lerp(DOT_W, BASE_W, p), lerp(DOT_W, H, p)
            L.opacity *= clamp(p * 1.6)
            L.scale *= lerp(0.7, 1, p)
            L.wave *= clamp((now - self.appear_t - 0.1) / 0.15)
        elif self.appear_style == "pop":
            p = ease_out(phase(self.appear_t, now, APPEAR))
            L.opacity *= p
            L.dy += lerp(8, 0, p)
            L.scale *= lerp(0.96, 1, p)

        # leaving
        if self.exit is not None:
            how, t_exit = self.exit
            if how == "cancel" and kind == "handsfree":
                p = ease_out(phase(t_exit, now, CANCEL_EXIT))
                L.flat = max(L.flat, clamp(p * 2))
                L.dim = min(L.dim, lerp(1, 0.3, p))
                L.cancel_rot = 90 * p
                L.confirm_btn *= 1 - p
                L.confirm_sc *= lerp(1, 0.6, p)
                L.cancel_btn *= 1 - clamp((p - 0.5) * 2)
                L.w, L.h = lerp(L.w, DOT_W, p), lerp(L.h, DOT_W, p)
                L.opacity *= 1 - p
                L.scale *= lerp(1, 0.7, p)
                L.tip_alpha = 0.0
                if phase(t_exit, now, CANCEL_EXIT) >= 1:
                    return None
            else:
                length = FADE if self.nospeech_t is None else 0.5
                raw = phase(t_exit, now, length)
                p = ease_out(raw)
                L.opacity *= 1 - p
                L.dy += 4 * p
                L.scale *= lerp(1, 0.97, p)
                L.tip_alpha *= 1 - p
                if raw >= 1:
                    return None
        return L

    def _compose(self, L: Look, now: float):
        """The pill frame placed on a canvas with room for tooltips. Returns (image, x, y)."""
        from PIL import Image, ImageChops

        s = self.scale
        frame, pad = self.renderer.render(L, now - self._t0, self._shown_bars)
        if abs(L.scale - 1) > 0.002:
            fw, fh = frame.size
            nw, nh = max(1, int(fw * L.scale)), max(1, int(fh * L.scale))
            frame = frame.resize((nw, nh), Image.BILINEAR)
        if L.opacity < 0.999:
            a = frame.getchannel("A").point(lambda v, o=L.opacity: int(v * o))
            frame.putalpha(a)
        need_w = int((max(self.renderer.width_for(L.kind, L.text), BASE_W) + 2 * PAD + 24) * s)
        if need_w > self._canvas_w:
            self._canvas_w = need_w
        cw, ch = self._canvas_w, int((TIP_H + 2 * PAD + H) * s)
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        pill_cy = (TIP_H + PAD + H / 2 + L.dy) * s
        fx = int(cw / 2 - frame.width / 2 + L.dx * s)
        fy = int(pill_cy - frame.height / 2)
        canvas.alpha_composite(frame, (max(0, fx), max(0, fy)),
                               (max(0, -fx), max(0, -fy)))
        if L.tip and L.tip_alpha > 0.02:
            if L.tip not in self._tips:
                self._tips[L.tip] = self.renderer.tooltip({"cancel": "Cancel", "confirm": "Finish and paste"}[L.tip])
            tip = self._tips[L.tip].copy()
            tip.putalpha(ImageChops.multiply(tip.getchannel("A"),
                                             Image.new("L", tip.size, int(255 * clamp(L.tip_alpha * L.opacity)))))
            bx = cw / 2 + (-1 if L.tip == "cancel" else 1) * (BASE_W / 2 - 22) * s
            ty = (TIP_H + PAD - 9 + 4 * (1 - L.tip_alpha)) * s - tip.height
            tx = int(min(max(0, bx - tip.width / 2), cw - tip.width))
            canvas.alpha_composite(tip, (tx, int(max(0, ty))))
        left, top, right, bottom = self._area or theme.work_area(self.root)
        x = left + (right - left - cw) // 2
        gap = int(12 * s)
        if self.position == "top":
            y = top + gap - int((TIP_H + PAD) * s)
        else:
            y = bottom - gap - int((TIP_H + PAD + H) * s)
        return canvas, int(x), int(y)

    def _draw(self) -> bool:
        now = time.monotonic()
        if self.kind in ("listening", "handsfree") and now - self._last_sample >= 0.05:
            # Newest loudness goes in the middle and ripples outward.
            self._last_sample = now
            half = BARS // 2
            self._levels = [level_to_height(self.level())] + self._levels[:half - 1]
        half = BARS // 2
        for i in range(BARS):
            dist = int(abs(i - (BARS - 1) / 2))
            target = self._levels[min(dist, half - 1)]
            self._shown_bars[i] += (target - self._shown_bars[i]) * 0.45
        if self.kind == "handsfree" or self._clickable:
            self._track_mouse(now)
        L = self._look(now)
        if L is None:
            self._hide_now()
            return False
        img, x, y = self._compose(L, now)
        self._pos = (x, y)
        self.surface.update(img, x, y)
        return True

    def _tick(self) -> None:
        self._tick_job = None
        if self.kind == "hidden":
            return
        try:
            alive = self._draw()
        except Exception as exc:
            print(f"[indicator] {exc}")
            alive = True
        if alive and self.kind != "hidden":
            still = self.kind in ("note", "error") and self.exit is None and self._flash is None \
                and time.monotonic() - self.appear_t > APPEAR + 0.05
            self._tick_job = self.root.after(120 if still else FRAME_MS, self._tick)
