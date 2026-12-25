"""The key that works in every app. A tap opens or ends a call; held down it is push to talk.

Each desktop has its own way, and this is one face for all of them:
    X11 of any kind     XKeys            a key grab, by desktops/x11.py
    GNOME               GnomeHotkeys     the extension of TerpPilot, or else the portal
    KDE Plasma          KdeHotkeys       KGlobalAccel
    Sway                SwayKeys         a binding for as long as TerpPilot runs. No file is changed
    Hyprland            HyprKeys         the same
    others              PortalKeys       the desktop asks the user
Where none of them works, `advice()` says how to bind a key to `terppilot talk` by hand.

Ctrl+Alt+L is the usual choice, but it locks the screen on some desktops. So what the desktop uses already is read first, and another key is chosen there."""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Callable

from .core import Trouble

CHOICES = ("ctrl+alt+l", "ctrl+alt+space", "alt+super+space", "ctrl+alt+j", "ctrl+shift+f9")
ORDER = ("ctrl", "alt", "altgr", "shift", "super")


# ---- how a key is written ----

def norm(combo: str) -> str:
    """"<Primary><Alt>L", "Ctrl + Alt + L" and "Mod1+Control+l" are the same key. "" if it is none."""
    s = re.sub(r"<([^>]+)>", r"\1+", combo.strip())
    s = re.sub(r"\b(?:primary|control)(?:_[lr])?\b", "ctrl", s, flags=re.I)
    s = re.sub(r"\b(?:mod1|alt_[lr]|mod1mask)\b", "alt", s, flags=re.I)
    s = re.sub(r"\b(?:mod4|meta|win|logo)\b", "super", s, flags=re.I)
    from .hands import combo as c
    try:
        p = c.parse(s)
    except Trouble:
        return ""
    return "+".join([m for m in ORDER if m in p.mods] + [p.key.lower() if len(p.key) == 1 else p.key])


def pretty(combo: str) -> str:
    """For people: "Ctrl+Alt+L"."""
    names = dict(ctrl="Ctrl", alt="Alt", altgr="AltGr", shift="Shift", super="Super")
    parts = [p for p in re.split(r"\+(?=.)", combo) if p]
    return "+".join(names.get(p, p.upper() if len(p) == 1 else p[:1].upper() + p[1:]) for p in parts)


def _xkb(key: str) -> str:
    return dict(space="space", enter="Return", escape="Escape", tab="Tab", backspace="BackSpace", delete="Delete", insert="Insert", home="Home", end="End", pageup="Prior", pagedown="Next",
                left="Left", right="Right", up="Up", down="Down").get(key, key.upper() if re.fullmatch(r"f\d+", key) else key)


# ---- what is taken already ----

def _out(args: list[str], timeout: float = 1.5) -> str:
    """What a command prints, or "" for any reason."""
    if not shutil.which(args[0]):
        return ""
    try:
        return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout).stdout.decode(errors="replace")
    except (OSError, subprocess.SubprocessError):
        return ""


SCHEMAS = {
    "gnome": ("org.gnome.settings-daemon.plugins.media-keys", "org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings", "org.gnome.mutter.keybindings", "org.gnome.mutter.wayland.keybindings"),
    "cinnamon": ("org.cinnamon.desktop.keybindings.media-keys", "org.cinnamon.desktop.keybindings.wm", "org.cinnamon.desktop.keybindings"),
    "mate": ("org.mate.SettingsDaemon.plugins.media-keys", "org.mate.Marco.global-keybindings", "org.mate.Marco.window-keybindings"),
}
SCHEMAS["unity"] = SCHEMAS["budgie"] = SCHEMAS["pantheon"] = SCHEMAS["gnome"]
WORDS = {"screensaver": "locks the screen", "lock": "locks the screen", "lock-screen": "locks the screen", "xflock4": "locks the screen", "lock session": "locks the screen"}


def what(name: str) -> str:
    """What a key does there, to follow "Ctrl+Alt+L"."""
    n = name.strip().strip("'\"")
    low = n.lower()
    if low in WORDS or re.search(r"\block(?:er)?\b|lock-session|xflock|swaylock|hyprlock|i3lock|screensaver|gtklock|waylock", low):
        return "locks the screen"
    return "is in use here already" + (f" ({re.sub('[-_]+', ' ', n)[:40]})" if n else "")


