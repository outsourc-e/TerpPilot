"""terp/atspi.py on a made-up app: no desktop and no D-Bus is needed. The real windows are in lab/atspi_live.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import atspi as S                                   # noqa: E402
from terp.core import Rect, Trouble                           # noqa: E402

ON = S.SHOWING | S.VISIBLE | S.ENABLED | S.SENSITIVE


class Thing:
    def __init__(self, role, name="", at=(0, 0, 100, 20), kids=(), states=ON, **more):
        self.role, self.name, self.at, self.kids, self.states = role, name, at, list(kids), states
        self.text, self.about, self.rel, self.attrs, self.acts, self.url, self.num, self.key, self.locked = (more.get(k) for k in ("text", "about", "rel", "attrs", "acts", "url", "num", "key", "locked"))
        self.up, self.pressed = None, 0


class Bus:
    """Answers like an app would."""
    def __init__(self, monkeypatch, *tops, kit="gtk", version="3.24", name="Shop"):
        self.root = Thing(75, name, kids=tops)
        self.kit, self.version, self.all, self.asked, self.dead = kit, version, {}, [], False
        self.note(self.root, S.ROOT)
        monkeypatch.setattr(S, "ask_all", self.ask)
        monkeypatch.setattr(S, "_pid", lambda bus: 0)
        monkeypatch.setattr(S, "_sly", lambda a, b: False)
        monkeypatch.setattr(S.time, "sleep", lambda s: None)

    def note(self, t, path=None):
        t.acc = S.Acc(":1.9", path or f"/org/a11y/atspi/accessible/{len(self.all) + 1}")
        self.all[t.acc] = t
        for k in t.kids:
            k.up = t
            self.note(k)

    def ask(self, asks, wait=1.0):
        return [S.No("org.freedesktop.DBus.Error.NoReply") if self.dead else self.answer(*a) for a in asks]

    def answer(self, a, iface, method, sig="", *args):
        t, no = self.all.get(a), S.No("org.freedesktop.DBus.Error.UnknownMethod")
        if t is None:
            return no
        self.asked.append((t, iface, method))
        if iface == S.PROPS and method == "Get":
            what = args[1]
            return {"Name": t.name, "Description": t.about or "", "ChildCount": len(t.kids), "ToolkitName": self.kit, "Version": self.version, "Parent": t.up.acc if t.up else no,
                    "CharacterCount": len(t.text) if t.text is not None else no, "CurrentValue": t.num if t.num is not None else no}.get(what, no)
        if method == "GetState":
            return [t.states & 0xffffffff, t.states >> 32]
        if method == "GetRole":
            return t.role
        if method == "GetExtents":
            return t.at
        if method == "GetChildren":
            return [k.acc for k in t.kids]
        if method == "GetIndexInParent":
            return t.up.kids.index(t) if t.up else -1
        if method == "GetRelationSet":
            return [(2, [t.rel.acc])] if t.rel else []
        if method == "GetAttributes":
            return t.attrs or {}
        if method == "GetText":
            return t.text[args[0]:args[1] if args[1] >= 0 else None] if t.text is not None else no
        if method == "SetTextContents" and t.text is not None and not t.locked:
            t.text = args[0]
            return True
        if method == "GetActions":
            return [(n, "", "") for n in t.acts] if t.acts else no
        if method == "DoAction":
            t.pressed += 1
            if t.role == 7:
                t.states ^= S.CHECKED
            return True
        if method == "GetKeyBinding":
            return t.key or ""
        if method == "GetURI":
            return t.url or no
        if method == "GetAttributeValue":
            return t.url or no
        return no


def window(*kids, role=23, title="Order"):
    return Thing(role, title, (0, 0, 800, 600), kids)


def rows(s):
    s.read()
    return {r.label: r for r in s.rows}


def test_rows(monkeypatch):
    label = Thing(29, "Name")
    box = Thing(61, "", text="Ann", rel=label, states=ON | S.EDITABLE | S.FOCUSABLE)
    pw = Thing(40, "Password", text="hunter2", states=ON | S.EDITABLE)
    hidden = Thing(43, "Hidden", states=S.VISIBLE)
    grey = Thing(43, "Refund", acts=["Click"], states=S.SHOWING | S.VISIBLE)
    combo = Thing(11, "Germany", rel=Thing(29, "Country"), kids=[Thing(33, "", kids=[Thing(35, "Germany", states=S.SELECTED), Thing(35, "France", states=0)], states=0)])
    w = window(label, box, pw, hidden, grey, combo, combo.rel, Thing(43, "Pay", acts=["Click"]), Thing(7, "Gift", acts=["Click"]))
    bus = Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    got = rows(s)
    assert "Hidden" not in got and not got["Refund"].enabled
    assert got["Password"].secret and "hunter2" not in repr(s.rows)
    assert not any(t is pw and i == S.TEXT for t, i, _ in bus.asked)              # not even asked for
    name = next(r for r in s.rows if r.holds_text and r.label == "Name")
    assert name.value == "Ann" and s.whole(name) == "Ann"
    popup = next(r for r in s.rows if r.kind == "popup")
    assert (popup.label, popup.value, popup.options) == ("Country", "Germany", ("Germany", "France"))
    ids = [r.id for r in s.rows]
    s.read()
    assert ids == [r.id for r in s.rows]
    s.press(got["Pay"])
    assert next(t for t in bus.all.values() if t.name == "Pay").pressed == 1
    with pytest.raises(Trouble, match="greyed"):
        s.press(got["Refund"])
    with pytest.raises(Trouble, match="password"):
        s.set(got["Password"], "x")
    assert pw.text == "hunter2"
    s.set(got["Gift"], "on")
    s.set(got["Gift"], "on")
    assert rows(s)["Gift"].selected is True


def test_writing(monkeypatch):
    box = Thing(61, "Name", text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    stuck = Thing(61, "Stuck", text="old", locked=True, states=ON | S.EDITABLE | S.FOCUSABLE)
    w = window(box, stuck)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.set(rows(s)["Name"], "Ann\nLee")
    assert box.text == "Ann Lee"                              # Return in a box of one line could send the form
    s.set(rows(s)["Name"], "Ü", add=True)
    assert box.text == "Ann Lee Ü"
    with pytest.raises(Trouble, match="no keys"):
        s.set(rows(s)["Stuck"], "new")
    with pytest.raises(Trouble):
        s.key_press("ctrl+s")


def test_gtk4_hides_a_pin(monkeypatch):
    """GTK 4 gives away the text of a box that shows dots."""
    w = window(Thing(61, "PIN", text="4711", states=ON | S.EDITABLE), Thing(61, "Pinboard", text="hello", states=ON | S.EDITABLE))
    Bus(monkeypatch, w, version="4.14")
    s = S.AtspiScreen(w.acc)
    got = rows(s)
    assert got["PIN"].secret and "4711" not in repr(s.rows) and s.whole(got["PIN"]) == "" and got["Pinboard"].value == "hello"


def test_gone_and_hanging(monkeypatch):
    w = window(Thing(43, "Pay", acts=["Click"]))
    bus = Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    pay = rows(s)["Pay"]
    bus.dead = True
    with pytest.raises(Trouble, match="does not answer"):
        s.read()
    assert s.rows == []
    bus.dead, w.states = False, 0
    with pytest.raises(Trouble, match="gone"):
        s.read()
    with pytest.raises(Trouble, match="gone"):
        s.press(pay)                                          # nothing old may be pressed


def test_private(monkeypatch):
    page = Thing(95, "Bank", (0, 100, 800, 500), [Thing(116, "Balance 12", (10, 120, 100, 20))], url="https://www.chase.com/x")
    w = window(page, title="Bank - Firefox")
    bus = Bus(monkeypatch, w, kit="Gecko", name="Firefox")
    s = S.AtspiScreen(w.acc)
    assert "Balance 12" in rows(s) and s.is_browser and s.host == "chase.com" and s.url.endswith("/x")
    shut = S.AtspiScreen(w.acc, is_private=lambda look: look.host == "chase.com")
    bus.asked.clear()
    with pytest.raises(Trouble, match="private"):
        shut.read()
    assert not any(t.name == "Balance 12" for t, *_ in bus.asked)               # nothing below the page was looked at
    assert (shut.rows, shut.title, shut.url, shut.selection(), shut.focused()) == ([], S.PRIVATE, "", "", None)


def test_page(monkeypatch):
    text = Thing(73, "", (0, 100, 500, 20), [Thing(116, "Read the ", (0, 100, 50, 20)), Thing(88, "help", (50, 100, 50, 20), url="https://a.b/help", acts=["jump"])])
    below = Thing(73, "Far below", (0, 5000, 500, 20))
    page = Thing(95, "Page", (0, 100, 800, 500), [text, below], url="https://a.b/")
    w = window(Thing(43, "Reload", (0, 0, 20, 20), acts=["press"]), page)
    Bus(monkeypatch, w, kit="Chromium", name="Chromium")
    s = S.AtspiScreen(w.acc, frame=Rect(100, 50, 800, 600))
    got = rows(s)
    assert got["help"].web and got["help"].url == "https://a.b/help" and not got["Reload"].web and "Far below" not in got
    assert got["help"].frame == Rect(150, 150, 50, 20) and s.frame == Rect(100, 50, 800, 600)


def test_mute_chromium_says_why(monkeypatch):
    w = window(title="Page - Chromium")
    Bus(monkeypatch, w, kit="Chromium", name="Chromium")
    s = S.AtspiScreen(w.acc)
    s.read()
    assert s.partial and "--force-renderer-accessibility" in s.hint


def test_dialog(monkeypatch):
    w = window(Thing(29, "Delete all orders?"), Thing(43, "Cancel", acts=["Click"]), role=16)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    assert s.dialog == ["Delete all orders?"]


def test_table_lines(monkeypatch):
    cells = [Thing(56, t, (x, y, 50, 20)) for y in (0, 20) for x, t in ((0, f"Item {y}"), (50, f"{y}.50"))]
    w = window(Thing(55, "", (0, 0, 100, 40), cells))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    assert list(rows(s)) == ["Item 0 · 0.50", "Item 20 · 20.50"] and s.rows[0].frame == Rect(0, 0, 100, 20)


def test_menu(monkeypatch):
    def item(name, key="", **more):
        return Thing(35, name, states=more.pop("states", S.ENABLED | S.SENSITIVE), acts=["Click"], key=key, **more)
    save, undo = item("Save", "s;<Alt>f:s;<Primary>s"), item("Undo", states=0)
    w = window(Thing(34, "", kids=[Thing(33, "File", kids=[save, Thing(33, "Export", kids=[item("PDF…")], states=0)]), Thing(33, "Edit", kids=[undo])]))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    assert s.menu_commands() == [["File", "Save"], ["File", "Export", "PDF…"], ["Edit", "Undo"]]
    assert s.shortcut(["File", "Save"]) == "ctrl+s" and s.command("Ctrl+S") == ["File", "Save"]
    s.menu(["file", "save"])
    assert save.pressed == 1
    for path, words in ((["Edit", "Undo"], "greyed"), (["File", "Fly"], "no menu command")):
        with pytest.raises(Trouble, match=words):
            s.menu(path)


@pytest.mark.parametrize("said, ours", [("s;<Alt>f:s;<Primary>s", "ctrl+s"), ("Ctrl+S", "ctrl+s"), ("S;;Ctrl+S", "ctrl+s"), ("E;;", ""), ("F5", "f5"), ("Alt+F", ""), ("Ctrl++", "ctrl++"), ("Shift+Ctrl+Z", "ctrl+shift+z"),
                                        ("<Primary><Shift>Page_Up", "ctrl+shift+pageup"), ("", ""), ("p", "")])
def test_shortcuts(said, ours):
    assert S._keys(said) == ours


def test_find(monkeypatch):
    a, b, c = (S.Acc(":1.1", f"/{n}") for n in "abc")
    monkeypatch.setattr(S, "windows", lambda wait=0: [(a, 5, "Editor", "one.txt - Editor", False), (b, 5, "Editor", "two.txt - Editor", True), (c, 9, "Mail", "Inbox", False)])
    monkeypatch.setattr(S, "_relatives", lambda pid: set())
    assert S.find(5, "one.txt — Editor") == a and S.find(5) == b and S.find(77, "Inbox") == c
    assert S.find(77, "Something else") is None and S.find(0, "") is None


def test_flags():
    assert S.app_flags("/usr/bin/google-chrome-stable") == ["--force-renderer-accessibility"] and S.app_flags("/usr/bin/gedit") == []
