"""Turns hotkey presses and releases into start / stop / cancel.

mode = "smart" (default) gives both ways of dictating at once:
  * Hold the keys while you talk. Let go and it stops and types.
  * Double-tap the keys: recording stays on, hands-free. A single tap stops it.
  * Optional hands-free shortcut (handsfree_hotkey): press it to start hands-free, press again to stop.
  * One quick tap on its own is treated as an accident and does nothing.
Recording starts the moment the keys go down, so no words are lost while it works out
whether you are holding or tapping.

mode = "toggle": press once to start, press again to stop.
mode = "hold":   hold while talking, release to stop.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

HOLD_MIN = 0.35        # a press longer than this is "holding"
DOUBLE_TAP_GAP = 0.40  # the second tap must come within this many seconds


class Gestures:
    def __init__(self, mode: str, start: Callable[[], None], stop: Callable[[], None],
                 cancel: Callable[[], None], on_locked: Callable[[], None] = lambda: None,
                 clock: Callable[[], float] = time.monotonic, timer_factory=threading.Timer):
        self.mode = mode
        self._start, self._stop, self._cancel, self._on_locked = start, stop, cancel, on_locked
        self._clock = clock
        self._timer_factory = timer_factory
        self._lock = threading.RLock()
        self.state = "idle"  # idle | held | tap_wait | locked | stopping | (toggle) on
        self._pressed_at = 0.0
        self._timer = None
        self._ignore_release = False

    # -- events from the hotkey listener -------------------------------------------
    def press(self) -> None:
        with self._lock:
            if self.mode == "toggle":
                if self.state == "on":
                    self.state = "idle"
                    self._stop()
                else:
                    self.state = "on"
                    self._start()
                return
            if self.mode == "hold":
                self.state = "held"
                self._start()
                return
            # smart
            self._ignore_release = False
            if self.state == "idle":
                self.state = "held"
                self._pressed_at = self._clock()
                self._start()
            elif self.state == "tap_wait":  # second tap of a double-tap: lock it on
                self._cancel_timer()
                self.state = "locked"
                self._ignore_release = True
                self._on_locked()
            elif self.state == "locked":  # single tap while hands-free: stop when the keys come up
                # (on release, so a longer hands-free shortcut that includes these keys can claim it)
                self.state = "stopping"

    def release(self) -> None:
        with self._lock:
            if self.mode == "toggle":
                return
            if self.mode == "hold":
                if self.state == "held":
                    self.state = "idle"
                    self._stop()
                return
            if self._ignore_release:
                self._ignore_release = False
                return
            if self.state == "stopping":
                self.state = "idle"
                self._stop()
                return
            if self.state != "held":
                return
            if self._clock() - self._pressed_at >= HOLD_MIN:
                self.state = "idle"  # it was hold-to-talk
                self._stop()
            else:  # a quick tap: wait to see whether a second tap follows
                self.state = "tap_wait"
                self._timer = self._timer_factory(DOUBLE_TAP_GAP, self._tap_timeout)
                self._timer.daemon = True
                self._timer.start()

    def handsfree_key(self) -> None:
        """The hands-free shortcut: start hands-free, or stop if already recording.
        It may contain the main keys (e.g. ctrl+win+space), so their press has already
        been seen: a recording they just started becomes hands-free instead."""
        with self._lock:
            if self.mode == "smart":
                if self.state == "idle":
                    self.state = "locked"
                    self._ignore_release = False
                    self._start()
                    self._on_locked()
                elif self.state in ("held", "tap_wait"):
                    self._cancel_timer()
                    self.state = "locked"
                    self._ignore_release = True  # the main keys' release must not stop it
                    self._on_locked()
                elif self.state in ("locked", "stopping"):
                    self.state = "idle"
                    self._ignore_release = True
                    self._stop()
                return
            if self.state in ("on", "held"):
                self.state = "idle"
                self._stop()
            else:
                self.state = "on"
                self._start()
                self._on_locked()

    def external_start(self) -> None:
        """Recording was started from the tray menu: the next hotkey press should stop it."""
        with self._lock:
            self._cancel_timer()
            self._ignore_release = False
            self.state = {"smart": "locked", "toggle": "on"}.get(self.mode, "idle")

    def abandon(self) -> None:
        """The recording ended without the hotkey (nothing heard, or a pill button was clicked).
        If the keys are still held, their release must not start or stop anything."""
        with self._lock:
            self._cancel_timer()
            held = self.state == "held"
            self.state = "idle"
            self._ignore_release = held and self.mode == "smart"

    def reset(self) -> None:
        """Forget everything (used when dictation is paused)."""
        with self._lock:
            self._cancel_timer()
            self.state = "idle"
            self._ignore_release = False

    # -- internals -----------------------------------------------------------------
    def _tap_timeout(self) -> None:
        with self._lock:
            if self.state == "tap_wait":  # a lone accidental tap: throw the audio away
                self.state = "idle"
                self._cancel()

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
