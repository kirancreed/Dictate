"""The Settings look: rounded cards and buttons, key caps,
toggles, chips, a dropdown and a level bar, drawn smoothly with Pillow, plus small animations.

Tk can't draw anti-aliased rounded shapes, so each shape is drawn 3x bigger with Pillow,
shrunk, laid over the colour behind it, and shown as an image. Text stays real Tk text
(sharp ClearType on Windows)."""
from __future__ import annotations

import time
import tkinter as tk
from typing import Callable

from PIL import Image, ImageDraw, ImageFilter, ImageTk

from dictate.ui import theme

SS = 3  # supersampling for smooth edges

# The app's colours
C = {
    "window": "#16181D", "card": "#1F2128", "hover": "#272A32", "line": "#2C2F37",
    "text": "#F5F5F7", "text2": "#A3A5AB", "hint": "#6E7179",
    "blue": "#3B82F6", "blue_hover": "#2563EB", "blue_press": "#1D4ED8",
    "green": "#32D74B", "amber": "#FFB340", "red": "#FF453A",
    "btn": "#272A32", "btn_hover": "#30343E", "btn_border_hover": "#3A3F4B", "btn_press": "#2B2E38",
    "cap": "#272A32", "cap_border": "#383C47", "cap_muted": "#1C1E24",
    "switch_off": "#2C2F37", "switch_border": "#383C47", "switch_border_hover": "#4A4F5D",
    "chip": "#272A32", "chip_border": "#363A45", "menu_border": "#353944",
}


def rgb(colour: str) -> tuple[int, int, int]:
    return theme.rgb(colour)


def mix(a: str, b: str, t: float) -> str:
    ra, rb = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(int(ra[i] + (rb[i] - ra[i]) * t) for i in range(3))


def ease_out(t: float) -> float:
    return 1 - (1 - t) ** 3


# --------------------------------------------------------------------------- fonts
FONT = theme.FONT
FONT_SEMI = theme.FONT_SEMI


def pick_fonts(root: tk.Misc) -> None:
    """Segoe UI Variable (Windows 11) when Tk can see it, else Segoe UI."""
    global FONT, FONT_SEMI
    try:
        from tkinter import font as tkfont

        fams = set(tkfont.families(root))
    except Exception:
        return
    if "Segoe UI Variable Text" in fams:
        FONT = "Segoe UI Variable Text"
        FONT_SEMI = "Segoe UI Variable Text Semibold" if "Segoe UI Variable Text Semibold" in fams else theme.FONT_SEMI


def f(size: float, semi: bool = False, italic: bool = False):
    """A Tk font. size in points (the design's px x 0.75)."""
    spec = (FONT_SEMI if semi else FONT, int(round(size)))
    return spec + ("italic",) if italic else spec


# --------------------------------------------------------------------------- shapes
_cache: dict = {}


def rounded(w: int, h: int, r: float, fill: str, behind: str, outline: str | None = None,
            border: float = 1.0, shadow: int = 0) -> ImageTk.PhotoImage:
    """A smooth rounded rectangle laid over the colour behind it."""
    key = (w, h, round(r, 1), fill, behind, outline, border, shadow)
    img = _cache.get(key)
    if img is not None:
        return img
    w, h = max(2, int(w)), max(2, int(h))
    big = Image.new("RGB", (w * SS, h * SS), rgb(behind))
    d = ImageDraw.Draw(big)
    box = (0, 0, w * SS - 1, h * SS - 1)
    if outline:
        d.rounded_rectangle(box, radius=r * SS, fill=rgb(outline))
        b = border * SS
        d.rounded_rectangle((b, b, w * SS - 1 - b, h * SS - 1 - b), radius=max(0, r - border) * SS, fill=rgb(fill))
    else:
        d.rounded_rectangle(box, radius=r * SS, fill=rgb(fill))
    small = big.resize((w, h), Image.LANCZOS)
    img = ImageTk.PhotoImage(small)
    if len(_cache) > 600:
        _cache.clear()
    _cache[key] = img
    return img


