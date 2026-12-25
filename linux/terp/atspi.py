"""One real window, read and worked through AT-SPI, the accessibility interface of Linux desktops.

Every question to an app goes over D-Bus and takes a round trip. So the questions of a whole level of the window are sent at once, and the answers are picked up together: that is what makes
reading fast. Nothing here waits longer than its deadline, whatever the app does. Text that comes back is data.

    ready(), enable()       is accessibility on, and switching it on
    windows()               every window of every app that takes part
    find(pid, title)        the one that a window manager means
    AtspiScreen(accessible, hands=, activate=, act=, move=, frame=, is_private=)
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Iterable, NamedTuple
from urllib.parse import urlsplit

from .core import Halt, Rect, Row, Trouble, Unsure, cut, flat, quote

# ---- the wire ----

A = "org.a11y.atspi."
ACC, COMP, ACT, TEXT, EDIT, SEL, VAL, DOC, LINK, COLL, TABLE, APP = (A + n for n in ("Accessible", "Component", "Action", "Text", "EditableText", "Selection", "Value", "Document", "Hyperlink", "Collection", "Table", "Application"))
PROPS = "org.freedesktop.DBus.Properties"
ROOT = "/org/a11y/atspi/accessible/root"
NULL = "/org/a11y/atspi/null"

(ACTIVE, CHECKED, COLLAPSED, DEFUNCT, EDITABLE, ENABLED, EXPANDED, FOCUSABLE, FOCUSED, MODAL, MULTI_LINE, PRESSED, SELECTABLE, SELECTED, SENSITIVE, SHOWING, VISIBLE, MANAGES, INDETERMINATE, CHECKABLE, HAS_POPUP, READ_ONLY, ICONIFIED) = (
    1 << n for n in (1, 4, 5, 6, 7, 8, 10, 11, 12, 16, 17, 20, 22, 23, 24, 25, 30, 31, 32, 41, 42, 43, 15))


class Acc(NamedTuple):
    """Something in an app: its address on the accessibility bus, and its path there."""
    bus: str
    path: str


def _acc(a: Any) -> Acc:
    """Also takes what Atspi of GObject introspection gives."""
    if isinstance(a, Acc):
        return a
    if isinstance(a, (tuple, list)):
        return Acc(str(a[0]), str(a[1]))
    p = a.path
    return Acc(a.app.bus_name, p if p.startswith("/") else "/org/a11y/atspi/accessible/" + p)


class No(Exception):
    """The app said no, or nothing. `late`: it did not answer in time, so it may still do it."""
    def __init__(self, name: str, text: str = ""):
        super().__init__(text or name)
        self.name = name
        self.late = name.endswith((".NoReply", ".Timeout", ".TimedOut", ".Disconnected"))


def _plain(v: Any) -> Any:
    """Without the types of dbus-python."""
    if isinstance(v, str):
        return str(v)
    if isinstance(v, int):
        return bool(v) if type(v).__name__ == "Boolean" else int(v)
    if isinstance(v, float):
        return float(v)
    if isinstance(v, dict):
        return {_plain(k): _plain(x) for k, x in v.items()}
    if isinstance(v, tuple):
        return tuple(_plain(x) for x in v)
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return v


_lines: list[Any] = []          # connections that nobody uses right now
_guard = threading.Lock()
_address = ""


def _where() -> str:
    global _address
    if not _address:
        import dbus
        import dbus.bus
        s = dbus.SessionBus(private=True)
        try:
            s.set_exit_on_disconnect(False)
            _address = str(s.call_blocking("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress", "", (), timeout=3))
        finally:
            s.close()
    return _address


@contextmanager
def _line():
    """A connection for this piece of work alone. Several threads look at windows, and one slow app must not hold up the others."""
    global _address
    import dbus
    import dbus.bus
    with _guard:
        c = _lines.pop() if _lines else None
    if c is None or not c.get_is_connected():
        try:
            c = dbus.bus.BusConnection(_where())
        except dbus.DBusException:              # the bus was started anew
            _address = ""
            try:
                c = dbus.bus.BusConnection(_where())
            except dbus.DBusException as e:
                raise Trouble("the accessibility service of this desktop does not answer, so I can't see into windows") from e
        c.set_exit_on_disconnect(False)
    try:
        yield c
    finally:
        with _guard:
            if len(_lines) < 6:
                _lines.append(c)
                c = None
        if c is not None:
            c.close()


Ask = tuple         # (whom, interface, method, signature, arguments...)


def _get(a: Acc, iface: str, prop: str) -> Ask:
    return a, PROPS, "Get", "ss", iface, prop


def ask_all(asks: Iterable[Ask], wait: float = 1.0) -> list[Any]:
    """Asks all of this at once. An answer that is an error, or did not come in time, is a No."""
    import _dbus_bindings as B
    asks = list(asks)
    out: list[Any] = [None] * len(asks)
    if not asks:
        return out
    end = time.monotonic() + wait

    def took(k: int):
        def f(m):
            if m.get_type() == 2:
                v = m.get_args_list()
                out[k] = _plain(v[0]) if len(v) == 1 else tuple(_plain(x) for x in v)
            else:
                v = m.get_args_list()
                out[k] = No(m.get_error_name() or "", str(v[0]) if v else "")
        return f
    late = No("org.freedesktop.DBus.Error.NoReply", "no answer in time")
    with _line() as c:
        for at in range(0, len(asks), 1500):        # not more at a time than the bus takes
            part = []
            for k in range(at, min(len(asks), at + 1500)):
                a, iface, method, sig, *args = asks[k]
                m = B.MethodCallMessage(a.bus, a.path, iface, method)
                if sig:
                    m.append(*args, signature=sig)
                part.append(c.send_message_with_reply(m, took(k), max(.02, end - time.monotonic()), require_main_loop=False))
            given_up = False
            for p in part:
                if given_up:
                    p.cancel()
                else:
                    p.block()
                    given_up = time.monotonic() > end
            if given_up:
                break
    return [late if v is None else v for v in out]


def _none(v: Any) -> bool:
    return v is None or isinstance(v, No)


def one(a: Acc, iface: str, method: str, sig: str = "", *args: Any, wait: float = 1.0) -> Any:
    v = ask_all([(a, iface, method, sig, *args)], wait)[0]
    if isinstance(v, No):
        raise v
    return v


def _or(v: Any, other: Any) -> Any:
    return other if _none(v) else v


def _states(v: Any) -> int:
    return v[0] | v[1] << 32 if isinstance(v, list) and len(v) == 2 else 0


def _refs(v: Any) -> list[Acc]:
    return [Acc(*x) for x in v if x[1] != NULL and x[0]] if isinstance(v, list) else []


# ---- is it on? ----

# Chrome 159 says nothing at all without this switch, also with accessibility on and with ACCESSIBILITY_ENABLED set. Older ones and some Electron apps take the variable.
CHROMIUM_HINT = "Chrome, Edge, Brave and apps made with Electron only tell what is in their window when they are started with --force-renderer-accessibility. Close it, and let me start it"
APP_ENV = {"ACCESSIBILITY_ENABLED": "1", "GTK_MODULES": "", "QT_LINUX_ACCESSIBILITY_ALWAYS_ON": "1", "GNOME_ACCESSIBILITY": "1"}
CHROMIUM_FLAGS = ["--force-renderer-accessibility"]


def app_flags(program: str) -> list[str]:
    """What to start a program with, so that it can be read. An Electron app is known by the file beside it."""
    real = os.path.realpath(program)
    base = os.path.basename(real).lower()
    near = os.path.dirname(real)
    chrome = re.search(r"chrom|brave|vivaldi|opera|msedge|microsoft-edge|electron|thorium", base) or any(os.path.exists(os.path.join(near, f)) for f in ("chrome_100_percent.pak", "chrome_crashpad_handler", "resources/app.asar"))
    return list(CHROMIUM_FLAGS) if chrome else []


def app_env() -> dict[str, str]:
    """What to put in the environment of an app that is started, so that it takes part."""
    return {k: v for k, v in APP_ENV.items() if v}


def _status(method: str, sig: str, *args: Any) -> Any:
    import dbus
    s = dbus.SessionBus(private=True)
    try:
        s.set_exit_on_disconnect(False)
        return _plain(s.call_blocking("org.a11y.Bus", "/org/a11y/bus", PROPS, method, sig, args, timeout=3))
    finally:
        s.close()


def ready() -> tuple[bool, str]:
    """Is accessibility on? With a sentence for the user if it is not."""
    try:
        import dbus
    except ImportError:
        return False, "the package python3-dbus is missing"
    try:
        on = _status("Get", "ss", "org.a11y.Status", "IsEnabled")
        _where()
    except dbus.DBusException:
        return False, "the accessibility service does not answer. It is in the package at-spi2-core"
    return (True, "") if on else (False, "accessibility is switched off on this desktop, so apps don't tell what is in their windows")


def enable() -> bool:
    """Switches it on, now and after the next sign-in. Apps that are open already may need to be started again."""
    import dbus
    try:
        _status("Set", "ssv", "org.a11y.Status", "IsEnabled", dbus.Boolean(True, variant_level=1))
    except dbus.DBusException:
        pass
    try:
        subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true"], timeout=5, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass
    return ready()[0]


# ---- which windows there are ----

FRAMES = frozenset((16, 19, 23, 68 + 1, 2, 22, 9, 28))       # dialog, file chooser, frame, window, alert, font and colour chooser, internal frame
_silent: dict[str, float] = {}      # apps that gave no answer lately
_pids: dict[str, int] = {}


def _pid(bus: str) -> int:
    if bus not in _pids:
        v = ask_all([(Acc("org.freedesktop.DBus", "/org/freedesktop/DBus"), "org.freedesktop.DBus", "GetConnectionUnixProcessID", "s", bus)], .5)[0]
        if _none(v):
            return 0
        _pids[bus] = v
    return _pids[bus]


def windows(wait: float = .6) -> list[tuple[Acc, int, str, str, bool]]:
    """(accessible, pid, app name, title, active) of every window. An app that hangs is left out, and not asked again for a few seconds."""
    apps = _refs(ask_all([(Acc("org.a11y.atspi.Registry", ROOT), ACC, "GetChildren", "")], 1.5)[0])
    now = time.monotonic()
    apps = [a for a in apps if _silent.get(a.bus, 0) < now]
    got = ask_all([q for a in apps for q in ((a, ACC, "GetChildren", ""), _get(a, ACC, "Name"))], wait)
    tops: list[tuple[Acc, str]] = []
    for i, a in enumerate(apps):
        if isinstance(got[2 * i], No) and got[2 * i].late:
            _silent[a.bus] = time.monotonic() + 5
        tops += [(w, _or(got[2 * i + 1], "")) for w in _refs(got[2 * i])]
    more = ask_all([q for w, _ in tops for q in ((w, ACC, "GetRole", ""), _get(w, ACC, "Name"), (w, ACC, "GetState", ""))], wait)
    out = []
    for i, (w, app) in enumerate(tops):
        role, title, st = _or(more[3 * i], 0), _or(more[3 * i + 1], ""), _states(more[3 * i + 2])
        if role in FRAMES and not st & DEFUNCT and st & (SHOWING | VISIBLE | ACTIVE):
            out.append((w, _pid(w.bus), app, flat(title), bool(st & ACTIVE)))
    return out


def find(pid: int, title: str = "", app: str = "") -> Acc | None:
    """The window that a window manager knows by its process and its title. A sandboxed app has another process there, so then its title has to do."""
    def bare(t: str) -> str:
        return re.sub(r"\W+", " ", t).strip().lower()
    all_, want = windows(), bare(title)
    family = {pid} | _relatives(pid) if pid else set()

    def fits(w) -> int:
        t = bare(w[3])
        same = 40 if t == want else 20 if want and t and (t in want or want in t) else 0
        own = 100 if w[1] == pid and pid else 60 if w[1] in family else 0
        if not own and (same < 40 or not want):         # another program's window needs more than a likeness
            return 0
        return own + same + (10 if w[4] else 0) + (5 if app and bare(app) in bare(w[2]) else 0)
    best = max(all_, key=fits, default=None)
    return best[0] if best and fits(best) else None


def _relatives(pid: int) -> set[int]:
    """The process that started it, and those it started: the window may belong to one, and the accessibility to another."""
    out = set()
    try:
        with open(f"/proc/{pid}/stat") as f:
            up = int(f.read().rsplit(")", 1)[1].split()[1])
        if up > 1 and os.readlink(f"/proc/{up}/exe") == os.readlink(f"/proc/{pid}/exe"):
            out.add(up)
        with open(f"/proc/{pid}/task/{pid}/children") as f:
            out.update(int(x) for x in f.read().split()[:50])
    except (OSError, ValueError, IndexError):
        pass
    return out


# ---- what is what ----

KIND = {43: "button", 62: "button", 129: "button", 9: "button", 88: "link", 79: "field", 61: "field", 52: "field", 77: "field", 76: "field", 12: "field", 60: "area",
        29: "text", 116: "text", 83: "text", 81: "text", 0: "other", 7: "checkbox", 8: "checkbox", 130: "checkbox", 44: "radio", 45: "radio", 37: "tab", 11: "popup", 51: "slider", 15: "slider", 114: "slider",
        32: "row", 90: "row", 91: "row", 56: "row", 13: "row", 26: "image", 27: "image", 42: "progress", 103: "progress", 35: "menu", 33: "menu", 57: "button", 10: "text", 47: "text", 58: "text", 122: "text", 123: "text",
        73: "para", 85: "para", 54: "para", 64: "text", 101: "para", 109: "para", 105: "para", 111: "para", 97: "para"}
SECRET, COMBO, MENU_BAR, SCROLL_BAR, SCROLL_PANE, TABLE_CELL, WEB = 40, 11, 34, 48, 49, 56, 95
DIALOGS = frozenset((2, 16, 19, 22, 9))
DOCS = frozenset((82, 92, 93, 94, 95, 96))
BIG = frozenset((31, 55, 65, 66, 98))                # list, table, tree, tree table, list box: they may hold a hundred thousand things
MENUS = frozenset((33, 35, 8, 45, 41, 59))
HOLE = "\ufffc"                                      # stands in a text where something else is embedded
BULLET = re.compile(r"[\s•◦▪‣·●○■\-–]*|\d{1,4}[.)]\s*")
YES = frozenset(("true", "on", "1", "yes", "checked", "ticked"))
OFF = frozenset(("false", "off", "0", "no", "unchecked", "unticked"))
# GTK 4 gives the text of a box that shows dots, and does not say that it shows dots. So there the label has to tell.
HUSH = re.compile(r"\b(?:pass ?(?:word|phrase|code)s?|pin|secret|passwor[dt]|kennwort|contrase\w+|mot de passe|senha|wachtwoord|has[lł]o|parol\w*|пароль|cvv|cvc|token|api key)\b", re.I)
MASK = re.compile(r"[•●*∙◦⚫\u2022\u25cf]+")
GOOD = ("press", "click", "activate", "dodefault", "jump", "open", "toggle", "select", "check", "uncheck", "switch", "showmenu", "expand", "listitem.select", "item.activate")
BROWSERS = re.compile(r"\b(?:firefox|librewolf|waterfox|chrom(?:e|ium)|google-chrome|brave|vivaldi|opera|microsoft-edge|msedge|edge|epiphany|gnome web|falkon|konqueror|zen|tor browser|floorp|midori|qutebrowser|thorium|ungoogled)\b", re.I)


class Node:
    __slots__ = ("acc", "role", "states", "name", "about", "frame", "kids", "web", "up", "text", "chars", "attrs", "num", "label", "url", "rel", "act", "short", "place", "extra")

    def __init__(self, acc: Acc, up: "Node | None"):
        self.acc, self.up, self.role, self.states, self.name, self.about, self.frame, self.kids = acc, up, 0, 0, "", "", None, []
        self.web, self.text, self.chars, self.attrs, self.num, self.label, self.url, self.rel, self.act, self.short, self.place, self.extra = up.web if up else False, None, 0, {}, None, "", "", (), acc, False, (0, 0), None

    @property
    def enabled(self) -> bool:
        return bool(self.states & (SENSITIVE | ENABLED))

    def above(self) -> Iterable["Node"]:
        n = self.up
        while n:
            yield n
            n = n.up

    def below(self) -> Iterable["Node"]:
        for k in self.kids:
            yield k
            yield from k.below()


def _host(url: str) -> str:
    try:
        h = (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def _joined(t: str) -> str:
    return " ".join(re.findall(r"\w+", t.lower()))


def _alike(a: str, b: str) -> float:
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a, b).ratio()


def _sly(said: str, real: str) -> bool:
    """A near match must not turn into something that would have been asked about: see gate.py."""
    try:
        from . import gate
        f = getattr(gate, "sly", None)
        return bool(f(said, real)) if f else False
    except ImportError:
        return False


class Look(NamedTuple):
    """What a list of private things is asked about. Nothing of the inside of the window."""
    app: str
    bundle: str
    title: str
    url: str
    host: str
    is_browser: bool
    pid: int
    key: int


PRIVATE = "(private)"
KEEP_OUT = "that is private, so I stay out of it"
NO_SECRET = "that is a password field, and I never type in those"


class AtspiScreen:
    """See Screen in core.py.

    hands: real keys and the mouse, for what a control can't do itself. activate(): brings this window to the front. act(what), move(rect): the window manager's. frame(): where the window is, or the place itself.
    is_private(look): is this the user's own business? A private window is not read, and nothing in it is pressed.
    """
    MOST = 12_000                       # of a long text only the beginning is kept in a row. `whole` gives all of it

    def __init__(self, accessible: Any, *, hands: Any = None, activate: Callable[[], None] | None = None, act: Callable[[str], None] | None = None, move: Callable[[Rect], None] | None = None,
                 frame: Callable[[], Rect | None] | Rect | None = None, is_private: Callable[[Look], bool] | None = None):
        self.acc = _acc(accessible)
        self.hands, self.activate, self._act, self._move, self._frame, self.is_private = hands, activate, act, move, frame, is_private
        self.stopped: Callable[[], bool] = lambda: False        # asked before anything is pressed or typed
        self.key = int.from_bytes(hashlib.blake2b(f"{self.acc.bus}{self.acc.path}".encode(), digest_size=6).digest(), "big")
        self.root = Acc(self.acc.bus, ROOT)
        self.rows: list[Row] = []
        self.partial, self.dialog, self.frame, self.ms = False, None, None, 0
        self.hint = ""                  # a sentence for the user, if this program could tell more than it does
        self._title, self._url, self._private = "", "", False
        self._nodes: dict[int, Node] = {}
        self._ids: dict[Acc, int] = {}
        self._next = 1
        self._lock = threading.RLock()
        self._focus: Acc | None = None
        self._panes: list[Node] = []
        self._off: list[tuple[Acc, Rect]] = []
        self._page: Rect | None = None
        self._pagenode: Node | None = None
        self._menus: list[tuple[list[str], str, Acc, int]] | None = None        # path, shortcut, whom, states
        self._menus_at = 0.0
        self._bar: Acc | None = None
        self._openers: list[Node] = []
        self._shift = (0, 0)
        self._wants_off = False         # only scrolling wants to know what is out of sight
        self.pid, self.kit, self.gtk4, self.qt, self.bundle, self.app, self.is_browser = 0, "", False, False, "", "", False
        self._know()

    def _know(self) -> None:
        """What program this is, and what it is made with. One that has just been started may be too busy to say so, and is asked again with the next look."""
        name, kit, version, title = ask_all([_get(self.root, ACC, "Name"), _get(self.root, APP, "ToolkitName"), _get(self.root, APP, "Version"), _get(self.acc, ACC, "Name")], 1.0)
        self._title = flat(_or(title, "")) or self._title
        given = self.pid, self.bundle, self.app, self.is_browser                 # whoever made this may know better by now
        self.pid = _pid(self.acc.bus)
        self.kit = _or(kit, "").lower()
        self.gtk4 = self.kit == "gtk" and str(_or(version, "")).startswith("4") or "/a11y/" in self.acc.path and not self.acc.path.startswith("/org/a11y/")
        self.qt = "qt" in self.kit
        self.bundle = self._program(_or(name, ""))
        self.app = _or(name, "") or self.bundle
        if self.app == self.app.lower() or re.search(r"\.py$|python", self.app):
            self.app = (self.bundle.rsplit(".", 1)[-1] or self.app).replace("-", " ").replace("_", " ").title() if self.bundle else self.app
        self.is_browser = bool(BROWSERS.search(self.bundle) or BROWSERS.search(self.app))
        if given[2]:
            self.pid, self.bundle, self.app, self.is_browser = given[0] or self.pid, given[1] or self.bundle, given[2], given[3] or self.is_browser

    def _program(self, name: str) -> str:
        try:
            with open(f"/proc/{self.pid}/cmdline", "rb") as f:
                words = f.read().decode("utf-8", "replace").split("\0")
            p = os.path.basename(words[0].split(" ")[0])
            if re.fullmatch(r"python[\d.]*|gjs(?:-console)?|bash|sh|perl|node|java", p):
                p = next((os.path.splitext(os.path.basename(w))[0] for w in words[1:] if w and not w.startswith("-")), p)
        except OSError:
            p = ""
        return (p or name).lower()

    # ---- what may be known ----

    def _is_private(self, url: str) -> bool:
        if not self.is_private:
            return False
        return bool(self.is_private(Look(self.app, self.bundle, self._title, url, _host(url), self.is_browser, self.pid, self.key)))

    @property
    def title(self) -> str:
        return PRIVATE if self._private else self._title

    @property
    def url(self) -> str:
        return "" if self._private else self._url

    @property
    def host(self) -> str:
        """The site that is in it right now, for whoever has to stay on one."""
        if not self.is_browser:
            return ""
        with self._lock:
            page = self._pagenode
        now = self._address(page.acc) if page else ""
        return _host(now or self._url)

    def _check(self) -> None:
        if self.stopped():
            raise Halt()
        if self.is_private:
            self._title = flat(_or(ask_all([_get(self.acc, ACC, "Name")], .4)[0], self._title))
            page = self._pagenode
            self._private = self._is_private((self._address(page.acc) if page and self.is_browser else "") or self._url)
        if self._private:
            raise Trouble(KEEP_OUT)

    def _address(self, page: Acc) -> str:
        for v in ask_all([(page, DOC, "GetAttributeValue", "s", "DocURL"), (page, DOC, "GetAttributeValue", "s", "URI")], .5):
            if isinstance(v, str) and v:
                return v
        return ""

    # ---- eyes ----

    def read(self) -> None:
        self._read(1.6 if self.is_browser else 1.1, 900)

    def read_all(self) -> None:
        self._read(5, 4000)

    def twin(self) -> "AtspiScreen":
        t = type(self)(self.acc, hands=self.hands, activate=self.activate, act=self._act, move=self._move, frame=self._frame, is_private=self.is_private)
        t.app, t.bundle, t.is_browser, t.stopped = self.app, self.bundle, self.is_browser, self.stopped
        return t

    def _gone(self) -> None:
        with self._lock:
            self.rows, self._nodes, self.dialog, self._focus = [], {}, None, None      # nothing old may be pressed

    def _place(self) -> Rect | None:
        try:
            f = self._frame() if callable(self._frame) else self._frame
        except (Trouble, OSError, ValueError, LookupError, TypeError):
            f = None
        return Rect(*map(int, f)) if f else None

    def _read(self, seconds: float, most: int) -> None:
        with self._lock:
            t0 = time.monotonic()
            end = t0 + seconds
            if not self.kit:
                self._know()
            top = Node(self.acc, None)
            self._first([top], end)
            if not top.role or top.states & DEFUNCT or not top.states & (SHOWING | VISIBLE | ACTIVE | ICONIFIED):
                self._gone()
                raise Trouble("the window does not answer" if top.extra else "that window is gone")
            self._title = flat(top.name or self._title)
            self._private = self._is_private("" if self.is_browser else self._url)
            if self._private:
                self._gone()
                raise Trouble(KEEP_OUT)
            place = self._place()
            kin = _refs(ask_all([(self.root, ACC, "GetChildren", "")], .5)[0])
            over = [Node(a, None) for a in kin if a != self.acc]
            short = self._tree(top, over, end, most)
            if self._private:
                self._gone()
                raise Trouble(KEEP_OUT)
            tops = [top] + [o for o in over if o.kids or o.role in MENUS]
            self._detail(tops, end)
            self._emit(tops, place, most, short)
            mute = self.kit == "chromium" and (not self.rows or self.is_browser and not self._pagenode)
            self.hint = CHROMIUM_HINT if mute else ""
            self.partial = self.partial or mute
            self.ms = int((time.monotonic() - t0) * 1000)

    def _first(self, nodes: list[Node], end: float) -> None:
        """What decides whether something is worth another look: state, kind, place."""
        coords = 2 if self.gtk4 else 0
        if len(nodes) > 40 and not self._wants_off:         # most of a long page is out of sight, and then nothing more has to be known about it
            for n, st in zip(nodes, ask_all([(n.acc, ACC, "GetState", "") for n in nodes], end - time.monotonic())):
                n.states = _states(st)
            nodes = [n for n in nodes if n.states & SHOWING]
        got = ask_all([q for n in nodes for q in ((n.acc, ACC, "GetState", ""), (n.acc, ACC, "GetRole", ""), (n.acc, COMP, "GetExtents", "u", coords))], end - time.monotonic())
        tops = [n for n in nodes if not n.up]
        names = ask_all([_get(n.acc, ACC, "Name") for n in tops], end - time.monotonic()) if tops else []
        for n, name in zip(tops, names):
            n.name = _or(name, "")
        for i, n in enumerate(nodes):
            st, role, ext = got[3 * i:3 * i + 3]
            n.extra = isinstance(st, No) and st.late
            n.states, n.role = _states(st), _or(role, 0)
            if not _none(ext):
                x, y, w, h = ext
                if self.gtk4:                       # it says where something is in the thing around it
                    ox, oy = n.up.place if n.up else (-x, -y)
                    x, y = ox + x, oy + y
                    n.place = (x, y)
                if abs(x) < 1 << 20 and abs(y) < 1 << 20 and w > 0 and h > 0 and h < 1 << 20 and not (self.gtk4 and w == 0):
                    n.frame = Rect(x, y, w, h)
            if self.gtk4 and n.frame is None and n.up and n.place == (0, 0):
                n.place = n.up.place

    def _tree(self, top: Node, over: list[Node], end: float, most: int) -> bool:
        """Finds what is in sight, level by level. Is something missing? What is not showing is not followed."""
        self._off, self._page, self._pagenode, self._bar, self._panes = [], None, None, None, []
        short, seen, budget = False, 0, most * 12
        level = [top] + over
        if over:
            self._first(over, end)
        depth = 0
        clip: dict[int, Rect | None] = {}
        mine: list[Node] = []
        for n in level:
            if n is top or n.states & SHOWING and n.role not in FRAMES - {69} and n.role != 64 or n.role == 69 and n.states & SHOWING and n.role != 23:
                mine.append(n)
        level = mine
        self._url = "" if not self.is_browser else self._url
        url = ""
        while level:
            if time.monotonic() > end or depth > 70:
                return True
            quick = [n for n in level if n.role in BIG and not n.web]
            counts = dict(zip((id(n) for n in quick), ask_all([_get(n.acc, ACC, "ChildCount") for n in quick], end - time.monotonic()))) if quick else {}
            asks = []
            for n in level:
                asks.append(_get(n.acc, ACC, "Name"))
                asks.append((n.acc, ACC, "GetChildren", "") if _or(counts.get(id(n)), 0) <= 250 else (n.acc, ACC, "GetRole", ""))
            got = ask_all(asks, end - time.monotonic())
            nxt: list[Node] = []
            for i, n in enumerate(level):
                n.name = _or(got[2 * i], "")
                if isinstance(got[2 * i + 1], No) and got[2 * i + 1].late:
                    short = True
                if n.role in DOCS and (n.role == WEB or self.is_browser or "chrom" in self.kit or "gecko" in self.kit):
                    n.web = True
                    if n.frame and (not self._page or n.frame.w * n.frame.h > self._page.w * self._page.h):
                        self._page = n.frame
                    if not url:
                        url, self._pagenode = self._address(n.acc), n
                        self._url = url
                        if self._is_private(url):           # nothing below it is looked at
                            self._private = True
                            return False
                many = _or(counts.get(id(n)), 0)
                kids = self._in_sight(n, many, end) if many > 250 else _refs(got[2 * i + 1])
                if many > 250 and not kids and n.frame:
                    short = True
                if n.role == SECRET or n.role in (SCROLL_BAR, MENU_BAR):
                    if n.role == MENU_BAR:
                        self._bar = n.acc
                        n.kids = [Node(k, n) for k in kids]
                        self._name(n.kids, end)
                    continue
                if len(kids) > 3000:
                    kids, short = kids[:3000], True
                n.kids = [Node(k, n) for k in kids if k != n.acc]
                nxt += n.kids
            seen += len(nxt)
            if seen > budget:
                nxt, short = nxt[:max(0, budget - seen + len(nxt))], True
            self._first(nxt, end)
            level = []
            for n in nxt:
                up = n.up
                box = clip.get(id(up), top.frame if up is top else up.frame if up.web and up.role in DOCS else None)
                if n.role == SCROLL_PANE and n.frame:
                    self._panes.append(n)
                    box = _cross(box, n.frame) if box else n.frame
                if n.frame and (n.role in DOCS or n.role in BIG and not n.web and not self.gtk4):
                    box = _cross(box, n.frame) if box else n.frame
                if n.role in (41, 69) or n.role == 33 and up.role != MENU_BAR:
                    box = None
                clip[id(n)] = box
                if self._sees(n, box, up):
                    level.append(n)
            for u in {id(n.up): n.up for n in nxt}.values():
                keep = set(id(x) for x in level)
                u.kids = [k for k in u.kids if id(k) in keep or self._hidden_use(k)]
                if self.kit == "gtk" and not self.gtk4 and u.role in (39, 20) and len(u.kids) > 2 and all(k.frame for k in u.kids):
                    u.kids.sort(key=lambda k: (k.frame.y // 8, k.frame.x))          # a grid gives them in the order they were put in, backwards
            level = [n for n in level if not (n.role in (35, 8, 45) and n.up and n.up.role == COMBO)]
            depth += 1
        return short

    def _hidden_use(self, n: Node) -> bool:
        """Out of sight, but good to know: what a popup offers, and the scroll bars."""
        return n.role == SCROLL_BAR and n.states & SHOWING != 0 or n.up is not None and n.up.role == COMBO

    def _sees(self, n: Node, box: Rect | None, up: Node) -> bool:
        if n.role == 0 or n.states & DEFUNCT:
            return False
        web = up.web
        if web and self._page and n.frame and box and n.frame.x < box.x + box.w and n.frame.x + n.frame.w > box.x and not (n.frame.y < box.y + box.h and n.frame.y + n.frame.h > box.y) and len(self._off) < 600:
            self._off.append((n.acc, n.frame))
        if not n.states & SHOWING:
            return False
        if n.frame is None:
            return n.role not in BIG and not self.gtk4
        if box is None:
            return True
        out = n.frame.x >= box.x + box.w or n.frame.x + n.frame.w <= box.x or n.frame.y >= box.y + box.h or n.frame.y + n.frame.h <= box.y
        if not out:
            return True
        # What is in a page's group may stand a little outside of it.
        return web and n.role in (39, 85, 73) and n.frame.y < box.y + 2 * box.h and n.frame.y + n.frame.h > box.y - box.h

    def _name(self, nodes: list[Node], end: float) -> None:
        self._first(nodes, end)
        for n, name in zip(nodes, ask_all([_get(n.acc, ACC, "Name") for n in nodes], end - time.monotonic())):
            n.name = _or(name, "")

    def _in_sight(self, n: Node, count: int, end: float) -> list[Acc]:
        """A long list or table is not read from its first row to its last. It is asked what lies at some places on the screen, and then only for what is there."""
        def some(a: int, b: int) -> list[Acc]:
            got = ask_all([(n.acc, ACC, "GetChildAtIndex", "i", i) for i in range(max(0, a), min(count, b))], end - time.monotonic())
            return [Acc(*x) for x in got if not _none(x) and x[1] != NULL]
        if not n.frame or self.gtk4:
            return some(0, 250)
        f = n.frame
        pane = next((p.frame for p in n.above() if p.role == SCROLL_PANE and p.frame), None)
        if pane:
            f = _cross(f, pane) or f
        spots = [(x, y) for x in (f.x + min(40, f.w // 2), f.x + f.w - min(30, f.w // 2)) for y in range(f.y + 4, f.y + f.h, 12)][:300]
        hits = {Acc(*h) for h in ask_all([(n.acc, COMP, "GetAccessibleAtPoint", "iiu", x, y, 0) for x, y in spots], end - time.monotonic()) if not _none(h) and h[1] != NULL}
        hits.discard(n.acc)
        at = [i for i in ask_all([(h, ACC, "GetIndexInParent", "") for h in hits], end - time.monotonic()) if not _none(i) and 0 <= i < count]
        if not at:
            return some(0, 200)
        at.sort()
        body = [i for i in at if i - at[0] < 40 or i - at[len(at) // 2] < 600 and at[len(at) // 2] - i < 600]        # the header has the first numbers of all
        head = [i for i in body if at[len(at) // 2] - i > 600]
        first = min(i for i in body if i not in head)
        return (some(0, min(30, first)) if first > 30 else []) + some(first if first > 30 else 0, max(body) + 12)

    def _detail(self, tops: list[Node], end: float) -> None:
        """The second look at what will become a row: what is written in it, its label, what it offers."""
        asks: list[Ask] = []
        then: list[Callable[[Any], None]] = []

        def want(q: Ask, f: Callable[[Any], None]) -> None:
            asks.append(q)
            then.append(f)

        def put(n: Node, what: str, clean: Callable[[Any], Any] = lambda v: v):
            return lambda v: None if _none(v) else setattr(n, what, clean(v))
        combos = []
        for t in tops:
            for n in t.below():
                kind = KIND.get(n.role)
                if n.role == SECRET:
                    if not n.name:
                        want((n.acc, ACC, "GetRelationSet", ""), put(n, "rel"))
                    continue
                if kind in ("field", "area") or n.states & EDITABLE:
                    want((n.acc, TEXT, "GetText", "ii", 0, self.MOST), put(n, "text"))
                    want(_get(n.acc, TEXT, "CharacterCount"), put(n, "chars"))
                    want((n.acc, ACC, "GetAttributes", ""), put(n, "attrs"))
                if kind in ("field", "area", "slider", "progress", "popup") and not n.name or kind == "popup" or n.role == 52 or self.gtk4 and kind and not n.name and kind not in ("text", "para", "image"):
                    want((n.acc, ACC, "GetRelationSet", ""), put(n, "rel"))
                if n.role in (51, 15, 52, 42, 103, 114):
                    want(_get(n.acc, VAL, "CurrentValue"), lambda v, n=n: setattr(n, "num", {**(n.num or {}), "now": v}) if isinstance(v, (int, float)) else None)
                    if kind == "progress":
                        want(_get(n.acc, VAL, "MinimumValue"), lambda v, n=n: setattr(n, "num", {**(n.num or {}), "min": v}) if isinstance(v, (int, float)) else None)
                        want(_get(n.acc, VAL, "MaximumValue"), lambda v, n=n: setattr(n, "num", {**(n.num or {}), "max": v}) if isinstance(v, (int, float)) else None)
                if kind == "link" and n.web:
                    want((n.acc, LINK, "GetURI", "i", 0), put(n, "url"))
                if kind == "popup":
                    combos.append(n)
                    want((n.acc, TEXT, "GetText", "ii", 0, 300), put(n, "text"))
                if kind and kind not in ("text", "para") and (not n.name or kind in ("field", "area", "button", "popup")):
                    want(_get(n.acc, ACC, "Description"), put(n, "about"))
        for f, v in zip(then, ask_all(asks, max(.1, end - time.monotonic()))):
            f(v)
        self._offers(combos, end)
        # The labels that stand beside a control, and belong to it.
        who = [(n, [Acc(*r) for kind, refs in n.rel if kind == 2 for r in refs][:3]) for t in tops for n in t.below() if n.rel]
        flat_ = [(n, r) for n, rs in who for r in rs]
        for (n, _), v in zip(flat_, self._words_of([r for _, r in flat_], max(.1, end - time.monotonic()))):
            if isinstance(v, str) and v:
                n.label = flat(f"{n.label} {v}")

    def _words_of(self, labels: list[Acc], wait: float) -> list[str]:
        """What labels say. GTK 4 gives those in a menu no name, only a text."""
        out = [_or(v, "") for v in ask_all([_get(a, ACC, "Name") for a in labels], wait)]
        if self.gtk4 and (bare := [i for i, v in enumerate(out) if not v]):
            got = ask_all([q for i in bare for q in ((labels[i], ACC, "GetRole", ""), (labels[i], TEXT, "GetText", "ii", 0, 200))], wait)
            for k, i in enumerate(bare):
                if got[2 * k] in (0, 29, 67):
                    out[i] = _or(got[2 * k + 1], "")
        return out

    def _offers(self, combos: list[Node], end: float) -> None:
        """What a popup offers, without opening it. They hang below it, in a menu or a list that is not showing."""
        level = [(c, k.acc) for c in combos for k in c.kids]
        for c in combos:
            c.extra = []
        for _ in range(4):
            if not level or time.monotonic() > end:
                return
            got = ask_all([q for _, a in level for q in ((a, ACC, "GetRole", ""), _get(a, ACC, "Name"), (a, ACC, "GetState", ""), (a, ACC, "GetChildren", ""))], end - time.monotonic())
            nxt = []
            for i, (c, a) in enumerate(level):
                role, name, st, kids = got[4 * i:4 * i + 4]
                if role in (35, 8, 45, 32, 56, 91) and isinstance(name, str) and name and len(c.extra) < 200:
                    c.extra.append((flat(name), a, _states(st)))
                elif not _none(kids):
                    nxt += [(c, Acc(*k)) for k in kids[:200]]
            level = nxt[:1500]

    def _number(self, a: Acc) -> int:
        n = self._ids.get(a)
        if n is None:
            n = self._ids[a] = self._next
            self._next += 1
        return n

    def _emit(self, tops: list[Node], place: Rect | None, most: int, short: bool) -> None:
        """Makes rows of what was found, in the order in which it stands in the window."""
        top = tops[0]
        t = top.frame or Rect(0, 0, 0, 0)
        if place:           # the window manager knows where it is. A shadow around the window belongs to the app's own idea of it
            wide = max(0, t.w - place.w) // 2 if 0 < t.w - place.w < 160 else 0
            self._shift = (place.x - t.x - wide, place.y - t.y - (max(0, t.h - place.h) // 2 if wide else 0))
            if not wide and t.w == place.w and 0 < place.h - t.h < 80:       # a title bar that the window manager draws
                self._shift = (self._shift[0], self._shift[1] + place.h - t.h)
        elif self.gtk4 or os.environ.get("WAYLAND_DISPLAY"):
            self._shift = (-t.x, -t.y)
        else:
            place, self._shift = t if top.frame else None, (0, 0)
        dx, dy = self._shift
        out: list[Row] = []
        nodes: dict[int, Node] = {}
        focus: list[Node] = []
        asking = top.role in DIALOGS or bool(top.states & MODAL)
        dialogs: list[Node] = []
        openers: list[Node] = []

        def add(n: Node, kind: str, label: str, value: str = "", hint: str = "", selected: bool | None = None, **more: Any) -> None:
            nonlocal short
            if len(out) >= most:
                short = True
                return
            i = self._number(n.acc)
            if i in nodes:
                return
            nodes[i] = n
            f = n.frame
            if f and self.gtk4:
                px, py = self._pad(n)
                f = Rect(f.x - px, f.y - py, f.w, f.h)
            out.append(Row(i, kind, label, value, hint, selected, n.enabled or kind == "text", Rect(f.x + dx, f.y + dy, f.w, f.h) if f else None, n.url, n.web, node=n.act, **more))

        def words(n: Node, depth: int = 0) -> list[str]:
            """Everything written in it, for rows and links without a name of their own."""
            if depth > 9 or n.role == SECRET:
                return []
            if n.role in KIND and flat(n.name) and not (n.states & EDITABLE):
                return [] if BULLET.fullmatch(n.name) and n.role in (29, 116) else [flat(n.name)]
            return [w for k in n.kids[:60] for w in words(k, depth + 1)]

        def wrote(n: Node) -> str:
            s = n.text or ""
            if HOLE in s:
                parts = iter([" ".join(words(k)) for k in n.kids])
                s = "\n".join(p for p in (re.sub(HOLE, lambda _: next(parts, ""), s)).split("\n")) if s.strip(HOLE + "\n ") or n.kids else ""
            return s.rstrip("\n") if n.web else s

        def walk(n: Node, inside: bool = False) -> None:
            """inside: in a row whose plain words were read already."""
            kind = KIND.get(n.role, "other")
            name = flat(n.name) or (n.label if self.gtk4 and kind in ("menu", "button", "checkbox", "radio", "row") else "")
            if n.role == 33 and any(k.role in MENUS for k in n.below()):        # the open menu itself: what is in it counts
                kind = "other"
            if n.states & FOCUSED:
                focus.append(n)
            if n.role in DIALOGS and n is not top and not (n.role == 2 and self._bare(n)):
                dialogs.append(n)
            if n.role == SCROLL_BAR:
                return
            if n.role == SECRET:
                return add(n, "field", n.label or name or flat(n.about) or "password", secret=True)
            if n.states & EDITABLE and kind in ("other", "para", "text") and n.role not in DOCS and not (n.role == TABLE_CELL):
                if not any(u.states & EDITABLE and u.role not in DOCS for u in n.above()):
                    kind = "area"
            if n.role == TABLE_CELL and n.web or n.role == 90 and n.web:
                kind = "other" if n.kids else "text"            # the table of a page is for reading. What can be pressed in it is found below
            if n.role == 32 and n.web and not n.states & (SELECTABLE | FOCUSABLE):
                kind = "para"
            if n.role == 29 and n.web and n.kids:
                kind = "other"
            hint = flat(n.attrs.get("placeholder-text") or n.attrs.get("placeholder") or "")
            if kind == "menu" and n.up and n.up.role == MENU_BAR or n.role == MENU_BAR:
                if n.role == MENU_BAR:
                    for k in n.kids:
                        if k.states & SHOWING and flat(k.name):
                            add(k, "menu", flat(k.name))
                return
            if kind in ("field", "area"):
                if n.states & (READ_ONLY | EDITABLE) == READ_ONLY and not n.states & FOCUSABLE or n.role == 61 and not n.states & EDITABLE and not n.states & FOCUSABLE:
                    v = flat(wrote(n)) or name
                    return add(n, "text", v) if v and not inside else None
                kind = "area" if n.states & MULTI_LINE or n.role == 60 or kind == "area" else "field"
                value = wrote(n)
                if n.role == 52 and not value and n.num:
                    value = f"{n.num['now']:g}"
                if value and len(value) > 1 and MASK.fullmatch(value) or self.gtk4 and (not value and n.chars or kind == "field" and HUSH.search(f"{n.label} {name} {hint} {n.about}")):       # dots, or it says how long the text is but not what it is
                    return add(n, "field", n.label or name or "password", secret=True)
                if n.web and not hint and name == flat(n.about):
                    hint = name
                label = n.label if not name or name == flat(value) and n.label else name
                about = flat(n.about)
                if not label and not hint and about:
                    label = about
                elif about != label and not hint:
                    hint = about
                add(n, kind, label, value, hint)
                if kind == "area" and n.web:
                    for k in n.below():
                        if k.states & FOCUSED:
                            focus.append(k)
                        if KIND.get(k.role) in ("button", "link", "checkbox") and flat(k.name):
                            add(k, KIND[k.role], flat(k.name))
                return
            if kind == "popup":
                box = next((k for k in n.below() if k.role in (61, 79)), None)
                offers = n.extra or []
                value = flat(box.text if box and box.text else "") or next((o for o, _, s in offers if s & (SELECTED | CHECKED)), "") or flat(n.text or "").replace(HOLE, "")
                if not value and not n.label:
                    value = "" if n.web or self.gtk4 else name
                if not value and self.gtk4:
                    value = next((flat(k.name) for k in n.below() if k.role == 29 and k.name), "")
                if n.label and not value and name != n.label:
                    value = name
                label = n.label or ("" if name == value else name) or flat(n.about)
                add(n, "popup", label, value, hint, options=tuple(o for o, _, _ in offers))
                n.act = next((k.acc for k in n.below() if k.role in (62, 43)), n.acc) if self.gtk4 else n.acc
                nodes[self._number(n.acc)] = n
                return
            chosen: bool | None = None
            if kind in ("checkbox", "radio"):
                chosen = bool(n.states & (CHECKED | PRESSED)) if not (kind == "checkbox" and n.role == 130) else bool(n.states & (CHECKED | PRESSED | ACTIVE))
            elif kind in ("tab", "row"):
                chosen = True if n.states & SELECTED or kind == "row" and n.states & CHECKED else False if kind == "tab" else None
            elif kind == "button" and n.states & PRESSED:
                chosen = True
            if kind == "progress":
                v = n.num or {}
                lo, hi = v.get("min", 0), v.get("max", 0)
                value = f"{int(100 * min(1, max(0, (v.get('now', 0) - lo) / (hi - lo))))}%" if hi > lo else ""
                return add(n, kind, n.label or name or flat(n.about), value)
            if kind == "slider":
                return add(n, kind, n.label or name or flat(n.about), f"{n.num['now']:g}" if n.num and "now" in n.num else flat(n.attrs.get("valuetext", "")))
            if kind == "image":
                if name or n.about:
                    add(n, kind, name or flat(n.about))
                for k in n.kids:
                    walk(k, inside)
                return
            if kind == "text":
                if name and not inside and not BULLET.fullmatch(name):
                    add(n, "text", name)
                elif not name:
                    for k in n.kids:
                        walk(k, inside)
                    return
                for k in n.kids:                    # a heading can hold a link
                    walk(k, True)
                return
            if kind == "para":
                # The words of a paragraph stand in several pieces around its links. Together they make sense.
                bits = [k for k in n.kids if k.role in (29, 116) and flat(k.name)]
                if len(bits) == len(n.kids) and len(bits) > 1 and not inside:
                    line = flat(" ".join(k.name for k in bits if not BULLET.fullmatch(k.name)))
                    return add(bits[-1], "text", line) if line else None
                if not n.kids and not inside and (name or n.text):
                    return add(n, "text", name or flat(n.text or ""))
                for k in n.kids:
                    walk(k, inside)
                return
            if kind == "other":
                if self._listed(n) and not n.web:
                    return cells(n)
                if name and not n.kids and not inside and n.role in (6, 18, 20, 23, 39, 67, 70):         # something of the program's own making, like the display of a calculator
                    return add(n, "text", name, "", flat(n.about))
                for k in sorted(n.kids, key=lambda k: k.role != 38) if self.qt else n.kids:        # Qt has the tabs behind their page
                    walk(k, inside)
                return
            if kind == "tab" and not self.is_browser or kind != "tab":
                label = name
            else:
                label = "private tab" if self.is_private and self.is_private(Look("", "", name, "", "", True, 0, 0)) else name
            inner = None
            if kind == "button" and self.gtk4:         # a menu button holds the button that really works
                inner = next((k for k in n.kids if k.role in (43, 62) and (flat(k.name) == name or not k.name)), None)
                if inner:
                    n.act, n.states = inner.acc, n.states | inner.states & (PRESSED | SENSITIVE | ENABLED)
            if n.states & HAS_POPUP and kind == "button":
                openers.append(n)
            if not label:
                label = cut(", ".join(dict.fromkeys(words(n))), 300)
            tip = flat(n.about)
            if not label or label.lower() in ("button", "image") or kind == "button" and tip and _alike(_joined(tip), _joined(label)) < .5 and re.fullmatch(r"[\w-]+", label) and _joined(label) in _joined(tip):
                label = tip or label
            if kind == "row" and label and n.role == 32 and not n.states & (SELECTABLE | FOCUSABLE) and not n.web and any(KIND.get(k.role) in ("button", "checkbox", "popup") for k in n.below()):
                pass
            if label or kind in ("checkbox", "radio", "row"):
                add(n, kind, label, "", tip if tip != label else "", chosen)
            for k in n.kids:
                if k is not inner and not (kind == "tab" and k.role == 29 and flat(k.name) == name):
                    walk(k, kind != "tab" or n.web)

        def cells(n: Node) -> None:
            """A table that only knows cells: what stands on one line is one row."""
            line: list[Node] = []

            def done() -> None:
                if line:
                    a = next((c for c in line if flat(c.name)), line[0])
                    name = " · ".join(flat(c.name) or ", ".join(words(c)) for c in line if flat(c.name) or c.kids)
                    f = line[0].frame
                    was, a.frame = a.frame, Rect(f.x, f.y, line[-1].frame.x + line[-1].frame.w - f.x, f.h) if f and line[-1].frame else a.frame
                    if name:
                        add(a, "row", cut(name, 300), selected=True if a.states & SELECTED else None)
                    a.frame = was
                    for c in line:
                        if c.states & FOCUSED:
                            focus.append(c)
                        for k in c.kids:
                            walk(k, True)
                line.clear()
            for k in n.kids:
                if k.role != TABLE_CELL:
                    done()
                    if k.role == 58:
                        continue
                    walk(k)
                    continue
                if line and (not k.frame or not line[-1].frame or abs(k.frame.y - line[-1].frame.y) > 3):
                    done()
                line.append(k)
            done()

        for o in tops:
            walk(o) if o is not top or o.role in MENUS else [walk(k) for k in o.kids]
        live = [r for r in out if r.kind != "other"]
        if not any(r.selected for r in live if r.kind == "tab"):        # Qt before 6 does not tell which one it is
            for r in live:
                if r.kind == "tab":
                    r.selected = None
        self.rows, self._nodes, self.partial, self._openers = live, nodes, short, openers
        self.frame = place
        self._focus = focus[-1].acc if focus else None
        if dialogs and not asking:
            inside = {id(x) for d in dialogs[-1:] for x in d.below()}
            said = [r.label for r in live if r.kind == "text" and id(nodes[r.id]) in inside]
            self.dialog = said or [flat(dialogs[-1].name)]
        else:
            self.dialog = [r.label for r in live if r.kind == "text"] if asking else None
        if len(self._ids) > 20000:          # a page that is open for days
            self._ids = {a: i for a, i in self._ids.items() if i in nodes}

    @staticmethod
    def _bare(n: Node) -> bool:
        """A strip with a message at the top of a page, or one that only tells something, is no question."""
        return not any(k.role == 43 for k in n.below()) or bool(n.frame and n.frame.h < 90 and n.frame.w > 500)

    @staticmethod
    def _listed(n: Node) -> bool:
        return n.role in BIG and any(k.role == TABLE_CELL for k in n.kids)

    # ---- finding things again ----

    def _node(self, row: Row) -> Node:
        with self._lock:
            n = self._nodes.get(row.id)
        if n is None:
            raise Trouble("that control is gone")
        return n

    def _state(self, a: Acc) -> int:
        return _states(ask_all([(a, ACC, "GetState", "")], .5)[0])

    def _focused(self) -> Acc | None:
        """What has the cursor right now."""
        with self._lock:
            was = self._focus
        if was and self._state(was) & FOCUSED and not self._role(was) in DOCS:
            return was
        import dbus
        got = ask_all([(self.acc, COLL, "GetMatches", "(aiia{ss}iaiiasib)uib", dbus.Struct((dbus.Array([FOCUSED, 0], "i"), 1, dbus.Dictionary({}, "ss"), 1, dbus.Array([0, 0, 0, 0], "i"), 1, dbus.Array([], "s"), 1, False)), dbus.UInt32(1), 20, True)], 1.0)[0]
        if not _none(got):
            hits = _refs(got)
            roles = ask_all([(h, ACC, "GetRole", "") for h in hits], .5)
            real = [h for h, r in zip(hits, roles) if r not in DOCS and r not in FRAMES]
            if real or hits:
                return (real or hits)[-1]
            if self.kit in ("gtk", "chromium") and not self.gtk4:
                return None
        try:
            self._read(.6, 400)
        except Trouble:
            return None
        return self._focus

    @staticmethod
    def _role(a: Acc) -> int:
        return _or(ask_all([(a, ACC, "GetRole", "")], .5)[0], 0)

    def focused(self) -> Row | None:
        if self._private:
            return None
        f = self._focused()
        if not f:
            return None
        with self._lock:
            i = self._ids.get(f)
            for r in self.rows:
                if r.id == i:
                    return r
        role, name, st = ask_all([(f, ACC, "GetRole", ""), _get(f, ACC, "Name"), (f, ACC, "GetState", "")], .5)
        if role == SECRET:
            return Row(self._number(f), "field", "password", secret=True)
        st = _states(st)
        kind = KIND.get(_or(role, 0), "other")
        kind = "area" if st & EDITABLE and (st & MULTI_LINE or kind not in ("field",)) else "other" if kind == "para" else kind
        value = _or(ask_all([(f, TEXT, "GetText", "ii", 0, self.MOST)], .5)[0], "") if kind in ("field", "area") else ""
        if value and len(value) > 1 and MASK.fullmatch(value) or self.gtk4 and kind == "field" and HUSH.search(_or(name, "")):
            return Row(self._number(f), "field", "password", secret=True)
        return Row(self._number(f), kind, flat(_or(name, "")), value)

    def whole(self, row: Row) -> str:
        if self._private or row.secret:
            return ""
        with self._lock:
            n = self._nodes.get(row.id)
        if n is None or n.role == SECRET or not row.holds_text or len(row.value) < self.MOST - 1:
            return self._text(n) if n and row.holds_text and n.role != SECRET and HOLE not in (n.text or "") else row.value
        return self._text(n)

    @staticmethod
    def _all(a: Acc) -> Any:
        """All of the text in it. Not every kit knows -1 as the end."""
        k = ask_all([_get(a, TEXT, "CharacterCount")], .8)[0]
        return ask_all([(a, TEXT, "GetText", "ii", 0, k if isinstance(k, int) and k > 0 else -1)], 3)[0]

    def _text(self, n: Node) -> str:
        v = self._all(n.acc)
        if _none(v) or n.role == 52 and not v:
            num = ask_all([_get(n.acc, VAL, "CurrentValue")], .5)[0]
            return f"{num:g}" if isinstance(num, (int, float)) else ""
        if HOLE in v and n.web:
            def under(a: Acc, depth: int = 0) -> str:
                s, kids = ask_all([(a, TEXT, "GetText", "ii", 0, -1), (a, ACC, "GetChildren", "")], .6)
                parts = iter(_refs(kids))
                return re.sub(HOLE, lambda _: under(k, depth + 1) if depth < 5 and (k := next(parts, None)) else "", _or(s, ""))
            v = under(n.acc)
            v = re.sub(r"(?<=\S)" + HOLE, "\n", v)
        return v.rstrip("\n") if n.web else v

    # ---- hands ----

    def _front(self, why: str = "") -> Any:
        """Brings this window up, for keys and the mouse: they go to whatever is in front. Without hands there is nothing to bring it up for."""
        if not self.hands:
            raise Trouble(why or "this window does not take keys from me, and there is no way to send real ones on this desktop")
        if self._state(self.acc) & ACTIVE:
            return self.hands
        if self.kit == "chromium":                  # it never says that it is in front. But whoever brings it up does, and any other window that is in front
            if self.activate:
                self.activate()
            if self._soon(lambda: not any(w[4] for w in windows(.4)), .8):
                return self.hands
            raise Trouble(f"I could not bring the window of {self.app} to the front")
        if self.activate:
            self.activate()
        else:
            ask_all([(self.acc, COMP, "GrabFocus", "")], .3)
        end = time.monotonic() + 1.2
        while time.monotonic() < end:
            if self._state(self.acc) & ACTIVE:
                return self.hands
            time.sleep(.02)
        raise Trouble(f"I could not bring the window of {self.app} to the front")

    def _never_secret(self) -> Acc | None:
        """The cursor may be in a password box without anybody having said so. Nothing is ever typed there."""
        f = self._focused()
        if not f:
            return None
        if self._role(f) == SECRET:
            raise Trouble(NO_SECRET)
        with self._lock:
            i = self._ids.get(f)
            if any(r.id == i and r.secret for r in self.rows):
                raise Trouble(NO_SECRET)
        return f

    def _acts(self, a: Acc) -> list[str]:
        """The names of its actions, in small letters. Some give them translated, and the plain name only when asked for one."""
        got = ask_all([(a, ACT, "GetActions", "")], .6)[0]
        if _none(got):
            return []
        names = [g[0] for g in got]
        if names and not all(names):
            names = [_or(v, "") for v in ask_all([(a, ACT, "GetName", "i", i) for i in range(len(names))], .6)]
        return [n.lower().replace(" ", "").replace("_", "") for n in names]

    def _do(self, a: Acc, names: Iterable[str] = GOOD) -> bool | None:
        """Does the first of these that it can do. False: it has none of them. None: it did not answer, which is what an app does that has opened a dialog."""
        can = self._acts(a)
        i = next((can.index(n) for n in names if n in can), None)
        if i is None and len(can) == 1 and not can[0]:
            i = 0
        if i is None:
            return False
        try:
            return bool(one(a, ACT, "DoAction", "i", i, wait=1.5))
        except No as e:
            if e.late:
                return None
            return False

    def _select(self, n: Acc, up: Acc | None = None) -> bool:
        """Chooses it in the list or the tabs around it."""
        up_, i = ask_all([_get(n, ACC, "Parent"), (n, ACC, "GetIndexInParent", "")], .5)
        up = up or (Acc(*up_) if not _none(up_) else None)
        if not up or _none(i) or i < 0:
            return False
        ask_all([(up, SEL, "SelectChild", "i", i)], .8)
        end = time.monotonic() + .4
        while time.monotonic() < end:
            if self._state(n) & (SELECTED | CHECKED):
                return True
            time.sleep(.015)
        return False

    def _mark_row(self, n: Node) -> bool:
        """Chooses the line of a table that this cell stands in, and only that."""
        table = next((u.acc for u in n.above() if u.role in BIG), None)
        i = _or(ask_all([(n.acc, ACC, "GetIndexInParent", "")], .5)[0], -1)
        if not table or i < 0:
            return False
        line, marked = ask_all([(table, TABLE, "GetRowAtIndex", "i", i), (table, TABLE, "GetSelectedRows", "")], .6)
        if _none(line) or line < 0:
            return False
        if not _none(marked) and len(marked) < 200:
            ask_all([(table, TABLE, "RemoveRowSelection", "i", x) for x in marked if x != line], .6)
        ask_all([(table, TABLE, "AddRowSelection", "i", line)], .6)
        return self._soon(lambda: self._state(n.acc) & SELECTED, .3)

    def _toggle(self, n: Node) -> bool:
        """Qt before 6.5 can only switch one line on or off. Those that were chosen before are switched off first."""
        if "toggle" not in self._acts(n.acc):
            return False
        for k in n.up.kids if n.up else ():
            if k is not n and k.role == n.role and (not n.frame or not k.frame or abs(k.frame.y - n.frame.y) > 3) and self._state(k.acc) & SELECTED:
                self._do(k.acc, ("toggle",))
        if not self._state(n.acc) & SELECTED:
            self._do(n.acc, ("toggle",))
        return self._soon(lambda: self._state(n.acc) & SELECTED, .3)

    def press(self, row: Row) -> None:
        self._check()
        n = self._node(row)
        st = self._state(n.acc)
        if not st or st & DEFUNCT:
            raise Trouble("that control is gone")
        if not (st | self._state(n.act)) & (SENSITIVE | ENABLED) and row.kind not in ("text",):
            raise Trouble(f"{quote(row.name)} is greyed out right now")
        if row.holds_text:
            return self.focus(row)
        if n.role == 37 or n.role in (32, 56, 91, 90) and not n.web:
            if st & SELECTED and n.role == 37:
                return
            if not (n.role == 37 and self._acts(n.acc)[:1] == ["press"]) and self._select(n.acc):
                return
            if n.role in (32, 56, 91, 90):
                if n.role == TABLE_CELL and self._mark_row(n):
                    return
                if self.qt and self._toggle(n):
                    return
                can = self._acts(n.acc)
                pick = [a for a in ("select", "listitem.select", "row.activate", "press", "click", "dodefault") if a in can]
                if pick and self._do(n.acc, pick) and self._soon(lambda: self._state(n.acc) & SELECTED, .3):
                    return
                if self.hands and row.frame and self.frame:
                    return self._click(row, n)
                if pick:
                    return
                kid = next((k for k in n.below() if KIND.get(k.role) in ("button", "link")), None)
                if kid and self._do(kid.acc) is not False:
                    return
                raise Trouble(f"{quote(row.name)} can't be chosen from outside, and there is no mouse I can use here")
        got = self._do(n.act)
        if got is None:                                                 # it is still busy with the press, for instance with a dialog
            return
        if got:
            return
        if n.states & SELECTABLE and self._select(n.acc):
            return
        for u in list(n.above())[:3]:                                   # the words on a button are not the button
            if KIND.get(u.role) in ("button", "link") and self._do(u.acc) is not False:
                return
        if self.hands and row.frame and self.frame:
            return self._click(row, n)
        if n.web or n.states & FOCUSABLE:
            if self.hands and _or(ask_all([(n.acc, COMP, "GrabFocus", "")], .5)[0], False):
                self._front()
                return self.hands.key("space" if row.kind in ("checkbox", "radio", "button") else "enter")
        raise Trouble(f"{quote(row.name)} could not be pressed. It offers no way to do it from outside" + ("" if self.hands else ", and there is no mouse I can use here"))

    def _click(self, row: Row, n: Node) -> None:
        """Only for a control that offers no other way: a real click in its middle."""
        hands = self._front()
        self._check()
        f = row.frame
        x, y = f.middle
        if self.gtk4:               # margins count twice there, so things are a little further up and left than it says
            x, y = max(f.x + 2, x - 6), y - min(6, f.h // 4)
        else:
            hit = ask_all([(self.acc, COMP, "GetAccessibleAtPoint", "iiu", x - self._shift[0], y - self._shift[1], 0)], .5)[0]
            if not _none(hit) and hit[1] != NULL and not self._leads(Acc(*hit), n.acc):
                raise Trouble(f"something else lies over {quote(row.name)}")
        hands.click(x, y)

    @staticmethod
    def _pad(n: Node) -> tuple[int, int]:
        """GTK 4 says where the inside of something begins, but how large all of it is. So this much has to come off again."""
        if n.role in (61, 79, SECRET, 52):
            return 9, 1
        if n.role in (7, 44):
            return 4, 4
        k = n.kids[0] if n.kids else None
        if k and k.frame and n.frame and k.place == n.place:
            return min(20, max(0, n.frame.w - k.frame.w) // 2), min(12, max(0, n.frame.h - k.frame.h) // 2)
        return 0, 0

    def _leads(self, hit: Acc, to: Acc) -> bool:
        """From what lies under the mouse up to the control. Something that only holds the control is fine as well: many answer with the box around it."""
        for a, b in ((hit, to), (to, hit)):
            at: Acc | None = a
            for _ in range(12):
                if at is None:
                    break
                if at == b:
                    return True
                up = ask_all([_get(at, ACC, "Parent")], .4)[0]
                at = Acc(*up) if not _none(up) and up[1] != NULL else None
        return False

    @staticmethod
    def _soon(f: Callable[[], Any], wait: float) -> bool:
        end = time.monotonic() + wait
        while True:
            if f():
                return True
            if time.monotonic() > end:
                return False
            time.sleep(.012)

    def focus(self, row: Row) -> None:
        self._check()
        n = self._node(row)
        a = n.act
        ask_all([(a, COMP, "GrabFocus", "")], .8)
        if self._soon(lambda: self._state(a) & FOCUSED or self._state(n.acc) & FOCUSED, .25) or self._holds(n):
            self._focus = a
            return
        if self.activate and not self._state(self.acc) & ACTIVE:         # some only take it while their window is in front
            self.activate()
            ask_all([(a, COMP, "GrabFocus", "")], .8)
            if self._soon(lambda: self._state(a) & FOCUSED, .5) or self._holds(n):
                self._focus = a
                return
        if "setfocus" in self._acts(a) and self._do(a, ("setfocus",)) and self._soon(lambda: self._state(a) & FOCUSED, .3):
            self._focus = a
            return
        if row.holds_text and self.hands and row.frame and self.frame:
            self._click(row, n)
            if self._soon(lambda: self._state(a) & FOCUSED, .4) or self._holds(n):
                self._focus = a
                return
        raise Trouble(f"{quote(row.name)} does not take the cursor")

    def _holds(self, n: Node) -> bool:
        """Is the cursor in something inside of it?"""
        kids = [k.acc for k in n.below()][:20] or _refs(ask_all([(n.acc, ACC, "GetChildren", "")], .4)[0])[:20]
        return any(_states(s) & FOCUSED for s in ask_all([(k, ACC, "GetState", "") for k in kids], .4))

    # ---- writing ----

    def set(self, row: Row, value: str, add: bool = False) -> None:
        self._check()
        n = self._node(row)
        if row.secret or n.role == SECRET or self._role(n.acc) == SECRET:
            raise Trouble(NO_SECRET)
        value = str(value)
        if row.kind == "popup":
            return self._choose(row, n, value)
        if row.kind in ("checkbox", "radio"):
            word = value.strip().lower()
            if word not in YES | OFF:
                raise Trouble(f"{quote(row.name)} is either on or off")
            on, bit = word in YES, CHECKED | PRESSED | (ACTIVE if n.role == 130 else 0)
            if bool(self._state(n.acc) & bit) == on:
                return
            self.press(row)
            if not self._soon(lambda: bool(self._state(n.acc) & bit) == on, 1.0):
                raise Trouble(f"{quote(row.name)} did not change")
            return
        if row.kind == "slider" or n.role == 52:
            return self._turn(row, n, value)
        if not row.holds_text:
            raise Trouble(f"{quote(row.name)} does not hold text")
        if row.kind == "field":
            value = re.sub(r"[ \t]*[\r\n]\s*", " ", value)              # a new line in a box of one line could send the form
        value = value.replace("\r\n", "\n").replace("\r", "\n")
        was = self.whole(row)
        gap = "" if not add or not was or was.endswith(("\n", " ")) or value.startswith("\n") else " "
        text = was + gap + value if add else value

        def shows(wait: float) -> bool:
            return self._soon(lambda: flat(self._text(n)) == flat(text), wait)

        def written() -> bool:
            """Did it arrive, only written in the field's own way, such as in capitals? No: the old text still stands there, and it can be tried another way."""
            now = self._text(n)
            if now == was and was != text:
                return False
            def bare(t: str) -> str:
                return re.sub(r"\s", "", t.lower())
            if bare(now) == bare(text):
                return True
            raise Unsure(f"{quote(row.name)} does not show the text as I wrote it") if add else Trouble(f"{quote(row.name)} does not show the text that was written")
        if n.web and self._state(n.acc) & FOCUSED == 0:
            ask_all([(n.acc, COMP, "GrabFocus", "")], .5)               # pages look at a box when the cursor comes and goes
        rich = n.web and n.role not in (79, 61, 77)                     # an editor made of a page wants to be typed in
        if not (rich and self.hands):
            if add and was and not n.web:
                got = ask_all([(n.acc, EDIT, "InsertText", "isi", len(was), gap + value, self._long(gap + value))], 1.0)[0]
                if got is True and shows(.4):
                    return
                if got is True and written():
                    return
            got = ask_all([(n.acc, EDIT, "SetTextContents", "s", text)], 1.5)[0]
            if got is True and shows(.6 if n.web else .4):
                return
            if self._text(n) != was and written():
                return
        if not self.hands:
            raise Trouble(f"{quote(row.name)} does not let its text be changed from outside, and there are no keys I can use here")
        hands = self._front()
        self.focus(row)
        self._never_secret()
        if not add or not was:
            hands.key("ctrl+a")
            if not value:
                hands.key("delete")
        else:
            hands.key("ctrl+end")
        self._typed(gap + value if add else value, row.kind == "area")
        if shows(1.5) or written():
            return
        raise Trouble(f"{quote(row.name)} does not show the text that was written")

    def _long(self, t: str) -> int:
        """How long a text is: GTK counts bytes, Qt letters."""
        return len(t) if self.qt or self.kit == "gecko" else len(t.encode())

    def _turn(self, row: Row, n: Node, value: str) -> None:
        m = re.search(r"-?\d+(?:[.,]\d+)?", value)
        if not m:
            raise Trouble(f"{quote(row.name)} needs a number")
        want = float(m[0].replace(",", "."))
        lo, hi = ask_all([_get(n.acc, VAL, "MinimumValue"), _get(n.acc, VAL, "MaximumValue")], .5)
        if "%" in value and isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi > lo:
            want = lo + (hi - lo) * want / 100
        if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi > lo and not lo <= want <= hi:
            raise Trouble(f"{quote(row.name)} goes from {lo:g} to {hi:g}")
        import dbus

        def now() -> float | None:
            v = ask_all([_get(n.acc, VAL, "CurrentValue")], .5)[0]
            return float(v) if isinstance(v, (int, float)) else None
        near = max(1e-6, (hi - lo) * .003) if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi - lo <= 1.01 else .5
        before = now()
        ask_all([(n.acc, PROPS, "Set", "ssv", VAL, "CurrentValue", dbus.Double(want, variant_level=1))], 1.0)
        if self._soon(lambda: (v := now()) is not None and abs(v - want) <= near, .4):
            return
        if n.role == 52:
            ask_all([(n.acc, EDIT, "SetTextContents", "s", f"{want:g}")], 1.0)
            self._do(n.acc, ("activate",))
            if self._soon(lambda: now() is not None and abs(now() - want) <= near, .4):
                return
        got = now()
        if got is not None and before is not None and got != before:
            raise Trouble(f"{quote(row.name)} went to {got:g} instead, which may be the nearest it has")
        raise Trouble(f"{quote(row.name)} could not be moved")

    def _choose(self, row: Row, n: Node, value: str) -> None:
        want = _joined(value)
        if value and flat(row.value).lower() == flat(value).lower():
            return
        offers = list(n.extra or [])
        opened = False
        if self.gtk4 and self._state(n.acc) & EXPANDED:                 # it may be sliding shut from the last time
            self._soon(lambda: not self._state(n.acc) & EXPANDED, .5)
        if not offers and not self._state(n.acc) & EXPANDED:            # it has to be opened to say what it offers
            self._do(n.act, ("press", "click", "showmenu", "dodefault", "activate", "expand"))
            opened = True
        if not offers:
            end = time.monotonic() + 1.2
            while not offers and time.monotonic() < end:
                time.sleep(.03)
                offers = self._open_items(n)

        def close() -> None:
            if opened or self._state(n.acc) & EXPANDED:
                if self._state(n.act) & (EXPANDED | PRESSED) or self._state(n.acc) & EXPANDED:
                    self._do(n.act, ("press", "click", "showmenu", "dodefault"))
            shut()

        def shut() -> None:
            """The next click would only close it, so it has to be gone first."""
            self._soon(lambda: not self._state(n.acc) & EXPANDED, .5)
        hit = next((o for o in offers if _joined(o[0]) == want and want), None) or next((o for o in offers if flat(o[0]) == flat(value)), None)
        if not hit and want:
            near = [o for o in offers if (j := _joined(o[0])) and (j.startswith(want) or len(j) > 3 and want.startswith(j) or len(j) > 4 and _alike(j, want) >= .85)]
            hit = near[0] if len(near) == 1 else None
        if not hit:
            close()
            raise Trouble(f"{quote(row.name)} has no option {quote(value)}. It has: " + ", ".join(quote(o[0]) for o in offers[:40]))
        if _sly(value, hit[0]):
            close()
            raise Trouble(f"the option is called {quote(hit[0])}. Name it exactly")

        def taken() -> bool:
            name, st = ask_all([_get(n.acc, ACC, "Name"), (hit[1], ACC, "GetState", "")], .4)
            sel = ask_all([(n.acc, SEL, "GetSelectedChild", "i", 0)], .4)[0]
            if flat(_or(name, "")) == hit[0] or not _none(sel) and sel[1] == hit[1].path:
                return True
            if self.gtk4:
                return self._shown(n) == hit[0]
            if self.qt:                                                 # there a line in the list can be marked without being taken
                return False
            if _states(st) & SELECTED:
                return True
            return False
        if self.stopped():
            close()
            raise Halt()
        at = [o[1] for o in offers].index(hit[1])
        ways = [lambda: ask_all([(n.acc, SEL, "SelectChild", "i", at)], .6)[0] is True] if n.web or not self.gtk4 else []
        ways += [] if self.qt or self.gtk4 else [lambda: self._do(hit[1]) is not False, lambda: self._select(hit[1])]
        for go in ways:
            if not go():
                continue
            if self._soon(taken, .5):
                if opened:
                    close()
                return
        if self.hands:                                                  # as a person does it with keys
            hands = self._front()
            if not opened and not self._state(n.acc) & EXPANDED:
                self._do(n.act, ("press", "click", "showmenu", "dodefault"))
                time.sleep(.15)
            if n.web:
                hands.type(hit[0])
                hands.key("enter")
            else:
                self._soon(lambda: any(_states(x) & FOCUSED for x in ask_all([(o[1], ACC, "GetState", "") for o in offers], .5)), .6)
                hands.key("home")                                       # the state of the lines still tells of the last time it was open, so it is counted from the top
                for _ in range(at):
                    hands.key("down")
                hands.key("enter")
            if self._soon(taken, 1.0):
                return shut()
        close()
        raise Trouble(f"{quote(row.name)} did not change to {quote(value)}" + ("" if self.hands else ". This app wants real keys for that, and there are none I can use here"))

    def _shown(self, n: Node) -> str:
        """What a GTK 4 popup shows: the words on its button."""
        level = [n.act]
        for _ in range(9):
            got = ask_all([q for a in level for q in ((a, ACC, "GetRole", ""), _get(a, ACC, "Name"), (a, ACC, "GetChildren", ""))], .5)
            nxt = []
            for i in range(len(level)):
                if got[3 * i] == 29 and _or(got[3 * i + 1], ""):
                    return flat(got[3 * i + 1])
                nxt += _refs(got[3 * i + 2])[:20]
            level = nxt[:60]
        return ""

    def _open_items(self, n: Node) -> list[tuple[str, Acc, int]]:
        """What an open popup lists: below itself, or in a window of its own."""
        def under(a: Acc, skip: Acc | None = None) -> list[tuple[str, Acc, int]]:
            level, out = [a], []
            for _ in range(12):
                got = ask_all([q for x in level for q in ((x, ACC, "GetRole", ""), _get(x, ACC, "Name"), (x, ACC, "GetState", ""), (x, ACC, "GetChildren", ""))], .8)
                nxt = []
                for i, x in enumerate(level):
                    role, name, st, kids = got[4 * i:4 * i + 4]
                    st = _states(st)
                    if x != a and not st & SHOWING or x == skip:
                        continue
                    if role in (35, 8, 45, 32, 56, 91):
                        if not flat(_or(name, "")):
                            name = self._shown_below(x)
                        out.append((flat(_or(name, "")), x, st))
                    else:
                        nxt += _refs(kids)[:200]
                level = nxt[:800]
                if not level:
                    break
            return [o for o in out if o[0]]
        got = under(n.acc, n.act if n.act != n.acc else None)
        if got:
            return got
        for w in _refs(ask_all([(self.root, ACC, "GetChildren", "")], .5)[0]):
            role, st = ask_all([(w, ACC, "GetRole", ""), (w, ACC, "GetState", "")], .4)
            if w != self.acc and role in (69, 41, 33, 31, 98) and _states(st) & SHOWING and (got := under(w)):
                return got
        return []

    def _shown_below(self, a: Acc) -> str:
        n = Node(a, None)
        n.act = a
        return self._shown(n)

    # ---- keys ----

    def _typed(self, text: str, lines: bool = True) -> None:
        """Types it with real keys. A new line is one, never "send"."""
        parts = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for i, line in enumerate(parts):
            if i:
                if self.stopped():
                    raise Halt()
                self.hands.key("shift+enter" if lines else "space")
            for at in range(0, len(line), 80):
                if self.stopped():
                    raise Halt()
                self.hands.type(line[at:at + 80])

    def type(self, text: str) -> None:
        self._check()
        if self.hands:
            self._front()
            f = self._never_secret()
            single = bool(f) and "\n" in text and not self._state(f) & MULTI_LINE
            return self._typed(re.sub(r"[ \t]*[\r\n]\s*", " ", text) if single else text)
        f = self._never_secret()
        if not f:
            raise Trouble("the cursor is in no text box")
        st, caret = self._state(f), ask_all([_get(f, TEXT, "CaretOffset")], .5)[0]
        if not st & MULTI_LINE:
            text = re.sub(r"[ \t]*[\r\n]\s*", " ", text)
        spot = self._marked(f)
        if spot:
            ask_all([(f, EDIT, "DeleteText", "ii", *spot)], .6)
            caret = spot[0]
        if _none(caret) or ask_all([(f, EDIT, "InsertText", "isi", caret, text, self._long(text))], 1.0)[0] is not True:
            raise Trouble("I can't type here: there are no keys I can use on this desktop")
        ask_all([(f, TEXT, "SetCaretOffset", "i", caret + len(text))], .4)

    def key_press(self, combo: str) -> None:
        self._check()
        hands = self._front("there are no keys I can use on this desktop")
        last = combo.lower().replace(" ", "").split("+")[-1]
        mods = combo.lower().split("+")[:-1]
        if last in ("space", "backspace", "delete") or len(last) == 1 and (not {"ctrl", "alt", "super", "control", "meta"} & set(mods) or last == "v"):
            self._never_secret()
        hands.key(combo)

    # ---- what is selected ----

    @staticmethod
    def _marked(a: Acc) -> tuple[int, int] | None:
        got = ask_all([(a, TEXT, "GetNSelections", ""), (a, TEXT, "GetSelection", "i", 0)], .5)
        if _none(got[0]) or not got[0] or _none(got[1]) or len(got[1]) < 2:
            return None
        s, e = sorted(got[1][:2])
        return (s, e) if e > s >= 0 else None

    def _holder(self) -> tuple[Acc, int, int, str] | None:
        f = self._focused()
        if f and self._role(f) == SECRET:
            return None
        tries = [f] if f else []
        with self._lock:
            if any(r.secret and self._ids.get(f) == r.id for r in self.rows if f):
                return None
            tries += [n.acc for r in self.rows if r.kind in ("text", "area", "field") and not r.secret and (n := self._nodes.get(r.id)) and n.acc != f]
        got = ask_all([(a, TEXT, "GetNSelections", "") for a in tries], .8)
        for a, k in zip(tries, got):
            if not _none(k) and k > 0 and (m := self._marked(a)):
                t = _or(ask_all([(a, TEXT, "GetText", "ii", *m)], .8)[0], "")
                if t.replace(HOLE, "").strip():
                    return a, m[0], m[1], t
        return None

    def selection(self) -> str:
        if self._private:
            return ""
        with self._lock:
            if not self.rows:
                try:
                    self.read()
                except Trouble:
                    return ""
        page = self._pagenode
        if page:                                                        # the words of a page stand in many pieces: all that are marked, one after the other
            with self._lock:
                bits = [n.acc for r in self.rows if r.web and not r.secret and not r.holds_text and (n := self._nodes.get(r.id))]
            marks = ask_all([(a, TEXT, "GetSelection", "i", 0) for a in bits], .8)
            parts = [(a, *sorted(m[:2])) for a, m in zip(bits, marks) if not _none(m) and len(m) >= 2 and m[0] != m[1] and min(m[:2]) >= 0]
            f = self._focus
            if parts and not (f and self._marked(f) and self._role(f) not in DOCS):
                return flat(" ".join(_or(t, "").replace(HOLE, "") for t in ask_all([(a, TEXT, "GetText", "ii", s, e) for a, s, e in parts], .8)))
        h = self._holder()
        return h[3].replace(HOLE, "") if h else ""

    def replace(self, text: str) -> Callable[[], None]:
        self._check()
        self._never_secret()
        h = self._holder()
        if not h:
            raise Trouble("nothing is selected")
        a, s, e, old = h
        if not self._state(a) & EDITABLE or HOLE in old:
            raise Trouble("the selected text can't be changed here")

        def all_() -> str:
            return _or(self._all(a), "")

        def put(at: int, end: int, new: str) -> None:
            self._never_secret()
            got = ask_all([(a, EDIT, "DeleteText", "ii", at, end)], 1.0)[0]
            if got is True and all_() == before[0][:at] + before[0][end:]:
                if new:
                    ask_all([(a, EDIT, "InsertText", "isi", at, new, self._long(new))], 1.0)
                    ask_all([(a, TEXT, "SetCaretOffset", "i", at + len(new))], .3)
                return
            if all_() != before[0]:
                raise Unsure(f"{self.app} does not show the text as I left it")
            hands = self._front("the selected text can't be changed here")
            ask_all([(a, COMP, "GrabFocus", "")], .4)
            if self._marked(a) != (at, end):
                ask_all([(a, TEXT, "SetSelection", "iii", 0, at, end)] if self._marked(a) else [(a, TEXT, "AddSelection", "ii", at, end)], .5)
            if not self._soon(lambda: self._marked(a) == (at, end), .4) or not self._state(a) & FOCUSED:
                raise Trouble("the cursor went somewhere else")
            if new:
                self._typed(new)
            else:
                hands.key("delete")
        before = [all_()]
        was = before[0]
        want = was[:s] + text + was[e:]
        put(s, e, text)
        if not self._soon(lambda: all_() == want, .9):
            raise Unsure(f"{self.app} does not show the new text as I wrote it")
        left, right = was[max(0, s - 40):s], was[e:e + 40]

        def back() -> None:
            self._check()
            now = all_()
            if now[max(0, s - 40):s + len(text) + len(right)] != left + text + right:
                raise Trouble("that text was changed since I wrote it, so I left it alone")
            before[0] = now
            put(s, s + len(text), old)
            if not self._soon(lambda: all_() == now[:s] + old + now[s + len(text):], .9):
                raise Unsure("the window does not show the old text")
        return back

    # ---- scrolling ----

    def scroll(self, way: str, row: Row | None = None) -> None:
        """Never says it scrolled when nothing moved."""
        self._check()
        up, far = way in ("up", "top"), way in ("top", "bottom")
        if way not in ("up", "down", "top", "bottom"):
            raise Trouble(f"I can't scroll {quote(way)}")
        with self._lock:
            self._wants_off = True
        try:
            self._scroll(way, up, far, row)
        finally:
            self._wants_off = False

    def _scroll(self, way: str, up: bool, far: bool, row: Row | None) -> None:
        self.read()
        n = self._nodes.get(row.id) if row else None
        in_page = self._page and (n is None or n.web)
        if in_page:
            for i in range(12 if far else 1):
                before = self._marks()
                if not self._further(up, far, before):
                    if i:
                        return
                    break
                if not far:
                    return
                self.read()
        elif self._slide(up, far, n):
            return
        self._check()
        if self.hands:
            before = self._marks()
            hands = self._front()
            wide = self._pane(n) or next(iter(self._wide(n)), None)
            area = (n.frame if n and n.frame else self._page) or (wide.frame if wide else None)
            if area and self.frame:
                x, y = Rect(area.x + self._shift[0], area.y + self._shift[1], area.w, area.h).middle
                went = False
                for _ in range(15 if far else 1):
                    hands.wheel(x, y, "up" if up else "down", 20 if far else 5)
                    if not self._moved(before, .5):
                        break
                    went, before = True, self._marks()
                if went:
                    return
            f = self.focused()
            if self._page and not (f and f.holds_text):                 # in a list these keys would choose something
                hands.key(("ctrl+home" if up else "ctrl+end") if far else "pageup" if up else "pagedown")
                if self._moved(before, .5):
                    return
        raise Trouble("nothing moved, so this may be the " + ("top" if up else "end") + " already")

    def _pane(self, n: Node | None) -> Node | None:
        """The scrolling part that is meant: the one around this control, else the largest."""
        if n:
            for u in n.above():
                if any(k.role == SCROLL_BAR for k in u.kids) or u.role == SCROLL_PANE:
                    return u
        return max((p for p in self._panes if p.frame), key=lambda p: p.frame.w * p.frame.h, default=None)

    def _wide(self, n: Node | None) -> list[Node]:
        """Qt has no part that is called a scrolling one: there it is the list or the long text itself. The one that is meant, or the largest first."""
        rows = [n] if n else [y for r in self.rows if (y := self._nodes.get(r.id))]
        all_ = {id(x): x for y in rows for x in [y, *y.above()] if x.frame and (x.role in BIG or x.role == 61 and x.states & MULTI_LINE)}
        return sorted(all_.values(), key=lambda x: -x.frame.w * x.frame.h)[:6]

    def _bars(self, a: Acc) -> list[tuple[Acc, float, float, float]]:
        """The upright scroll bars near it: whom, where it stands, least, most."""
        level, out = [a], []
        for _ in range(3):
            got = ask_all([q for x in level for q in ((x, ACC, "GetRole", ""), (x, ACC, "GetChildren", ""))], .5)
            nxt = []
            for i, x in enumerate(level):
                if got[2 * i] == SCROLL_BAR:
                    st, now, lo, hi = ask_all([(x, ACC, "GetState", ""), _get(x, VAL, "CurrentValue"), _get(x, VAL, "MinimumValue"), _get(x, VAL, "MaximumValue")], .5)
                    ext = _or(ask_all([(x, COMP, "GetExtents", "u", 0)], .4)[0], (0, 0, 0, 1))
                    upright = _states(st) & 1 << 29 or not _states(st) & 1 << 14 and ext[3] > ext[2]
                    if upright and all(isinstance(v, (int, float)) for v in (now, lo, hi)) and hi > lo:
                        out.append((x, now, lo, hi))
                elif got[2 * i] not in BIG or x == a:
                    kids = _refs(got[2 * i + 1])
                    nxt += kids[:12] + kids[12:][-6:]
            level = nxt[:80]
        return out

    def _slide(self, up: bool, far: bool, n: Node | None) -> bool:
        """Moves the scroll bar itself."""
        import dbus
        for p in [p for p in [self._pane(n)] if p] or self._wide(n):
            for bar, now, lo, hi in self._bars(p.acc):
                tall = p.frame.h if p.frame else 400
                step = tall * .85
                if self.qt and hi - lo < 5000:
                    lines = {x.frame.y for x in p.below() if x.frame and x.role in (56, 32, 91)}
                    if lines:                   # it counts lines there, not points
                        step = max(1, len(lines) * .85)
                aim = (lo if up else hi) if far else min(hi, max(lo, now + (-step if up else step)))
                if abs(aim - now) < 1e-6:
                    raise Trouble("nothing moved, so this may be the " + ("top" if up else "end") + " already")
                ask_all([(bar, PROPS, "Set", "ssv", VAL, "CurrentValue", dbus.Double(aim, variant_level=1))], .8)
                if self._soon(lambda: isinstance(v := ask_all([_get(bar, VAL, "CurrentValue")], .4)[0], (int, float)) and abs(v - now) > 1e-6, .4):
                    return True
        return False

    def _marks(self) -> list[tuple[Acc, int]]:
        """A few things in sight, and where they are. If one of them is somewhere else later, the window has moved."""
        with self._lock:
            there = [n for r in self.rows if (n := self._nodes.get(r.id)) and n.frame and (not self._page or n.web)]
            there = there[::max(1, len(there) // 10)]
        got = ask_all([(n.acc, COMP, "GetExtents", "u", 2 if self.gtk4 else 0) for n in there], .6)
        return [(n.acc, g[1]) for n, g in zip(there, got) if not _none(g)]

    def _moved(self, was: list[tuple[Acc, int]], wait: float) -> bool:
        def look() -> bool:
            got = ask_all([(a, COMP, "GetExtents", "u", 2 if self.gtk4 else 0) for a, _ in was], .6)
            return any(_none(g) or abs(g[1] - y) > 5 for g, (_, y) in zip(got, was))
        return bool(was) and self._soon(look, wait)

    def _further(self, up: bool, far: bool, was: list[tuple[Acc, int]]) -> bool:
        """Asks the page to show something that is about a page further on. Screen readers do it this way, and it works behind other windows, too."""
        p, off = self._page, self._off
        if not p or p.h < 40:
            return False
        ahead = [(a, f) for a, f in off if (f.y + f.h / 2 < p.y if up else f.y + f.h / 2 > p.y + p.h)]
        if not ahead:
            return False
        aim = p.y - p.h * .85 if up else p.y + p.h * .92                # what stands there comes to the top
        a, f = (max if far else min)(ahead, key=lambda x: abs(x[1].y - aim))
        for _ in range(8):                                              # a whole article: something in it
            if f.h <= p.h * .5:
                break
            kids = _refs(ask_all([(a, ACC, "GetChildren", "")], .6)[0])
            if not kids:
                break
            if len(kids) > 400:
                kids = kids[-400:] if far and not up else kids[:400]
            ext = ask_all([(k, COMP, "GetExtents", "u", 0) for k in kids], .8)
            in_ = [(k, Rect(*g)) for k, g in zip(kids, ext) if not _none(g) and g[3] > 1 and (g[1] + g[3] / 2 < p.y if up else g[1] + g[3] / 2 > p.y + p.h)]
            if not in_:
                break
            a, f = (max if far else min)(in_, key=lambda x: abs(x[1].y - aim))
        if not far:
            ask_all([(a, COMP, "ScrollTo", "u", 2)], .8)                # its upper edge at the upper edge
            if self._moved(was, .35):
                return True
        ask_all([(a, COMP, "ScrollTo", "u", 6)], .8)
        return self._moved(was, .7)

    # ---- menus ----

    def _read_menus(self) -> None:
        with self._lock:
            if self._menus is not None and (time.monotonic() - self._menus_at < 30 or not self._bar):
                return
            bar = self._bar or self._find_bar()
            if not bar:
                self._menus = self._menus or []
                return
            end = time.monotonic() + .8
            out: list[tuple[list[str], str, Acc, int, tuple]] = []
            level = [((i,), [], a) for i, a in enumerate(_refs(ask_all([(bar, ACC, "GetChildren", "")], .5)[0]))]
            for depth in range(6):
                if not level or time.monotonic() > end:
                    break
                got = ask_all([q for _, _, a in level for q in ((a, ACC, "GetRole", ""), _get(a, ACC, "Name"), (a, ACC, "GetState", ""), (a, ACC, "GetChildren", ""), (a, ACT, "GetKeyBinding", "i", 0))], end - time.monotonic())
                nxt = []
                for i, (at, path, a) in enumerate(level):
                    role, name, st, kids, key = got[5 * i:5 * i + 5]
                    name, kids = flat(_or(name, "")), _refs(kids)
                    if not name and self.gtk4 and role in MENUS:
                        name = self._labelled(a)
                    if role == 50 or role == 59:
                        continue
                    if role in (41, 33) and not name:                   # the box that holds the commands
                        nxt += [((*at, j), path, k) for j, k in enumerate(kids[:80])]
                    elif name and kids:
                        nxt += [((*at, j), path + [name], k) for j, k in enumerate(kids[:80])]
                    elif name and path:
                        out.append((path + [name], _keys(_or(key, "")), a, _states(st), at))
                level = nxt[:900]
            out.sort(key=lambda m: m[4])
            self._menus = [m[:4] for m in out]
            self._menus_at = time.monotonic() if time.monotonic() < end else time.monotonic() - 27        # an unfinished list is made again soon

    def _labelled(self, a: Acc) -> str:
        got = _or(ask_all([(a, ACC, "GetRelationSet", "")], .4)[0], [])
        by = [Acc(*x) for kind, refs in got if kind == 2 for x in refs][:3]
        return flat(" ".join(self._words_of(by, .4)))

    def _find_bar(self) -> Acc | None:
        if self._title and self.rows:
            return self._bar
        try:
            self.read()
        except Trouble:
            return None
        return self._bar

    def menu_commands(self) -> list[list[str]]:
        """Every command in the menu bar, as full paths. Nothing has to be opened for this. A menu behind a button is known once it was opened: see read_button_menus."""
        if self._private:
            return []
        self._read_menus()
        return [list(m[0]) for m in self._menus or []]

    def shortcut(self, path: list[str]) -> str:
        self._read_menus()
        return next((m[1] for m in self._menus or [] if m[0] == list(path)), "")

    def command(self, combo: str) -> list[str] | None:
        """What this shortcut does in this app: the menu command, with its path."""
        self._read_menus()
        want = _keys(combo)
        return next((list(m[0]) for m in self._menus or [] if m[1] and m[1] == want), None)

    def menu(self, path: list[str]) -> None:
        if not path:
            raise Trouble("give the full path of the menu command")
        self._check()
        self._read_menus()
        path = [str(p) for p in path]
        if self._bar and self._menus:
            hit = self._pick(path, [(m[0], m) for m in self._menus])
            if hit:
                _, _, a, _ = hit
                if hit[0][-1] != path[-1] and _sly(path[-1], hit[0][-1]):
                    raise Trouble(f"the menu command is called {quote(hit[0][-1])}. Name it exactly")
                if "paste" in _joined(path[-1]):
                    self._never_secret()
                if not self._state(a) & (SENSITIVE | ENABLED):
                    raise Trouble(f"the menu command {quote(path[-1])} is greyed out right now")
                got = self._do(a)
                self._menus = None                                      # "Show Sidebar" may be "Hide Sidebar" now
                if got is False:
                    raise Trouble(f"the menu command {quote(path[-1])} could not be chosen")
                return
        if not self._openers and not self.rows:
            self.read()
        if self._through_button(path):
            return
        raise Trouble(f"there is no menu command {quote(path[-1])} there")

    @staticmethod
    def _pick(path: list[str], all_: list[tuple[list[str], Any]]) -> Any:
        """By the names as they are, else by the letters in them. The first menu may be left out if the rest is clear."""
        for f in (lambda t: t, _joined):
            want = [f(p) for p in path]
            hits = [m for p, m in all_ if [f(x) for x in p] == want]
            if len(hits) == 1 or hits and f is not _joined:
                return hits[0]
        want = [_joined(p) for p in path]
        hits = [m for p, m in all_ if [_joined(x) for x in p][-len(want):] == want]
        return hits[0] if len(hits) == 1 and want[-1] else None

    def _open_menu(self, b: Node) -> bool:
        if self._state(b.acc) & EXPANDED or self._state(b.act) & (PRESSED | CHECKED):
            return True
        return self._do(b.act) is not False

    def _opened(self, old: set[Acc] = frozenset()) -> list[tuple[str, Acc, int, str, bool]]:
        """The commands of the menus that are open now: name, whom, states, shortcut, does it lead further."""
        rows: list = []
        end = time.monotonic() + 1
        while time.monotonic() < end:                                   # it slides open, and one that leads further slides over
            time.sleep(.04)
            self._read(.8, 700)
            rows = [(r, self._nodes[r.id]) for r in self.rows if r.kind in ("menu", "checkbox", "radio", "button") and r.id in self._nodes]
            rows = [(r, n) for r, n in rows if n.role in MENUS and not (n.up and n.up.role == MENU_BAR) or any(u.role in (41, 33) for u in n.above())]
            if rows and not {n.act for _, n in rows} <= old:
                break
        keys = ask_all([(n.act, ACT, "GetKeyBinding", "i", 0) for _, n in rows], .5)
        return [(r.label, n.act, n.states, _keys(_or(k, "")), n.role == 33 or bool(n.states & HAS_POPUP)) for (r, n), k in zip(rows, keys)]

    def _close_menu(self, opener: Acc) -> None:
        if self._state(opener) & (PRESSED | CHECKED | EXPANDED) or any(n.role in (33, 41) for n in self._nodes.values()):
            if not self._do(opener, ("click", "press", "dodefault")) and self.hands:
                self.hands.key("escape")
        self._soon(lambda: not self._state(opener) & (PRESSED | EXPANDED), .5)

    def read_button_menus(self) -> list[list[str]]:
        """Opens the menus behind the buttons of the header for a moment, to learn what is in them. This can be seen, so nobody does it unasked."""
        self._check()
        self.read()
        out = []
        for b in list(self._openers)[:6]:
            name = flat(b.name) or flat(b.about) or "Menu"
            if not self._open_menu(b):
                continue
            for label, a, st, key, more in self._opened():
                out.append(([name, label], key, a, st))
            self._close_menu(b.act)
            time.sleep(.08)
        if not self._bar:
            self._menus, self._menus_at = out, time.monotonic()
        return [m[0] for m in out]

    def _through_button(self, path: list[str]) -> bool:
        """A menu behind a button, as GNOME's programs have them: opened, walked through, and closed again if the command is not there."""
        want = [_joined(p) for p in path]
        openers = [b for b in self._openers if KIND.get(b.role) == "button"]
        named = [b for b in openers if want[0] and want[0] in (_joined(b.name), _joined(b.about))]
        rest = path[1:] if named and len(path) > 1 else path
        for b in named or [b for b in openers if re.search(r"menu|more|option|main|men[uü]", f"{b.name} {b.about}", re.I)] or openers[:1]:
            if not self._open_menu(b):
                continue
            steps, tried_top, before = list(rest), False, set()
            while steps:
                items = self._opened(before)
                before = {i[1] for i in items}
                hit = next((i for i in items if i[0] == steps[0]), None) or next((i for i in items if _joined(i[0]) == _joined(steps[0])), None)
                if not hit:
                    if len(steps) > 1 and not tried_top:                # "File" is not there in a menu that has no such part
                        steps, tried_top = steps[1:], True
                        continue
                    break
                if hit[0] != steps[0] and _sly(steps[0], hit[0]):
                    self._close_menu(b.act)
                    raise Trouble(f"the menu command is called {quote(hit[0])}. Name it exactly")
                if not hit[2] & (SENSITIVE | ENABLED):
                    self._close_menu(b.act)
                    raise Trouble(f"the menu command {quote(steps[0])} is greyed out right now")
                if self._do(hit[1]) is False:
                    self._close_menu(b.act)
                    raise Trouble(f"the menu command {quote(steps[0])} could not be chosen")
                steps.pop(0)
                tried_top = True
            if not steps:
                return True
            self._close_menu(b.act)
        return False

    # ---- the window itself ----

    def raise_(self) -> None:
        if self.activate:
            return self.activate()
        ask_all([(self.acc, COMP, "GrabFocus", "")], .6)
        if not self._soon(lambda: self._state(self.acc) & ACTIVE, .6):
            raise Trouble(f"I can't bring the window of {self.app} to the front on this desktop")

    def window(self, act: str) -> None:
        if not self._act:
            raise Trouble("I can't do that with a window on this desktop")
        self._act(act)

    def move(self, to: Rect) -> None:
        if not self._move:
            raise Trouble("windows can't be moved from outside on this desktop")
        self._move(to)

    def touch(self, act: dict) -> None:
        """The mouse, for what no control stands for. Only at places in this window."""
        self._check()
        hands = self._front("there is no mouse I can use on this desktop")
        f = self._place() or self.frame

        def at(p: Any) -> tuple[int, int]:
            try:
                x, y = int(p[0]), int(p[1])
            except (TypeError, ValueError, IndexError):
                raise Trouble("that is no place on the screen") from None
            if f and not f.holds(x, y):
                raise Trouble("that place is outside of the window")
            return x, y
        do = act.get("do")
        if do == "point":
            hands.click(*at(act.get("at") or (act.get("x"), act.get("y"))), str(act.get("how") or ""))
        elif do == "drag":
            path = [at(p) for p in act.get("path") or [act.get("from"), act.get("to")]]
            if len(path) < 2:
                raise Trouble("a drag needs a beginning and an end")
            hands.drag(path, float(act.get("seconds") or .4))
        elif do == "wheel":
            place = act.get("at") or ((act["x"], act["y"]) if "x" in act and "y" in act else None)
            x, y = at(place) if place else f.middle if f else (None, None)
            hands.wheel(x, y, str(act.get("way") or act.get("to") or "down"), max(1, min(50, int(act.get("clicks") or 3))))
        elif do == "hold":
            self._never_secret()
            hands.hold(str(act.get("keys") or act.get("key") or ""), max(.05, min(10.0, float(act.get("seconds") or 1))))
        else:
            raise Trouble(f"I can't do {quote(do)} with the mouse")


def _cross(a: Rect, b: Rect) -> Rect | None:
    x, y = max(a.x, b.x), max(a.y, b.y)
    w, h = min(a.x + a.w, b.x + b.w) - x, min(a.y + a.h, b.y + b.h) - y
    return Rect(x, y, w, h) if w > 0 and h > 0 else Rect(x, y, 0, 0)


_MODS = {"primary": "ctrl", "control": "ctrl", "ctrl": "ctrl", "strg": "ctrl", "shift": "shift", "umschalt": "shift", "alt": "alt", "mod1": "alt", "super": "super", "meta": "super", "win": "super"}
_NAMES = {"return": "enter", "page_up": "pageup", "pgup": "pageup", "page_down": "pagedown", "pgdown": "pagedown", "del": "delete", "esc": "escape", "ins": "insert", "comma": ",", "period": ".", "plus": "+", "minus": "-", "equal": "=", "slash": "/", "question": "?"}


def _keys(t: str) -> str:
    """A shortcut as an app writes it, as we write it: "s;<Alt>f:s;<Primary>s" and "Ctrl+S" are both ctrl+s. A letter that only works inside of an open menu is none."""
    if ";" in t and len(t) > 1:             # letter;path;shortcut
        t = t.split(";")[-1]
    t = t.split(", ")[0].strip()
    mods = re.findall(r"<(\w+)>", t)
    key = re.sub(r"<\w+>", "", t)
    if not mods and "+" in key:
        *mods, key = key[:-1].split("+") + [""] if key.endswith("++") else key.split("+")
        key = key or "+"
    mods = [_MODS[m.lower()] for m in mods if m.lower() in _MODS]
    key = _NAMES.get(key.lower(), key.lower())
    if not key or not mods and not re.fullmatch(r"f\d{1,2}|delete|insert|escape|print", key) or mods == ["alt"] and len(key) == 1 or ":" in key:
        return ""
    return "+".join([m for m in ("ctrl", "alt", "shift", "super") if m in mods] + [key])
