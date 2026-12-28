"""Quiet the computer while you dictate (pause_media = true, the default).

When recording starts:
  1. Music and videos that Windows can control (Spotify, YouTube and other sites in Chrome / Edge /
     Firefox, the Media Player, VLC, ...) are paused, through the same media controls that the
     keyboard's play/pause key uses.
  2. Any other app still making sound is muted (only that app, in the Windows volume mixer).
When recording stops, exactly those apps are played / unmuted again. Nothing else is touched.

Uses two free packages, Windows only: winrt-Windows.Media.Control (pause/play) and pycaw (mute).
If either is missing or fails, dictation still works; the log says why.
All the work happens on one background thread, so it never slows the start of a recording.
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time


class MediaQuieter:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled and sys.platform == "win32"
        self._jobs: queue.Queue = queue.Queue()
        self._paused: list = []   # media sessions we paused
        self._muted: list = []    # app volumes we muted
        self._active = False
        if sys.platform == "win32":  # started even when off, so Settings can turn it on at once
            threading.Thread(target=self._run, daemon=True, name="media").start()

    # -- called from any thread -------------------------------------------------------
    def quiet(self, still_wanted=lambda: True) -> None:
        """still_wanted() is asked again on the media thread, so a recording that ended in the
        meantime never leaves your music paused."""
        if self.enabled:
            self._jobs.put(("quiet", still_wanted))

    def restore(self) -> None:
        if sys.platform == "win32":
            self._jobs.put(("restore", None))  # always: also undoes a pause made before it was turned off

    def shutdown(self, timeout: float = 2.0) -> None:
        """On quit: give back anything still paused or muted, so no app stays silent."""
        if sys.platform != "win32":
            return
        done = threading.Event()
        self._jobs.put(("restore", done.set))
        done.wait(timeout)

    # -- the media thread --------------------------------------------------------------
    def _run(self) -> None:
        self._init_com()
        while True:
            job, arg = self._jobs.get()
            # Coalesce: a quick start/stop/start only needs the latest state.
            callbacks = []
            try:
                while True:
                    if job == "restore" and arg:
                        callbacks.append(arg)
                    job, arg = self._jobs.get_nowait()
            except queue.Empty:
                pass
            try:
                if job == "quiet" and not self._active and arg():
                    self._active = True
                    self._pause_players()
                    time.sleep(0.15)  # give paused players a moment to fall silent
                    self._mute_others()
                elif job == "restore" and self._active:
                    self._active = False
                    self._unmute()
                    self._resume_players()
            except Exception as exc:
                print(f"[media] {exc}")
            for cb in callbacks:
                cb()

    def _init_com(self) -> None:
        try:
            if "comtypes" not in sys.modules:
                sys.coinit_flags = 0  # COINIT_MULTITHREADED for this thread, so WinRT can share it
            import comtypes

            try:
                comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
            except OSError:
                pass  # already set up on this thread
        except Exception as exc:
            print(f"[media] mute not available ({exc})")
        try:
            from winrt.runtime import ApartmentType, init_apartment

            try:
                init_apartment(ApartmentType.MULTI_THREADED)
            except Exception:
                pass  # already set up on this thread
        except Exception as exc:
            print(f"[media] pause not available ({exc})")

    def _pause_players(self) -> None:
        self._paused = []
        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as Manager,
                GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
            )
        except ImportError as exc:
            print(f"[media] can't pause players: {exc}. Run install.bat again to add it.")
            return
        manager = Manager.request_async().get()
        for session in manager.get_sessions():
            try:
                info = session.get_playback_info()
                if info is None or info.playback_status != Status.PLAYING:
                    continue
                if session.try_pause_async().get():
                    self._paused.append(session)
                    print(f"[media] paused {session.source_app_user_model_id}")
            except Exception as exc:
                print(f"[media] could not pause a player ({exc})")

    def _resume_players(self) -> None:
        for session in self._paused:
            try:
                session.try_play_async().get()
                print(f"[media] resumed {session.source_app_user_model_id}")
            except Exception as exc:
                print(f"[media] could not resume a player ({exc})")
        self._paused = []

    def _mute_others(self) -> None:
        self._muted = []
        try:
            from pycaw.pycaw import AudioUtilities
        except ImportError as exc:
            print(f"[media] can't mute apps: {exc}. Run install.bat again to add it.")
            return
        me = os.getpid()
        for s in AudioUtilities.GetAllSessions():
            try:
                pid = s.ProcessId
                if pid in (0, me) or s.State != 1:  # 1 = AudioSessionStateActive (playing sound)
                    continue
                vol = s.SimpleAudioVolume
                if vol.GetMute():
                    continue  # already muted by you: leave it alone
                vol.SetMute(1, None)
                self._muted.append(vol)
                name = s.Process.name() if s.Process else pid
                print(f"[media] muted {name}")
            except Exception as exc:
                print(f"[media] could not mute an app ({exc})")

    def _unmute(self) -> None:
        for vol in self._muted:
            try:
                vol.SetMute(0, None)
            except Exception as exc:
                print(f"[media] could not unmute an app ({exc})")
        self._muted = []