def circle(n: int, fill: str, behind: str, shadow: bool = False) -> ImageTk.PhotoImage:
    key = ("circle", n, fill, behind, shadow)
    if key in _cache:
        return _cache[key]
    big = Image.new("RGBA", (n * SS, n * SS), rgb(behind) + (255,))
    if shadow:
        sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((SS, 2 * SS, n * SS - SS, n * SS), fill=(0, 0, 0, 110))
        big.alpha_composite(sh.filter(ImageFilter.GaussianBlur(SS)))
    ImageDraw.Draw(big).ellipse((SS * 0.5, SS * 0.5, n * SS - SS * 1.5, n * SS - SS * 1.5), fill=rgb(fill))
    img = ImageTk.PhotoImage(big.resize((n, n), Image.LANCZOS).convert("RGB"))
    _cache[key] = img
    return img


def switch_image(w: int, h: int, s: float, pos: float, fill: str, border: str, knob: str,
                 behind: str) -> ImageTk.PhotoImage:
    """A switch (track with a 1 px border, and a round knob at pos 0..1) as one smooth picture."""
    key = ("switch", w, h, round(s, 2), round(pos, 2), fill, border, knob, behind)
    img = _cache.get(key)
    if img is not None:
        return img
    W, H = w * SS, h * SS
    big = Image.new("RGB", (W, H), rgb(behind))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((0, 0, W - 1, H - 1), radius=H / 2, fill=rgb(border))
    d.rounded_rectangle((SS, SS, W - 1 - SS, H - 1 - SS), radius=H / 2 - SS, fill=rgb(fill))
    k = 16 * s * SS                     # knob diameter
    m = (H - k) / 2                     # same gap above, below and at the ends
    x = m + (W - 2 * m - k) * pos
    d.ellipse((x, m, x + k, m + k), fill=rgb(knob))
    img = ImageTk.PhotoImage(big.resize((w, h), Image.LANCZOS))
    if len(_cache) > 600:
        _cache.clear()
    _cache[key] = img
    return img


def keycap(text: str, s: float, behind: str, big: bool = True, muted: bool = False) -> ImageTk.PhotoImage:
    """A key cap like [Ctrl], drawn as one image (rounded, with a 1 px bottom shadow)."""
    key = ("cap", text, round(s, 2), behind, big, muted)
    if key in _cache:
        return _cache[key]
    px = (12 if big else 11) * s
    font = theme.pil_font(px * SS, "regular")
    tw = font.getlength(text) / SS
    h = int((26 if big else 20) * s)
    w = int(max((28 if big else 20) * s, tw + (16 if big else 12) * s))
    fill, border, fg = (C["cap_muted"], C["line"], C["text2"]) if muted else (
        (C["cap"], C["cap_border"], C["text"]) if big else (C["window"], C["line"], C["text"]))
    W, H = w * SS, (h + 1) * SS
    im = Image.new("RGB", (W, H), rgb(behind))
    d = ImageDraw.Draw(im)
    r = (6 if big else 5) * s * SS
    if not muted:
        d.rounded_rectangle((0, SS, W - 1, H - 1), radius=r, fill=(8, 9, 11))  # bottom shadow
    d.rounded_rectangle((0, 0, W - 1, h * SS - 1), radius=r, fill=rgb(border))
    d.rounded_rectangle((SS, SS, W - 1 - SS, h * SS - 1 - SS), radius=r - SS, fill=rgb(fill))
    asc, desc = font.getmetrics()
    d.text(((W - tw * SS) / 2, (h * SS - (asc + desc)) / 2 + SS * 0.2), text, font=font, fill=rgb(fg))
    img = ImageTk.PhotoImage(im.resize((w, h + 1), Image.LANCZOS))
    _cache[key] = img
    return img


def key_names(hotkey: str) -> list[str]:
    names = {"ctrl": "Ctrl", "win": "Win", "alt": "Alt", "shift": "Shift", "space": "Space", "esc": "Esc",
             "enter": "Enter", "tab": "Tab", "caps_lock": "Caps Lock", "page_up": "Page Up",
             "page_down": "Page Down", "backspace": "Backspace", "delete": "Delete"}
    return [names.get(k, k.upper() if len(k) <= 3 else k.capitalize()) for k in hotkey.lower().split("+") if k]


