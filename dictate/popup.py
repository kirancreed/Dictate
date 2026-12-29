"""The copy popup, shown when no text box was selected: the text is already on the clipboard.

  ┌───────────────────────────────────────────────┐
  │ [glyph] (tick) Copied to clipboard     Paused  ✕ │
  │ Let's move the design review to 2:30 PM…      │   (up to 4 lines, then fades)
  │ [Copy again] [Edit]             Ctrl+V to paste│
  └▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔ (closes in 8 s) ─────┘

It sits at the bottom centre of the screen the mouse is on, above the taskbar. Hovering stops
the countdown. Edit opens the text in a small box to fix it and copy it again.
One window is made at start-up and reused, so showing it never takes the keyboard away from
the app you are in. All methods must be called on the Tk main thread.
"""
from __future__ import annotations

import sys
import time
import tkinter as tk

from dictate.ui import theme
from dictate.ui.glyph import glyph
from dictate.ui.theme import FONT, FONT_SEMI
from dictate.ui.widgets import FlatButton, fg_mix

IS_WIN = sys.platform == "win32"
W = 380
LINE = 20.25
MAX_LINES = 4


def wrap(text: str, font, width: float) -> list[str]:
    lines: list[str] = []
    for para in text.splitlines() or [""]:
        cur = ""
        for word in para.split(" "):
            test = f"{cur} {word}" if cur else word
            if font.getlength(test) <= width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


