"""Small home-made widgets in the Dictate style (flat, dark or light, Segoe UI).
Plain Tk widgets look like Windows 95, so the windows are built from these instead."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from dictate.ui import theme
from dictate.ui.theme import FONT, FONT_SEMI, Palette


def mix(a: str, b: str, t: float) -> str:
    """Blend colour a toward colour b by t (0..1). Tk has no see-through colours, so the
    design's white-at-6 % fills become solid colours mixed with the background."""
    ra, rb = theme.rgb(a), theme.rgb(b)
    return "#%02x%02x%02x" % tuple(int(ra[i] + (rb[i] - ra[i]) * t) for i in range(3))


def fg_mix(pal: Palette, base: str, t: float) -> str:
    """Background `base` with the text colour laid over it at strength t."""
    return mix(base, pal.text, t)


def apply_ttk_style(root: tk.Misc, pal: Palette) -> None:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    field = fg_mix(pal, pal.card, 0.06)
    style.configure("D.TCombobox", fieldbackground=field, background=field, foreground=pal.text,
                    arrowcolor=pal.text2, bordercolor=pal.line, lightcolor=field, darkcolor=field,
                    selectbackground=field, selectforeground=pal.text, padding=(8, 5))
    style.map("D.TCombobox", fieldbackground=[("readonly", field)], foreground=[("readonly", pal.text)],
              bordercolor=[("focus", pal.accent)], arrowcolor=[("active", pal.text)])
    style.configure("D.Horizontal.TScale", background=pal.card, troughcolor=fg_mix(pal, pal.card, 0.12),
                    bordercolor=pal.card, lightcolor=pal.card, darkcolor=pal.card)
    root.option_add("*TCombobox*Listbox.background", pal.card)
    root.option_add("*TCombobox*Listbox.foreground", pal.text)
    root.option_add("*TCombobox*Listbox.selectBackground", pal.accent)
    root.option_add("*TCombobox*Listbox.selectForeground", pal.accent_text)
    root.option_add("*TCombobox*Listbox.font", (FONT, 10))
    root.option_add("*TCombobox*Listbox.borderWidth", 0)


class FlatButton(tk.Label):
    """kind: primary (blue), ghost (outlined), link (text only)."""

    def __init__(self, parent, pal: Palette, text: str, command: Callable[[], None] | None = None,
                 kind: str = "ghost", bg: str | None = None, width: int | None = None, **kw):
        self.pal, self.kind, self.command = pal, kind, command
        self.base_bg = bg or pal.card
        self._enabled = True
        colours = self._colours()
        super().__init__(parent, text=text, cursor="hand2", font=(FONT_SEMI if kind == "primary" else FONT, 10),
                         bg=colours[0], fg=colours[2], padx=14 if kind != "link" else 2, pady=5,
                         highlightthickness=1 if kind == "ghost" else 0,
                         highlightbackground=colours[3], highlightcolor=colours[3], bd=0, **kw)
        if width:
            self.configure(width=width)
        self.bind("<Enter>", lambda e: self._paint(True))
        self.bind("<Leave>", lambda e: self._paint(False))
        self.bind("<ButtonRelease-1>", self._click)

    def _colours(self, hover=False):
        p = self.pal
        if self.kind == "primary":
            bg = mix(p.accent, "#ffffff", 0.12) if hover else p.accent
            return bg, bg, p.accent_text, bg
        if self.kind == "link":
            return self.base_bg, self.base_bg, (p.text if hover else p.accent), self.base_bg
        bg = fg_mix(p, self.base_bg, 0.10 if hover else 0.04)
        return bg, bg, p.text, fg_mix(p, self.base_bg, 0.18 if hover else 0.10)

    def _paint(self, hover: bool):
        if not self._enabled:
            return
        bg, _, fg, border = self._colours(hover)
        self.configure(bg=bg, fg=fg, highlightbackground=border, highlightcolor=border)

    def _click(self, _e=None):
        if self._enabled and self.command:
            self.command()

    def set_enabled(self, on: bool):
        self._enabled = on
        if on:
            self._paint(False)
            self.configure(cursor="hand2")
        else:
            self.configure(fg=self.pal.text3, cursor="arrow")

    def set_text(self, text: str):
        self.configure(text=text)