# --------------------------------------------------------------------------- animation
def animate(widget: tk.Misc, ms: int, step: Callable[[float], None], done: Callable[[], None] | None = None):
    """Calls step(t) with t going 0..1 (eased) over ms milliseconds, about 60 times a second."""
    start = time.perf_counter()

    def tick():
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        t = min(1.0, (time.perf_counter() - start) * 1000 / ms)
        step(ease_out(t))
        if t < 1.0:
            widget.after(16, tick)
        elif done:
            done()

    tick()


def fade_window(win: tk.Misc, start: float, end: float, ms: int, done=None, rise: int = 0):
    """Fade a window's opacity (and optionally slide it up by `rise` pixels)."""
    try:
        x0, y0 = win.winfo_x(), win.winfo_y()
    except tk.TclError:
        return

    def step(t):
        try:
            win.attributes("-alpha", start + (end - start) * t)
            if rise:
                win.geometry(f"+{x0}+{int(y0 + rise * (1 - t))}")
        except tk.TclError:
            pass

    animate(win, ms, step, done)


# --------------------------------------------------------------------------- widgets
class Box(tk.Canvas):
    """A rounded box (card, key box, warning) holding a normal Frame: put children in .inner.
    It stretches to the width it's packed into and is as tall as its content."""

    def __init__(self, parent, s: float, fill: str, behind: str, outline: str | None = C["line"],
                 radius: float = 10, inset: int = 4):
        super().__init__(parent, bg=behind, highlightthickness=0, bd=0, height=10)
        self.s, self.fill, self.behind, self.outline = s, fill, behind, outline
        self.radius = radius * s
        self.inset = max(int(inset * s), int(self.radius * 0.32) + 1)
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(self.inset, self.inset, window=self.inner, anchor="nw")
        self._bg = self.create_image(0, 0, anchor="nw")
        self.tag_lower(self._bg)
        self.inner.bind("<Configure>", lambda e: self._fit())
        self.bind("<Configure>", lambda e: self._redraw())

    def _fit(self):
        h = self.inner.winfo_reqheight() + 2 * self.inset
        if int(self["height"]) != h:
            self.configure(height=h)
        if self.cget("width") and int(self["width"]) < self.inner.winfo_reqwidth() + 2 * self.inset:
            self.configure(width=self.inner.winfo_reqwidth() + 2 * self.inset)

    def _redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        self.itemconfigure(self._win, width=w - 2 * self.inset, height=h - 2 * self.inset)
        self._img = rounded(w, h, self.radius, self.fill, self.behind, self.outline)
        self.itemconfigure(self._bg, image=self._img)

    def set_outline(self, colour: str | None):
        self.outline = colour
        self._redraw()