class ToastRenderer:
    def __init__(self, pal: theme.Palette, scale: float):
        self.pal, self.s = pal, scale

    def layout(self, text: str) -> dict:
        s = self.s
        f = theme.pil_font(13.5 * s)
        lines = wrap(text, f, (W - 30) * s)
        n = min(MAX_LINES, len(lines))
        body_top = 13 + 28 + 6
        footer_top = body_top + n * LINE + 10
        height = footer_top + 28 + 15
        f_btn = theme.pil_font(12 * s, "semibold")
        b1w = (f_btn.getlength("Copied") + 15 * s) / s + 22   # "Copied" plus a drawn check
        b1w = max(b1w, f_btn.getlength("Copy again") / s + 22)
        b2w = f_btn.getlength("Edit") / s + 22
        return {
            "lines": lines, "n": n, "overflow": len(lines) > MAX_LINES, "body_top": body_top,
            "footer_top": footer_top, "height": height,
            "close": (W - 15 - 28, 13, W - 15, 41),
            "copy": (15, footer_top, 15 + b1w, footer_top + 28),
            "edit": (15 + b1w + 6, footer_top, 15 + b1w + 6 + b2w, footer_top + 28),
        }

    def render(self, text: str, lay: dict, hover: str | None, paused: bool, progress: float,
               copied_flash: bool):
        from PIL import Image, ImageDraw

        s, p = self.s, self.pal
        SS = 2
        k = s * SS
        Wp, Hp = int(W * s), int(lay["height"] * s)
        surface = theme.rgb(p.window if p.name == "light" else "#181a20")
        img = Image.new("RGB", (Wp * SS, Hp * SS), surface)
        d = ImageDraw.Draw(img, "RGBA")  # "RGBA" mode blends see-through colours
        text_c = theme.rgb(p.text)

        def a(alpha, base=text_c):
            return tuple(base) + (int(255 * alpha),)

        # header: glyph, green tick, "Copied to clipboard"
        cy = (13 + 14) * k
        g = glyph(int(16 * k), a(0.82))
        img.paste(g, (int(15 * k), int(cy - 8 * k)), g)
        bx = (15 + 16 + 9 + 7.5) * k
        green = theme.rgb(p.green)
        d.ellipse((bx - 7.5 * k, cy - 7.5 * k, bx + 7.5 * k, cy + 7.5 * k), fill=green + (40,))
        d.line(((bx - 3 * k, cy + 0.2 * k), (bx - 0.8 * k, cy + 2.3 * k), (bx + 3.2 * k, cy - 2 * k)),
               fill=green + (255,), width=int(1.6 * k), joint="curve")
        f_head = theme.pil_font(12 * k, "semibold")
        d.text((bx + 13 * k, cy), "Copied to clipboard", font=f_head, fill=a(0.92), anchor="lm")

        # close button (28 x 28)
        x0, y0, x1, y1 = [v * k for v in lay["close"]]
        if hover == "close":
            d.rounded_rectangle((x0, y0, x1, y1), radius=6 * k, fill=a(0.08))
        ccx, ccy, r = (x0 + x1) / 2, (y0 + y1) / 2, 4.5 * k
        xc = a(0.92 if hover == "close" else 0.6)
        d.line(((ccx - r, ccy - r), (ccx + r, ccy + r)), fill=xc, width=int(1.4 * k))
        d.line(((ccx + r, ccy - r), (ccx - r, ccy + r)), fill=xc, width=int(1.4 * k))
        if paused:
            f_tag = theme.pil_font(10.5 * k, "semibold")
            tw = f_tag.getlength("Paused")
            tx1 = x0 - 6 * k
            tx0 = tx1 - tw - 14 * k
            d.rounded_rectangle((tx0, ccy - 9 * k, tx1, ccy + 9 * k), radius=9 * k, fill=a(0.06),
                                outline=a(0.10), width=max(1, int(k)))
            d.text(((tx0 + tx1) / 2, ccy), "Paused", font=f_tag, fill=a(0.6), anchor="mm")

        # body text, fading out after 4 lines
        f_body = theme.pil_font(13.5 * k)
        body = Image.new("RGBA", (int((W - 30) * k), int(lay["n"] * LINE * k)), (0, 0, 0, 0))
        bd = ImageDraw.Draw(body)
        for i, line in enumerate(lay["lines"][: lay["n"]]):
            bd.text((0, (i + 0.5) * LINE * k), line, font=f_body, fill=a(0.88), anchor="lm")
        if lay["overflow"]:
            mask = Image.new("L", body.size, 255)
            md = ImageDraw.Draw(mask)
            h = body.height
            start = int(h * 0.56)
            for y in range(start, h):
                md.line((0, y, body.width, y), fill=int(255 * (1 - (y - start) / (h - start))))
            alpha = body.getchannel("A")
            from PIL import ImageChops

            body.putalpha(ImageChops.multiply(alpha, mask))
        img.paste(body, (int(15 * k), int(lay["body_top"] * k)), body)

        # buttons
        f_btn = theme.pil_font(12 * k, "semibold")
        for key, label in (("copy", "Copied" if copied_flash else "Copy again"), ("edit", "Edit")):
            x0, y0, x1, y1 = [v * k for v in lay[key]]
            hov = hover == key
            d.rounded_rectangle((x0, y0, x1, y1), radius=7 * k, fill=a(0.10 if hov else 0.05),
                                outline=a(0.18 if hov else 0.10), width=max(1, int(k)))
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if key == "copy" and copied_flash:
                # "Copied" and a check mark drawn as lines (the UI font has no check character)
                col = green + (255,)
                tw, cw = f_btn.getlength(label), 15 * k
                tx = cx - (tw + cw) / 2
                d.text((tx, cy), label, font=f_btn, fill=col, anchor="lm")
                mx = tx + tw + 6 * k
                d.line(((mx, cy + 0.3 * k), (mx + 2.6 * k, cy + 2.9 * k), (mx + 8 * k, cy - 2.8 * k)),
                       fill=col, width=max(1, int(1.6 * k)), joint="curve")
            else:
                col = a(1.0 if hov else 0.88)
                d.text((cx, cy), label, font=f_btn, fill=col, anchor="mm")

        # "Ctrl+V to paste" hint, secondary text at ~60 %
        fy = (lay["footer_top"] + 14) * k
        f_hint = theme.pil_font(11.5 * k)
        f_kbd = theme.pil_font(11 * k, "semibold")
        rest = " to paste"
        rw = f_hint.getlength(rest)
        kw = f_kbd.getlength("Ctrl+V") + 10 * k
        xr = (W - 15) * k
        d.text((xr, fy), rest, font=f_hint, fill=a(0.6), anchor="rm")
        kx1 = xr - rw - 2 * k
        d.rounded_rectangle((kx1 - kw, fy - 9 * k, kx1, fy + 9 * k), radius=4 * k, fill=a(0.06),
                            outline=a(0.12), width=max(1, int(k)))
        d.text((kx1 - kw / 2, fy), "Ctrl+V", font=f_kbd, fill=a(0.75), anchor="mm")

        # countdown bar along the bottom edge
        accent = theme.rgb(p.accent)
        by = Hp * SS - 3 * k
        d.rectangle((0, by, Wp * SS, Hp * SS), fill=a(0.05))
        if progress > 0:
            d.rectangle((0, by, int(Wp * SS * progress), Hp * SS), fill=accent + (int(255 * (0.7 if paused else 1)),))
        return img.resize((Wp, Hp), Image.LANCZOS)