def kind() -> str:
    """The desktop, as far as its key settings are concerned."""
    now = (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "").lower()
    if os.environ.get("SWAYSOCK"):
        return "sway"
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    for k in ("cinnamon", "mate", "xfce", "kde", "unity", "budgie", "pantheon", "gnome", "i3", "lxqt", "sway", "hyprland", "niri", "cosmic"):
        if k in now or k == "kde" and "plasma" in now:
            return k
    return "i3" if os.environ.get("I3SOCK") else ""


def used(where: str | None = None) -> dict[str, str]:
    """{key: what it does} for every key the desktop has a use for, as far as that can be read quickly."""
    where = kind() if where is None else where
    found: dict[str, str] = {}

    def put(combo: str, name: str) -> None:
        k = norm(combo)
        if k and k not in found:
            found[k] = what(name)
    if where in SCHEMAS:
        for text in (_out(["gsettings", "list-recursively", s]) for s in SCHEMAS[where]):
            for line in text.splitlines():
                _, _, rest = line.partition(" ")
                name, _, value = rest.partition(" ")
                for combo in re.findall(r"'((?:<[^'>]+>)*[^'<>]+)'", value):
                    if "<" in combo or re.fullmatch(r"F\d+|XF86\w+", combo):
                        put(combo, name)
        text = _out(["dconf", "dump", "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"]) if where in ("gnome", "unity", "budgie") else ""
        for block in text.split("["):
            combo, name = re.search(r"binding='([^']+)'", block), re.search(r"name='([^']*)'", block)
            if combo:
                put(combo[1], name[1] if name else "")
    elif where == "xfce":
        for line in _out(["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-l", "-v"]).splitlines():
            if m := re.match(r"/\w+/(?:custom|default)/(\S+)\s+(.*)", line):
                put(m[1], m[2])
    elif where == "kde":
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kglobalshortcutsrc"
        try:
            text = base.read_text(errors="replace")[:400_000]
        except OSError:
            text = ""
        for line in text.splitlines():
            name, eq, value = line.partition("=")
            if eq and not name.startswith("_k"):
                fields = re.split(r"(?<!\\),", value)
                for combo in re.split(r"\\t|\t", fields[0]):
                    if "+" in combo or re.fullmatch(r"F\d+", combo):
                        put(combo, fields[2] if len(fields) > 2 and fields[2] else name)
        found.setdefault("super+l", "locks the screen")
        if not text:
            found.setdefault("ctrl+alt+l", "locks the screen")          # Plasma's own second key for it, with nothing written down yet
    elif where in ("sway", "i3"):
        text = _out(["swaymsg" if where == "sway" else "i3-msg", "-t", "get_config"])
        try:
            text = json.loads(text)["config"]
        except (ValueError, KeyError, TypeError):
            pass
        found.update(config_keys(text))
    elif where == "hyprland":
        try:
            for b in json.loads(_out(["hyprctl", "binds", "-j"]) or "[]"):
                m = int(b.get("modmask", 0))
                put("+".join([n for bit, n in ((4, "ctrl"), (8, "alt"), (1, "shift"), (64, "super")) if m & bit] + [str(b.get("key", ""))]), f"{b.get('dispatcher', '')} {b.get('arg', '')}")
        except (ValueError, TypeError, AttributeError):
            pass
    return found


def config_keys(text: str) -> dict[str, str]:
    """What the config of Sway or i3 binds, with its variables filled in."""
    names = dict(re.findall(r"^\s*set\s+(\$\S+)\s+(.+?)\s*$", text, re.M))
    found: dict[str, str] = {}
    for combo, does in re.findall(r"^\s*bindsym\s+(?:--\S+\s+)*(\S+)\s+(.+)$", text, re.M):
        for n in sorted(names, key=len, reverse=True):
            combo = combo.replace(n, names[n])
        if k := norm(combo):
            found.setdefault(k, what(does))
    return found


# ---- Sway and Hyprland: a binding that lasts as long as the program ----