class Switch(tk.Canvas):
    """An on/off switch like Windows 11's."""

    def __init__(self, parent, pal: Palette, value: bool = False, command=None, bg: str | None = None):
        s = theme.ui_scale(parent)
        self.w, self.h = int(40 * s), int(20 * s)
        super().__init__(parent, width=self.w, height=self.h, bg=bg or pal.card, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.pal, self.value, self.command = pal, value, command
        self.bind("<ButtonRelease-1>", self._toggle)
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h, p = self.w, self.h, self.pal
        on = self.value
        fill = p.accent if on else fg_mix(p, self["bg"], 0.18)
        r = h / 2
        self.create_oval(0, 0, h, h, fill=fill, outline=fill)
        self.create_oval(w - h, 0, w, h, fill=fill, outline=fill)
        self.create_rectangle(r, 0, w - r, h, fill=fill, outline=fill)
        k = h * 0.3
        cx = w - r if on else r
        self.create_oval(cx - k, r - k, cx + k, r + k, fill=p.accent_text if on else p.text, outline="")

    def _toggle(self, _e=None):
        self.set(not self.value)
        if self.command:
            self.command(self.value)

    def set(self, value: bool):
        self.value = bool(value)
        self._draw()


class Segmented(tk.Frame):
    """A row of options where exactly one is picked (like radio buttons, but neater)."""

    def __init__(self, parent, pal: Palette, options: list[tuple[str, str]], value: str,
                 command=None, bg: str | None = None):
        base = bg or pal.card
        super().__init__(parent, bg=fg_mix(pal, base, 0.07), padx=2, pady=2)
        self.pal, self.value, self.command, self.base = pal, value, command, base
        self.labels: dict[str, tk.Label] = {}
        for key, text in options:
            lab = tk.Label(self, text=text, font=(FONT, 10), padx=12, pady=3, cursor="hand2", bd=0)
            lab.pack(side="left", padx=1)
            lab.bind("<ButtonRelease-1>", lambda e, k=key: self.set(k, notify=True))
            self.labels[key] = lab
        self._paint()

    def _paint(self):
        p = self.pal
        track = fg_mix(p, self.base, 0.07)
        for key, lab in self.labels.items():
            if key == self.value:
                lab.configure(bg=p.accent, fg=p.accent_text, font=(FONT_SEMI, 10))
            else:
                lab.configure(bg=track, fg=p.text2, font=(FONT, 10))

    def set(self, key: str, notify: bool = False):
        self.value = key
        self._paint()
        if notify and self.command:
            self.command(key)


class LevelMeter(tk.Canvas):
    """A horizontal bar that shows how loud the microphone is."""

    def __init__(self, parent, pal: Palette, width: int = 220, bg: str | None = None):
        s = theme.ui_scale(parent)
        self.w, self.h = int(width * s), int(8 * s)
        super().__init__(parent, width=self.w, height=self.h, bg=bg or pal.card, highlightthickness=0, bd=0)
        self.pal = pal
        self._v = 0.0
        self.set(0)

    def set(self, value: float, good: bool = False):
        self._v = 0.6 * self._v + 0.4 * max(0.0, min(1.0, value))
        self.delete("all")
        w, h, p = self.w, self.h, self.pal
        track = fg_mix(p, self["bg"], 0.10)
        self._pill(0, w, track)
        fill_w = max(h, int(w * self._v)) if self._v > 0.02 else 0
        if fill_w:
            self._pill(0, fill_w, p.green if good else p.accent)

    def _pill(self, x0, x1, colour):
        h = self.h
        self.create_oval(x0, 0, x0 + h, h - 1, fill=colour, outline=colour)
        self.create_oval(x1 - h, 0, x1 - 1, h - 1, fill=colour, outline=colour)
        if x1 - x0 > h:
            self.create_rectangle(x0 + h / 2, 0, x1 - h / 2, h - 1, fill=colour, outline=colour)


def kbd_text(hotkey: str) -> str:
    names = {"ctrl": "Ctrl", "win": "Win", "alt": "Alt", "shift": "Shift", "space": "Space", "esc": "Esc",
             "caps_lock": "Caps Lock", "page_up": "Page Up", "page_down": "Page Down"}
    return " + ".join(names.get(k, k.upper() if len(k) <= 3 else k.capitalize())
                      for k in hotkey.lower().split("+") if k)


class KeyChips(tk.Frame):
    """Shows a hotkey as little key caps: [Ctrl] + [Win]."""

    def __init__(self, parent, pal: Palette, hotkey: str, bg: str | None = None):
        self.base = bg or pal.card
        super().__init__(parent, bg=self.base)
        self.pal = pal
        self.set(hotkey)

    def set(self, hotkey: str, waiting: bool = False):
        for w in self.winfo_children():
            w.destroy()
        p = self.pal
        if waiting:
            tk.Label(self, text="Press your new keys together…", font=(FONT, 10, "italic"),
                     bg=self.base, fg=p.accent).pack(side="left")
            return
        parts = kbd_text(hotkey).split(" + ")
        for i, part in enumerate(parts):
            if i:
                tk.Label(self, text="+", font=(FONT, 10), bg=self.base, fg=p.text2).pack(side="left", padx=4)
            tk.Label(self, text=part, font=(FONT_SEMI, 10), bg=fg_mix(p, self.base, 0.08), fg=p.text,
                     padx=9, pady=2, highlightthickness=1,
                     highlightbackground=fg_mix(p, self.base, 0.16)).pack(side="left")


# Shortcuts that Windows or most apps already use. Warn before taking one of them.
CLASHES = {
    frozenset({"win", "h"}): "Windows uses Win + H for its own voice typing.",
    frozenset({"alt", "tab"}): "Alt + Tab switches windows.",
    frozenset({"win", "d"}): "Win + D shows the desktop.",
    frozenset({"win", "l"}): "Win + L locks the PC.",
    frozenset({"win", "e"}): "Win + E opens File Explorer.",
    frozenset({"win", "r"}): "Win + R opens Run.",
    frozenset({"win", "v"}): "Win + V opens clipboard history.",
    frozenset({"win", "shift", "s"}): "Win + Shift + S takes a screenshot.",
    frozenset({"ctrl", "c"}): "Ctrl + C is copy.", frozenset({"ctrl", "v"}): "Ctrl + V is paste.",
    frozenset({"ctrl", "x"}): "Ctrl + X is cut.", frozenset({"ctrl", "z"}): "Ctrl + Z is undo.",
    frozenset({"ctrl", "a"}): "Ctrl + A selects everything.", frozenset({"ctrl", "s"}): "Ctrl + S saves.",
    frozenset({"ctrl", "shift"}): "Ctrl + Shift changes the keyboard layout on some PCs.",
    frozenset({"alt", "shift"}): "Alt + Shift changes the keyboard language on many PCs.",
}


def hotkey_warning(keys: frozenset[str]) -> str:
    from dictate.hotkey import MODIFIERS

    if keys in CLASHES:
        return CLASHES[keys] + " It may do both."
    if len(keys) == 1:
        k = next(iter(keys))
        if k in MODIFIERS or (len(k) == 1):
            return "A single key will go off while you type. Two keys together are safer."
    if not keys & MODIFIERS and any(len(k) == 1 for k in keys):
        return "Letter keys without Ctrl, Alt or Win will go off while you type."
    return ""


class HotkeyCapture:
    """Records the next key combination pressed anywhere (the Win key included).
    on_done(hotkey_text) is called on the Tk thread when all keys are let go."""

    def __init__(self, root: tk.Misc, on_done: Callable[[str], None], before=None, after=None):
        self.root, self.on_done = root, on_done
        self.before, self.after = before, after
        self._listener = None

    def start(self):
        from pynput import keyboard

        from dictate.hotkey import key_name

        if self.before:
            self.before()
        down: set[str] = set()
        best: set[str] = set()

        def press(key):
            name = key_name(key)
            if name is None:
                return
            if name == "esc" and not down:
                self.root.after(0, lambda: self._finish(""))
                return False
            down.add(name)
            if len(down) >= len(best):
                best.clear()
                best.update(down)

        def release(key):
            name = key_name(key)
            down.discard(name)
            if not down and best:
                order = ["ctrl", "alt", "shift", "win"]
                keys = sorted(best, key=lambda k: (order.index(k) if k in order else 9, k))
                text = "+".join(keys)
                self.root.after(0, lambda: self._finish(text))
                return False

        self._listener = keyboard.Listener(on_press=press, on_release=release, suppress=False)
        self._listener.daemon = True
        self._listener.start()

    def _finish(self, text: str):
        if self.after:
            # Let the keys settle before the real hotkey listens again.
            self.root.after(400, self.after)
        self.on_done(text)

    def cancel(self):
        if self._listener:
            self._listener.stop()
        if self.after:
            self.after()


class ScrollArea(tk.Frame):
    """A frame whose content scrolls when the window is smaller than it. Put children in
    .inner. A thin scrollbar appears only when it's needed; the mouse wheel scrolls it."""

    def __init__(self, parent, pal: Palette, bg: str | None = None):
        bg = bg or pal.window
        super().__init__(parent, bg=bg)
        s = theme.ui_scale(parent)
        self.pal, self.bg = pal, bg
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.bar = tk.Canvas(self, width=int(8 * s), bg=bg, highlightthickness=0, bd=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._bar_shown = False
        self._drag: tuple[int, float] | None = None
        self.inner.bind("<Configure>", lambda e: self._update())
        self.canvas.bind("<Configure>", self._resize)
        top = self.winfo_toplevel()  # every widget in the window has it in its bindtags
        top.bind("<MouseWheel>", self._on_wheel, add="+")
        top.bind("<Button-4>", lambda e: self._scroll(-1), add="+")
        top.bind("<Button-5>", lambda e: self._scroll(1), add="+")
        self.bar.bind("<ButtonPress-1>", self._bar_press)
        self.bar.bind("<B1-Motion>", self._bar_drag)

    def _resize(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)
        self._update()

    def _update(self):
        self.canvas.configure(scrollregion=(0, 0, self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()))
        need = self.inner.winfo_reqheight() > self.canvas.winfo_height() + 1
        if need != self._bar_shown:
            self._bar_shown = need
            if need:
                self.bar.pack(side="right", fill="y", padx=(6, 0))
            else:
                self.bar.pack_forget()
                self.canvas.yview_moveto(0)
        self._draw_bar()

    def _draw_bar(self):
        self.bar.delete("all")
        if not self._bar_shown:
            return
        top, bottom = self.canvas.yview()
        h = max(1, self.bar.winfo_height())
        w = int(self.bar["width"])
        y0, y1 = top * h, max(top * h + 20, bottom * h)
        colour = fg_mix(self.pal, self.bg, 0.22)
        r = w / 2
        self.bar.create_oval(1, y0, w - 1, y0 + w - 2, fill=colour, outline=colour)
        self.bar.create_oval(1, y1 - w + 2, w - 1, y1, fill=colour, outline=colour)
        self.bar.create_rectangle(1, y0 + r, w - 1, y1 - r, fill=colour, outline=colour)

    def scroll_to_top(self):
        self.canvas.yview_moveto(0)
        self._draw_bar()

    def _on_wheel(self, event):
        self._scroll(-1 if event.delta > 0 else 1)

    def _scroll(self, steps: int):
        if self._bar_shown:
            self.canvas.yview_scroll(steps * 3, "units")
            self._draw_bar()

    def _bar_press(self, event):
        self._drag = (event.y, self.canvas.yview()[0])

    def _bar_drag(self, event):
        if self._drag is None:
            return
        y, start = self._drag
        h = max(1, self.bar.winfo_height())
        self.canvas.yview_moveto(start + (event.y - y) / h)
        self._draw_bar()


# --------------------------------------------------------------------------- icons, radios, modals
class IconButton(tk.Canvas):
    """A small round icon button drawn with lines, so it looks the same on every PC.
    icon: pencil | bin | plus | info | more | close"""

    def __init__(self, parent, pal: Palette, icon: str, command: Callable[[], None] | None = None,
                 bg: str | None = None, size: int = 28, tip: str = ""):
        s = theme.ui_scale(parent)
        self.n = int(size * s)
        self.base = bg or pal.card
        super().__init__(parent, width=self.n, height=self.n, bg=self.base, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.pal, self.icon, self.command, self.s = pal, icon, command, s
        self._hover = False
        self._enabled = True
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self._draw()

    def _set_hover(self, on: bool):
        self._hover = on
        self._draw()

    def _click(self, _e=None):
        if self._enabled and self.command:
            self.command()

    def set_enabled(self, on: bool):
        self._enabled = on
        self.configure(cursor="hand2" if on else "arrow")
        self._draw()

    def _draw(self):
        self.delete("all")
        n, p = self.n, self.pal
        if self._hover and self._enabled:
            c = fg_mix(p, self.base, 0.12)
            self.create_oval(1, 1, n - 1, n - 1, fill=c, outline=c)
        col = (p.text if self._hover else p.text2) if self._enabled else p.text3
        w = max(1.4, 1.5 * self.s)
        m = n / 2
        u = n / 28  # drawing unit
        if self.icon == "pencil":
            self.create_line(m - 6 * u, m + 6 * u, m + 5 * u, m - 5 * u, fill=col, width=w * 2.2, capstyle="butt")
            self.create_line(m - 7 * u, m + 7 * u, m - 5.5 * u, m + 5.5 * u, fill=col, width=w)
        elif self.icon == "bin":
            self.create_line(m - 7 * u, m - 5 * u, m + 7 * u, m - 5 * u, fill=col, width=w)
            self.create_line(m - 2.5 * u, m - 7 * u, m + 2.5 * u, m - 7 * u, fill=col, width=w)
            self.create_polygon(m - 5 * u, m - 4 * u, m + 5 * u, m - 4 * u, m + 4 * u, m + 7 * u,
                                m - 4 * u, m + 7 * u, outline=col, fill="", width=w)
            self.create_line(m, m - 1.5 * u, m, m + 4.5 * u, fill=col, width=w * 0.8)
        elif self.icon == "plus":
            self.create_line(m - 6 * u, m, m + 6 * u, m, fill=col, width=w)
            self.create_line(m, m - 6 * u, m, m + 6 * u, fill=col, width=w)
        elif self.icon == "close":
            self.create_line(m - 5 * u, m - 5 * u, m + 5 * u, m + 5 * u, fill=col, width=w)
            self.create_line(m - 5 * u, m + 5 * u, m + 5 * u, m - 5 * u, fill=col, width=w)
        elif self.icon == "more":
            for dx in (-5, 0, 5):
                r = 1.5 * u + 0.5
                self.create_oval(m + dx * u - r, m - r, m + dx * u + r, m + r, fill=col, outline=col)
        elif self.icon == "info":
            r = 8 * u
            self.create_oval(m - r, m - r, m + r, m + r, outline=col, width=w)
            self.create_line(m, m - 1 * u, m, m + 4.5 * u, fill=col, width=w)
            d = 1.1 * u + 0.4
            self.create_oval(m - d, m - 4 * u - d, m + d, m - 4 * u + d, fill=col, outline=col)


class Radio(tk.Canvas):
    """A round radio dot."""

    def __init__(self, parent, pal: Palette, on: bool = False, bg: str | None = None):
        s = theme.ui_scale(parent)
        self.n = int(18 * s)
        super().__init__(parent, width=self.n, height=self.n, bg=bg or pal.card, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.pal = pal
        self.set(on)

    def set(self, on: bool):
        self.on = on
        self.delete("all")
        n, p = self.n, self.pal
        if on:
            self.create_oval(1, 1, n - 1, n - 1, fill=p.accent, outline=p.accent)
            k = n * 0.2
            self.create_oval(n / 2 - k, n / 2 - k, n / 2 + k, n / 2 + k, fill=p.accent_text, outline="")
        else:
            self.create_oval(1.5, 1.5, n - 1.5, n - 1.5, outline=fg_mix(p, self["bg"], 0.35), width=1.5)


class Tag(tk.Label):
    """A small rounded-looking label: tone = accent | amber | green | muted."""

    def __init__(self, parent, pal: Palette, text: str, tone: str = "accent", bg: str | None = None):
        base = bg or pal.card
        colour = {"accent": pal.accent, "amber": pal.amber, "green": pal.green, "muted": pal.text2}[tone]
        super().__init__(parent, text=text, font=(FONT, 8), bg=mix(base, colour, 0.16), fg=colour,
                         padx=7, pady=1)


class Modal:
    """A dialog over its window, in the app's dark style: the window behind is dimmed and
    can't be used until the dialog closes. Put content in .body and buttons in .foot.
    Esc, the close button or a click on the dimmed area closes it."""

    def __init__(self, owner: tk.Misc, pal: Palette, title: str, width: int = 460,
                 on_close: Callable[[], None] | None = None, subtitle: str = ""):
        self.owner = owner.winfo_toplevel()
        self.pal, self.on_close = pal, on_close
        self.s = s = theme.ui_scale(owner)
        self.closed = False
        self.width = int(width * s)
        o = self.owner
        self.scrim = tk.Toplevel(o, bg="#000000")
        self.scrim.withdraw()
        self.scrim.overrideredirect(True)
        try:
            self.scrim.attributes("-alpha", 0.55)
        except tk.TclError:
            pass
        self.scrim.bind("<ButtonRelease-1>", lambda e: self.close())
        self.win = win = tk.Toplevel(o, bg=pal.line)
        win.withdraw()  # shown only once it's in place (never flashes at the top-left corner)
        win.overrideredirect(True)
        win.transient(o)
        frame = tk.Frame(win, bg=pal.card, padx=int(22 * s), pady=int(18 * s))
        frame.pack(fill="both", expand=True, padx=1, pady=1)
        head = tk.Frame(frame, bg=pal.card)
        head.pack(fill="x")
        IconButton(head, pal, "close", command=self.close, size=26).pack(side="right", anchor="n")
        tk.Label(head, text=title, font=(FONT_SEMI, 14), bg=pal.card, fg=pal.text, anchor="w").pack(fill="x")
        if subtitle:
            tk.Label(frame, text=subtitle, font=(FONT, 9), bg=pal.card, fg=pal.text2, anchor="w", justify="left",
                     wraplength=self.width - int(48 * s)).pack(fill="x", pady=(2, 0))
        self.body = tk.Frame(frame, bg=pal.card)
        self.body.pack(fill="both", expand=True, pady=(int(14 * s), 0))
        self.foot = tk.Frame(frame, bg=pal.card)
        self.foot.pack(fill="x", pady=(int(18 * s), 0))
        win.bind("<Escape>", lambda e: self.close())
        self._where = None
        self.place()
        win.after(10, self._show)
        win.after(200, self._follow)

    def _follow(self):
        """Keep the dialog centred on its window if that is moved or resized."""
        if self.closed:
            return
        try:
            o = self.owner
            where = (o.winfo_rootx(), o.winfo_rooty(), o.winfo_width(), o.winfo_height())
            if where != self._where:
                self.place()
            self.win.after(200, self._follow)
        except tk.TclError:
            self.close()

    def _show(self):
        if self.closed:
            return
        self.place()
        self.scrim.deiconify()
        self.win.deiconify()
        self.place()  # again once on screen: Windows may ignore a position set while hidden
        theme.style_window(self.win, self.pal, rounded=True)
        self.win.lift()
        try:
            self.win.grab_set()
        except tk.TclError:
            pass
        self.win.focus_force()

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
            theme.move_window(self.win, x + (w - mw) // 2, y + max(0, (h - mh) // 2), mw, mh)
            self.scrim.lift()
            self.win.lift()
        except tk.TclError:
            pass

    def refit(self):
        """Call after changing the content, so the dialog grows or shrinks to fit."""
        self.place()

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        for w in (self.win, self.scrim):
            try:
                w.destroy()
            except tk.TclError:
                pass
        if self.on_close:
            self.on_close()