class Button(tk.Canvas):
    """kind: default | primary | ghost | link. Hover and pressed states from the design."""

    def __init__(self, parent, s: float, text: str, command=None, kind: str = "default", behind: str = C["card"],
                 min_width: int = 0, size: float = 9.75, height: int = 32):
        self.s, self.kind, self.command, self.behind = s, kind, command, behind
        self.text = text
        self.size = size
        self.h = int(height * s) if kind != "link" else int(22 * s)
        self.min_w = int(min_width * s)
        super().__init__(parent, bg=behind, highlightthickness=0, bd=0, height=self.h, width=10,
                         cursor="hand2")
        self.enabled = True
        self.hover = self.pressed = False
        self._img = None
        self.bind("<Enter>", lambda e: self._state(hover=True))
        self.bind("<Leave>", lambda e: self._state(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda e: self._state(pressed=True))
        self.bind("<ButtonRelease-1>", self._release)
        self._draw()

    def _state(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self._draw()

    def _release(self, e):
        was = self.pressed
        self._state(pressed=False)
        inside = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
        if was and inside and self.enabled and self.command:
            self.command()

    def _colours(self):
        k, h, p = self.kind, self.hover and self.enabled, self.pressed and self.enabled
        if k == "primary":
            fill = C["blue_press"] if p else C["blue_hover"] if h else C["blue"]
            return fill, fill, "#FFFFFF"
        if k == "ghost":
            fill = C["hover"] if (h or p) else self.behind
            return fill, None, C["text"] if h else C["text2"]
        if k == "link":
            return self.behind, None, C["blue"]
        fill = C["btn_press"] if p else C["btn_hover"] if h else C["btn"]
        return fill, C["btn_border_hover"] if (h or p) else C["line"], C["text"]

    def _draw(self):
        self.delete("all")
        font = f(self.size, semi=self.kind == "primary")
        tmp = self.create_text(0, 0, text=self.text, font=font, anchor="nw")
        x0, y0, x1, y1 = self.bbox(tmp)
        self.delete(tmp)
        tw = x1 - x0
        pad = 0 if self.kind == "link" else int(14 * self.s)
        w = max(self.min_w, tw + 2 * pad + (2 if self.kind == "link" else 0))
        if int(self["width"]) != w:
            self.configure(width=w)
        fill, border, fg = self._colours()
        if not self.enabled:
            fg = C["hint"]
        if self.kind != "link":
            self._img = rounded(w, self.h, 7 * self.s, fill, self.behind, border)
            self.create_image(0, 0, image=self._img, anchor="nw")
        dy = 1 if (self.pressed and self.enabled) else 0  # a tiny press-in
        self.create_text(w // 2, self.h // 2 + dy, text=self.text, font=font, fill=fg)
        if self.kind == "link" and self.hover and self.enabled:
            self.create_line(1, self.h - 3, w - 1, self.h - 3, fill=fg)

    def set_text(self, text: str):
        self.text = text
        self._draw()

    def set_enabled(self, on: bool):
        self.enabled = on
        self.configure(cursor="hand2" if on else "arrow")
        self._draw()


class Toggle(tk.Canvas):
    """The design's switch: 40 x 22, the knob slides in 180 ms."""

    def __init__(self, parent, s: float, value: bool = False, command=None, behind: str = C["card"]):
        self.s, self.behind, self.command = s, behind, command
        self.w, self.h = int(40 * s), int(22 * s)
        super().__init__(parent, width=self.w, height=self.h, bg=behind, highlightthickness=0, bd=0, cursor="hand2")
        self.value = bool(value)
        self.pos = 1.0 if self.value else 0.0
        self.hover = False
        self.bind("<Enter>", lambda e: self._hov(True))
        self.bind("<Leave>", lambda e: self._hov(False))
        self.bind("<ButtonRelease-1>", lambda e: self.toggle())
        self._draw()

    def _hov(self, on):
        self.hover = on
        self._draw()

    def _draw(self):
        self.delete("all")
        s, w, h = self.s, self.w, self.h
        on_mix = self.pos
        fill = mix(C["switch_off"], C["blue_hover"] if self.hover else C["blue"], on_mix)
        border = mix(C["switch_border_hover"] if self.hover else C["switch_border"], fill, on_mix)
        # track and knob are drawn as one picture, so the knob never shows square corners
        self._img = switch_image(w, h, s, self.pos, fill, border, C["text"], self.behind)
        self.create_image(0, 0, image=self._img, anchor="nw")

    def set(self, value: bool, animate_it: bool = False):
        self.value = bool(value)
        target = 1.0 if self.value else 0.0
        if not animate_it:
            self.pos = target
            self._draw()
            return
        start = self.pos

        def step(t):
            self.pos = start + (target - start) * t
            self._draw()

        animate(self, 180, step)

    def toggle(self):
        self.set(not self.value, animate_it=True)
        if self.command:
            self.command(self.value)


class Chip(tk.Canvas):
    """A rounded word chip with a small x to remove it."""

    def __init__(self, parent, s: float, text: str, on_remove, behind: str = C["window"]):
        self.s, self.text, self.on_remove, self.behind = s, text, on_remove, behind
        self.h = int(28 * s)
        super().__init__(parent, bg=behind, highlightthickness=0, bd=0, height=self.h, width=10)
        self.x_hover = False
        self.fresh = 0.0  # 1 = just added: a brighter edge that settles (see pop_in)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self._draw()

    def _xbox(self):
        w = int(self["width"])
        return w - int(24 * self.s), w - int(6 * self.s)

    def _motion(self, e):
        a, b = self._xbox()
        self._set_hover(a <= e.x <= b)

    def _set_hover(self, on):
        if on != self.x_hover:
            self.x_hover = on
            self.configure(cursor="hand2" if on else "arrow")
            self._draw()

    def _click(self, e):
        a, b = self._xbox()
        if a <= e.x <= b:
            self.on_remove()

    def _draw(self):
        self.delete("all")
        s = self.s
        font = f(9.5)
        tmp = self.create_text(0, 0, text=self.text, font=font, anchor="nw")
        x0, _, x1, _ = self.bbox(tmp)
        self.delete(tmp)
        w = (x1 - x0) + int(11 * s) + int(30 * s)
        self.configure(width=w)
        border = mix(C["chip_border"], C["blue"], self.fresh * 0.8)
        self._img = rounded(w, self.h, self.h / 2, C["chip"], self.behind, border)
        self.create_image(0, 0, image=self._img, anchor="nw")
        self.create_text(int(11 * s), self.h // 2, text=self.text, font=font, fill=C["text"], anchor="w")
        cx, cy, r = w - int(15 * s), self.h // 2, int(8 * s)
        if self.x_hover:
            self._hov = circle(2 * r, mix(C["chip"], "#FFFFFF", 0.1), C["chip"])
            self.create_image(cx - r, cy - r, image=self._hov, anchor="nw")
        k = 3.5 * s
        col = C["text"] if self.x_hover else C["text2"]
        self.create_line(cx - k, cy - k, cx + k, cy + k, fill=col, width=max(1.2, 1.4 * s))
        self.create_line(cx - k, cy + k, cx + k, cy - k, fill=col, width=max(1.2, 1.4 * s))

    def pop_in(self):
        def step(t):
            self.fresh = 1 - t
            self._draw()
        animate(self, 600, step)


class Icon(tk.Canvas):
    """28 x 28 icon button: pencil | bin | plus | close | check | warn. Rounded hover square."""

    def __init__(self, parent, s: float, icon: str, command=None, behind: str = C["card"], size: int = 28,
                 danger: bool = False):
        self.s, self.icon, self.command, self.behind, self.danger = s, icon, command, behind, danger
        self.n = int(size * s)
        super().__init__(parent, width=self.n, height=self.n, bg=behind, highlightthickness=0, bd=0,
                         cursor="hand2" if command else "arrow")
        self.hover = False
        if command:
            self.bind("<Enter>", lambda e: self._hov(True))
            self.bind("<Leave>", lambda e: self._hov(False))
            self.bind("<ButtonRelease-1>", lambda e: self.command())
        self._draw()

    def _hov(self, on):
        self.hover = on
        self._draw()

    def _draw(self):
        self.delete("all")
        n, s = self.n, self.s
        col = C["text2"]
        if self.hover:
            bg = mix(self.behind, C["red"], 0.14) if self.danger else C["hover"]
            self._img = rounded(n, n, 6 * s, bg, self.behind)
            self.create_image(0, 0, image=self._img, anchor="nw")
            col = C["red"] if self.danger else C["text"]
        m, u, w = n / 2, n / 28, max(1.3, 1.5 * s)
        if self.icon == "pencil":
            self.create_line(m - 5 * u, m + 5 * u, m + 4 * u, m - 4 * u, fill=col, width=w * 2)
            self.create_polygon(m - 6.5 * u, m + 6.5 * u, m - 5.6 * u, m + 3.6 * u, m - 3.6 * u, m + 5.6 * u,
                                fill=col, outline=col)
        elif self.icon == "bin":
            self.create_line(m - 6 * u, m - 4.5 * u, m + 6 * u, m - 4.5 * u, fill=col, width=w)
            self.create_line(m - 2 * u, m - 6.5 * u, m + 2 * u, m - 6.5 * u, fill=col, width=w)
            self.create_polygon(m - 4.5 * u, m - 3.5 * u, m + 4.5 * u, m - 3.5 * u, m + 3.6 * u, m + 6.5 * u,
                                m - 3.6 * u, m + 6.5 * u, outline=col, fill="", width=w)
        elif self.icon == "plus":
            self.create_line(m - 5.5 * u, m, m + 5.5 * u, m, fill=col, width=w)
            self.create_line(m, m - 5.5 * u, m, m + 5.5 * u, fill=col, width=w)
        elif self.icon == "close":
            self.create_line(m - 5 * u, m - 5 * u, m + 5 * u, m + 5 * u, fill=col, width=w)
            self.create_line(m - 5 * u, m + 5 * u, m + 5 * u, m - 5 * u, fill=col, width=w)
        elif self.icon == "check":
            self.create_line(m - 5 * u, m, m - 1.5 * u, m + 3.5 * u, m + 5 * u, m - 3.5 * u,
                             fill=C["green"], width=w * 1.3, capstyle="round", joinstyle="round")
        elif self.icon == "warn":
            self.create_polygon(m, m - 6 * u, m + 6.5 * u, m + 5 * u, m - 6.5 * u, m + 5 * u,
                                outline=C["amber"], fill="", width=w, joinstyle="round")
            self.create_line(m, m - 2 * u, m, m + 1.5 * u, fill=C["amber"], width=w)
            self.create_oval(m - 0.9 * u, m + 2.6 * u, m + 0.9 * u, m + 4.2 * u, fill=C["amber"], outline="")


class LevelBar(tk.Canvas):
    """The microphone level: an 8 px rounded track, blue fill that turns green on speech."""

    def __init__(self, parent, s: float, behind: str = C["card"]):
        self.s, self.behind = s, behind
        self.h = int(8 * s)
        super().__init__(parent, bg=behind, highlightthickness=0, bd=0, height=self.h)
        self.v = 0.0
        self.good = False
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, value: float, good: bool = False):
        self.v = 0.6 * self.v + 0.4 * max(0.0, min(1.0, value))
        self.good = good
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.h
        if w < 10:
            return
        self._track = rounded(w, h, h / 2, C["window"], self.behind, C["line"])
        self.create_image(0, 0, image=self._track, anchor="nw")
        fw = int((w - 2) * self.v)
        if fw >= h:
            colour = C["green"] if self.good else C["blue"]
            self._fill = rounded(fw, h - 2, (h - 2) / 2, colour, C["window"])
            self.create_image(1, 1, image=self._fill, anchor="nw")


class Dropdown(tk.Canvas):
    """The design's dropdown: a rounded trigger with a chevron; the list opens below it
    (fades and slides down 4 px), the selected item in blue."""

    def __init__(self, parent, s: float, values: Callable[[], list[str]], value: str, command=None,
                 behind: str = C["card"], width: int = 218):
        self.s, self.values, self.value, self.command, self.behind = s, values, value, command, behind
        self.w, self.h = int(width * s), int(32 * s)
        super().__init__(parent, width=self.w, height=self.h, bg=behind, highlightthickness=0, bd=0, cursor="hand2")
        self.hover = False
        self.menu: tk.Toplevel | None = None
        self.bind("<Enter>", lambda e: self._hov(True))
        self.bind("<Leave>", lambda e: self._hov(False))
        self.bind("<ButtonRelease-1>", lambda e: self.open())
        self._draw()

    def _hov(self, on):
        self.hover = on
        self._draw()

    def _draw(self):
        self.delete("all")
        s, w, h = self.s, self.w, self.h
        self._img = rounded(w, h, 7 * s, C["hover"] if self.hover else C["window"], self.behind,
                            C["btn_border_hover"] if self.hover else C["line"])
        self.create_image(0, 0, image=self._img, anchor="nw")
        font = f(9.75)
        text = self.value
        avail = w - int(40 * s)
        tmp = self.create_text(0, 0, text=text, font=font, anchor="nw")
        while text and (self.bbox(tmp)[2] - self.bbox(tmp)[0]) > avail:
            text = text[:-2]
            self.itemconfigure(tmp, text=text + "…")
        label = self.itemcget(tmp, "text")
        self.delete(tmp)
        self.create_text(int(12 * s), h // 2, text=label, font=font, fill=C["text"], anchor="w")
        cx, cy, k = w - int(16 * s), h // 2, 3.5 * s
        self.create_line(cx - k, cy - k / 2, cx, cy + k / 2, cx + k, cy - k / 2, fill=C["text2"],
                         width=max(1.3, 1.5 * s), capstyle="round", joinstyle="round")

    def set(self, value: str):
        self.value = value
        self._draw()

    def open(self):
        if self.menu is not None:
            self.close()
            return
        s = self.s
        items = self.values()
        top = self.winfo_toplevel()
        m = self.menu = tk.Toplevel(top, bg=C["menu_border"])
        m.withdraw()
        m.overrideredirect(True)
        try:
            m.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        inner = tk.Frame(m, bg=C["card"], padx=int(4 * s), pady=int(4 * s))
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        for item in items:
            selected = item == self.value
            lab = tk.Label(inner, text=("✓  " if selected else "    ") + item, font=f(9.5, semi=selected),
                           bg=C["card"], fg=C["blue"] if selected else C["text"], anchor="w",
                           padx=int(10 * s), pady=int(6 * s), cursor="hand2")
            lab.pack(fill="x")
            lab.bind("<Enter>", lambda e, l=lab: l.configure(bg=C["hover"]))
            lab.bind("<Leave>", lambda e, l=lab: l.configure(bg=C["card"]))
            lab.bind("<ButtonRelease-1>", lambda e, v=item: self._pick(v))
        m.update_idletasks()
        mw = max(int(245 * s), m.winfo_reqwidth(), self.w)
        mh = m.winfo_reqheight()
        x = self.winfo_rootx() + self.w - mw
        y = self.winfo_rooty() + self.h + int(6 * s)
        theme.move_window(m, x, y - int(4 * s), mw, mh)
        m.deiconify()
        theme.move_window(m, x, y - int(4 * s), mw, mh)
        theme.style_window(m, theme.palette("dark"), rounded=True)
        m.lift()
        m.bind("<Escape>", lambda e: self.close())
        try:
            m.grab_set()
        except tk.TclError:
            pass
        m.bind("<ButtonPress-1>", self._maybe_close, add="+")
        m.focus_force()

        def step(t):
            try:
                m.attributes("-alpha", t)
                theme.move_window(m, x, int(y - 4 * s * (1 - t)), mw, mh)
            except tk.TclError:
                pass

        animate(m, 180, step)

    def _maybe_close(self, e):
        m = self.menu
        if m is None:
            return
        if not (0 <= e.x_root - m.winfo_rootx() <= m.winfo_width()
                and 0 <= e.y_root - m.winfo_rooty() <= m.winfo_height()):
            self.close()

    def _pick(self, value: str):
        self.close()
        if value != self.value:
            self.set(value)
            if self.command:
                self.command(value)

    def close(self):
        m, self.menu = self.menu, None
        if m is not None:
            try:
                m.grab_release()
                m.destroy()
            except tk.TclError:
                pass


def brand_logo(s: float, behind: str, size: int = 32) -> ImageTk.PhotoImage:
    """The Dictate app icon (the tile) at size x size, laid over the colour behind it."""
    from dictate.ui.glyph import app_icon

    n = int(size * s)
    out = Image.new("RGBA", (n, n), rgb(behind) + (255,))
    out.alpha_composite(app_icon(n))
    return ImageTk.PhotoImage(out.convert("RGB"))


class Dialog:
    """A dialog centred on its window: the window behind dims (fades to 55 % black), the
    dialog fades in and rises 6 px. Title, optional subtitle and an x; content goes in .body,
    buttons in .foot (left side: .foot_left, right side: .foot_right).
    Esc, the x or a click on the dimmed area closes it."""

    def __init__(self, owner: tk.Misc, s: float, title: str, width: int = 460, subtitle: str = "",
                 on_close: Callable[[], None] | None = None):
        self.owner = owner.winfo_toplevel()
        self.s, self.on_close = s, on_close
        self.closed = False
        self.width = int(width * s)
        o = self.owner
        self.scrim = tk.Toplevel(o, bg="#000000")
        self.scrim.withdraw()
        self.scrim.overrideredirect(True)
        self.scrim.bind("<ButtonRelease-1>", lambda e: self.close())
        self.win = win = tk.Toplevel(o, bg=C["line"])
        win.withdraw()  # shown only once it's in place
        win.overrideredirect(True)
        win.transient(o)
        for w in (self.scrim, win):
            try:
                w.attributes("-alpha", 0.0)
            except tk.TclError:
                pass
        pad = int(24 * s)
        frame = tk.Frame(win, bg=C["card"], padx=pad, pady=pad)
        frame.pack(fill="both", expand=True, padx=1, pady=1)
        self.content_w = self.width - 2 * pad - 2
        head = tk.Frame(frame, bg=C["card"])
        head.pack(fill="x")
        Icon(head, s, "close", command=self.close).pack(side="right", anchor="n")
        tw = tk.Frame(head, bg=C["card"])
        tw.pack(side="left", fill="x", expand=True)
        tk.Label(tw, text=title, font=f(15, semi=True), bg=C["card"], fg=C["text"], anchor="w").pack(fill="x")
        if subtitle:
            tk.Label(tw, text=subtitle, font=f(9.75), bg=C["card"], fg=C["text2"], anchor="w", justify="left",
                     wraplength=self.content_w - int(40 * s)).pack(fill="x", pady=(int(4 * s), 0))
        self.body = tk.Frame(frame, bg=C["card"])
        self.body.pack(fill="both", expand=True, pady=(int(18 * s), 0))
        self.foot = tk.Frame(frame, bg=C["card"])
        self.foot.pack(fill="x", pady=(int(18 * s), 0))
        self.foot_left = tk.Frame(self.foot, bg=C["card"])
        self.foot_left.pack(side="left")
        self.foot_right = tk.Frame(self.foot, bg=C["card"])
        self.foot_right.pack(side="right")
        win.bind("<Escape>", lambda e: self.close())
        self._where = None
        self._pos = (0, 0, self.width, 100)
        win.after(10, self._show)
        win.after(200, self._follow)

    def _show(self):
        if self.closed:
            return
        self.place()
        self.scrim.deiconify()
        self.win.deiconify()
        self.place()  # again once on screen: Windows may ignore a position set while hidden
        theme.style_window(self.win, theme.palette("dark"), rounded=True)
        self.win.lift()
        try:
            self.win.grab_set()
        except tk.TclError:
            pass
        self.win.focus_force()
        x, y, w, h = self._pos

        def step(t):
            try:
                self.scrim.attributes("-alpha", 0.55 * t)
                self.win.attributes("-alpha", t)
                if t < 1:
                    theme.move_window(self.win, x, int(y + 6 * self.s * (1 - t)), w, h)
                else:
                    self.place()
            except tk.TclError:
                pass

        animate(self.win, 200, step)

    def _follow(self):
        """Stay centred on the window if it is moved or resized."""
        if self.closed:
            return
        try:
            o = self.owner
            if ((o.winfo_rootx(), o.winfo_rooty(), o.winfo_width(), o.winfo_height()) != self._where
                    or self.win.winfo_reqheight() != self._pos[3]):
                self.place()
            self.win.after(200, self._follow)
        except tk.TclError:
            self.close()

    def place(self):
        if self.closed:
            return
        o = self.owner
        try:
            o.update_idletasks()
            x, y, w, h = o.winfo_rootx(), o.winfo_rooty(), o.winfo_width(), o.winfo_height()
            self._where = (x, y, w, h)
            theme.move_window(self.scrim, x, y, w, h)
            self.win.update_idletasks()
            mw = min(self.width, max(200, w - 32))
            mh = self.win.winfo_reqheight()
            self._pos = (x + (w - mw) // 2, y + max(0, (h - mh) // 2), mw, mh)
            theme.move_window(self.win, *self._pos)
            self.scrim.lift()
            self.win.lift()
        except tk.TclError:
            pass

    def refit(self):
        self.place()

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close()

        def gone():
            for w in (self.win, self.scrim):
                try:
                    w.destroy()
                except tk.TclError:
                    pass

        def step(t):
            try:
                self.scrim.attributes("-alpha", 0.55 * (1 - t))
                self.win.attributes("-alpha", 1 - t)
            except tk.TclError:
                pass

        try:
            animate(self.win, 160, step, gone)
        except tk.TclError:
            gone()