class SwayKeys:
    """`nop` does nothing by itself, but Sway tells whoever listens that the key was pressed. So nothing has to be started, and it is as quick as a real hotkey."""
    releases = True
    MODS = dict(ctrl="Ctrl", alt="Mod1", altgr="Mod5", shift="Shift", super="Mod4")

    @staticmethod
    def here() -> bool:
        return bool(os.environ.get("SWAYSOCK")) and shutil.which("swaymsg") is not None

    def __init__(self, on: Callable[[str, bool], None]):
        self.on, self.bound, self.open, self.proc = on, {}, True, None

    def _listen(self) -> None:
        self.proc = subprocess.Popen(["swaymsg", "-t", "subscribe", "-m", '["binding"]'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

        def read() -> None:
            for line in self.proc.stdout:
                try:
                    said = json.loads(line)["binding"]["command"]
                except (ValueError, KeyError, TypeError):
                    continue
                if m := re.fullmatch(r"nop terppilot (\S+) (down|up)", said):
                    self.on(m[1], m[2] == "down")
        threading.Thread(target=read, name="sway-keys", daemon=True).start()

    def _say(self, command: str) -> bool:
        try:
            back = subprocess.run(["swaymsg", command], stdin=subprocess.DEVNULL, capture_output=True, timeout=2)
            return back.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def bind(self, name: str, combo: str) -> str:
        if self.proc is None:
            self._listen()
        *mods, key = re.split(r"\+(?=.)", combo)
        keys = "+".join([self.MODS[m] for m in mods] + [_xkb(key)])
        if not (self._say(f"bindsym --no-repeat {keys} nop terppilot {name} down") and self._say(f"bindsym --release {keys} nop terppilot {name} up")):
            raise Trouble("Sway did not take that key")
        self.unbind(name) if name in self.bound and self.bound[name] != keys else None
        self.bound[name] = keys
        return combo

    def unbind(self, name: str) -> None:
        if keys := self.bound.pop(name, None):
            self._say(f"unbindsym --no-repeat {keys}")
            self._say(f"unbindsym --release {keys}")

    def close(self) -> None:
        for n in list(self.bound):
            self.unbind(n)
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(1)
            except subprocess.TimeoutExpired:
                self.proc.kill()


class HyprKeys:
    """The same for Hyprland, with its dispatcher `event`."""
    releases = True
    MODS = dict(ctrl="CTRL", alt="ALT", altgr="MOD5", shift="SHIFT", super="SUPER")

    @staticmethod
    def here() -> bool:
        return bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")) and shutil.which("hyprctl") is not None

    def __init__(self, on: Callable[[str, bool], None]):
        self.on, self.bound, self.sock = on, {}, None

    def _listen(self) -> None:
        me = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
        for base in (Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "hypr", Path("/tmp/hypr")):
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(2)
            try:
                s.connect(str(base / me / ".socket2.sock"))
                s.settimeout(None)
                self.sock = s
                break
            except OSError:
                s.close()
        else:
            raise Trouble("Hyprland does not say which keys are pressed")

        def read() -> None:
            try:
                for line in s.makefile("r", errors="replace"):
                    if m := re.fullmatch(r"custom>>terppilot-(\S+)-(down|up)", line.strip()):
                        self.on(m[1], m[2] == "down")
            except (OSError, ValueError):
                pass
        threading.Thread(target=read, name="hypr-keys", daemon=True).start()

    def _say(self, *words: str) -> bool:
        return _out(["hyprctl", *words]).strip() == "ok"

    def bind(self, name: str, combo: str) -> str:
        if self.sock is None:
            self._listen()
        *mods, key = re.split(r"\+(?=.)", combo)
        keys = " ".join(self.MODS[m] for m in mods) + ", " + _xkb(key)
        if not (self._say("keyword", "bind", f"{keys}, event, terppilot-{name}-down") and self._say("keyword", "bindrt", f"{keys}, event, terppilot-{name}-up")):
            raise Trouble("Hyprland did not take that key")
        if name in self.bound and self.bound[name] != keys:
            self.unbind(name)
        self.bound[name] = keys
        return combo

    def unbind(self, name: str) -> None:
        if keys := self.bound.pop(name, None):
            self._say("keyword", "unbind", keys)

    def close(self) -> None:
        for n in list(self.bound):
            self.unbind(n)
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()


class XKeys:
    """X11's grabs. The grabbed keys are given all at once there, so a new one makes a new grab. It is told about the second Escape only, so that counts as two."""
    releases = True

    @staticmethod
    def here() -> bool:
        return bool(os.environ.get("DISPLAY"))

    def __init__(self, on: Callable[[str, bool], None]):
        self.on, self.bound, self.keys, self.esc = on, {}, None, None

    def escapes(self, fn: Callable[[], None]) -> None:
        self.esc = fn

    def _take(self, bound: dict[str, str]) -> None:
        from .desktops.x11 import X11Hotkeys
        old, self.keys = self.keys, None
        if old:
            old.close()
        if bound:
            self.keys = X11Hotkeys({c: (lambda down, n=n: self.on(n, down)) for n, c in bound.items()}, (lambda: (self.esc(), self.esc())) if self.esc else None)
        self.bound = bound

    def bind(self, name: str, combo: str) -> str:
        was = dict(self.bound)
        try:
            self._take({**was, name: combo})
        except Trouble:
            self._take(was)
            raise
        return combo

    def unbind(self, name: str) -> None:
        self._take({n: c for n, c in self.bound.items() if n != name})

    def close(self) -> None:
        self._take({})


class PortalKeys:
    """The desktop itself asks the user which key it shall be, once. What it answers counts, whatever was wished for."""
    releases = True
    once = True                                             # a no is a no, for every key

    @staticmethod
    def here() -> bool:
        from .hands.portal import PortalShortcuts
        return PortalShortcuts.here()

    def __init__(self, on: Callable[[str, bool], None]):
        self.on, self.portal, self.shown = on, None, ""

    def bind(self, name: str, combo: str) -> str:
        from .hands.portal import PortalShortcuts
        self.close()
        self.portal = PortalShortcuts({name: ("Talk to TerpPilot", combo, lambda down: self.on(name, down))})
        self.shown = self.portal.start(wait=120).get(name) or ""
        return combo

    def unbind(self, name: str) -> None:
        self.close()

    def close(self) -> None:
        if self.portal:
            self.portal.close()
            self.portal = None


# ---- which one ----

def ways(where: str | None = None) -> list[tuple[str, str]]:
    """Module and class, the best first. An X11 grab does not see keys in Wayland windows, so on Wayland it is never tried."""
    where = kind() if where is None else where
    if not os.environ.get("WAYLAND_DISPLAY"):
        return [("hotkeys", "XKeys")] if os.environ.get("DISPLAY") else []
    first = {"kde": [("desktops.kwin", "KdeHotkeys")], "sway": [("hotkeys", "SwayKeys")], "hyprland": [("hotkeys", "HyprKeys")]}
    gnome = [("desktops.gnome", "GnomeHotkeys")] if where in ("gnome", "unity", "budgie") else []
    return first.get(where, gnome) + [("hotkeys", "PortalKeys")]


def make(module: str, name: str, on: Callable[[str, bool], None]) -> Any:
    from importlib import import_module
    cls = getattr(import_module("." + module, __package__), name)
    here = getattr(cls, "here", None)
    if here and not here():
        raise Trouble(f"{name} does not work here")
    return cls(on)


class Hotkeys:
    """`down` and `up` for the key to talk, `escape` for each Escape where that can be watched. All of them come from other threads."""

    def __init__(self, down: Callable[[], None], up: Callable[[], None], escape: Callable[[], None] | None = None, *, taken: Callable[[], dict[str, str]] = used, way: Any = None):
        self.down, self.up, self.escape, self.taken = down, up, escape, taken
        self.way, self.fixed = way, way is not None
        self.combo, self.note, self.name, self.why = "", "", "", []         # the key that works, and what the user should know about it

    @property
    def shown(self) -> str:
        """The key as people write it."""
        return (getattr(self.way, "shown", "") or pretty(self.combo)) if self.combo else ""

    @property
    def releases(self) -> bool:
        return bool(self.way and getattr(self.way, "releases", False))

    def _on(self, name: str, down: bool = True) -> None:
        if name == "talk":
            (self.down if down else self.up)()

    def use(self, wish: str = "") -> str:
        """Takes the key the user chose, or the first of CHOICES that nothing else uses. Gives the one that works, or "". `note` says what there is to say."""
        busy, want = self.taken(), norm(wish) if wish else ""
        self.note, self.why, old = "", [], self.combo
        if wish and not want:
            self.note = f"“{wish[:30]}” is no key I know."
        order = [want] if want else []
        order += [c for c in CHOICES if c != want]
        for way in [self.way] if self.way else self._tries():
            if way is None:
                continue
            if self.escape and hasattr(way, "escapes"):
                try:
                    way.escapes(self.escape)
                except Exception as e:
                    self.why.append(f"escapes: {e}")
            for combo in order:
                if combo in busy and combo != old:
                    if combo == want or not want and combo == CHOICES[0]:
                        self.note = f"{pretty(combo)} {busy[combo]}."
                    continue
                try:
                    got = way.bind("talk", combo) or combo
                except Trouble as e:
                    self.why.append(str(e))
                    if combo == want or not want and combo == CHOICES[0]:
                        self.note = f"{pretty(combo)} is taken by another program."
                    if getattr(way, "once", False):
                        self.note = ""
                        break
                    continue
                except Exception as e:
                    self.why.append(f"{type(way).__name__}: {type(e).__name__} {e}")
                    break                                           # this way is broken, not this key
                self.way, self.combo, self.name = way, norm(got) or got, type(way).__name__
                if self.note:
                    self.note += f" I use {pretty(self.combo)} instead."
                return self.combo
            if not self.way:
                _shut(way)
        self.combo, self.note = "", (self.note + " " if self.note else "") + "No key could be set up. " + advice(kind(), order[0])
        return ""

    def _tries(self):
        for module, name in ways():
            try:
                yield make(module, name, self._on)
            except Exception as e:                                  # not installed, not there, not this desktop
                self.why.append(f"{name}: {e}")

    def close(self) -> None:
        if self.way:
            _shut(self.way)
            self.way = None


def _shut(way: Any) -> None:
    try:
        way.close()
    except Exception:
        pass


# ---- by hand ----

def program() -> str:
    """What a key binding has to start."""
    own = Path(__file__).resolve().parent.parent / "terppilot"
    return shutil.which("terppilot") or (str(own) if own.exists() else f"env PYTHONPATH={own.parent} {sys.executable} -m terp")


def lines(where: str, combo: str = CHOICES[0], run: str = "") -> list[str]:
    """The lines for the config file of a desktop that has one, or [] if it has none."""
    run, (*mods, key) = run or program(), re.split(r"\+(?=.)", combo)
    if where in ("sway", "i3"):
        k = "+".join([SwayKeys.MODS[m] for m in mods] + [_xkb(key)])
        start = "exec" if where == "sway" else "exec --no-startup-id"
        return [f"bindsym {k} {start} {run} talk"]
    if where == "hyprland":
        return [f"bind = {' '.join(HyprKeys.MODS[m] for m in mods)}, {_xkb(key)}, exec, {run} talk"]
    if where == "niri":
        return [f"{pretty(combo)} {{ spawn {' '.join(json.dumps(w) for w in run.split())} \"talk\"; }}"]
    return []


FILES = dict(sway="~/.config/sway/config", i3="~/.config/i3/config", hyprland="~/.config/hypr/hyprland.conf", niri="~/.config/niri/config.kdl, inside binds { }")


def advice(where: str | None = None, combo: str = "") -> str:
    """How to bind a key by hand, in one or two sentences."""
    where, combo = kind() if where is None else where, combo or CHOICES[0]
    if got := lines(where, combo):
        return f"Add this line to {FILES[where]}: {got[0]}"
    at = {"gnome": "Settings, Keyboard, View and Customize Shortcuts, Custom Shortcuts", "kde": "System Settings, Shortcuts, Add New, Command", "xfce": "Settings, Keyboard, Application Shortcuts",
          "cinnamon": "System Settings, Keyboard, Shortcuts, Custom Shortcuts", "mate": "Control Center, Keyboard Shortcuts, Add"}.get(where, "the keyboard settings of your desktop")
    return f"In {at}, add one for this command: {program()} talk"
