"""Tells when nobody is at the PC: the screen is locked, or it goes to sleep. The desktops say so on D-Bus, each a little differently."""
from __future__ import annotations

import os
import threading
from typing import Any, Callable

LOCKS = ("org.freedesktop.ScreenSaver", "org.gnome.ScreenSaver", "org.cinnamon.ScreenSaver", "org.mate.ScreenSaver", "org.xfce.ScreenSaver", "org.kde.screensaver")


class Away:
    """tell(True) when the screen is locked or the PC falls asleep, tell(False) when the user is back. It only listens, on a thread of its own."""

    def __init__(self, tell: Callable[[bool], None]):
        self.tell, self.gone, self.loop, self.kept = tell, False, None, []
        self.ready = threading.Event()
        threading.Thread(target=self._run, name="away", daemon=True).start()

    def _say(self, gone: bool) -> None:
        if gone != self.gone:
            self.gone = gone
            self.tell(gone)

    def _run(self) -> None:
        try:
            from gi.repository import Gio, GLib
        except ImportError:
            self.ready.set()
            return
        about = GLib.MainContext.new()
        about.push_thread_default()

        def bus(kind: Any) -> Any:
            try:
                b = Gio.bus_get_sync(kind, None)
                b.set_exit_on_close(False)
                return b
            except GLib.Error:
                return None

        def lock(_b: Any, _s: str, path: str, _i: str, name: str, args: Any) -> None:
            v = args.unpack()
            if name == "ActiveChanged":
                self._say(bool(v[0]))
            elif name == "PrepareForSleep":
                self._say(bool(v[0]))
            elif not mine or path == mine:
                if name in ("Lock", "Unlock"):
                    self._say(name == "Lock")
                elif name == "PropertiesChanged" and "LockedHint" in v[1]:
                    self._say(bool(v[1]["LockedHint"]))
        session, system, mine = bus(Gio.BusType.SESSION), bus(Gio.BusType.SYSTEM), ""
        none = Gio.DBusSignalFlags.NONE
        if system:
            login = "org.freedesktop.login1"
            if me := os.environ.get("XDG_SESSION_ID"):
                try:
                    mine = system.call_sync(login, "/org/freedesktop/login1", login + ".Manager", "GetSession", GLib.Variant("(s)", (me,)), None, Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()[0]
                except GLib.Error:
                    pass
            system.signal_subscribe(login, login + ".Manager", "PrepareForSleep", None, None, none, lock)
            if mine:                                        # without knowing which session is ours, another user's lock would count
                system.signal_subscribe(login, login + ".Session", None, mine, None, none, lock)
                system.signal_subscribe(login, "org.freedesktop.DBus.Properties", "PropertiesChanged", mine, None, none, lock)
        for name in LOCKS if session else ():
            session.signal_subscribe(None, name, "ActiveChanged", None, None, none, lock)
        self.kept = [session, system]
        self.loop = GLib.MainLoop.new(about, False)
        self.ready.set()
        self.loop.run()

    def close(self) -> None:
        if self.loop:
            self.loop.quit()