class Toast:
    def __init__(self, root: tk.Tk, theme_name: str = "auto"):
        self.root = root
        self.pal = theme.palette(theme_name)
        self.scale = theme.ui_scale(root)
        self.renderer = ToastRenderer(self.pal, self.scale)
        self.text = ""
        self.seconds = 8.0
        self.left = 0.0
        self.hover: str | None = None
        self.inside = False
        self.editing = False
        self.copied_until = 0.0
        self._job = None
        self._last = time.monotonic()
        self._photo = None
        self.lay: dict = {}
        self.pos = (0, 0, 0, 0)

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=self.renderer.pal.window)
        self.canvas = tk.Canvas(win, highlightthickness=0, bd=0, bg=self.pal.window)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Motion>", self._motion)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None, inside=False))
        self.canvas.bind("<Enter>", lambda e: self._set_hover(self.hover, inside=True))
        self.canvas.bind("<ButtonRelease-1>", self._click)
        self.edit_frame: tk.Frame | None = None
        self.hwnd = None
        if IS_WIN:
            try:
                win.attributes("-alpha", 0.97)
                win.deiconify()
                win.update_idletasks()
                self.hwnd = theme.hwnd_of(win)
                import ctypes

                u = ctypes.windll.user32
                style = u.GetWindowLongW(self.hwnd, -20) | 0x00000080  # TOOLWINDOW: no taskbar button
                u.SetWindowLongW(self.hwnd, -20, style)
                theme.style_window(win, self.pal, rounded=True)
                u.ShowWindow(self.hwnd, 0)
            except Exception as exc:
                print(f"[popup] {exc}")
                self.hwnd = None

    # -- public ----------------------------------------------------------------------
    def show(self, text: str, seconds: float = 8) -> None:
        self._close_edit()
        self.text, self.seconds, self.left = text, max(2.0, float(seconds)), max(2.0, float(seconds))
        self.copied_until = 0.0
        self._copy()
        self.lay = self.renderer.layout(text)
        self._redraw()
        s = self.scale
        w, h = int(W * s), int(self.lay["height"] * s)
        left, top, right, bottom = theme.work_area(self.root)
        x = left + (right - left - w) // 2
        y = bottom - h - int(12 * s)
        self.pos = (x, y, w, h)
        if self.hwnd:
            theme.place_window(self.win, self.hwnd, x, y, w, h)
            theme.show_no_activate(self.hwnd)
            theme.place_window(self.win, self.hwnd, x, y, w, h)  # once more, after showing
        else:
            self.win.geometry(f"{w}x{h}+{x}+{y}")
            self.win.deiconify()
            self.win.lift()
        self._last = time.monotonic()
        if self._job is None:
            self._job = self.root.after(50, self._tick)

    def dismiss_if_idle(self) -> None:
        """A new dictation started: get out of the way, unless the text is being edited."""
        if not (self.editing or self.inside):
            self.hide()

    def hide(self) -> None:
        self._close_edit()
        if self._job:
            self.root.after_cancel(self._job)
            self._job = None
        if self.hwnd:
            import ctypes

            ctypes.windll.user32.ShowWindow(self.hwnd, 0)
        else:
            self.win.withdraw()

    # -- internals -------------------------------------------------------------------
    def _copy(self, text: str | None = None):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.text if text is None else text)
        self.root.update()  # keep it on the clipboard after the window closes

    def _redraw(self):
        from PIL import ImageTk

        paused = self.inside or self.editing
        img = self.renderer.render(self.text, self.lay, self.hover, paused and self.inside,
                                   self.left / self.seconds, time.monotonic() < self.copied_until)
        self._photo = ImageTk.PhotoImage(img)
        self.canvas.configure(width=img.width, height=img.height)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self._photo, anchor="nw")

    def _hit(self, x, y) -> str | None:
        s = self.scale
        for key in ("close", "copy", "edit"):
            x0, y0, x1, y1 = self.lay.get(key, (0, 0, 0, 0))
            if x0 * s <= x <= x1 * s and y0 * s <= y <= y1 * s:
                return key
        return None

    def _motion(self, e):
        self._set_hover(self._hit(e.x, e.y), inside=True)

    def _set_hover(self, key, inside: bool):
        if key == self.hover and inside == self.inside:
            return
        self.hover, self.inside = key, inside
        self.canvas.configure(cursor="hand2" if key else "")
        if not self.editing:
            self._redraw()

    def _click(self, e):
        key = self._hit(e.x, e.y)
        if key == "close":
            self.hide()
        elif key == "copy":
            self._copy()
            self.copied_until = time.monotonic() + 1.5
            self.left = self.seconds  # start the countdown again
            self._redraw()
        elif key == "edit":
            self._open_edit()

    def _tick(self):
        self._job = None
        now = time.monotonic()
        dt, self._last = now - self._last, now
        if not (self.inside or self.editing):
            self.left -= dt
        if self.left <= 0:
            self.hide()
            return
        if not self.editing:
            self._redraw()
        self._job = self.root.after(50, self._tick)

    # -- edit mode -------------------------------------------------------------------
    def _open_edit(self):
        p, s = self.pal, self.scale
        self.editing = True
        self.canvas.pack_forget()
        bg = p.window if p.name == "light" else "#181a20"
        f = self.edit_frame = tk.Frame(self.win, bg=bg, padx=int(15 * s), pady=int(13 * s))
        f.pack(fill="both", expand=True)
        top = tk.Frame(f, bg=bg)
        top.pack(fill="x")
        tk.Label(top, text="Edit text", font=(FONT_SEMI, 10), bg=bg, fg=p.text).pack(side="left")
        tk.Label(top, text="Ctrl+Enter to copy", font=(FONT, 9), bg=bg, fg=p.text2).pack(side="right")
        box_bg = fg_mix(p, bg, 0.05)
        box = self.edit_box = tk.Text(
            f, wrap="word", height=6, width=44, font=(FONT, 10), bg=box_bg, fg=p.text,
            insertbackground=p.text, relief="flat", padx=8, pady=6, highlightthickness=1,
            highlightbackground=fg_mix(p, bg, 0.12), highlightcolor=p.accent, selectbackground=p.accent,
            selectforeground=p.accent_text, undo=True)
        box.insert("1.0", self.text)
        box.pack(fill="both", expand=True, pady=(int(8 * s), int(10 * s)))
        row = tk.Frame(f, bg=bg)
        row.pack(fill="x")
        copy_btn = FlatButton(row, p, "Copy", kind="primary", bg=bg, command=self._edit_copy)
        copy_btn.pack(side="left")
        self.edit_copy_btn = copy_btn
        FlatButton(row, p, "Cancel", kind="ghost", bg=bg, command=self._edit_cancel).pack(side="left", padx=6)
        box.bind("<Control-Return>", lambda e: (self._edit_copy(), "break")[1])
        box.bind("<Escape>", lambda e: self._edit_cancel())
        # Taller window for the box; keep the bottom edge where it was.
        self.win.update_idletasks()
        x, y, w, h = self.pos
        new_h = max(h, int(250 * s))
        theme.place_window(self.win, self.hwnd, x, y + h - new_h, w, new_h)
        if IS_WIN and self.hwnd:
            import ctypes

            ctypes.windll.user32.SetForegroundWindow(self.hwnd)
        self.win.focus_force()
        box.focus_set()
        box.mark_set("insert", "end-1c")
        box.see("insert")

    def _edit_copy(self):
        self.text = self.edit_box.get("1.0", "end-1c").strip()
        self._copy()
        self.edit_copy_btn.set_text("Copied")
        self.root.after(700, self.hide)

    def _edit_cancel(self):
        self.hide()

    def _close_edit(self):
        if self.edit_frame is not None:
            self.edit_frame.destroy()
            self.edit_frame = None
            self.canvas.pack(fill="both", expand=True)
        self.editing = False


_toast: Toast | None = None


def show_popup(root: tk.Tk, text: str, seconds: float, theme_name: str = "auto") -> None:
    """Kept for older callers: show the popup (made on first use)."""
    global _toast
    if _toast is None:
        _toast = Toast(root, theme_name)
    _toast.show(text, seconds)
