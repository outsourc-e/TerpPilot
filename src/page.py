"""Browsers and the many apps built like one (Discord, ChatGPT, VS Code and so on).

The driver walks a page piece by piece and gives up after a second, so on a long
page it never reached the tabs. Here Windows is asked once, for the tabs and for
what is visible, and answers in 50 to 350 ms however long the page is.

Clicks and typing are posted to the window itself. It stays in the background:
the keyboard, the pointer and the window in front are left alone.
"""
import bisect
import contextlib
import ctypes as c
import itertools
import json
import re
import sys
import threading
import time
from collections import Counter, deque
from urllib.parse import urlsplit

sys.coinit_flags = 0        # one shared COM apartment, so any thread may use what another one found
import comtypes                                                         # noqa: E402
import comtypes.client                                                  # noqa: E402

import effects                                                          # noqa: E402
import gecko                                                            # noqa: E402
import handover                                                         # noqa: E402
import knobs                                                            # noqa: E402
import gaming                                                           # noqa: E402
import native                                                           # noqa: E402
import overlay                                                          # noqa: E402
import pc
import privacy                                                          # noqa: E402
import reflex                                                           # noqa: E402
import words                                                            # noqa: E402
from fresh import Kept, changes, frame_of                               # noqa: E402
from pilot import FIRST, SEARCHY, STRONG, Private, Stop, Window, risky, wording        # noqa: E402
from native import u, w                                                 # noqa: E402

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as U                        # noqa: E402

ROLES = {50000: "Button", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink", 50006: "Image", 50007: "ListItem",
         50011: "MenuItem", 50013: "RadioButton", 50015: "Slider", 50016: "Spinner", 50019: "TabItem", 50020: "Text", 50024: "TreeItem",
         50026: "Group", 50029: "DataItem", 50031: "SplitButton"}
WRAP = {"ListItem", "Group", "DataItem", "TreeItem"}                    # often just boxes around the real controls
RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, OFF, VALUE, PICKED, TOGGLE = \
    30000, 30001, 30003, 30005, 30008, 30010, 30011, 30019, 30022, 30045, 30079, 30086
SCROLLS, UNFOLDED, READONLY, CLASS, ABOUT, DEEP, SHARE, LISTS = 30058, 30070, 30046, 30012, 30159, 30055, 30056, 30104
ERRORS = ("chrome-error", "about:neterror", "about:certerror")          # where a browser is when a page did not load
CANSELECT, CANINVOKE, CANTYPE, CANFOCUS, VALID, HASTEXT = 30036, 30031, 30149, 30009, 30103, 30040
LOOSE = {50020, 50026, 50029}           # what a box for writing may be called if the page only made it one and did not say so
WANTED = (RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, VALUE, PICKED, TOGGLE, CANSELECT, CANINVOKE, CANTYPE, CANFOCUS, UNFOLDED, VALID, READONLY)
MODERN = "Chrome_WidgetWin_"
VIVALDI = "chrome-extension://mpognobbkildjkofajifpdfhcoklimli/"        # its own window is a page as well, with the name of the page in it
BARS = re.compile(r"Omnibox|^AddressTextfieldView$|^UrlBar-UrlField\b|^urlbar-input\b")
TABS = re.compile(r"Tab|^tab-wrapper|^tabbrowser-tab\b")
GONE = "0x80040201"                             # Windows: that part of the window is not there any more
LIVELY = 20                              # seconds a page counts as one that changes by itself, after it was seen to
THIN = 6                                # fewer things than this on a web page: probably not described yet
KEYS = dict(enter=13, tab=9, escape=27, esc=27, space=32, backspace=8, delete=46, up=38, down=40, left=37, right=39,
            pageup=33, pagedown=34, home=36, end=35, f5=116, f11=122, plus=187, minus=189)
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
at_once = c.PyDLL("user32").PostMessageW         # the same, but Python does not switch to another thread meanwhile
at_once.argtypes = u.PostMessageW.argtypes
native.k.GetCurrentThread.restype, native.k.GetThreadPriority.argtypes, native.k.SetThreadPriority.argtypes = w.HANDLE, [w.HANDLE], [w.HANDLE, c.c_int]
u.ScreenToClient.argtypes = [w.HWND, c.POINTER(w.POINT)]
u.GetWindow.argtypes, u.GetWindow.restype = [w.HWND, w.UINT], w.HWND
u.FindWindowExW.argtypes, u.FindWindowExW.restype = [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR], w.HWND
u.GetWindowThreadProcessId.argtypes, u.GetWindowThreadProcessId.restype = [w.HWND, c.POINTER(w.DWORD)], w.DWORD
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]

here = threading.local()
_client, _lock = None, threading.Lock()


def client():
    global _client
    if not getattr(here, "ready", False):
        comtypes.CoInitializeEx(0)
        here.ready = True
    with _lock:
        if _client is None:
            _client = comtypes.client.CreateObject("{e22ad333-b25f-460c-83d0-0581107395c9}", interface=U.IUIAutomation2)
            _client.ConnectionTimeout, _client.TransactionTimeout = 1500, 4000
            _client.AutoSetFocus = False            # on by default: every action would pull its window to the front
            a = _client
            _client.wanted = a.CreateCacheRequest()
            for p in WANTED:
                _client.wanted.AddProperty(p)
            kinds = None
            for k in ROLES:
                one = a.CreatePropertyCondition(KIND, k)
                kinds = a.CreateOrCondition(kinds, one) if kinds else one
            kinds = a.CreateOrCondition(kinds, a.CreateAndCondition(a.CreatePropertyCondition(CANTYPE, True), a.CreatePropertyCondition(CANFOCUS, True)))      # editors that do not say they are one
            _client.kinds = kinds
            _client.visible = a.CreateAndCondition(kinds, a.CreatePropertyCondition(OFF, False))
            # Everything in view, and tabs that do not fit. Asking for the kinds as well takes the window half as long again, so rows_of sorts those out
            _client.showing = a.CreateOrCondition(a.CreatePropertyCondition(OFF, False), a.CreatePropertyCondition(KIND, 50019))
            _client.scrolls = a.CreateAndCondition(a.CreatePropertyCondition(SCROLLS, True), a.CreatePropertyCondition(OFF, False))
            _client.raw = _client.wanted.Clone()            # the usual view leaves out plain boxes, and the words of a line in a list, since its name has them already
            _client.raw.TreeFilter = a.RawViewCondition
            _client.glimpse = a.CreateCacheRequest()        # enough to know what a row says and where it is
            for p in (RECT, KIND, NAME):
                _client.glimpse.AddProperty(p)
            _client.scrolled = a.CreateCacheRequest()       # how far down a list is, and how long
            for p in (DEEP, SHARE):
                _client.scrolled.AddProperty(p)
            _client.lists = a.CreateAndCondition(a.CreateOrCondition(a.CreatePropertyCondition(KIND, 50008), a.CreatePropertyCondition(KIND, 50023)), a.CreatePropertyCondition(OFF, False))
            _client.holders = a.CreateAndCondition(a.CreatePropertyCondition(OFF, False), a.CreateOrCondition(_client.lists, a.CreateAndCondition(a.CreatePropertyCondition(CANFOCUS, True), a.CreateOrCondition(a.CreatePropertyCondition(KIND, 50026), a.CreatePropertyCondition(KIND, 50033)))))
            _client.document = a.CreatePropertyCondition(KIND, 50030)
            _client.tab = a.CreatePropertyCondition(KIND, 50019)
            _client.option = a.CreatePropertyCondition(KIND, 50007)
            _client.edit = a.CreatePropertyCondition(KIND, 50004)
            _client.reload = a.CreatePropertyCondition(CLASS, "ReloadButton")
    return _client


def modern(window_id):
    return native.kind(window_id).startswith(MODERN) or gecko.ours(window_id)


def fox(window_id):
    """Is this a window of a Firefox that tells Windows itself what is in it, as Chrome does?"""
    return gecko.ours(window_id)


def browser(window_id):
    """Is this a window as a browser has them, and not an app that is built like one?"""
    return native.kind(window_id) == MODERN + "1" or fox(window_id)


def part(root, id):
    """The part of the window that its maker calls this. The browser's own come before those of any page."""
    return root.FindFirst(4, client().CreatePropertyCondition(AUTO, id))


def kids(el):
    found = el.FindAll(2, client().CreateTrueCondition())
    return [found.GetElement(i) for i in range(found.Length)]


def wake(hwnd):
    """What a screen reader does on arrival: ask the page's own window for its accessible object."""
    found, out = [], c.c_size_t()
    kid = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(lambda h, _: found.append(h) or True)
    u.EnumChildWindows(w.HWND(hwnd), kid, 0)
    for h in [hwnd] + found:
        for thing in (1, -4):
            u.SendMessageTimeoutW(w.HWND(h), 0x3D, 0, thing, 2, 300, c.byref(out))
    return bool(found)


# What a message box turns into something else while it is typed: an emoji by its name or as itself, and @somebody.
EMOJI = r":[a-z0-9_+-]{2,}:|[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u200D\uFE0F]+"
TURNS = re.compile(rf"(?P<emoji>{EMOJI})|(?P<who>(?<![^\s(])@\w[\w.-]*)", re.I)
NAMED = re.compile(r"((?<![^\s(])@\w[\w.-]*\w)")


# "- milk", "2. eggs": many editors make a list of that by themselves, show a dot instead of the dash, and begin the next line with a sign of their own.
SIGN = r"(?:[-+*\u2022\u25e6\u25aa\u2023]|\d{1,3}[.)])"
TICK = r"(?:[ \t]+\[[ xX]\](?=\s|$))?"               # "- [ ] milk": one to tick off
LISTED = re.compile(rf"([ \t]*){SIGN}({TICK})[ \t]+(?=\S)")
READY = re.compile(rf"(?:^|\n)[ \t]*{SIGN}({TICK})\s*$")         # a sign with nothing behind it yet
HEADS = re.compile(rf"(?m)^[ \t]*(?:{SIGN}{TICK}|#{{1,6}}|>)[ \t]+(?=\S)")
TWICE = re.compile(rf"(?<!\S){SIGN}(?=\s+{SIGN}\s)")          # "• - milk"
SHOWN = {"\ue000": r"[-+*\u2022\u25e6\u25aa\u2023]?+", "\ue001": r"(?:\d{1,3}[.)])?+", "\ue002": r"(?:#{1,6}|>)?+",
         "\ue003": r"[-+*\u2022\u25e6\u25aa\u2023]?+\s*+(?:\[[ xX]\])?+"}       # what can stand there for a dash, a number, a mark of a heading and a box to tick, if anything does. "?+": once found it stays, see same()
AS_SHOWN = re.compile(rf"{TURNS.pattern}|(?P<head>[\ue000-\ue003])", re.I)
HALF = re.compile(rf"(?:^|\n)[ \t]*(?:{SIGN}{TICK}|{SIGN}[ \t]+\[[ xX]?|\d{{1,3}})?[ \t]*(?:@[\w.-]*)?$|(?:^|\s)@[\w.-]*$")         # half a name, or the sign of a list
BITS = re.compile(rf"(?:^|(?<=\n))[ \t]*{SIGN}{TICK}[ \t]+\B@[\w.-]{{0,31}}|[^\n@]{{1,32}}|\B@[\w.-]{{0,31}}|@|\n")        # what is typed at once, before it is looked whether the cursor is still there: a name is not cut in two, and the sign of a list stays with it
numbered = lambda sign: any(x.isdigit() for x in sign)


def afresh(page, line=""):
    """A text begins here, behind this in the same line. signs: the one that its editor has just put there; unsigned: which kinds of list are left to him to go on with."""
    page.line, page.signs, page.unsigned, page.as_typed = line, None, set(), True


class Astray(Stop):
    """The cursor is not in the box any more that is being written in."""


def beyond(had, now):
    """What stands behind what was in the box before, if that is still there."""
    had = " ".join(had.split()).casefold()
    if not now.casefold().startswith(had):
        return now
    n = len(had)
    while len(now[:n].casefold()) > len(had):           # "ß" becomes two letters there
        n -= 1
    return now[n:]


def same(want, now, part=False):
    """Is this the text that was typed, apart from emoji that became pictures, names that were filled in, and dashes that became the dots of a list? Gives it with the names as they are now.
    part: it can be a part of what stands there. "start": but nothing may stand in front of it."""
    if HEADS.search(want) and len(TWICE.findall(now)) > len(TWICE.findall(want)):
        return ""
    heads = " ".join(HEADS.sub(lambda m: "\ue001 " if numbered(m[0]) else "\ue002 " if m[0].strip()[0] in "#>" else "\ue003 " if "[" in m[0] else "\ue000 ", want).split())
    want, now = (" ".join(x.split()) for x in (want, now))
    if want.casefold() == now.casefold() or part and (now.casefold().startswith(want.casefold()) if part == "start" else want.casefold() in now.casefold()):
        return want or " "
    letters = lambda t: r"\s*+".join(map(re.escape, "".join(t.split())))        # a picture leaves empty lines where it is. "+": what is behind a gap never changes how long it was, and to try that out takes for ever with a long list
    rule, at = "", 0
    for m in AS_SHOWN.finditer(heads):
        rule = r"\s*+".join(filter(None, (rule, letters(heads[at:m.start()]))))
        if not m["emoji"]:                      # the next line of a list does not stick to the one before
            rule += (r"\s++" if m["head"] else r"\s*+") * bool(rule) + (SHOWN[m["head"]] if m["head"] else f"(@?{re.escape(m[0][1:])}(?:[ .]?[\\w'-]++){{0,2}}?)")
        at = m.end()
    if not at:
        return ""
    rule = r"\s*+".join(filter(None, (rule, letters(heads[at:]))))
    hit = (re.match if part == "start" else re.search if part else re.fullmatch)(rule, re.sub(EMOJI + "|\ufffc", "", now, flags=re.I).strip(), re.I)
    names = iter(hit.groups()) if hit else ()
    return TURNS.sub(lambda m: next(names) if m["who"] else m[0], want) if hit else ""


MANY = 60_000                   # controls of one window whose numbers are remembered


class Provider(comtypes.IUnknown):
    """Where another program gives more than Windows' own ways of asking have room for."""
    _iid_ = comtypes.GUID("{6D5140C1-7436-11CE-8034-00AA006009FA}")
    _methods_ = [comtypes.COMMETHOD([], comtypes.HRESULT, "QueryService", (["in"], c.POINTER(comtypes.GUID)), (["in"], c.POINTER(comtypes.GUID)), (["out"], c.POINTER(c.POINTER(comtypes.IUnknown))))]


class IAccessible2(U.IAccessible):
    """What screen readers ask a browser. Only the last of these is used here: the others hold its place in the list."""
    _iid_ = comtypes.GUID("{E89F726E-C4F4-4C19-BB19-B647D7FA8478}")
    _methods_ = [comtypes.COMMETHOD([], comtypes.HRESULT, f"other{n}") for n in range(7)] + [comtypes.COMMETHOD([], comtypes.HRESULT, "states", (["out"], c.POINTER(c.c_long)))]


class Known(Kept):
    """What stays true for one window between reads: the number of each control, and where its tabs are."""
    windows = {}

    def __init__(self):
        super().__init__()
        self.ids, self.next, self.strip, self.looked, self.woken, self.layers = {}, 1, None, False, False, False
        self.reload = None                      # its reload button, which says when a page is loading
        self.frame = None                       # how big the window was when its tabs were looked for: a full screen video hides them
        self.again = 0                          # when to look for its tabs once more
        self.deck = None                        # where Firefox keeps the pages of all its tabs
        self.told = None                        # the list that enter was held back for
        self.trails = {}                        # what was seen of its long lists, see Trail
        self.placed = False                     # Firefox has told where things on its pages are
        self.page, self.since = None, 0         # its page, and when that was seen for the first time
        self.bare = False                       # it does not describe itself, however long one waits
        self.full = None                        # the tab that was last read with something on it
        self.lively = -1e9                      # when it last changed although nothing was done here
        self.thin, self.counting = None, threading.Lock()      # a page that really has next to nothing on it; one reader at a time

    def number(self, key):          # never reused, so an old number can only miss, not hit something else
        with self.counting:             # not "busy": a page being waited for must not hold up a look at the tabs
            n = self.ids[key] = self.ids.pop(key, 0) or self.next       # what was seen last stands last
            self.next += n == self.next
            if len(self.ids) > MANY:        # a browser that stays open for days shows new controls with every page
                for old in list(self.ids)[:MANY // 2]:
                    del self.ids[old]
            return n


def clean(value):
    """Rich text boxes pad themselves with invisible characters and an empty last line."""
    return str(value or "").replace("\u200b", "").replace("\ufeff", "").strip()


def wordings(rows):
    """What the rows of a page say, without the numbers in it: those go on by themselves."""
    bare = lambda t: re.sub(r"\d+", "#", str(t or ""))
    return Counter((r["role"], bare(r["label"]), bare(r["value"]), r["enabled"], r["selected"]) for r in rows)


def units(text):
    """As Windows counts letters: an emoji is two."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def paragraphs(part, most=-1):
    """The words of a piece of text, each paragraph on a line of its own. Firefox runs them together, "HomeAboutThe title", and only tells them apart one after the other."""
    said = part.GetText(most) or ""
    if not said or len(said) < 2 and said != "\ufffc" or part.GetEnclosingElement().CurrentFrameworkId != "Gecko":
        return said
    if said == "\ufffc":                    # what it says of a box with nothing in it. A picture has its name there
        return ""
    one, out, n, end = part.Clone(), [], 0, units(said)
    one.MoveEndpointByRange(1, one, 0)
    one.ExpandToEnclosingUnit(4)
    one.MoveEndpointByRange(0, part, 0)     # it may begin in the middle of one
    while n < end:
        text = (one.GetText(end - n) or "")
        out.append(text if text.endswith("\n") else text + "\n")
        n += units(text)
        if not one.Move(4, 1):
            break
    return "".join(out)[:None if said.endswith("\n") else -1]


def written(el, most=4000):
    """What is in an editor that does not offer its text the usual way."""
    try:
        return clean(paragraphs(el.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange, most))
    except (comtypes.COMError, ValueError, AttributeError):
        return ""


def editor(e):
    """Can one write in this, though it does not say that it is a box? In Firefox it shows in this: of all that can have the keyboard, only a box tells what is written in it."""
    if e.CurrentFrameworkId != "Gecko":
        return bool(e.GetCurrentPropertyValue(CANTYPE))
    return bool(e.CurrentControlType in LOOSE and e.CurrentIsKeyboardFocusable and e.GetCurrentPropertyValue(HASTEXT))


def rows_of(found, known, web):
    out, gecko, door = [], None, {}
    for i in range(found.Length):
        e = found.GetElement(i)
        get = e.GetCachedPropertyValue
        kind = e.CachedControlType
        plain = kind not in (50003, 50004, 50016, 50020) and bool(get(CANTYPE)) and bool(get(CANFOCUS)) and not (kind == 50030 and get(READONLY) is True)       # a page inside the page: what is in it is listed by itself
        if web and gecko is not False and (kind == 50004 or kind in LOOSE and get(CANFOCUS)):
            gecko = gecko or e.CurrentFrameworkId == "Gecko"
            plain = plain or gecko and kind != 50004 and editor(e)
        if kind not in ROLES and not plain:
            continue
        role, r = ROLES.get(kind, "Text"), e.CachedBoundingRectangle
        out.append(dict(id=known.number(tuple(get(RUNTIME) or ())), role="Edit" if plain else role, label=(e.CachedName or "").strip(),
                        value="" if get(PASSWORD) else written(e) if plain else gecko and kind == 50004 and len(get(VALUE) or "") > 1 and written(e, -1) or clean(get(VALUE)), plain=plain, enabled=bool(e.CachedIsEnabled), is_password=bool(get(PASSWORD)), filled=bool(get(PASSWORD) and get(VALUE)), focused=bool(get(FOCUS)),
                        selected=bool(get(PICKED)) if get(CANSELECT) else (get(TOGGLE) == 1 if get(TOGGLE) in (0, 1) else None),
                        open=get(UNFOLDED) if role == "TreeItem" else None, hint=e.CachedAutomationId or "",
                        wrong=web and role in ("Edit", "ComboBox", "Spinner", "CheckBox", "RadioButton") and get(VALID) is False and refused(e, door),
                        at=(r.left, r.top, r.right, r.bottom), web=web, el=e))
    return out


def ask_ahead(doc):
    """Where single words stand, and which of them are in view, Firefox only begins to note when it is asked for the first time, and gives no answer then."""
    try:
        text = doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern)
        one = text.DocumentRange
        one.MoveEndpointByRange(1, one, 0)
        one.MoveEndpointByUnit(1, 0, 1)
        one.GetBoundingRectangles()
        text.GetVisibleRanges()
    except (comtypes.COMError, ValueError, AttributeError):
        pass


def words_in(el):
    """The words that stand in this part of a page itself, and not in anything it holds."""
    a = client()
    found = el.FindAllBuildCache(2, a.CreatePropertyCondition(KIND, 50020), a.raw)
    return " ".join(found.GetElement(i).CachedName or "" for i in range(min(found.Length, 40)))


DOTS = "\u2022\u25e6\u25aa"               # in front of the lines of a list


def dated(rows):
    """Firefox calls the label beside a box a group, and to him and the model it is text. It calls its box for a date or a time a group as well, and the fields in it only
    "Day" or "Hours". Here they get the names they have in Chrome, "Day Due date", and each one is told what it is. Firefox does not say how far a field goes, which would
    show it in every language, so that is seen from the order: the year is wider than the rest. The dots of a list go, and so do rows of a table that only say again what is in them."""
    rows = [r for r in rows if r["role"] != "Text" or r["label"] not in DOTS]
    for n, g in enumerate(rows):
        if g["role"] == "ListItem":
            sign = next((x for x in rows[n + 1:n + 2] if x["role"] == "Text" and x["label"] and x["at"][2] <= g["at"][0] + 2 and g["label"].startswith(x["label"] + " ")), None)      # its number
            g["label"] = g["label"][len(sign["label"]) if sign else 0:].lstrip(DOTS + " ")
            if sign:
                sign["role"] = None
        elif g["role"] == "DataItem" and len(rows) > n + 2 and rows[n + 1]["role"] == rows[n + 2]["role"] == "DataItem" and inside(rows[n + 1]["at"], g["at"]) and inside(rows[n + 2]["at"], g["at"]) and not g["selected"] and not g["el"].CachedIsKeyboardFocusable:
            g["role"] = None
        if g["role"] != "Group":
            continue
        l, t, r, b = g["at"]
        within = [x for x in rows[n + 1:n + 24] if l <= x["at"][0] and x["at"][2] <= r and min(b, x["at"][3]) - max(t, x["at"][1]) > 3]       # a box can be higher than the line it stands in
        if g["label"] and not within:
            g["role"] = "Text"                      # nothing in it but its own words: the label of a box, or the head of a few
            continue
        if any(x["value"] and " ".join(str(x["value"]).split()) in g["label"] for x in within if x["role"] in ("Edit", "ComboBox", "Spinner")):
            own = " ".join(words_in(g["el"]).split())       # a label around its box carries what he wrote in there as well: "Customer Priya"
            if own and all(x in g["label"] for x in own.split()):
                g.update(role="Text", label=own)
                continue
        fields = [x for x in within if x["role"] in ("Spinner", "Edit") and t <= x["at"][1] and x["at"][3] <= b]
        if len(fields) < 2 or not all((x["el"].CurrentClassName or "").startswith("datetime-edit-field") for x in fields):
            continue
        wide = [x["at"][2] - x["at"][0] for x in fields[:3]]
        day = ("ymd" if wide[0] == max(wide) else "mdy" if fields[0]["label"].casefold() == "month" else "dmy") if len(wide) > 2 and max(wide) > 1.3 * min(wide) else ""        # only in English the month comes before the day
        for x, what in itertools.zip_longest([x for x in fields if x["role"] == "Spinner"], [*day, "h", "mi", "s"]):
            if x:
                x["part"] = what or ""
        for x in fields:
            x.update(role="Spinner", part=x.get("part", "pm"), label=f"{x['label']} {g['label']}".strip())
        g["role"] = "Edit"
    return [r for r in rows if r["role"]]


def old_way(hwnd):
    """The window as programs were told of it before UI Automation: Firefox tells a few things only there. The number of a part is the last one of its id."""
    top = c.POINTER(U.IAccessible)()
    c.oledll.oleacc.AccessibleObjectFromWindow(w.HWND(hwnd), 0xFFFFFFFC, c.byref(U.IAccessible._iid_), c.byref(top))
    return top


def state(e, door):
    """What Firefox says there about a part: 0x800 busy, 0x4000000 has to be filled in, 0x10000000 not valid. door: where the window was asked already, for the next part."""
    try:
        _, hwnd, _, number = e.GetRuntimeId()
        door[hwnd] = door.get(hwnd) or old_way(hwnd)
        return door[hwnd].accChild(number).QueryInterface(U.IAccessible).accState(0)
    except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
        return 0


def refused(e, door):
    """Does the page mark this box as not valid?"""
    if e.CurrentFrameworkId != "Gecko":
        return "invalid=true" in (e.CurrentAriaProperties or "")
    state_ = state(e, door)
    return bool(state_ & 0x10000000) and not (state_ & 0x4000000 and not e.GetCurrentPropertyValue(VALUE))         # a box that has to be filled in and is empty counts as not valid from the start


class Typed(str):
    """What stands in one of his boxes, and not a name on the page."""
    typed = True


def labels(window_id, most=700, inside=False):
    """Only the names of what is visible in any window, its tabs included, and what stands in its boxes. Never what is in a password box.
    inside: of a browser only the page, without the names of other tabs, groups and bookmarks. Nobody can tell what sites those belong to."""
    if gaming.closed(window_id):
        return []
    a = client()
    root = a.ElementFromHandle(window_id)
    if inside and modern(window_id):
        root = showing(root, window_id) or (root if not tabs(window_id) else None)
        if not root:
            return []
    found = root.FindAllBuildCache(4, a.visible, a.wanted)
    out = []
    for i in range(min(found.Length, most)):
        e = found.GetElement(i)
        out.append(e.CachedName or "")
        if e.CachedControlType in (50003, 50004) and not e.GetCachedPropertyValue(PASSWORD):
            out.append(Typed(clean(e.GetCachedPropertyValue(VALUE))[:200]))
    return [x for x in out if x]


def tab_name(name):
    """Chrome writes what a tab is doing behind its title: "Song - YouTube - Audio playing". So does Firefox with the two of a split view."""
    while (cut := re.sub(r" [-\u2013] (?:(?:High m|M)emory usage(?: - .*)?|Audio (?:playing|muted)|(?:Camera|Microphone|Camera and microphone|Screen|Tab)[\w ]* (?:recording|sharing|shared)|"
                         r"Pinned|Permission requested.*|Part of (?:unnamed )?(?:group|tab group).*|(?:Bluetooth|USB|HID|Serial) \w+ connected|Picture-in-picture\w*)$|, Split view (?:left|right|top|bottom)$", "", name)) != name:
        name = cut
    return name


class Slide:
    """How a part of a window scrolls, for Firefox, which has no answer when Windows asks for that. It tells where everything is, also what cannot be seen, and
    brings into view what it is asked for. The names are those that Windows has for it."""

    def __init__(self, el, page):
        self.el, self.page = el, page

    def look(self, all_=False):
        """How much there is above what shows, how much below, and how much shows, in points of the screen."""
        a, b = client(), self.el.CurrentBoundingRectangle
        found = self.el.FindAllBuildCache(4 if all_ else 2, a.CreateTrueCondition(), a.glimpse)
        self.box, self.held, self.sides = b, [(r.top, r.bottom, e, r.left, r.right) for e in map(found.GetElement, range(found.Length)) for r in [e.CachedBoundingRectangle] if r.bottom - r.top > 1 and r.left < b.right and r.right > b.left], self.page.CurrentBoundingRectangle
        return max([0] + [b.top - x[0] for x in self.held]), max([0] + [x[1] - b.bottom for x in self.held]), max(1, b.bottom - b.top)

    CurrentVerticallyScrollable = property(lambda self: sum(self.look()[:2]) > 2)
    CurrentVerticalViewSize = property(lambda self: self.where()[1])
    CurrentVerticalScrollPercent = property(lambda self: self.where()[0])

    def where(self):
        """How far down it is, 0 to 100, and what share of it can be seen."""
        up, down, seen = self.look()
        return 100 * up / (up + down) if up + down > 2 else -1, 100 * seen / (up + down + seen)

    def SetScrollPercent(self, _, to):
        """What it is asked for comes to the middle, unless it can be seen already. So it is asked for whatever ends up nearest, and if need be for something else first."""
        for all_ in (False, True):              # its largest parts first: often there is one for every row
            up, down, seen = self.look(all_)
            go, middle = to / 100 * (up + down) - up, (self.box.top + self.box.bottom) / 2
            if abs(go) < 3:
                return
            rows = [x for x in self.held if x[1] - x[0] <= seen and self.sides.left <= x[3] and x[4] <= self.sides.right]          # one that sticks out would move the page sideways

            def moves(x, at=0):                 # how far from here it stands after it was asked for this one, or nothing if that one can be seen already
                return None if x[0] - at >= self.box.top and x[1] - at <= self.box.bottom else min(down, max(-up, (x[0] + x[1]) / 2 - middle))
            ways = [(at, [x]) for x in rows if (at := moves(x)) is not None]
            if ways and min(abs(at - go) for at, _ in ways) > 2:
                first = {round(at): x for at, (x,) in ways}
                ways += [(at, [first[a], x]) for a in sorted(first)[::max(1, len(first) // 6)] + sorted(first)[-1:] for x in rows if (at := moves(x, a)) is not None]
            at, way = min(ways, key=lambda x: (abs(x[0] - go), len(x[1])), default=(0, None))
            if way and abs(at - go) < min(seen / 4, abs(go)):
                for x in way:
                    x[2].GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                return
        raise ValueError("nothing in it can be brought there")


def scrolling(el, page=None):
    """How to ask this part of a page to scroll, or nothing if only the wheel can move it."""
    client()
    p = el.GetCurrentPattern(10004)
    if p:
        return p.QueryInterface(U.IUIAutomationScrollPattern)
    slide = Slide(el, page or el) if el.CurrentFrameworkId == "Gecko" else None
    return slide if slide and slide.CurrentVerticallyScrollable else None


def depth(doc):
    """How far down a page is, 0 to 100, or nothing when it does not say."""
    try:
        at = scrolling(doc).CurrentVerticalScrollPercent
        return at if at >= 0 else None
    except (comtypes.COMError, ValueError, AttributeError):
        return None


def turns_at(window_id, x, y):
    """Would the turn of a wheel at this spot get to that window? Firefox gives it to the one that can be seen there, also to another one of its own that he is reading in."""
    return not fox(window_id) or native.at(x, y) == window_id


ELSEWHERE = "you went to another tab, so nothing is scrolled there"
COVERED = "other windows lie over all of that page, and Firefox lets nothing scroll there. Let a part of it show, then say it again"


def nudge(doc):
    """Asked to show what is already showing, a page tells at once what has changed, and not only 150 to 500 ms later."""
    with contextlib.suppress(comtypes.COMError, ValueError, AttributeError):
        doc.GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()


def panes(window_id):
    """The windows in which a Chromium browser shows its pages. Those of tabs behind are hidden, so mostly there is one."""
    found = []
    u.EnumChildWindows(window_id, native.PROC(lambda h, _: found.append(h) or True), 0)
    return [h for h in found if u.IsWindowVisible(w.HWND(h)) and native.kind(h) == "Chrome_RenderWidgetHostHWND"]


def holds(pane, x, y):
    """Is this window of a page still there, visible, and is this spot in it?"""
    r = w.RECT()
    return bool(u.IsWindowVisible(w.HWND(pane)) and u.GetWindowRect(w.HWND(pane), c.byref(r)) and r.left <= x < r.right and r.top <= y < r.bottom)


def size(pane):
    r = w.RECT()
    u.GetWindowRect(w.HWND(pane), c.byref(r))
    return (r.right - r.left) * (r.bottom - r.top)


def address_of(doc):
    return doc.GetCurrentPropertyValue(VALUE) or ""


def fits(doc, title):
    """How well a page goes with the title of its window: 3 the same, 2 the beginning, 1 no name of its own but its address is there, 0 not at all."""
    if address_of(doc).startswith(VIVALDI):
        return 0
    name, title = " ".join(tab_name(doc.CurrentName or "").split()).casefold(), " ".join(title.split()).casefold()
    if name:
        rest = title[len(name):] if title.startswith(name) else None
        return 0 if rest is None else 3 if re.match(r"(?: and \d+ more pages?)?(?: [-\u2013\u2014] |$)", rest) else 2
    at = re.sub(r"^\w+://(?:www\.)?", "", doc.GetCurrentPropertyValue(VALUE) or "").casefold()
    return 1 if at and (title.startswith(at.rstrip("/")) or title.startswith("untitled")) else 0


OF_YOUTUBE = re.compile(r"https://(?:www\.|m\.|music\.)?youtube\.com/")
A_VIDEO = re.compile(r"https://(?:www\.|m\.)?youtube\.com/(?:watch\?v=|shorts/)[\w-]{11}")


def showing(root, window_id):
    """The page he sees. A window can hold several that all say they are visible: tabs behind (Brave), a split view, the developer tools.
    The first one is not always his, and what is read or pressed there would happen where he is not looking."""
    a = client()
    if fox(window_id):
        return in_front(root, window_id)[0]
    first = root.FindFirst(4, a.document)
    if not first or native.kind(window_id) != MODERN + "1":
        return first
    if address_of(first).startswith(VIVALDI):           # what he sees stands in this part of it, and pages at its side do not
        found = (root.FindFirst(4, a.CreatePropertyCondition(AUTO, "webview-container")) or root).FindAll(4, a.document)
        docs = [d for d in map(found.GetElement, range(min(found.Length, 16))) if address_of(d) and not address_of(d).startswith(VIVALDI)]
        return max(docs, key=lambda d: fits(d, root.CurrentName or "")) if docs else None
    docs = [d for d in (a.ElementFromHandle(x).FindFirst(7, a.document) for x in panes(window_id)) if d]
    if len(docs) == 1:                      # the browser's own word, and it holds when two tabs have the same name
        return docs[0]
    if not docs:
        found = root.FindAll(4, a.document)
        docs = [found.GetElement(i) for i in range(min(found.Length, 16))]
    if not docs:                            # it went away while it was looked for: the page is being loaded again
        return None
    title = root.CurrentName or ""
    best = max(docs, key=lambda d: (fits(d, title), bool(d.CurrentHasKeyboardFocus)))
    return best if fits(best, title) else first             # nothing goes with the title: an app that is no browser


def awake(root, window_id):
    """The page he sees, for what is read or done there. Firefox lets one sleep that other windows cover completely."""
    for _ in range(3):
        doc = showing(root, window_id)
        if not doc or not fox(window_id) or gecko.rouse(window_id, doc) or not behind(doc):
            break                               # or else he went to another tab while it woke up
    return doc


def in_front(root, window_id):
    """Firefox keeps the pages of all its tabs in one place and marks the one in front. Gives that page, and what the browser asks over it."""
    a, known = client(), Known.of(window_id)
    for again in (True, False):
        try:
            known.deck = known.deck or part(root, "tabbrowser-tabpanels") or None
            shown = next((e for e in kids(known.deck) if "deck-selected" in (e.CurrentClassName or "").split()), None) if known.deck else None       # none in its list of bookmarks and the like
            first = shown and shown.FindFirst(4, a.document) or None
            if first and not address_of(first):     # the developer tools, at the left of the page
                found = shown.FindAll(4, a.document)
                first = next((d for d in map(found.GetElement, range(min(found.Length, 16))) if address_of(d)), first)
            return (first, [e for e in kids(shown) if "dialogFrame" in f"{e.CurrentAutomationId} {e.CurrentClassName}"]) if shown else (None, [])
        except comtypes.COMError:               # that was before the window was built anew
            known.deck = None
            if not again:
                raise


def pages_in(root, window_id):
    """The pages of a window, also those inside another one. In Firefox only of the tab in front: it keeps those of all others in the window as well."""
    top, wide = (in_front(root, window_id)[0], 7) if fox(window_id) else (root, 4)
    found = top.FindAll(wide, client().document) if top else None
    return [found.GetElement(i) for i in range(min(found.Length, 12))] if found else []


def holder(el):
    """The part of Firefox's window that one tab shows its pages in, or nothing. It stays the same while he goes from page to page in that tab."""
    walk = client().RawViewWalker
    while el and "browserSidebarContainer" not in (el.CurrentClassName or "").split():
        el = walk.GetParentElement(el)
    return el or None


def covered(part):
    """Is that part of the window not the one that shows?"""
    return not {"deck-selected", "split-view-panel-active"} & set((part.CurrentClassName or "").split())      # in a split view two of them show


def behind(el):
    """Is this on a page in a tab of Firefox that is not showing? There all of them stay in the window. Any other browser takes them out of it."""
    part = holder(el)
    return part is not None and covered(part)


def address(window_id):
    """Only the address of the page that is showing, or nothing."""
    try:
        doc = showing(client().ElementFromHandle(window_id), window_id)
        return doc and doc.GetCurrentPropertyValue(VALUE) or ""
    except comtypes.COMError:
        return ""


def makes_sound(tab):
    """Does this tab play something? Chrome says so behind its title. Firefox has a button there that silences it, and gives it a sound again once it is."""
    if tab.CurrentFrameworkId != "Gecko":
        return " - Audio playing" in (tab.CurrentName or "")
    b = tab.FindFirst(4, client().CreatePropertyCondition(CLASS, "main-button"))
    return bool(b) and not (b.CurrentName or "").casefold().startswith("unmute")


def drawn(el, root):
    """Is this a part of a page, and not of the browser around it?"""
    a, up = client(), el
    while up := a.ControlViewWalker.GetParentElement(up):
        if up.CurrentControlType == 50030:
            return not address_of(up).startswith(VIVALDI)       # that one is the browser around it
        if a.CompareElements(up, root):
            break
    return False


def row_of(tab, root):
    """The row that a tab stands in. In Opera a tab can stand in a group, and in Vivaldi the row is a part of a page."""
    a = client()
    up = first = a.ControlViewWalker.GetParentElement(tab)
    for _ in range(4):
        if not up or a.CompareElements(up, root):
            break
        if up.CurrentControlType == 50018:
            return up
        up = a.ControlViewWalker.GetParentElement(up)
    return first if first.CurrentControlType != 50030 else None


def tabs(window_id):
    """The open tabs of a browser window, in order. Fast after the first time."""
    his = fox(window_id)
    if native.kind(window_id) == gecko.KIND and not his:
        return []
    a, known, frame = client(), Known.of(window_id), frame_of(window_id)
    if known.strip is None and (known.frame != frame or known.again and time.perf_counter() > known.again):
        known.looked = False
    try:
        if known.strip is None and not known.looked:
            root = a.ElementFromHandle(window_id)
            first = root.FindFirst(4, a.tab) if not his else None
            if first and drawn(first, root):        # tabs drawn by the page itself do not count
                first = None
            if not first and native.kind(window_id) == MODERN + "1":
                found = root.FindAll(4, a.tab)
                first = next((e for e in (found.GetElement(i) for i in range(found.Length - 1, -1, -1)) if TABS.search(e.CurrentClassName or "") and not drawn(e, root)), None)
            known.looked, known.frame = True, frame
            if not first and native.kind(window_id) == MODERN + "1":
                doc = root.FindFirst(4, a.document)
                known.looked = bool(doc) and not address_of(doc).startswith(VIVALDI)       # it has not described itself yet, or only its frame: the next look finds them
            if his:
                known.strip = part(root, "tabbrowser-tabs") or None                     # a window of its own has none, such as that of the bookmarks
                known.again = 0 if known.strip else time.perf_counter() + 1             # after a full screen video they come back later than the window
            elif first:
                known.strip = row_of(first, root)
        if known.strip is None:
            return []
        found = rows_of(known.strip.FindAllBuildCache(4, a.tab, a.wanted), known, False)
    except comtypes.COMError:
        known.strip, known.looked = None, False
        return []
    if not found and his:                       # a full screen video. Firefox makes its row anew after one, and goes on answering for the old one
        known.strip = known.frame = None
    shut = privacy.names.shut(window_id)
    for t in found:
        t["label"] = tab_name(t["label"])
        if t["selected"] and shut or privacy.names.hides(title=t["label"]):
            t["label"] = "(private)"
    return found


def turned(window_id, known=None, doc=None):
    """known, doc: the tabs and the page as they were read a moment ago. A quick question for while something is typed: is another tab in front by now? Firefox changes the title of its window a moment after the tab, and a letter in between would land there.
    While a video fills the screen there is no row of tabs. Then it is asked which page shows, for he can go to another one from there as well."""
    if not fox(window_id):
        return lambda: False
    part, mine = None, next((t["el"] for t in (tabs(window_id) if known is None else known) if t["selected"]), None)
    try:
        part = holder(showing(client().ElementFromHandle(window_id), window_id) if known is None and mine is None else doc)
    except comtypes.COMError:                   # that page went away just now. In the same tab that is no other one
        if mine is None:
            return lambda: True
    if mine is None and part is None:           # one without tabs and pages, such as that of the bookmarks. Any other one is changing right now, and nobody knows to what
        def there():
            Known.of(window_id).looked = False  # now, and not what was so up to a second ago
            try:
                return bool(tabs(window_id) or Known.of(window_id).strip or showing(client().ElementFromHandle(window_id), window_id) or Known.of(window_id).deck)
            except comtypes.COMError:
                return True
        lost = bool(known) or there()
        return lambda: lost or there()          # it can also be one that is still opening, and has its first page a moment later

    def is_it():
        try:
            return mine is not None and not mine.GetCurrentPropertyValue(PICKED) or part is not None and covered(part)
        except comtypes.COMError:               # that tab is closed
            return True
    return is_it


def field(window_id):
    """The address field of a browser, or nothing. Each one calls it something else: Chrome, Edge and Brave, Opera, Vivaldi, Firefox."""
    a = client()
    root = a.ElementFromHandle(window_id)
    if fox(window_id):
        e = part(root, "urlbar-input")
        return e if e and not drawn(e, root) else None
    found = root.FindAll(4, a.edit)
    return next((e for e in map(found.GetElement, range(found.Length)) if BARS.search(e.CurrentClassName or "") and not drawn(e, root)), None)


fields = {}                                     # the address field of each window of Firefox, once it was found


def ask_field(window_id, question):
    """What Firefox's address field answers to this. False: there is none in that window. Nothing: it cannot be told."""
    for again in (True, False):
        try:
            e = fields.get(window_id) or field(window_id)
            if not e:
                return False
            fields[window_id] = e
            return question(e)
        except comtypes.COMError:               # that window is gone, and another one may get its number
            fields.pop(window_id, None)
    return None


def unfolded(window_id):
    """Firefox: its address field, if the list under it is open. False: it is closed. Nothing: it cannot be told."""
    return ask_field(window_id, lambda e: e.GetCurrentPropertyValue(UNFOLDED) == 1 and e)


def in_field(window_id):
    """Firefox: is the cursor in its address field? Also yes if that cannot be told."""
    return ask_field(window_id, lambda e: bool(e.CurrentHasKeyboardFocus)) is not False


def looks_up(name, id):
    """Is this certainly a box to search in? Its name begins or ends with that, as "Search mail" and "Google Search" do. One for writing to "#search-team" is none."""
    if not name.strip():
        return bool(re.fullmatch(r"(?i)(?:[a-z]+[-_])*search[-_]?(?:input|box|field|bar|text|query|term|form|q)?[-_]?\d*", id))
    first, last = re.match(r"(?i)\W*(?:search|find|look ?up|suche)\b", name), re.search(r"(?i)\bsearch\W*$", name)
    return bool(effects.searchy(name) and "#" not in name and "@" not in name and (first or last and not re.search(r"(?i):|\b(?:dm|to|reply|ask|with)\b", name)))


class Trail:
    """What was seen of one list or talk while going through it, each row at its height counted from where the first look began. In memory only, and for a few minutes."""
    lasts, most = 300, 40000

    def __init__(self):
        self.rows, self.tops, self.when = {}, {}, time.perf_counter()
        self.lo = self.hi = None                # from where to where everything was seen
        self.ends, self.holes = set(), False    # which ends were reached (-1 the upper one); a place where something may have been missed
        self.tall = None                        # how long the whole of it was then

    def add(self, rows, shift):
        for r in rows:
            y = r["at"][1] + shift
            if r["label"] and (key := (r["label"], round(y / 24))) not in self.rows and (r["label"], key[1] - 1) not in self.rows and (r["label"], key[1] + 1) not in self.rows:
                if len(self.rows) >= self.most:
                    self.holes = True
                    return
                self.rows[key] = dict(role=r["role"], label=r["label"], at=(r["at"][0], y, r["at"][2], r["at"][3] + shift))
                self.tops.setdefault(r["label"], []).append(y)

    def shift(self, rows, guess=None):
        """How far the list has been moved since that first look, by the rows that were seen before. Most of them have to agree: a heading that stays on top of everything does not."""
        votes = {}
        for r in rows:
            for y in tops if 0 < len(tops := self.tops.get(r["label"], ())) < 6 else ():
                by = round((y - r["at"][1]) / 4)
                n, sure, real = votes.get(by, (0, False, 0))
                votes[by] = n + 1, sure or len(r["label"]) > 7, y - r["at"][1]
        near = lambda by: sum(votes.get(b, (0,))[0] for b in (by - 1, by, by + 1))
        best = max(votes, key=lambda by: (near(by), -abs(votes[by][2] - guess) if guess is not None else 0), default=None)
        return votes[best][2] if best is not None and (near(best) > 1 or votes[best][1]) else None

    def fits(self, rows, shift):
        """Is it still the same list? Not if most of what stands in the part that was seen is new."""
        there = [r["label"] for r in rows if r["label"] and self.lo <= r["at"][1] + shift and r["at"][3] + shift <= self.hi]
        now = [n in self.tops for n in [n for n in there if len(n) > 7] or there]       # who wrote it says little
        return 2 * sum(now) >= len(now)


class Lift:
    """One part of a window that scrolls: through it in steps as long as nothing can be missed, and back to where it was."""

    def __init__(self, page, part, check=lambda: None):
        self.page, self.part, self.check, self.wide = page, part, check, True
        self.full = False                       # all of it is there without going anywhere
        self.grew, self.sure, self.stuck, self.due, self.slow = False, True, False, 0, 0            # did it load more; is it certain where it stands; it does not answer; how far it still has to glide; how long reading it took at most, which tells how busy the PC is
        self.box, self.p, b = page.inside(part), page.scroller(part), part.CurrentBoundingRectangle
        self.high = b.bottom - b.top
        whole = page.doc and page.doc.GetCurrentPattern(10017)
        self.nudge = whole and whole.QueryInterface(U.IUIAutomationScrollItemPattern)
        self.first, self.way, self.behind = self.p and self.where(), 0, 0           # way: the one it goes
        self.tall = self.p and self.height(self.first[1])
        self.look()
        self.recalled = False                   # it was not gone through again, so something new in it may have been missed
        for known in list(Known.windows.values()):
            for old in [k for k, t in list(known.trails.items()) if time.perf_counter() - t.when > t.lasts]:
                known.trails.pop(old, None)
        trails = Known.of(page.at["window_id"]).trails
        key = self.key = tuple(part.GetRuntimeId()), re.sub(r"^\(\d+\+?\) ", "", page.title), re.sub(r"#[\w-]*$", "", page.url)        # another talk often stands in the same box
        self.trail = trails.get(key)
        self.shift = self.trail.shift(self.rows) if self.trail else None
        if self.shift is None or not self.trail.fits(self.rows, self.shift):        # not seen before, or something else is in it by now
            self.trail, self.shift = Trail(), 0
        trails[key] = self.trail
        self.home = self.top
        if not self.joins():                    # it was scrolled to a place that was not come by
            self.trail = trails[key] = Trail()
            self.shift, self.home = 0, self.box[1]
            self.joins()

    @property
    def top(self):
        """The height of the upper edge of what can be seen."""
        return self.box[1] + self.shift

    def where(self):
        """How far down it is, 0 to 100, and what share of it can be seen. One question instead of two: on a busy PC every one waits for its turn."""
        if isinstance(self.p, Slide):
            return self.p.where()
        e = self.part.BuildUpdatedCache(client().scrolled)
        return e.GetCachedPropertyValue(DEEP), e.GetCachedPropertyValue(SHARE)

    def height(self, share):
        """The whole of it, in points of the screen."""
        return self.high * 100 / max(.01, share)

    def look(self):
        a, begun = client(), time.perf_counter()
        for left in (3, 2, 1, 0):
            try:
                found = self.part.FindAllBuildCache(4, a.kinds if self.wide else a.visible, a.glimpse)      # also what is there already a little above and below what can be seen
                rows = []
                for i in range(found.Length):
                    if i % 200 == 199:          # he may say stop while a very long page is read
                        self.check()
                    e = found.GetElement(i)
                    b = e.CachedBoundingRectangle
                    rows.append(dict(role=ROLES.get(e.CachedControlType, "Text"), label=(e.CachedName or "").strip(), at=(b.left, b.top, b.right, b.bottom)))
                self.rows = rows
                break
            except comtypes.COMError:           # a row went away while it was read
                if not left:
                    raise
                time.sleep(.01)
        self.slow = max(self.slow, time.perf_counter() - begun)
        tops = {}
        for r in self.rows:
            if r["label"]:
                tops.setdefault((r["role"], r["label"]), []).append(r["at"][1])
        self.place = {k: min(ys) for k, ys in tops.items() if max(ys) - min(ys) < 24}        # not what stands in many rows, like "Edit". A row and the button in it that has its name are one place

    def reach(self):
        """From where to where on the screen everything is known, also beyond what can be seen, and whether the part that can be seen is filled.
        By the lines of the list: as wide as the list, with words in them, one right after the other."""
        x0, y0, x1, y1 = self.box
        said = sorted((r["at"][1] + r["at"][3]) / 2 for r in self.rows if r["label"] and r["at"][3] > r["at"][1])
        lines = sorted((r["at"][1], r["at"][3]) for r in self.rows if r["at"][2] - r["at"][0] >= (x1 - x0) / 2 and 0 < r["at"][3] - r["at"][1] <= self.high
                       and (n := bisect.bisect_left(said, r["at"][1])) < len(said) and said[n] <= r["at"][3])
        runs, gap = [], max(24, (y1 - y0) / 8)
        for a, b in lines:
            if runs and a <= runs[-1][1] + gap:
                runs[-1][1] = max(runs[-1][1], b)
            else:
                runs.append([a, b])
        run = next(([a, b] for a, b in runs if a <= y0 + gap and b >= y1 - gap), None)
        words = [y for y in said if y0 <= y <= y1]
        return (min(run[0], y0), max(run[1], y1), True) if run else (y0, y1, bool(words) and max(b - a for a, b in zip([y0] + words, words + [y1])) < (y1 - y0) / 3)

    def whole(self):
        """Is all of it there already, as on most plain pages? Then its words stand from its very beginning to its end, without a larger gap."""
        if not self.p or self.way:              # asked once, before it goes anywhere
            return None
        at, share = self.where()
        lo = self.box[1] - at / 100 * (self.height(share) - self.high)
        hi = lo + self.height(share)
        said = [lo] + sorted(y for r in self.rows if r["label"] and lo <= (y := (r["at"][1] + r["at"][3]) / 2) <= hi) + [hi]
        self.full = max(b - a for a, b in zip(said, said[1:])) < self.high / 2
        return (lo, hi, True) if self.full else None

    def joins(self):
        """Adds what is there now to what was seen, if the two touch. Says whether they do."""
        t, (lo, hi, _) = self.trail, self.whole() or self.reach()
        lo, hi = lo + self.shift, hi + self.shift
        if t.lo is not None and (lo > t.hi or hi < t.lo):
            return False
        self.behind = max(0, hi - self.top - self.box[3] + self.box[1] if self.way < 0 else self.top - lo)      # so much is read ahead on the other side
        t.lo, t.hi = min(lo, t.lo if t.lo is not None else lo), max(hi, t.hi if t.hi is not None else hi)
        t.add(self.rows, self.shift)
        self.wide = self.wide and len(self.rows) < 1500         # a whole long page: once is enough
        return True

    def by(self, far):
        """Moves it by so many points, down if more than 0. Says whether it moved."""
        self.stuck = False
        if self.p:
            at, share = self.where()
            self.tall = self.height(share)
            each = 100 / max(1, self.tall - self.high)      # what a point is on its scale
            to = max(0, min(100, at + far * each))
            if abs(to - at) < 2 * each:
                return False
            self.due = far = (to - at) / each
            done = self.moved(lambda: self.p.SetScrollPercent(-1, to), 2)       # it is not at its end, so it will: a busy PC only takes longer
            self.stuck = not done and abs(to - self.where()[0]) > 3 * each
        else:
            for _ in range(2):                              # nobody says whether it is at its end
                turn = far - self.due                       # it may still be gliding from the last time
                self.due += turn
                done = self.moved(lambda: self.wheel(-turn) if abs(turn) > 2 else None, max(.3, min(1.5, 20 * self.slow)))
                if done or self.stuck:
                    break
                self.due = 0
        if done:
            self.stand(self.shift + far)
        return done

    def stand(self, guess):
        """Where it is by now. If nothing in view was seen before: probably there."""
        shift = self.trail.shift(self.rows, guess)
        if shift is None and self.p and self.way < 0:       # perhaps more was put on top, and then all that was seen is further down now
            was, self.tall = self.tall, self.height(self.where()[1])
            guess -= max(0, self.tall - was)
        left = self.due - (guess if shift is None else shift) + self.shift
        self.sure, self.shift, self.due = shift is not None, guess if shift is None else shift, 0 if self.p or left * self.due < 0 else left

    def wheel(self, far, wait=2):
        """As if the wheel were turned over the middle of it, so that it moves by this many points of the screen."""
        h, b, end = w.HWND(self.page.at["window_id"]), self.box, time.perf_counter() + wait
        (x, y), turn = native.free(self.page.at["window_id"], b, .5), self.page.turner()
        while (u.GetAsyncKeyState(0x11) | u.GetAsyncKeyState(0x10)) & 0x8000:
            if time.perf_counter() > end:       # with ctrl the wheel zooms, with shift it goes sideways; he is pressing one of them
                self.stuck = True
                return
            self.check()
            time.sleep(.02)
        most = .95 * (b[3] - b[1])              # a page takes no more than a screen at once
        for _ in range(min(200, int(abs(far) / most) + 1)):
            now = max(-most, min(most, far))
            far, step = far - now, round(now * 1.2 / (u.GetDpiForWindow(h) / 96))         # 120 on the wheel are 100 points on a page
            turn(x, y, step)

    def moved(self, act, wait=.4):
        """Does it, and waits until the rows of the new place are there. First they slide, and a moment later the empty place is filled."""
        old, last, since, first = self.place, None, 0, 0

        def slid():
            """Rows that are read ahead come and go as well. It has moved when what is still there is somewhere else."""
            both = [n for n in old if n in self.place]
            return 2 * sum(abs(old[n] - self.place[n]) > 2 for n in both) > len(both) if both else self.place != old
        act()
        end = time.perf_counter() + wait
        for n in itertools.count():
            self.check()
            if n or not self.p:                 # a part that scrolls when asked is there already with the first look
                time.sleep(.004)
            if self.nudge and (n or not self.p):                      # asked to show what is already showing, a page tells at once what has changed, and not only 150 ms later
                try:
                    self.nudge.ScrollIntoView()
                except comtypes.COMError:
                    pass
            now = time.perf_counter()
            self.look()
            if slid():
                if self.place != last:
                    last, since, first = self.place, now, first or now
                if self.reach()[2] or now - since > .15 or now - first > .6:       # a picture, or the end of it, or something in it never stands still
                    return True
            elif now > end:
                return False

    def rest(self):
        """The wheel makes a list glide. Wait until it stands still."""
        end = time.perf_counter() + 3           # some never do: a clock in it, a talk that goes on
        while self.moved(lambda: None, .06) and time.perf_counter() < end:
            pass
        self.stand(self.shift)
        self.due = 0

    def go(self, top):
        """To where this height is the upper edge of what can be seen, or as near as it gets."""
        end = time.perf_counter() + 8
        while time.perf_counter() < end:
            if abs(top - self.top) < 3:
                self.rest()
            if abs(top - self.top) < 3 or not self.by(top - self.top):
                break

    def longer(self):
        """Did a list load more after it had been gone through to its end? That can take a second, so it is not waited for but looked at once more in the end."""
        if self.p and 1 in self.trail.ends and self.height(self.where()[1]) > 1.001 * self.tall:
            self.trail.ends.discard(1)
            return True

    def grows(self, over, wait=1.2):
        """At its end some lists load more. Then the part that shows is a smaller share of it, or no longer the last one."""
        was, end = self.where(), time.perf_counter() + wait
        while not (more := self.where() != was) and time.perf_counter() < end and not over():
            time.sleep(.025)
        if more:
            self.grew = True
            self.rest()
        return more

    def screens(self, way, over, loads=False):
        """Everything from the end of what was seen up to the end of the list. Where a step was too long it goes back for what is between."""
        t, long, self.way = self.trail, 1, way
        if self.full and not loads:
            t.ends.add(way)
        while way not in t.ends and not over():
            view = self.box[3] - self.box[1]
            ahead = max(0, t.hi - self.top - view if way > 0 else self.top - t.lo)     # so much is known already
            step = way * ((ahead + .8 * self.behind) * long + .85 * view)
            if not self.by(step):
                if self.stuck or over():
                    return
                if not loads or not self.p or not self.grows(over):
                    if not over():
                        t.ends.add(way)
                        t.tall = self.tall = self.p and self.height(self.where()[1])
                    return
            for n in range(6 if t.holes else 10):
                if self.sure and self.joins():
                    long = min(1, long * 1.2)
                    break
                if over():
                    return
                if n > 2:                       # a very busy PC draws the rows later
                    self.check()
                    time.sleep(.1)
                self.rest()                     # perhaps it is only not there yet
                if not self.sure:
                    apart = t.lo - self.top - view if way < 0 else t.hi - self.top
                    long, step = .5, apart - way * .3 * view if apart * way < 0 else -way * abs(step) / 2
                    self.by(step)
            else:                               # nothing in it can be told apart
                t.holes = self.sure = True
                t.lo, t.hi = min(t.lo, self.top), max(t.hi, self.top + view)
                self.joins()
            t.when = time.perf_counter()
            yield self.rows

    def all(self, talk, until, more, loads):
        """All rows there are, first those that were seen before, then the way that is more likely. more: so much longer it may take if that brings it to the end.
        A talk is gone through from its newest line up. What is under the part that he sees stays there: showing a new message can mark it as read for the one who wrote it."""
        t, self.far, begun = self.trail, "", time.perf_counter()
        self.recalled = not talk and not self.full and {-1, 1} <= t.ends
        if not self.recalled and t.tall and self.p and abs(self.tall - t.tall) > 4 + t.tall / 1e5:       # more was loaded since its end was reached
            t.ends.clear()
        yield sorted((dict(r, seen=True) for r in t.rows.values()), key=(lambda r: -r["at"][1]) if talk else lambda r: (r["at"][1] < self.home, abs(r["at"][1] - self.home)))
        for way, share in ((-1, 1),) if talk else ((1, 1 if self.p and self.first[0] < .1 else .5), (-1, 1), (1, 1)):
            stop = [time.perf_counter() + (until - time.perf_counter()) * share, more]

            def over():
                self.check()
                now = time.perf_counter()
                if now > stop[0] and stop[1] and self.p and share == 1 and not self.grew:         # nearly there? One that loads more never is
                    at, share_ = self.where()
                    left = (at if way < 0 else 100 - at) / 100 * (self.height(share_) - self.high)
                    took = (now - begun) / max(1, abs(self.top - self.home))
                    stop[:] = now + stop[1] if left * took < stop[1] else 0, 0
                return now > stop[0]
            for rows in self.screens(way, over, loads and way == (-1 if talk else 1)):
                yield rows[::-1] if talk else rows
        ways = [w for w in ((-1,) if talk else (-1, 1)) if w not in t.ends]
        if ways:
            edge = lambda way: next((r["label"][:60] for r in sorted(t.rows.values(), key=lambda r: way * -r["at"][1]) if len(r["label"]) > 7), "")
            far = " and ".join(f"{'up' if w < 0 else 'down'} to {json.dumps(edge(w), ensure_ascii=False)}" for w in ways)
            self.far = f"In the time I had I got {far}, and there may be more. The same scroll again goes on from there. "
        if t.holes:
            t.when, self.far = 0, self.far + "Some of it could not be read. "
        if talk and not (self.p and self.first[0] > 99.9):
            self.far += "I left what is further down in this talk alone, because showing new messages can mark them as read. If the user wants that, or this is no talk, scroll to the bottom first. "

    def back(self):
        """To where it was."""
        there = False
        for _ in range(6 if self.p else 0):     # more than once: a list that is just loading more ends up a little off
            at, share = self.where()
            if self.first[0] <= 99.9 and abs(share - self.first[1]) > .001 * self.first[1]:
                break                           # it is longer now, so this share of it is another place
            if abs(at - self.first[0]) <= .001:
                if there:                       # a page can be late to tell that it is longer now, and then only the wheel gets to its end
                    if self.sure and 3 <= abs(self.top - self.home) < self.high / 2:
                        self.moved(lambda: self.wheel(self.top - self.home, .15), .3)
                    return
                there = True                    # but the last row may still grow when it is drawn
            else:
                self.moved(lambda: self.p.SetScrollPercent(-1, self.first[0]), 1)
            self.rest()
        self.rest()
        self.go(self.home)

    def forget(self):
        Known.of(self.page.at["window_id"]).trails.pop(self.key, None)
        return self.part

    def leave(self):
        """The same without looking at it: he said stop."""
        self.check = lambda: None
        far = self.home - self.top - self.due
        if self.p:
            at, share = self.first if self.first[0] > 99.9 else self.where()
            same = abs(share - self.first[1]) < .001 * self.first[1]
            self.p.SetScrollPercent(-1, self.first[0] if same else max(0, min(100, at + far * 100 / max(1, self.height(share) - self.high))))
        else:
            self.wheel(-far, .15)               # the keys that say stop may still be down


def bubbles(hwnd):
    """Small windows with a title that belong to this one: "example.com wants to know your location". Gives each one, and the part to read."""
    out, x, his = [], None, fox(hwnd)
    while x := u.FindWindowExW(None, x, "MozillaDropShadowWindowClass" if his else MODERN + "1", None):
        if u.GetWindow(x, 4) == hwnd and u.IsWindowVisible(w.HWND(x)) and (his or u.GetWindowTextLengthW(w.HWND(x))):
            out.append(x)
    if not his:
        return [(x, client().ElementFromHandle(x)) for x in out]
    root, found = client().ElementFromHandle(hwnd), []          # in Firefox their parts are listed with the window, and menus and lists have such a window as well
    for name in ("notification-popup", "invalid-form-popup") if out else ():            # the second one says "Please fill out this field"
        if note := part(root, name):
            spot = box_of(note)
            found += [(x, note) for x in out if holds(x, (spot[0] + spot[2]) // 2, (spot[1] + spot[3]) // 2)][:1]
    return found + [(hwnd, e) for e in in_front(root, hwnd)[1]]


class Moved(Stop):
    """He went to another tab or box while something was typed. It ends there: tried once more, or in another way, it would land where he is now."""


class NoBar(Stop):
    """There is no address field here that takes an address. Nothing was opened, so it can go into a new tab."""


class Deaf(Stop, pc.Trouble):
    """The window took no key. For whoever expects a step to stop, and for whoever expects trouble with a list or a sheet."""


class Page(Window):
    """Same as a Window for the brain: rows with ids. Only what is visible on the page is listed."""
    settle_for = 2.5
    kept, keeps = "title doc tabs body url rows options labels text snapshot blind canvas asks".split(), Known
    url, title, body, tabs, doc = "", "", (), (), None              # until it has been read
    home = None                 # a browser window belongs to no other, see onward() in pilot.py
    loudness = None             # what the video's sound was before it was changed, for undo
    spaced, lists = False, True             # did the app put a space behind the name it filled in; does it offer names at all
    line, signs, as_typed = "", None, True      # what was typed into this line so far; did the editor begin it with the sign of a list by itself; does the box show what was typed as it was typed
    topbar = False              # its address field. False: not looked for yet
    quit = staticmethod(lambda: False)      # did he say stop? Then a slow page is not waited for any longer
    asks, left, felt = "", None, None       # the browser's own question over the page; how it was before the last press; the spot that was just looked at
    cleared = ""                # what was closed on the way to a control

    @property
    def fox(self):
        """Is it a Firefox? Its window takes the same presses and letters, and tells less about itself."""
        return gecko.ours(self.at["window_id"])

    def read(self):
        """Right after a tab is switched to, a browser says the page is empty for up to a few seconds, until it has described it.
        Taking that for an answer once made TerpPilot open X in a new tab instead of pressing Home. A tab it has described already is believed sooner: "Thank you" can be all there is."""
        known = Known.of(self.at["window_id"])
        with known.busy:
            was = known.last
            self.steady()
            end = time.perf_counter() + 3
            while self.tabs and not self.asks and (not self.doc or len(self.body) < THIN and not self.canvas) and known.thin != (self.title, self.url) and browser(self.at["window_id"]):
                if time.perf_counter() > end or not u.IsWindow(w.HWND(self.at["window_id"])) or self.doc and self.body and self.fox and not state(self.doc, {}) & 0x800 or \
                        self.body and not self.fox and known.full == self.open_tab() and changes.quiet(self.at["window_id"]) > .6 and not self.loading() and not overlay.waiting(self.body):       # Firefox says when it is done
                    known.thin = (self.title, self.url)
                    break
                time.sleep(.07)
                self.steady()
            while self.fox and self.unplaced and time.perf_counter() < known.since + 1.5 and u.IsWindow(w.HWND(self.at["window_id"])):          # a page that has only just come up
                time.sleep(.04)
                self.steady()
            if self.blind and not self.tabs:
                self.unveil(known)
            if len(self.body) >= THIN:
                known.full = self.open_tab()
            if was and was[0] - known.stirred > 1.2 and was[4]["url"] == self.url and [r["label"] for r in was[4]["body"]] != [r["label"] for r in self.body] and wordings(was[4]["body"]) != wordings(self.body):
                known.lively = time.perf_counter()      # nothing was done here, so that was the page itself: a chat, a ticker
            self.keep(self.begun)
        return self

    def open_tab(self):
        """The number of the tab that is open."""
        return next((t["id"] for t in self.tabs if t["selected"]), None)

    def dropped(self):
        """What is in the drop-down list that is open, where the browser keeps it outside the page. Firefox does."""
        box = self.fox and part(client().ElementFromHandle(self.at["window_id"]), "ContentSelectDropdown")
        return knobs.elements(box, 50007) if box and not box.CurrentIsOffscreen else []

    def unveil(self, known):
        """An app such as Discord describes itself only once it is asked, and not while it is busy, as it is right after its start. An empty answer
        is not the last word then. A window that stays empty is waited for only once, and from then on it is looked at as a picture."""
        hwnd, begun = self.at["window_id"], time.perf_counter()
        if not known.bare:
            wake(hwnd)
        while self.blind and not known.bare and u.IsWindow(w.HWND(hwnd)):
            known.bare = time.perf_counter() - begun > (1 if self.doc else 3)
            time.sleep(.07)
            self.steady()

    def holds_still(self, was):
        client()                                # perhaps the first time on this thread
        if any(r.get("win") for r in was["body"]) != bool(was["tabs"] and bubbles(self.at["window_id"])):
            return False                        # the browser asks something, or does not any more, in a window of its own
        try:
            if was["doc"] and self.fox:         # it does not say so when things on a page only move
                there = [r for r in was["body"] if r.get("web")]
                for r in there[::-max(1, len(there) // 12)]:
                    b = r["el"].CurrentBoundingRectangle
                    if (b.left, b.top, b.right, b.bottom) != r["at"]:
                        return False
            return not was["doc"] or (was["doc"].GetCurrentPropertyValue(VALUE) or "") == was["url"]
        except comtypes.COMError:               # that page is gone
            return False

    def filled(self, wait=1.6):
        """Wait until a page that is still coming up stops growing, then give what is on it."""
        if self.still(4) and changes.quiet(self.at["window_id"]) > 1.2:
            return self.body                    # it is up, and has been for a while
        end, last, since = time.perf_counter() + wait, None, time.perf_counter()
        while time.perf_counter() < end:
            now = (self.url, len(self.body))
            if now != last:
                last, since = now, time.perf_counter()
            elif time.perf_counter() - since > .35:
                break
            time.sleep(.05)
            self.steady()
        return self.body

    def glance(self):
        """Only the tabs and the title: 10 to 40 ms."""
        name = c.create_unicode_buffer(300)
        u.GetWindowTextW(w.HWND(self.at["window_id"]), name, 300)
        self.title, self.tabs = "(private)" if privacy.names.shut(self.at["window_id"]) else tab_name(name.value), tabs(self.at["window_id"])
        return self

    def steady(self):
        """A page can change while it is being read; then the answer is thrown away and it is asked again. A large app that is just drawing itself takes a second or two for that: VS Code after it was started, or typed into."""
        end, tries = time.perf_counter() + 2.5, 0
        while True:
            try:
                return self.once()
            except Private:
                raise
            except Stop as e:
                tries += 1
                if tries > 3 and not (GONE in str(e) and time.perf_counter() < end) or not u.IsWindow(w.HWND(self.at["window_id"])):
                    raise
                time.sleep(.06)

    @property
    def known_page(self):
        return Known.of(self.at["window_id"])

    def other_tab(self):
        """Firefox: is another tab in front than when this page was read? What is pressed or typed now would arrive there."""
        return self.fox and self.leaving()()

    def leaving(self):
        """Firefox: a function that says the same later on, also when this page has been read again by then. One that was never read is the one that shows now;
        one that was read while it told neither its tab nor its page is nobody's."""
        return turned(self.at["window_id"], *(() if self.tabs == () and not self.doc else (self.tabs, self.doc)))

    def gone(self):
        """Is another tab in front by now, so that this page does not show any more?"""
        return bool(self.doc.CurrentIsOffscreen) and (not self.fox or behind(self.doc) or not gecko.rouse(self.at["window_id"], self.doc))

    def cursor(self):
        """The control the keyboard would go to in this window, or nothing."""
        if self.fox and not gecko.active(self.at["window_id"]) and gecko.wake(self.at["window_id"]):
            self.steady()                       # only an active window says it, and what a key would do is asked about before it is pressed
        return next((r for r in self.body if r["focused"]), None)

    def once(self):
        a, hwnd = client(), self.at["window_id"]
        known = self.known_page
        self.begun = self.now()
        try:
            root = a.ElementFromHandle(hwnd)
            self.title = tab_name(root.CurrentName or "")
            self.doc = awake(root, hwnd)
            if not self.doc and not known.woken:            # some apps only describe themselves once something asks the old way
                known.woken = True
                if wake(hwnd):
                    end = time.perf_counter() + 1.5
                    while not self.doc and time.perf_counter() < end:
                        time.sleep(.08)
                        self.doc = awake(root, hwnd)
            if self.doc and fox(hwnd) and (page := tuple(self.doc.GetRuntimeId())) != known.page:
                known.page, known.since = page, time.perf_counter()
            self.allow(hwnd, (self.doc.GetCurrentPropertyValue(VALUE) or "") if self.doc else "")        # before anything on it is read
            self.tabs = tabs(hwnd)
            if self.doc and fox(hwnd) and self.doc.CurrentIsOffscreen:
                if behind(self.doc):
                    raise Stop("you went to another tab just now")          # once more: the page and the tab that is chosen have to go together
                if not u.IsIconic(w.HWND(hwnd)):
                    raise Stop("Firefox lets a page sleep while other windows cover all of it, and this one did not wake up. Let a part of that window show, then say it again")
            told = dated if fox(hwnd) else list
            def look(doc):
                for _ in range(8):
                    rows = told(rows_of(doc.FindAllBuildCache(4, a.showing, a.wanted), known, True))
                    if known.placed or told is list or not any(r["at"] == (0, 0, 0, 0) for r in rows):
                        break
                    time.sleep(.03)         # Firefox starts to note where things are when somebody asks for the first time, and until then all of it is nowhere
                if rows and not known.placed:
                    known.placed = True
                    if told is dated:
                        ask_ahead(doc)      # so that it has begun to by the time somebody wants to know
                return rows
            body = look(self.doc) if self.doc and not known.layers else []
            if self.doc and len(body) < 2:                  # some apps stack several pages, and the first can be an empty one
                pile = pages_in(root, hwnd)
                if pile and address_of(pile[0]).startswith(VIVALDI):
                    pile = []                   # there the one he sees is known, however little is on it, and another would be a panel at its side
                area = lambda d: (lambda b: (b.right - b.left) * (b.bottom - b.top))(d.CurrentBoundingRectangle)
                for doc in sorted(pile, key=area, reverse=True):
                    rows = look(doc)
                    if len(rows) > len(body):
                        self.doc, body, known.layers = doc, rows, len(pile) > 1
                    if len(body) > 20:
                        break
            self.url = (self.doc.GetCurrentPropertyValue(VALUE) or "") if self.doc else ""
            if known.layers:
                self.allow(hwnd, self.url)
            if not self.doc:
                body = rows_of(root.FindAllBuildCache(4, a.showing, a.wanted), known, False)
            question = lambda rows: " ".join(r["label"] for r in rows if r["role"] == "Text")[:400] if any(r["focused"] and r["role"] == "Button" for r in rows) else ""
            his = lambda rows: tidy([dict(r, role="Text") if r["role"] == "Group" else r for r in rows]) if fox(hwnd) else rows      # Firefox puts its words into boxes
            self.asks = question(body) if self.tabs and not self.doc else ""
            for x, el in bubbles(hwnd) if self.tabs else ():
                try:
                    seen, end = lambda: his(rows_of(el.FindAllBuildCache(4, a.visible, a.wanted), known, False)), time.perf_counter() + .4
                    while not (more := [dict(r, win=x) for r in seen()]) and x == hwnd and time.perf_counter() < end:
                        time.sleep(.01)         # a message box of the page is there about 40 ms before its words are
                except comtypes.COMError:
                    continue                    # it went away meanwhile; the page itself can be read all the same
                body, self.asks = body + more, self.asks or question(more) or x == hwnd and " ".join(r["label"] for r in more if r["role"] == "Text")[:400] or ""
        except comtypes.COMError as e:
            raise Stop(f"cannot read the window ({e.hresult & 0xFFFFFFFF:#x})")
        self.app = getattr(self, "app", "") or ""
        self.canvas = self.paints_in(body)
        if self.fox and not gecko.active(self.at["window_id"]):
            for r in body:                      # where it was when he left, and not where it is now
                r["focused"] = False
        self.unplaced = sum(r["at"] == (0, 0, 0, 0) for r in body)      # Firefox names the parts of a page before it says where they are, and announces neither
        self.body = tidy(body)
        if spins := [r for r in self.body if r["role"] == "Spinner"]:
            for r in self.body:
                try:
                    if (now := knobs.says(self, r, spins)) is not None:
                        r["value"] = now
                except comtypes.COMError:       # the page has just taken it away
                    pass
        self.rows = {**{r["id"]: r for r in self.tabs + [r for r in self.body if r["role"] != "Text"]}, **self.painted}
        self.options = self.choices()
        self.labels = [r["label"] for r in self.body if r["role"] == "Text"]
        self.text = "\n".join([self.title, self.url] + [t["label"] for t in self.tabs] +
                              [r["label"] + "\n" + str(r["value"]) for r in self.body] + self.labels)
        self.snapshot, self.blind = True, len(self.body) < 2 and not self.tabs
        return self

    def paints_in(self, body):
        """The part of the page that is a picture without a name, if that is a large part: Google Docs, Figma, maps, charts and games are made this way."""
        if not self.doc:
            return None
        d = self.doc.CurrentBoundingRectangle
        cut = [(max(l, d.left), max(t, d.top), min(r, d.right), min(b, d.bottom)) for l, t, r, b in (r["at"] for r in body if r["role"] == "Image" and not r["label"])]
        cut = [b for b in cut if (b[2] - b[0]) * (b[3] - b[1]) > .15 * (d.right - d.left) * (d.bottom - d.top) and b[2] > b[0]]
        return (min(b[0] for b in cut), min(b[1] for b in cut), max(b[2] for b in cut), max(b[3] for b in cut)) if cut else None

    def covers(self):
        x0, y0, x1, y1 = self.canvas or native.inside(self.at["window_id"])
        return [(r["at"], r) for r in self.body if (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]) < .3 * (x1 - x0) * (y1 - y0)]

    def number(self, n):
        return self.known_page.number(("painted", n))

    def bare(self):
        return self.blind or sum(r["role"] != "Text" for r in self.body) < THIN
    def allow(self, hwnd, url):
        """Stops here when this is an app or a site that he wants left alone. Nothing of it stays, not even its title."""
        shut = gaming.closed(hwnd, url)
        if shut:
            self.title, self.url, self.doc, self.tabs, self.body, self.rows, self.options, self.labels, self.text = "(private)", "", None, [], (), {}, {}, [], ""
            raise Private(shut)

    def choices(self):
        found, a = {}, client()
        for r in [r for r in self.body if r["role"] == "ComboBox"][:8]:
            try:
                kids = r["el"].FindAllBuildCache(4, a.option, a.wanted)
                names = [kids.GetElement(i).CachedName for i in range(min(kids.Length, 300))]
            except comtypes.COMError:
                names = []
            if names:
                found[r["id"]] = names
        return found

    def describe(self):
        if self.blind:
            return super().describe()
        q = lambda s, n=160: json.dumps(s if len(s) <= n else s[:n] + "...", ensure_ascii=False)
        lines = [f"Window: {q(self.title)}"]
        if self.tabs:
            lines.append("Tabs:")
            lines += [f"[{t['id']}] tab {q(t['label'], 90)}" + (" (showing)" if t["selected"] else "") for t in self.tabs]
        if self.url:
            lines.append(f"Address: {q(self.url, 200)}")
        lines.append("Visible part, top to bottom:")
        body, words = [], []
        for r in self.body + [dict(role="end")]:
            if r["role"] == "Text":
                words.append(r["label"])
                continue
            if words:
                body.append(q(" ".join(words), 600))
                words = []
            if r["role"] == "end" or r.get("is_password"):
                continue
            line = f"[{r['id']}] {r['role'].lower()} {q(r['label'] or '')}"
            if not r["label"] and r["hint"]:
                line += f" (called {q(r['hint'], 40)})"
            if r["value"] and r["role"] not in ("Hyperlink", "Image", "ListItem"):
                line += f" = {q(str(r['value']), 300)}"
            if r["selected"] is not None:
                line += " (on)" if r["selected"] else " (off)" if r["role"] in ("CheckBox", "RadioButton", "Button") else ""
            if r.get("open") in (0, 1):         # set opens and closes it
                line += " (open)" if r["open"] else " (closed)"
            if r["focused"]:
                line += " (cursor here)"
            if not r["enabled"]:
                line += " (disabled)"
            if r.get("wrong"):
                line += " (marked as not valid)"
            if r["id"] in self.options:
                line += " options " + json.dumps(self.options[r["id"]], ensure_ascii=False)[:900]
            body.append(line)
        if any(r.get("win") for r in self.body):
            body.append("The last lines are a question of the browser itself.")
        no = (overlay.notice(self.body) or {}).get("no") if self.url.startswith("http") else None
        if no:
            body.append(f"There is a cookie notice. [{no['id']}] turns it down; accept only if he says so.")
        if handover.wall(self):
            body.append("Passwords, codes and proof that he is human are his to give. If the goal needs one, do what comes before it, then end with fail and \"Your turn: \" and what he has to do. You go on after that.")
        if self.painted:
            body.append("Painted part, read from its picture:")
            body += [f"[{i}] {r['role'].lower()}" + (f" {q(r['label'])}" if r["label"] else "") + (f" = {q(r['value'])}" if r["value"] else "")
                     for i, r in self.painted.items() if self.sees or r["role"] != "Icon"]
        size = 0
        for n, line in enumerate(body):
            size += len(line)
            if size > 30000:
                body[n:] = [f"({len(body) - n} more lines are not listed)"]
                break
        return "\n".join(lines + body) + self.about_painted()

    def signature(self, step):
        """What a yes covers here: this page, this control, and what has been typed. Not the video playing next to it."""
        r = self.rows.get(step.get("id")) or {}
        return json.dumps([self.url, r.get("label"), r.get("role"), [(x["label"], x["value"]) for x in self.body if x["role"] == "Edit"]])

    @staticmethod
    def his(r):
        """A password box, or the box that says he is not a robot: nobody fills those in for him."""
        return bool(r.get("is_password")) or r["role"] in ("CheckBox", "Button") and bool(overlay.HUMAN.search(r["label"])) or r["role"] == "Edit" and bool(overlay.LETTERS.search(r["label"]))
    def called(self, r):
        """What the page's own code calls a control, for one that has no name."""
        try:
            return r["el"].CurrentClassName or ""
        except comtypes.COMError:
            return ""

    def around(self, id):
        """The words that belong to a control: those of the dialog it is in, or else of the smallest part of the page that has any."""
        a, el, near, own = client(), self.rows[id].get("el"), "", self.rows[id].get("label") or ""
        if self.blind:
            return super().around(id)
        if not self.doc:                        # a small window of the browser itself, such as "Leave site?"
            return "\n".join([self.title] + self.labels), True
        boxes = [r["at"] for r in self.body if r["role"] == "Edit"]
        mine = lambda b: any(x0 <= b.left and y0 <= b.top and b.right <= x1 and b.bottom <= y1 for x0, y0, x1, y1 in boxes)       # what he wrote himself is not what the page says
        try:
            walk = a.RawViewWalker if self.fox else a.ControlViewWalker         # the usual view of Firefox leaves out the parts of a page that have no name
            for _ in range(40 if self.fox else 25):
                el = walk.GetParentElement(el)
                if not el or el.CurrentControlType == 50030:
                    break
                dialog = "dialog" in f"{el.CurrentAriaRole or ''} {el.CurrentLocalizedControlType or ''}".casefold()
                if near and not dialog:
                    continue
                found = el.FindAllBuildCache(4, a.CreatePropertyCondition(KIND, 50020), a.raw if self.fox else a.wanted)
                said = [x for e in (found.GetElement(i) for i in range(min(found.Length, 60))) for x in [(e.CachedName or "").strip()] if x and x != own and not mine(e.CachedBoundingRectangle)]
                if dialog:
                    return "\n".join([el.CurrentName or ""] + said)[:2000], True
                near = "\n".join(said)[:1200] if len("".join(said)) > 11 else ""
        except (comtypes.COMError, AttributeError):
            pass
        return near or self.above(self.rows[id], self.body), False      # many pages do not say what belongs together

    def whose(self, id, alone=True):
        """Which one it is: the nearest words that are not the name of a button. "Delete" stands in every line of a list, and only its line says of what.
        Not alone: all the words up to where the next one of that name begins, because "Shared" beside the button can stand in every line as well."""
        a, el, best = client(), self.rows[id].get("el"), ""
        if self.blind or not self.doc or not el:
            return self.around(id)[0]
        names = {r["label"] for r in self.body if r["role"] in ("Button", "SplitButton", "MenuItem")}
        try:
            like = a.CreateAndCondition(a.CreatePropertyCondition(KIND, el.CurrentControlType), a.CreatePropertyCondition(NAME, el.CurrentName or ""))
            walk = a.RawViewWalker if self.fox else a.ControlViewWalker
            for _ in range(40 if self.fox else 25):
                el = walk.GetParentElement(el)
                if not el or el.CurrentControlType == 50030 or best and el.FindAll(4, like).Length > 1:
                    break
                found = el.FindAllBuildCache(4, a.CreatePropertyCondition(KIND, 50020), a.raw)
                said = [x for i in range(min(found.Length, 200)) for x in [(found.GetElement(i).CachedName or "").strip()] if re.search(r"\w", x) and x not in names]
                if best and len("".join(said)) > 600:           # no line of a list any more: a whole feed, which never stands still
                    break
                best = "\n".join(said) or best
                if best and alone:
                    break
        except (comtypes.COMError, AttributeError):
            pass
        return best or self.around(id)[0]

    # ---- hands ------------------------------------------------------------
    def point(self, r):
        el = r["el"]
        try:
            if el.CurrentIsOffscreen:
                p = el.GetCurrentPattern(10017)
                if p:
                    p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    time.sleep(.15)
            box = el.CurrentBoundingRectangle
        except comtypes.COMError:
            raise Stop(f"{r['label']!r} is no longer there")
        if box.right <= box.left or box.bottom <= box.top:
            raise Stop(f"{r['label']!r} is not visible")
        if r["role"] == "TreeItem":
            return knobs.spot(r)
        return self.within(r, box)

    def within(self, r, box):
        """The middle of a control. One that the edge of the page cuts counts as visible, and its middle can lie outside, where a press reaches nothing: it is brought in first."""
        spot = (box.left + box.right) // 2, (box.top + box.bottom) // 2
        if not r.get("web") or not self.doc:
            return spot
        try:
            for again in (False, True):
                b, d = r["el"].CurrentBoundingRectangle, self.doc.CurrentBoundingRectangle
                spot = (b.left + b.right) // 2, (b.top + b.bottom) // 2
                left, top, right, bottom = max(b.left, d.left), max(b.top, d.top), min(b.right, d.right), min(b.bottom, d.bottom)
                if d.left <= spot[0] < d.right and d.top <= spot[1] < d.bottom:
                    if (left, top, right, bottom) != (b.left, b.top, b.right, b.bottom) and min(spot[0] - d.left, d.right - spot[0], spot[1] - d.top, d.bottom - spot[1]) < 24:
                        return (left + right) // 2, (top + bottom) // 2     # at its very edge a page scrolls away under whatever is dragged there
                    return spot
                p = None if again else r["el"].GetCurrentPattern(10017)
                if p:
                    p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    time.sleep(.15)
            if right - left > 3 and bottom - top > 3:       # it cannot be moved: the middle of what is there
                return (left + right) // 2, (top + bottom) // 2
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        return spot

    def named(self, r):
        """What the control says at this very moment, however old the reading is."""
        try:
            says = (r["el"].CurrentName or "").strip() if "el" in r else r["label"]
            return says if r.get("web") or r["role"] != "TabItem" else tab_name(says)
        except comtypes.COMError:
            raise Stop(f"{r['label']!r} is no longer there")

    def lands(self, box, x, y):
        """Does a press here arrive in this box? True, or the boxes that would get it, from the inside out. The page is asked itself, so it also
        works behind other windows. Its first answer to a question is a guess, the next one, a moment later, is right."""
        top, out, self.docs = self.felt[1] if self.felt and self.felt[0] == (x, y) else None, [], []       # docs: which of them are pages
        if not top:
            top = self.guess(x, y)
            time.sleep(.016)
        self.felt = None
        hit = top and top.accHitTest(x, y)
        while hit and not isinstance(hit, int) and len(out) < 40:
            hit = hit.QueryInterface(U.IAccessible)
            left, up, wide, high = hit.accLocation(0)
            out.append((left, up, left + wide, up + high))
            if inside(out[-1], box):
                return True
            self.docs.append(hit.accRole(0) == 15)
            hit = hit.accParent
        return out or True

    def guess(self, x, y):
        """Ask the page what lies there, and do not wait for the answer. Gives whom to ask again."""
        there = [self.at["window_id"]] if self.fox else panes(self.at["window_id"])
        view = min((h for h in there if holds(h, x, y)), key=size, default=there[0] if there else None)     # a split view and the developer tools have one each. That of the tools lies behind the whole page, so the smallest one counts
        if view:
            top = old_way(view)
            top.accHitTest(x, y)
            return top

    def first_line(self, r):
        """A link that runs over two lines has nothing of itself in the middle of its box, so it is pressed on its first line."""
        if r["role"] != "Hyperlink" or " " not in r["label"] or not self.doc or r["at"][3] - r["at"][1] < 21 * native.zoom(self.at["window_id"]):
            return None
        try:
            text = self.doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern)
            words = text.RangeFromChild(r["el"])
            for wait in (.025, .05, 0):         # the browser works its lines out when it is first asked for them
                lines = words.GetBoundingRectangles() or ()
                if not lines and (own := client().RawViewWalker.GetFirstChildElement(r["el"])):       # Firefox tells them only of the words themselves
                    lines = text.RangeFromChild(own).GetBoundingRectangles() or ()
                if lines:
                    break
                time.sleep(wait)
            left, top, wide, high = lines[:4]
            return (round(left + wide / 2), round(top + high / 2)) if len(lines) > 4 and wide > 4 and high > 4 else None
        except (comtypes.COMError, ValueError, AttributeError):
            return None

    def feel(self, r):
        """Ask ahead what lies at this control, so that the right answer is there by the time it is pressed."""
        try:
            if r.get("web"):
                spot = self.first_line(r) or self.point(r)
                self.felt = spot, self.guess(*spot)
        except (Stop, comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
            pass

    def reach(self, r, clear=True):
        """Where to press so that it arrives at this control. A cookie notice or a popup that lies over it is turned down first."""
        x, y = self.first_line(r) or self.point(r)
        self.left = self.url, self.loading(), overlay.waiting(self.body)
        if not r.get("web"):
            return x, y
        if self.fox:
            self.fold(y)
        try:
            b = r["el"].CurrentBoundingRectangle
            box = b.left, b.top, b.right, b.bottom
            got = self.lands(box, x, y)
            if got is True:
                return x, y
            got = [*zip(got, self.docs)]
            for a, b in ((.85, .25), (.15, .75), (.12, .5), (.88, .5), (.5, .15), (.5, .85)):        # a link over two lines has nothing of itself in the middle
                spot = round(box[0] + a * (box[2] - box[0])), round(box[1] + b * (box[3] - box[1]))
                if self.lands(box, *spot) is True:
                    return spot
            holds, up, walk = [], r["el"], client().RawViewWalker
            while up := walk.GetParentElement(up):
                q = up.CurrentBoundingRectangle
                holds.append(((q.left, q.top, q.right, q.bottom), up.CurrentControlType == 50030))
            over = layer(got, holds)
            if over is None or inside(over, (box[0] - 40, box[1] - 40, box[2] + 40, box[3] + 40)):
                return x, y                     # only its own decoration, such as the drawn part of a tick box
            if knobs.clear_view(self, x, y) and self.lands(box, x, y) is True:      # a bubble that the pointer had brought up
                return x, y
            self.hover(x, y)                    # a video brings its buttons out when the mouse is over it
            if self.lands(box, x, y) is True:
                return x, y
        except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
            return x, y                         # it cannot be told here, so it is pressed as ever
        big = risky(r["label"])                 # "Buy now" under "The price has changed": only a cookie notice is taken away there
        if clear and self.tabs and self.clear_way(over, not big):
            now = self.steady().rows.get(r["id"]) or r
            if wording(now) != wording(r):
                raise Stop(f"that control now says {now['label'][:60]!r}")
            return self.reach(now, False)
        if clear and over[3] - over[1] < .45 * (box_of(self.doc)[3] - box_of(self.doc)[1]) and self.middle(y):
            return self.reach(r, False)         # a bar at the edge
        words = self.lying(over)
        no = (overlay.notice(self.body) or {}).get("no")
        out = [f"[{o['id']}] {o['label']}" for o in ([no] if no else []) + overlay.closer(self.body, over)][:3]
        raise Stop(f"something lies over {r['label'][:60]!r}" + (f": {words!r}" if words else "") + (f"; close it first, with {' or '.join(out)}" if out else ""))

    def lying(self, over):
        """The words on what lies there. A popup often darkens the whole page, so its box holds all the words of the page behind it as well: only those count that a press would arrive at."""
        mid, found = ((over[0] + over[2]) / 2, (over[1] + over[3]) / 2), []
        off = lambda r: abs(r["at"][0] + r["at"][2] - 2 * mid[0]) + abs(r["at"][1] + r["at"][3] - 2 * mid[1])
        there, end = [r for r in self.body if r["role"] == "Text" and inside(r["at"], over)], time.perf_counter() + .3
        for r in sorted(there, key=off):        # what asks him something stands in the middle of it
            if len(found) > 3 or time.perf_counter() > end:
                break
            try:
                if self.lands(r["at"], round((r["at"][0] + r["at"][2]) / 2), round((r["at"][1] + r["at"][3]) / 2)) is True:
                    found.append(r)
            except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):     # it is gone meanwhile
                continue
        return " ".join(r["label"] for r in there if r in found or not found)[:120]

    def clear_way(self, over=None, popups=True):
        """Turn down the cookie notice or close the popup that lies there. Says what it pressed, or nothing.
        What needs his yes anywhere else, such as "Accept only necessary", is not pressed on the way here either."""
        if not over:
            over = box_of(self.doc) if self.doc else (0, 0, 0, 0)
        no = (overlay.notice(self.body) or {}).get("no")
        no = no if no and inside(no["at"], over) else None      # a notice somewhere else on the page is not what is in the way
        for r in ([no] if no else []) + (overlay.closer(self.body, over) if popups else []):
            if FIRST.search(r["label"]) or STRONG.search(r["label"]):
                continue
            try:
                what = self.lying(over)         # first, because it takes a moment, and between looking and pressing there must be none
                x, y = self.point(r)
                if self.lands(r["at"], x, y) is not True:
                    continue
                self.tap(x, y)
                end = time.perf_counter() + 1.5
                while time.perf_counter() < end:
                    time.sleep(.05)
                    if r["id"] not in self.steady().rows:
                        time.sleep(.1)          # it often fades out
                        self.cleared = f"{what!r} lay over the page and was closed with {r['label'][:40]!r}"
                        return r["label"]
            except (Stop, comtypes.COMError, OSError):
                continue
        return None

    def middle(self, y):
        """Scroll so that what is at this height comes to the middle of the page. Says whether it moved."""
        try:
            top, bottom = box_of(self.doc)[1::2]
            p = scrolling(self.doc)
            now, seen = p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize
            to = max(0, min(100, now + 100 * (y - (top + bottom) / 2) / (bottom - top) * seen / max(.5, 100 - seen)))
            if now < 0 or abs(to - now) < .01:
                return False
            p.SetScrollPercent(-1, to)
            time.sleep(.2)
            return True
        except (comtypes.COMError, ValueError, AttributeError):
            return False

    def loading(self):
        """Does the browser say that a page is on its way? Its reload button is a stop button then."""
        known = Known.of(self.at["window_id"])
        if not self.tabs:
            return False
        try:
            if fox(self.at["window_id"]):       # there it is two buttons, and only the one that counts is in the window
                known.reload = known.reload or part(client().ElementFromHandle(self.at["window_id"]), "nav-bar")
                return bool(known.reload) and bool(part(known.reload, "stop-button"))
            if known.reload is None:
                known.reload = client().ElementFromHandle(self.at["window_id"]).FindFirst(4, client().reload) or False
            return bool(known.reload) and bool(re.match(r"stop\b", known.reload.GetCurrentPropertyValue(ABOUT) or "", re.I))
        except comtypes.COMError:
            known.reload = None
            return False

    def coming(self):
        """After a press: is the next page still on its way, or does this one say that it is loading something?"""
        return bool(self.left) and not self.quit() and (self.left[0] == self.url and not self.left[1] and self.loading() or overlay.waiting(self.body) > self.left[2])

    def awake(self, r, wait=.8):
        """A button often lights up a moment after the text before it is typed."""
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            try:
                if r["el"].CurrentIsEnabled:
                    return True
            except comtypes.COMError:
                return False
            time.sleep(.03)
        return False

    def close_tab(self):
        """Close the tab that is showing. Never the window: with one tab left, that is a different request."""
        a, open_ = client(), tabs(self.at["window_id"])
        now = next((t for t in open_ if t["selected"]), None)
        if now is None:
            raise Stop("this window has no tabs")
        if len(open_) < 2:
            raise Stop("it is the only tab, so closing it closes the window; use close for that")
        found = now["el"].FindAll(4, a.CreatePropertyCondition(KIND, 50000))
        inside_ = [found.GetElement(i) for i in range(found.Length)]        # a tab that plays has a button for its sound as well, and in Firefox that is the first one
        x = next((e for e in inside_ if "close" in (e.CurrentClassName or "").casefold()), inside_[0] if len(inside_) == 1 else None)
        if not x and self.vivaldi:
            self.chord("ctrl+w")                # Vivaldi has the button only while a pointer is over the tab
        elif not x:
            raise Stop("this tab has no close button")
        elif (r := x.CurrentBoundingRectangle).right > r.left:                    # a plain click; asking through accessibility would pull the window to the front
            self.tap((r.left + r.right) // 2, (r.top + r.bottom) // 2)
        else:
            x.GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
        end = time.perf_counter() + 2
        while time.perf_counter() < end:
            time.sleep(.05)
            if now["id"] not in [t["id"] for t in tabs(self.at["window_id"])]:
                return
        raise Stop("the tab is still open; the page may be asking something first")

    def fold(self, y):
        """Firefox shows what it suggests under the address field in the same window, over the page. A press on what lies below would open one of those pages, so the list is closed first. What he typed up there stays."""
        end, was, closed = time.perf_counter() + .6, False, False
        while (bar := unfolded(self.at["window_id"])) is not False:
            if bar and y <= bar.CurrentBoundingRectangle.bottom:
                return
            if bar and not closed and self.has_cursor(bar, 0):
                self.key("escape")
                closed = True
            if time.perf_counter() > end:
                raise Stop("the list under the address field is in the way" if bar else "Firefox does not say whether the list under its address field is open")
            time.sleep(.01)
            was = True
        if was:
            time.sleep(.03)                     # pressed at once, it still hits what was there

    @native.single
    def tap(self, x, y, hwnd=None, pause=.012, top=False):
        """top: it is a part of the browser itself and not of the page, such as a line of the list under the address field."""
        self.stir()
        if self.fox and not top:
            self.fold(y)
            if self.other_tab():
                raise Moved("you went to another tab, so nothing was pressed there")
        hwnd, p = hwnd or self.at["window_id"], w.POINT(x, y)
        u.ScreenToClient(hwnd, c.byref(p))
        spot = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF
        me, them, was, out = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None), (c.c_ubyte * 256)(), c.c_size_t()
        if fox(hwnd):
            gecko.wake(hwnd)
            self.ripe()
            for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
                if keys and not top and self.other_tab():       # both of these take a moment
                    raise Moved("you went to another tab, so nothing was pressed there")
                try:
                    self.tell(message, keys, spot, hwnd, keys)
                except Stop:
                    if keys:                    # once it answers again it must not believe that the button is still down
                        u.PostMessageW(hwnd, 0x202, 0, spot)
                        native.FED.pop(self.at["window_id"], None)
                    raise
                time.sleep(pause)
            return
        if u.AttachThreadInput(me, them, True):
            try:
                u.GetKeyboardState(was)
                held = [k for k in native.HANDS if was[k] & 0x80]
                if held:                # he holds ctrl, or the browser never saw him let go of it: a link would open in a new tab
                    free = (c.c_ubyte * 256)(*was)
                    for k in held:
                        free[k] = 0
                    u.SetKeyboardState(free)
                    for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
                        u.SendMessageTimeoutW(hwnd, message, keys, spot, 2, 800, c.byref(out))
                    u.SetKeyboardState(native.as_held(was))
                    return
            finally:
                u.AttachThreadInput(me, them, False)
        for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
            self.tell(message, keys, spot, hwnd)
            time.sleep(pause)

    def aimed(self):
        """Before each key. Nothing may be typed into a page where he is working, and with several windows Firefox would do that, see gecko.wake."""
        if self.fox and not gecko.wake(self.at["window_id"]):
            raise Stop(gecko.why(self.at["window_id"]))

    def reached(self):
        """The same once more while the keyboard is shared with it. To wake it now would end that, so it is only asked."""
        if self.fox and not gecko.active(self.at["window_id"]):
            raise Stop(gecko.why(self.at["window_id"]))

    def apart(self):
        """Can no key be sent to it for that reason? Then a box can still be given its whole text."""
        return self.fox and gecko.elsewhere(self.at["window_id"])

    def ripe(self):
        """Firefox takes no press and no key for a page that has only been there for a tenth of a second, so that nobody hits what he has not seen yet. Nothing says that they are lost."""
        time.sleep(max(0, Known.of(self.at["window_id"]).since + .15 - time.perf_counter()))

    def tell(self, message, a, b, hwnd=None, button=None):
        """A press or a letter for the window. It waits in the window's queue, except in Firefox: that looks through its queue for the letter of each key, does not find it yet,
        and then takes one enter for two. So Firefox gets each one straight away, and has taken it when this is over.
        button: for his mouse, and says whether the left one is down. Firefox asks Windows for that and does not go by the message; and shift, ctrl and alt do not count then."""
        hwnd = hwnd or self.at["window_id"]
        if not fox(hwnd):
            u.PostMessageW(hwnd, message, a, b)
            native.FED.pop(self.at["window_id"], None)
            return
        self.ripe()
        if button is None:                      # last of all: he can go to another window while it waits
            self.aimed()
        me, them, was = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None), (c.c_ubyte * 256)()
        joined = button is not None and u.AttachThreadInput(me, them, True)
        try:
            if joined:
                u.GetKeyboardState(was)
                now = (c.c_ubyte * 256)(*was)
                now[1] = 0x80 if button else 0
                for k in native.HANDS:
                    now[k] = 0
                u.SetKeyboardState(now)
            took = u.SendMessageTimeoutW(hwnd, message, a, b, 2, 3000, c.byref(c.c_size_t()))
        finally:
            if joined:
                u.SetKeyboardState(native.as_held(was))
                u.AttachThreadInput(me, them, False)
        if not took and u.IsWindow(w.HWND(hwnd)):
            raise Stop("Firefox is not answering right now")

    def hover(self, x=None, y=None):
        """Point at the upper middle of the page, where a video is, so that it shows its buttons. His own mouse stays where it is."""
        self.stir()
        if self.doc:
            b, p = self.doc.CurrentBoundingRectangle, w.POINT()
            x, y = x or b.left + int(.35 * (b.right - b.left)), y or b.top + int(.35 * (b.bottom - b.top))
            for step in (12, 5, 0):
                p.x, p.y = x - step, y - step
                u.ScreenToClient(self.at["window_id"], c.byref(p))
                u.PostMessageW(self.at["window_id"], 0x200, 0, (p.y & 0xFFFF) << 16 | p.x & 0xFFFF)
                native.FED.pop(self.at["window_id"], None)
                time.sleep(.015)
            time.sleep(.09)

    def player(self):
        """The volume slider of the one video or stream on this page, or nothing. It is often there without being drawn, so it is asked for by name."""
        if not self.doc:
            self.steady()
        if not self.doc:
            return None
        a = client()
        found = self.doc.FindAll(4, a.CreatePropertyCondition(KIND, 50015))
        hits = [found.GetElement(i) for i in range(min(found.Length, 12))]
        hits = [e for e in hits if re.search(r"\bvolume\b", e.CurrentName or "", re.I)]
        return hits[0] if len(hits) == 1 and (re.search(r"youtube\.com/(?:watch|shorts|live)|twitch\.tv/\w|vimeo\.com/\d|netflix\.com/watch", self.url or "") or self.sounding()) else None

    def sounding(self):
        """Does the browser say that the tab in front is making sound?"""
        a = client()
        strip = Known.of(self.at["window_id"]).strip
        if not strip:
            return False
        found = strip.FindAll(4, a.tab)
        for i in range(found.Length):
            e = found.GetElement(i)
            if e.GetCurrentPropertyValue(PICKED) is True:
                return makes_sound(e)
        return False

    def loud(self, slider, act, to=None):
        """The video's own sound, as its slider and its button do it. Gives the volume it ended up at."""
        button = lambda: next((r for r in self.steady().body if r["role"] == "Button" and re.match(r"(?:un)?mute\b", r["label"], re.I)), None)
        silent = lambda b: b["label"].casefold().startswith("unmute")

        def switch(off):
            self.hover()
            b = button()
            if b and silent(b) != off:
                try:                            # by name, not by place: over an advert a click there opened its website
                    b["el"].GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                except (comtypes.COMError, ValueError):
                    spot = self.point(b)
                    self.hover(*spot)
                    self.tap(*spot)
                end = time.perf_counter() + 1
                while (b := button()) and silent(b) != off and time.perf_counter() < end:
                    time.sleep(.05)
                self.loudness = self.loudness or (None, None)
            if not b or silent(b) != off:
                raise Stop("the video's sound did not change")
        if act in ("mute", "unmute"):
            return switch(act == "mute")
        q = slider.GetCurrentPattern(10003).QueryInterface(U.IUIAutomationRangeValuePattern)
        low, high = q.CurrentMinimum, q.CurrentMaximum
        now = lambda: 100 * (q.CurrentValue - low) / ((high - low) or 1)
        was = now()
        self.loudness = was, now
        want = max(0, min(100, was + 10 if act == "louder" else was - 10 if act == "quieter" else float(to)))

        def settled(old, wait):
            end = time.perf_counter() + wait
            while abs(now() - old) < .5 and time.perf_counter() < end:
                time.sleep(.02)
            time.sleep(.04)
            return now()
        self.stir()
        try:
            q.SetValue(low + want / 100 * (high - low))     # a plain slider takes this
        except comtypes.COMError:
            pass
        if abs(want - was) >= 1 and abs(settled(was, .1) - want) > 1:
            def focus():                        # it returns seconds later, long after the slider has the keyboard
                comtypes.CoInitializeEx(0)
                try:
                    slider.SetFocus()
                except comtypes.COMError:
                    pass
            if not slider.CurrentHasKeyboardFocus:
                threading.Thread(target=focus, daemon=True).start()
            end = time.perf_counter() + 3       # usually a third of a second, more while the page is still loading
            while not slider.CurrentHasKeyboardFocus and time.perf_counter() < end:
                time.sleep(.02)
            if not slider.CurrentHasKeyboardFocus:
                raise Stop("the video's volume cannot be reached")
            step = 0
            for _ in range(4):                  # one press shows how far a press goes; then the rest at once
                left, at = want - now(), now()
                if abs(left) <= max(1, step / 2):
                    break
                for _ in range(max(1, round(abs(left) / step)) if step else 1):
                    self.key("up" if left > 0 else "down")
                    time.sleep(.008)
                step = step or abs(settled(at, .5) - at)
                settled(at, .3)
                if not step:
                    break
            if abs(now() - want) > max(3, step / 2 + .5):
                raise Stop("the video's volume did not change")
        if want:
            self.hover()
            b = button()
            if b and silent(b):
                switch(False)
        return round(now())

    def click(self, r):
        if not r["web"] and r["role"] == "TabItem":
            if not r.get("selected"):
                import deck
                deck.leave(self)
            b = r["el"].CurrentBoundingRectangle
            if not self.fox and b.right - b.left > 24 and not u.IsIconic(w.HWND(self.at["window_id"])) and not r["el"].CurrentIsOffscreen:       # with many tabs, Firefox has arrows over the first and the last one
                return self.tap((b.left + b.right) // 2 - 8, (b.top + b.bottom) // 2, pause=0)      # left of its close button. No pause: if his mouse moved in it, Vivaldi took the press for a drag and tore the tab off into a window of its own
            p = r["el"].GetCurrentPattern(10010)
            if p:
                self.stir()
                p.QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
                return
        if not self.video(r) and not self.press(r):
            self.tap(*self.reach(r), r.get("win"), **{} if r["web"] else dict(top=True))

    def video(self, r):
        """A video on YouTube is opened by its link, and by its address when that link leads somewhere else by now. Never by the place where it lies: an advert that slides in there would get the press. Gives whether it was one."""
        if not r.get("web") or r["role"] != "Hyperlink" or not OF_YOUTUBE.match(getattr(self, "url", "") or "") or not A_VIDEO.match(r.get("value") or ""):
            return False
        if not self.press(r):
            still = self.staying()
            try:                                # that the link leads somewhere else can also mean that he went to another tab, and the address would open in that one
                now = showing(client().ElementFromHandle(self.at["window_id"]), self.at["window_id"])
                mine = bool(now and self.doc and client().CompareElements(now, self.doc))
            except comtypes.COMError:
                mine = False
            if not mine:
                raise Moved("another page is in front by now, so I did not open the video there. Say it again where you want it")
            self.visit(r["value"], still)
        return True

    def press(self, r):
        """A video on YouTube, or its play button, is pressed itself and not the place where it lies: an advert that slides in at that moment would get the press. Gives whether it was."""
        if not r.get("web") or not OF_YOUTUBE.match(getattr(self, "url", "") or ""):
            return False
        try:
            if r["role"] == "Hyperlink" and A_VIDEO.match(r.get("value") or ""):
                if r["el"].GetCurrentPropertyValue(VALUE) != r["value"]:
                    return False                # the page uses this row for another video by now
            elif r["role"] != "Button" or not re.match(r"(?i)play\b", r["el"].CurrentName or "") or "ytp-" not in (r["el"].CurrentClassName or ""):
                return False
            self.stir()
            r["el"].GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
            import deck
            deck.begun(self)
            return True
        except (comtypes.COMError, ValueError, AttributeError):
            return False

    @contextlib.contextmanager
    def held(self, keys=()):
        """Meanwhile this window believes that these keys are held, and no others. It would count in what he holds for something else, also while he types in another program: shift for a capital there makes shift+enter of enter and ctrl+shift+a of ctrl+a, and ctrl for a copy there makes ctrl+enter, which sends in many mails and chats. His own keyboard never sees it."""
        me, them, end = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(w.HWND(self.at["window_id"]), None), time.perf_counter() + 2
        while u.GetWindowThreadProcessId(u.GetForegroundWindow(), None) == them and any(u.GetAsyncKeyState(k) & 0x8000 for k in native.HANDS[:5]):       # he presses something in this very browser: all its windows share one keyboard, and there it has to count
            if time.perf_counter() > end:
                raise Deaf("he is holding shift, ctrl or alt in this browser right now, so nothing was pressed")
            time.sleep(.01)
        with native.JOINED:
            if not u.AttachThreadInput(me, them, True):
                raise Deaf("the window does not take shortcuts right now")
            now = (c.c_ubyte * 256)()
            try:
                u.GetKeyboardState(now)
                for k in native.HANDS:
                    now[k] = 0x80 if k in keys else 0
                u.SetKeyboardState(now)
                yield
            finally:
                u.SetKeyboardState(native.as_held(now))
                u.AttachThreadInput(me, them, False)

    def hears(self, again=False):
        """Does the window take what is handed over to it? That overtakes what still waits in its queue, such as a click, so those have their turn first. No: it is gone.
        again: they had it, and this is only about now."""
        hwnd, out = w.HWND(self.at["window_id"]), c.c_size_t()
        again = again or time.perf_counter() - native.FED.get(self.at["window_id"], 0) < .3
        for _ in range(1 if again else 4):
            again or time.sleep(.001)
            if not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 5000, c.byref(out)):
                if u.IsWindow(hwnd):
                    raise Deaf("the window does not answer right now, so nothing was pressed")
                return False
        return True

    def stroke(self, code, letter=0, held=()):
        """A key, its letter, and the key up again. Handed over: from a key in its queue a browser makes the letter by itself, and with one beside it enter sent a form twice. Firefox makes that of enter, tab, escape and backspace in any case."""
        hwnd, scan, out = w.HWND(self.at["window_id"]), u.MapVirtualKeyW(code, 0), c.c_size_t()
        wide = 1 << 24 if code in (33, 34, 35, 36, 37, 38, 39, 40, 46) else 0
        down, up = (0x104, 0x105) if 18 in held and 17 not in held else (0x100, 0x101)
        left = [(down, code, 1 | scan << 16 | wide), *[(0x102, letter, 1 | scan << 16)] * (letter > 0 and not (self.fox and letter in (8, 9, 13, 27))), (up, code, 1 | scan << 16 | wide | 3 << 30)]
        if self.fox:
            self.ripe()
        self.aimed()
        if not self.hears():
            return
        takes = lambda m, ms: u.SendMessageTimeoutW(hwnd, *m, 2, ms, c.byref(out))
        try:
            with self.held(held):
                if not self.hears(True):
                    return
                self.reached()                  # to wait until he lets go can take a moment, and he can be in another window of it by now
                for n, m in enumerate(left):
                    if takes(m, 800):
                        continue
                    native.FED.pop(self.at["window_id"], None)
                    if not u.IsWindow(hwnd):    # the key closed it
                        return
                    took, last = takes((0, 0, 0), 200), m is left[-1]       # a question that the key opened keeps it busy, but answers. A window that hangs does not, and never gets what it did not take
                    if took and not last or n and not took:
                        u.PostMessageW(hwnd, *left[-1])         # no key stays down
                    if not took and not last:
                        raise Deaf("the window stopped answering, so perhaps that key did not arrive")
                    return
        except Deaf:
            if u.IsWindow(hwnd):
                raise
            return                              # it closed meanwhile
        native.FED[self.at["window_id"]] = time.perf_counter()

    def chord(self, keys):
        """A key with ctrl, shift or alt held, for this window only: the user's own keyboard never sees it."""
        self.stir()
        *mods, last = [k.strip().casefold() for k in keys.split("+")]
        held = [dict(ctrl=17, control=17, shift=16, alt=18).get(m) for m in mods]
        code = KEYS.get(last) or (ord(last.upper()) if len(last) == 1 and last.isalnum() else None)
        if None in held or code is None:
            raise Stop(f"the keys {keys!r} cannot be pressed here")
        letter = 0
        if code == 13 and held in ([], [16]):
            letter = 13
        elif held in ([], [16]) and len(last) == 1 and (last.isalpha() or not held):       # as a keyboard does it: some pages wait for the letter and not for the key. One that took the key is sent no letter, Chrome sees to that
            letter = ord(last.upper() if held else last)
        self.stroke(code, letter, held)

    def lines(self, r):
        """Does this box hold more than one line? Firefox says it only in the language of screen readers. If it does not say it there either, it is one that has a line break in it, or an editor of the
        page's own or a high box that is not there to search. What is not certain counts as one line: a new line becomes a space then, but shift+enter would send the form."""
        try:
            if "multiline=true" in (r["el"].CurrentAriaProperties or ""):
                return True
        except comtypes.COMError:
            return False
        if r.get("is_password") or not self.fox:
            return False
        if told := r.get("web") and self.states(r) & 0x2200:
            return told & 0x200 > 0
        if r["role"] != "Edit":
            return False
        if "\n" in self.value_of(r):
            return True
        high = r["at"][3] - r["at"][1] > 90 * (u.GetDpiForWindow(w.HWND(self.at["window_id"])) or 96) / 96
        return (high or bool(r.get("plain"))) and not SEARCHY.search(f"{r['label']} {r.get('hint') or ''}")

    def states(self, r):
        """What Firefox says about a box in the language of screen readers, for which Windows has a translator. If it cannot be told: nothing."""
        try:
            spot = self.point(r)
            for wait in (.02, .05, .1, 0):
                hit = self.guess(*spot)
                hit = hit and hit.accHitTest(*spot)
                if hit and not isinstance(hit, int):
                    break
                time.sleep(wait)
            for _ in range(8):                  # from the words in it to the box itself
                hit = hit.QueryInterface(U.IAccessible)
                said = hit.QueryInterface(Provider).QueryService(c.byref(U.IAccessible._iid_), c.byref(IAccessible2._iid_)).QueryInterface(IAccessible2).states()
                if said & 0x2200:               # one line, or several
                    left, top, wide, high = hit.accLocation(0)
                    return said if inside(r["at"], (left, top, left + wide, top + high)) or inside((left, top, left + wide, top + high), box_of(r["el"])) else 0
                hit = hit.accParent
        except (Stop, comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
            pass
        return 0

    def write(self, text, many, more=False, box=None, line="", still=None, bar=False):
        """Type. A new line is shift+enter where the box has lines, because a bare enter sends in many chats; elsewhere it is a space.
        more: this goes on where the last piece ended, and whoever says so looks whether the cursor is still there. Else that is done here, in Firefox, before each piece.
        box: this is typed at the end of that one, so it can be read what its editor puts there by itself. line: what its last line has in it already.
        still: says whether the cursor is where it has to be. Without that it has to stay where it is now. bar: that is the address field, which all tabs share, so there it is asked before each letter."""
        if self.fox and not more:
            still, bar = (still, bar) if still else self.rooted()
            afresh(self, line)
            if (sent := self.pieces(text if bar else BITS.findall(text), many, still, box=box)) < len(text):
                raise Moved(f"{'only a part of the text was typed' if sent else 'nothing was typed'}: the cursor went on to another box")
            if self.signs:
                self.unsign(box)
            return
        self.spaced = more and self.spaced
        if not more:
            afresh(self, line)
        parts = text.replace("\r", "").split("\n")
        if not many:
            return self.chars(" ".join(parts))
        over = self.quit()                      # a stop from before is not about this: he may be dictating by now
        for n, part in enumerate(parts):
            if n:
                if self.quit() and not over:
                    raise Stop("he said stop in the middle of the text")
                if self.signs:                  # an empty line ends the list
                    self.unsign(box)
                listed, last, self.line, self.signs = LISTED.match(self.line), self.line, "", None
                kind = listed and (numbered(listed[0]), listed[1] > "", listed[2] > "")      # an editor can take a dash for a list, and not one that is set in, or one to tick off
                asks = box and listed and kind not in self.unsigned
                before = asks and self.by_now(box, last[listed.end():])
                if box and self.gone_from(box):
                    raise Astray("the cursor went to another box while I was typing, so I stopped there")
                time.sleep(.05)
                self.chord("shift+enter")
                time.sleep(.03)
                if asks and not (sign := self.signed(box, before)):
                    if before.rpartition("\n")[2].strip().casefold() == last[listed.end():].strip().casefold() > "":
                        sign = listed[0]        # it took the sign for itself and draws a dot that is no letter. The next line has one, too
                    else:
                        self.unsigned.add(kind)
                self.signs = asks and sign and (sign, listed[1]) or None
            sign, there = LISTED.match(part), self.signs or not n and READY.search(self.line) and (self.line, "")
            if part and there:                  # the editor has begun this line with a sign already, or it stood there before
                if sign and numbered(sign[0]) == numbered(there[0]) and sign[1] == there[1] and ("[" in there[0] or not sign[2]) and ("[ ]" in sign[0]) == ("[ ]" in there[0]):
                    part = part[sign.end():]
                    self.line = sign[0]
                elif self.signs:
                    self.unsign(box)
                self.signs = None
            if box and part and self.gone_from(box):
                raise Astray("the cursor went to another box while I was typing, so I stopped there")
            self.line += part
            for bit in filter(None, NAMED.split(part)):
                old = {r["id"] for r in self.body}
                self.chars(bit[1:] if self.spaced and bit[0] == " " else bit)
                self.spaced = bool(NAMED.fullmatch(bit)) and self.mention(bit[1:], old)
        if self.signs and not more:             # it ended with a new line, and the editor began that one
            self.unsign(box)

    def by_now(self, box, end):
        """What is in the box, once it shows this at its end: it can need a moment for the last letters. One that shows them in its own way, such as a name as a button, is not waited for at every line."""
        till, end = time.perf_counter() + .3 * self.as_typed, end.strip().casefold()
        while not (now := self.value_of(box)).strip().casefold().endswith(end):
            if time.perf_counter() > till:
                self.as_typed = False
                break
            time.sleep(.01)
        return now

    def signed(self, box, before):
        """The next dash or number of the list, if the editor began the new line with that by itself. Nothing: this one does not do that. before: what was in the box, for one that shows the new line itself late."""
        end = time.perf_counter() + .4
        while time.perf_counter() < end:
            now = self.value_of(box)
            if now != before:
                if there := READY.search(now):
                    return there[0].strip()
                before, end = now, min(end, time.perf_counter() + .2)
            time.sleep(.01)
        return ""

    def astray(self, box):
        """Is the cursor on something else than this box, a part of it or what stands around it? He may have clicked there by now, and a letter or a mail of his would go with the next backspace.
        Only a yes that lasts is one: a page can need a moment to say where the cursor is.
        In Firefox the box may be drawn anew after the press: then "mine" in it is the one that aim() found in its place."""
        el, end = box["el"], time.perf_counter() + .3
        while True:
            try:
                away = self.up_there() or (not self.cursor_in(box, box.get("mine")) if self.fox else not el.CurrentHasKeyboardFocus and (not (e := self.focused()) or not self.kin(el, e)))
            except comtypes.COMError:           # the page has taken it away
                away = True
            if not away or time.perf_counter() > end:
                return away
            time.sleep(.03)

    def gone_from(self, box):
        """The same before what is typed, where only another box counts, or the address field: a page can put a new box in the place of this one while it is written in."""
        try:
            if self.up_there():
                return True
            if self.fox:
                return self.astray(box)
            if box["el"].CurrentHasKeyboardFocus:
                return False
            e = self.writes_in()
            return bool(e) and not self.kin(box["el"], e) and self.astray(box)
        except comtypes.COMError:
            return False

    def up_there(self):
        """Is the cursor in the address field? The page goes on saying that it is in a box of its own."""
        try:
            self.topbar = field(self.at["window_id"]) if self.topbar is False else self.topbar
            return bool(self.topbar and self.topbar.CurrentHasKeyboardFocus)
        except comtypes.COMError:
            self.topbar = False
            return False

    def focused(self):
        return self.doc and self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))

    def kin(self, el, e):
        """Is e this box, a part of it, what stands around it, or what is chosen in the list under it? The page as a whole is not: then the cursor is in no box."""
        a = client()
        if e.CurrentControlType == 50030 and e.GetCurrentPropertyValue(READONLY) is True:
            return False
        if e.CurrentControlType in (50007, 50011) and self.under(el, e):
            return True
        for up, other in ((e, el), (el, e)):
            for _ in range(12):
                if not up:
                    break
                if a.CompareElements(up, other):
                    return True
                up = a.RawViewWalker.GetParentElement(up)
        return False

    @staticmethod
    def under(el, e):
        """Is this an entry of the list that has opened under this box? While he goes through one with the arrows, the page says that the cursor is on the entry, and it is in the box all the same.
        The box names its list. If it does not, then it says that one is open, and the entry is one that cannot have the cursor itself."""
        a, b, r = client(), el.CurrentBoundingRectangle, e.CurrentBoundingRectangle
        if not e.CurrentIsKeyboardFocusable:
            return r.left < b.right and r.right > b.left and bool(re.search(r"expanded=true|autocomplete=(?:list|both)|haspopup=(?!false)", el.CurrentAriaProperties or ""))
        try:
            its = el.GetCurrentPropertyValue(LISTS).QueryInterface(U.IUIAutomationElementArray)
        except (AttributeError, ValueError):
            return False
        for i in range(its.Length):
            up = e
            for _ in range(8):
                if not up:
                    break
                if a.CompareElements(up, its.GetElement(i)):
                    return True
                up = a.RawViewWalker.GetParentElement(up)
        return False

    def wipe(self, box, had, all_of_it=False):
        """What is selected goes. Only needed when nothing takes its place, or when it is a list: in many editors its first sign would stay, and the new text would begin behind it."""
        listed = LISTED.match(had + " x")
        if listed or all_of_it:
            if self.astray(box):
                raise Astray("the cursor went somewhere else at that moment, so nothing was typed")
            self.key("backspace")
            if listed:
                time.sleep(.05)
                self.unsign(box)

    def unsign(self, box):
        """What comes now does not belong to the list any more: the sign goes away again. Where it is made of letters, all of its line is marked first. Where it is drawn, there is nothing to mark, and backspace ends the list."""
        inside = self.bare_line(box)[:1] in (" ", "\t")
        for n in range(4):
            last = self.bare_line(box)
            if not (READY.search(self.value_of(box)) or n and inside and last and not last.strip(" \t") or not n and self.signs and not last):
                break
            if self.astray(box):
                raise Astray("the cursor went somewhere else while I was typing, so I stopped there")
            self.chord("shift+home")
            self.key("backspace")
            time.sleep(.05)
        self.signs = None

    def bare_line(self, box):
        """The last line of a box with the spaces in it, if it says those."""
        with contextlib.suppress(comtypes.COMError):
            return re.sub("[\u200b\ufeff\r]", "", box["el"].GetCurrentPropertyValue(VALUE) or "").rpartition("\n")[2]
        return ""

    def waits(self, box, had):
        """Does it end with the sign of a list and nothing behind it, so that what comes belongs there? "5." alone is only that if a space follows, and the box says whether one does."""
        return bool(READY.search(had)) and (self.bare_line(box)[-1:].isspace() or had[-1] in "\u2022\u25e6\u25aa\u2023")

    def pieces(self, bits, many, still, spaced=False, box=None):
        """Type them one after the other, as long as still() says that the cursor is where it was. Gives how many letters were sent. box: see write(). Whoever begins a text calls afresh() before."""
        sent, self.spaced, over, named = 0, spaced, self.quit(), False
        for bit in bits:
            if self.quit() and not over:
                raise Stop("he said stop in the middle of the text")
            end = time.perf_counter() + .5 * named          # a name was taken from a list, and the box has the cursor back a moment later
            while not (here := still()) and time.perf_counter() < end:
                time.sleep(.02)
            if not here:
                break
            try:
                self.write(bit, many, True, box)
            except Astray:                      # nothing of this piece was typed
                break
            sent, named = sent + len(bit), "@" in bit
        return sent

    def rooted(self):
        """Firefox: (a function that says whether the cursor is still where it is now, whether that is the address field)."""
        old, away, bar = {x["id"] for x in self.body}, self.leaving(), field(self.at["window_id"])
        bar = bar if bar and self.has_cursor(bar, 0) else None
        if not bar and (e := self.writes_in()):
            return lambda: self.cursor_in(dict(el=e), e), False

        def still():
            """In no box: then it can be one that opens for the first letter, but not one that was there already."""
            e = not away() and not bar and self.writes_in()
            return not away() and (self.has_cursor(bar, 0) if bar else not e or self.known_page.number(tuple(e.GetRuntimeId())) not in old)
        return still, bool(bar)

    def offers(self, word, box, first=True):
        """The entries of a list that popped up at the text cursor, for what was just typed: people after "@", emoji after ":", commands after "/".
        It opens over or under the box. A list of chats beside it has names in it, too, and pressing one would open that chat."""
        name = lambda r: r["label"].casefold()
        fits = lambda r: re.match(rf"\W*{re.escape(word.casefold())}(?![\w-])", name(r)) and ("@" not in name(r) or re.search(rf"@{re.escape(word.casefold())}(?![\w.-])", name(r))) if first else word.casefold() in name(r)
        return [r for r in self.steady().body if r["role"] == "ListItem" and r["selected"] is not None and r["at"][0] < box["at"][2] and r["at"][2] > box["at"][0] and fits(r)]

    def mention(self, name, old):
        """After "@Ada" a chat offers the people it knows. Take Ada from its list, or nobody hears of it. If several fit, the text stays as it is.
        old: what was there before the name was typed, so it is no answer to it. Says whether the app put a space behind the name."""
        end, hits, box = time.perf_counter() + (.7 if self.lists else .15), [], self.cursor()
        while box and not hits and time.perf_counter() < end:
            time.sleep(.04)
            hits = [r for r in self.offers(name, box) if r["id"] not in old]
        self.lists = bool(hits)                 # a box that offers nobody is not waited for at every name
        exact = [r for r in hits if r["label"].casefold() == name.casefold()] or hits
        if len(exact) != 1:
            return False
        self.tap(*self.point(exact[0]))
        end = time.perf_counter() + .6
        while time.perf_counter() < end and self.offers(name, box):
            time.sleep(.03)
        box = self.cursor()
        try:
            return bool(box) and re.sub("[\u200b\ufeff]", "", box["el"].GetCurrentPropertyValue(VALUE) or "")[-1:] in (" ", "\u00a0")
        except comtypes.COMError:
            return False

    def picking(self):
        """What enter would pick instead of sending, because a list is open over the message box. Nothing if no such list is open."""
        at = self.cursor()                      # with such a list open, its marked entry can count as the place of the cursor
        known = self.known_page
        for box in [at] if at and at["role"] == "Edit" else [r for r in self.body if r["role"] == "Edit"] if at and at["role"] == "ListItem" else []:
            last = re.search(r"(?:^|\s)[@:/#]([\w+-]+)$", self.value_of(box))
            if last and self.lines(box):
                found = self.offers(last[1], box, False)
                now = self.value_of(box), [r["label"] for r in found]
                known.told = None if known.told == now else now         # still there after this was said once: then it is no list that enter picks from
                return found if known.told else []
        return []

    def pictures(self, r):
        try:
            return r["el"].FindAll(4, client().CreatePropertyCondition(KIND, 50006)).Length
        except comtypes.COMError:
            return 0

    def says(self, r, text):
        """What is in the box, for the question before it is sent. Emoji that became pictures are only in what was typed; pictures that nobody typed are counted."""
        now, seen = self.value_of(r), self.pictures(r)
        said = text and seen and not re.search(EMOJI, now, re.I) and self.took(r, text, now) or now or text
        more = seen - len(re.findall(r":[a-z0-9_+-]{2,}:|[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]", said, re.I))
        return said, f" (and {more} emoji or picture{'s' * (more > 1)})" if more > 0 else ""

    def took(self, r, text, now=None, part=False, less=0):
        """Does the box hold this text? Emoji may have become pictures by now, if there are as many of them. Gives it with the names that were filled in. less: pictures that stood there before."""
        now = self.value_of(r) if now is None else now
        hit, many = same(text, now, part), len(re.findall(EMOJI, text, re.I))
        return hit if hit and (not many or len(re.findall(EMOJI, now, re.I)) + self.pictures(r) - less >= many) else ""

    def mixed(self, r):
        """Firefox: would this box lose something if it were given its text anew? Of an editor of the page's own only the beginning is read."""
        try:
            return bool(r.get("plain")) or knobs.mixed(r["el"])
        except comtypes.COMError:
            return True

    def add(self, r, value):
        """Type after what is already in the box."""
        had, seen, many, said = self.all_of(r), self.pictures(r), self.lines(r), value
        waits = self.waits(r, had)              # a sign with nothing behind it waits for this
        value = ("" if not (had or seen) or had[-1:].isspace() or value[:1] in "\n ,.;:!?" or waits else "\n" if many else " ") + value
        whole = had + " " * (waits and not had[-1:].isspace()) + value
        plain = lambda: not ((had.strip() or seen) and self.mixed(r))       # else it would lose its links and pictures
        if self.apart():
            plain() or self.aimed()
            return self.set(r, whole)
        if not (mine := self.aim(r)):           # typed now, it would end up where he was writing
            if plain():
                return self.anew(r, whole)
            raise Stop(f"{r['label']!r} did not take the cursor, so nothing was typed")
        if had or seen:
            self.chord("ctrl+end")
            time.sleep(.15)
        if (sent := self.letters(r, mine, value, many, had.rpartition("\n")[2])) < len(value):
            return self.finish(r, had, said, max(0, sent - len(value) + len(said)), many, seen)
        was, end = " ".join(had.split()), time.perf_counter() + 1.2 + len(value) / 1000
        while time.perf_counter() < end:
            time.sleep(.03)
            shown = " ".join(self.all_of(r).split())
            new = beyond(had, shown)            # the same words can have stood there before
            if (not self.fox or shown.casefold().startswith(was.casefold())) and self.took(r, value, new, True if new == shown else "start", seen) and len(shown) >= len(was):
                return
        raise Stop(f"the box shows {shown[-80:]!r} at its end, not what was typed")

    def pour(self, r, flow, add, here, check):
        """Type a text while it is still being written. If he clicks somewhere else meanwhile, nothing more is typed until all of it is there."""
        if not r or r["role"] not in ("Edit", "Document"):
            raise Stop("there is no box to type into")
        if self.apart():
            if here:
                self.aimed()
            return (self.add if add else self.set)(r, flow.whole(check))
        had, many, seen = self.all_of(r), self.lines(r), self.pictures(r)
        flat = lambda t: " ".join(t.split()).casefold()
        waits, mine = bool(add and not here and self.waits(r, had)), not here and self.aim(r)
        lost = not here and not mine
        if not here and not lost:
            full = had or seen
            if full and add:
                self.chord("ctrl+end")
                time.sleep(.15)
            elif full:
                try:
                    self.mark(r, had, mine)
                    time.sleep(.25)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.set(r, flow.whole(check))
        gap = "" if here or not add or not had or had[-1:].isspace() or flow.text[:1] and flow.text[0] in "\n ,.;:!?" or waits else "\n" if many else " "
        last, held, self.spaced, done, before, box = 0.0, "", False, -len(gap), " " if waits and not had[-1:].isspace() else gap, None if here else dict(r, mine=mine)
        afresh(self, had.rpartition("\n")[2] if add and not here else "")
        try:
            if had and not here and not add and not lost:
                self.wipe(box, had)
        except Astray:
            lost = True
        for piece in itertools.chain(flow.pieces(check), [""]):
            piece, held = held + piece, ""
            if piece and (half := HALF.search(piece)) and not flow.over:         # half a name, or the sign of a list: wait for the rest of it
                piece, held = piece[:half.start()], piece[half.start():]
            if lost or not piece:
                continue
            time.sleep(max(0, last + .03 - time.perf_counter()))
            last = time.perf_counter()
            if gap and piece[0] in "\n ,.;:!?":         # known only now: at the beginning there may be no letter of it yet
                gap, done, before = "", 0, ""
            sent = self.pieces(BITS.findall(gap + piece), many, lambda: self.stays(r, mine), self.spaced, box)
            done, lost, gap = done + sent, sent < len(gap + piece), ""
        try:
            if self.signs and not lost:         # it ended with a new line, and the editor began that one
                self.unsign(box)
        except Astray:
            lost = True
        text = flow.text
        end = time.perf_counter() + 1.2 + len(text) / 1000
        while not lost and time.perf_counter() < end:
            shown = " ".join(self.all_of(r).split())
            now, new = flat(shown), beyond(had, shown) if add and not here else shown
            if add and not here and not now.startswith(flat(had)):       # the same words can have stood there before, or he writes in it as well. Or its editor made a dot of a dash that was there: then all of it has to fit
                there = self.took(r, had + before + text, shown)
            else:
                there = self.took(r, text, new, True if new == shown else "start", seen if add and not here else 0)
            if there and (add or len(now) <= len(flat(text)) + 2 or self.took(r, text, now)):
                return
            time.sleep(.03)
        if here:
            raise Stop("not all of the text arrived where the cursor was")
        if text[:1] and text[0] in "\n ,.;:!?":
            before = ""
        if add and (had or self.pictures(r)):
            if self.fox and done <= 0 and flat(self.all_of(r)) == flat(had) and not self.mixed(r):       # it never had the cursor, and loses nothing when it is given its whole text
                return self.anew(r, had + before + text)
            return self.finish(r, had, text, max(0, done), many, seen)
        self.set(r, text)

    def finish(self, r, had, text, done, many, seen=0):
        """What was added to a box is not all there yet. Given its whole text anew the box would lose its links, pictures and bold words, and what he wrote in it meanwhile. had: what was in it before, and seen: how many pictures; done: how many letters
        of the text were sent. If that is all of them, they are only waited for: a busy page takes them seconds later and shows nothing meanwhile, and typed again they would be there
        twice. If the cursor went to another box, all that was sent before is in this one by then, so what is missing goes behind it. When it cannot be told what that is, nothing."""
        flat = lambda t: " ".join(t.split()).casefold()
        was, long = flat(had), 3 + len(text) * .03

        def behind(want, wait):
            """What stands behind the old text once all of `want` is there, or nothing has come for so long. None: the old text is another one by now, or it does not come to rest."""
            last, since, end = None, time.perf_counter(), time.perf_counter() + wait + 12
            while (t := time.perf_counter()) < end and not self.quit():
                now = self.all_of(r)
                if text[done:] and not READY.search(had) and not READY.search(want):
                    now = READY.sub("", now)    # the editor has begun the next line of a list already
                now = flat(now)
                now = now[len(was):].strip() if now.startswith(was) else None
                if now != last:
                    last, since = now, t
                if now and self.took(r, want, now, less=seen) or t - since > (min(2, wait) if now and len(now) > .9 * len(flat(want)) else wait):        # so long, but not the same: the editor writes it in its own way
                    return now
                time.sleep(.03)
            return None
        now = behind(text[:done], 1 if text[done:] else long)
        got = None if now is None else done if not text[done:] else next((n for n in range(done, -1, -1) if (same(text[:n], now) if text[:n].strip() else not now)), None)
        if got is None:
            raise Stop(f"not all of the text arrived in {r['label']!r}, and it does not show how much. What stood there before is still there")
        if got < done:
            done = len(text[:got].rstrip())
        if text[done:]:
            if self.fox and (bar := field(self.at["window_id"])) and self.has_cursor(bar, 0):
                raise Stop(f"{'only a part' if done else 'nothing'} of the text is in {r['label']!r}: the cursor is in the address field now")
            if not (mine := self.aim(r)) or not self.fox and self.elsewhere(r):
                raise Stop(f"{'only a part' if done else 'nothing'} of the text is in {r['label']!r}: the cursor went on to another box")
            self.chord("ctrl+end")
            time.sleep(.15)
            old = self.all_of(r)                # the new line can be there already
            rest = ("" if done or not had or old[-1:].isspace() or text[:1] in "\n ,.;:!?" else "\n" if many else " ") + text[done:]
            line, box = old.rpartition("\n")[2], dict(r, mine=mine)
            if done and self.waits(r, old):     # the new line is there, with the sign that the editor put in it
                rest = rest.removeprefix("\n")
                if not LISTED.match(rest):
                    self.unsign(box)
                    line = ""
            afresh(self, line)
            if self.pieces(BITS.findall(rest), many, lambda: self.stays(r, mine), box=box) < len(rest):         # in every browser: by now it is known that something went wrong
                raise Stop(f"only a part of the text is in {r['label']!r}: the cursor went on to another box")
            if self.signs:
                self.unsign(box)
            if (now := behind(text, long)) and self.took(r, text, now, less=seen):
                return
        elif self.took(r, text, now, less=seen):
            return
        raise Stop(f"not all of the text arrived in {r['label']!r}. What stood there before is still there")

    @staticmethod
    def holds_cursor(r):
        try:
            return bool(r["el"].CurrentHasKeyboardFocus)
        except comtypes.COMError:
            return False

    def chars(self, text, stay=lambda: None):
        """stay: looks before each letter whether the cursor is still where it has to be.
        Every letter is taken before the next one goes. Left in the window's queue, they would come after the enter that is handed over behind them. In Firefox it is also looked before each one
        whether he is in another of its windows, which would get it."""
        self.stir()
        self.aimed()
        hwnd, out, taken, over = w.HWND(self.at["window_id"]), c.c_size_t(), self.hears(), self.quit()
        for n, letter in enumerate(text):
            stay()
            if n % 20 == 19 and self.quit() and not over:
                raise Stop("he said stop in the middle of the text")
            raw = letter.encode("utf-16-le")
            codes = [raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2)]
            if self.fox:
                self.ripe()
                self.aimed()
            with self.held() if any(u.GetAsyncKeyState(k) & 0x8000 for k in native.HANDS[1:5]) else contextlib.nullcontext():       # with ctrl, alt or the Windows key down a letter is none
                self.reached()                  # to wait until he lets go can take a moment
                if self.fox and len(codes) > 1:
                    self.emoji(*codes)
                else:
                    taken = taken and all(u.SendMessageTimeoutW(hwnd, 0x102, x, 1, 2, 5000, c.byref(out)) for x in codes)
            if not taken:
                raise Deaf("the window stopped taking letters, so perhaps not all of the text has arrived")
        native.FED[self.at["window_id"]] = time.perf_counter()

    def digits(self, text):
        """A number, into one field of a date. Firefox goes by the keys there, and those of the number block are the same on every keyboard."""
        if not self.fox:
            return self.chars(text)
        for x in text:
            self.stroke(0x60 + int(x))

    def emoji(self, high, low):
        """For Windows an emoji is two letters. Firefox drops a half that comes alone, and takes both when they wait behind a key in its queue. So they have to be there before it gets to that key:
        some messages that mean nothing go in front, and nothing comes in between while these are sent, neither another thread here nor another program. Without that, one emoji in 50 was lost on a PC
        with few cores. Whoever calls has just looked where the cursor is. The next letter, which goes straight in, waits until the queue is empty."""
        hwnd, out = self.at["window_id"], c.byref(c.c_size_t())
        all_ = *((hwnd, 0, 0, 0),) * 24, (hwnd, 0x100, 0xE7, 1), (hwnd, 0x102, high, 1), (hwnd, 0x102, low, 1), (hwnd, 0x101, 0xE7, 1 | 3 << 30)
        me = native.k.GetCurrentThread()
        was, columns = native.k.GetThreadPriority(me), tuple(zip(*all_))
        native.k.SetThreadPriority(me, 15)        # before all others, for less than a thousandth of a second
        try:
            deque(map(at_once, *columns), maxlen=0)
        finally:
            native.k.SetThreadPriority(me, was)
        for _ in range(40):                     # each answer means that it has been at its queue once more
            if not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 3000, out):
                raise Deaf("Firefox is not answering right now")

    def writes_in(self):
        """The box on this page that has the cursor, also while another window is in front. False: the cursor is in no box. Nothing: nobody knows."""
        if self.fox and not gecko.active(self.at["window_id"]):
            return None
        try:
            e = self.doc and self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))
            if not e:
                return False if self.doc else None
            return e if e.CurrentControlType in (50003, 50004) or editor(e) and (self.fox or e.GetCurrentPropertyValue(READONLY) is not True) else False
        except (comtypes.COMError, AttributeError):
            return None

    def with_cursor(self):
        """Firefox: what has the cursor in this window, a box or not, on the page or around it. Quick while the window is in front. Nothing: nobody knows."""
        hwnd = self.at["window_id"]
        if gecko.front() == hwnd:
            e = client().GetFocusedElement()
            if gecko.front() == hwnd:           # else that may be a part of the program he just went to
                return e or None
        return ask_field(hwnd, lambda e: e.CurrentHasKeyboardFocus and e) or self.doc and (
            self.doc.CurrentHasKeyboardFocus and self.doc or self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))) or None

    def wanders(self, moves):
        """Firefox, for while a key is held down: a function that says whether the cursor went somewhere else since now. Each key goes to whatever has it. So a backspace that is held would empty the next box
        he clicks into, and enter would press the next button. moves: a key that goes from row to row by itself, as the arrows do. It may, but not into a box."""
        hwnd, at, begun = self.at["window_id"], self.with_cursor(), time.perf_counter()
        box = lambda e: e.CurrentControlType in (50003, 50004, 50016) or editor(e)
        inside = at and box(at)

        def other():
            nonlocal at
            if at and gecko.front() != hwnd and at.CurrentHasKeyboardFocus:
                return False                    # he cannot click anywhere there while it is behind, so the quick question is enough
            now = self.with_cursor()
            if at and now and client().CompareElements(at, now):
                return False
            if at and not now or inside or now and (box(now) or at and not moves or not at and time.perf_counter() > begun + .5):
                return True                     # also when nobody says where it is now: that can be a question of Firefox's own
            at = now or at
            return False

        def gone():
            end = time.perf_counter() + .15     # when he comes back to that window, it is a moment without a cursor
            while gecko.active(hwnd) and other():       # one that is not active is woken before a key goes there, and asked again then
                if time.perf_counter() > end:
                    return True
                time.sleep(.02)
            return False
        return gone

    def key(self, name):
        name = name.casefold().replace(" ", "").replace("arrow", "")
        self.aimed()
        if len(name) == 1 and name.isalnum():
            return self.chord(name) if self.writes_in() is False else self.chars(name)       # "l" on YouTube, "j" in Gmail: a page's own shortcut wants the key itself, and a letter alone is none
        self.stir()
        code = KEYS.get(name)
        if code is None:
            raise Stop(f"the key {name!r} cannot be pressed here")
        if code == 13:
            self.left = self.url, self.loading(), overlay.waiting(self.body)
        self.stroke(code, code if code in (13, 32, 8, 27, 9) else 0)

    def value_of(self, r):
        if r.get("is_password"):
            return ""
        try:
            if (now := knobs.says(self, r)) is not None:
                return now
            text = "" if r.get("plain") else clean(r["el"].GetCurrentPropertyValue(VALUE))
            return written(r["el"]) if r.get("plain") else written(r["el"], -1) or text if len(text) > 1 and r["role"] == "Edit" and r.get("web") and self.fox else text
        except comtypes.COMError:
            return ""

    def all_of(self, r):
        """What is in a box, with the end of a long one: of an editor value_of gives only the first 4000 letters."""
        now = self.value_of(r)
        return written(r["el"], -1) or now if r.get("plain") and len(now) > 3000 else now

    def mark(self, r, had, mine, again=False):
        """Select all that is in a box the cursor is in. Where names were filled in or emoji are pictures, Windows would select only a part of it. mine: from aim()"""
        if again and not (mine := self.aim(r, self.point(r))):
            raise ValueError("it did not take the cursor")
        if again or NAMED.search(had) or LISTED.match(had) or self.pictures(r):          # of a list it would come a moment too late
            if self.fox and not self.cursor_in(r, mine):
                raise ValueError("the cursor went on to another box")
            return self.chord("ctrl+a")
        r["el"].GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange.Select()

    def set(self, r, value):
        """Type into a box the way a person would, so the page notices. Replaces what was there."""
        if r["id"] in self.options:
            return self.choose(r, value)
        try:
            if knobs.page_put(self, r, value):
                return
        except ValueError as e:                 # "gold" is not one of the options: said the same way as everything else that a box refuses
            raise Stop(str(e))
        if r["role"] not in ("Edit", "ComboBox", "Spinner", "Slider"):
            raise Stop(f"{r['label']!r} is not something you can type into")
        flat, many = value, self.lines(r)
        if r["role"] == "Slider":
            return self.put(r, value)
        if r["role"] == "ComboBox" and r["web"] and not r["el"].GetCurrentPattern(10014):
            return self.pick(r, value)
        if self.apart():
            with contextlib.suppress(Stop):
                return self.anew(r, value)
            self.aimed()
        mine = self.aim(r)
        text = lambda: " ".join(self.all_of(r).split())
        want, first, now = " ".join(flat.split()), text(), None
        if not mine or not self.fox and self.elsewhere(r):          # the page moved the cursor on by itself: what is typed now would end up in another box
            return self.put(r, value)
        for pause in (.04, .25):                # some editors notice a selection only a moment later
            had = text()
            if had or self.pictures(r):         # a box with nothing but an emoji in it says that it is empty
                try:
                    self.mark(r, had, mine, now == had)
                    time.sleep(pause)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.put(r, value)
            if self.fox and not self.cursor_in(r, mine):
                return self.anew(r, value)
            try:
                self.wipe(dict(r, mine=mine), had, not flat and bool(had or self.pictures(r)))
                if flat and self.letters(r, mine, flat, many) < len(flat):          # he went to another box meanwhile
                    return self.anew(r, value)
            except Astray:
                if not self.fox:
                    raise
                return self.anew(r, value)
            now, since, end = None, 0, time.perf_counter() + 1 + len(flat) / 1000
            while time.perf_counter() < end:
                time.sleep(.03)
                seen = text()
                if seen == want or self.took(r, flat, seen):
                    return
                if seen != now:
                    now, since = seen, time.perf_counter()
                elif time.perf_counter() - since > .3 and now != had:
                    break                       # it settled on something else
            if now == first and not had:
                break
        if now == first and not self.pictures(r):
            return self.put(r, value)
        if not want or want.casefold() not in now.casefold() or len(TWICE.findall(now)) > len(TWICE.findall(want)) or first and first.casefold() in now.casefold() and first.casefold() not in want.casefold():
            raise Stop(f"the box shows {now[:80]!r} instead of just what was typed")

    def anew(self, r, value):
        """Give a box its whole text at once. That needs no cursor."""
        for text in (value, " ".join(value.split("\n"))):          # the second: a box of one line keeps no new line
            try:
                return self.put(r, text)
            except Stop:
                if "\n" not in text:
                    raise

    def aim(self, r, spot=None):
        """Press on a box, so that it gets the cursor. In Firefox a press can be lost while a page is busy, and then the cursor is still where he was writing. So there it is tried once more, and only a yes is
        a yes. Gives the box that has the cursor now, for cursor_in()."""
        if self.fox and not gecko.wake(self.at["window_id"]):
            return None
        spot, had, old = spot or self.reach(r), self.fox and self.writes_in(), {x["id"] for x in self.body}
        for _ in range(1 + self.fox):
            self.tap(*spot)
            time.sleep(.06)
            end = time.perf_counter() + .6
            while self.fox and not (mine := self.took_cursor(r, had, old)) and time.perf_counter() < end:
                time.sleep(.02)
            if not self.fox or mine:
                return True if not self.fox else mine
        return None

    def cursor_in(self, r, mine):
        """Is the cursor still in this box? In Firefox it can also be in a part of it, or in the one that aim() found in its place. Asked before each thing that is typed."""
        if self.holds_cursor(r) and (not self.fox or gecko.active(self.at["window_id"])):
            return True
        e = self.fox and self.writes_in()
        try:
            return bool(e) and (mine not in (True, False, None) and bool(client().CompareElements(e, mine)) or self.part_of(e, r))
        except comtypes.COMError:
            return False

    def stays(self, r, mine):
        """The same for every browser: only Firefox tells it exactly. In another one the cursor can also be in a part of the box or on the list under it, see astray()."""
        return self.cursor_in(r, mine) if self.fox else not self.astray(r)

    def letters(self, r, mine, text, many, line=""):
        """Type it, in Firefox word by word and only as long as the cursor stays there. Gives how many letters were sent. line: what the last line of the box has in it already."""
        box = dict(r, mine=mine)
        if not self.fox:
            self.write(text, many, box=box, line=line)
            return len(text)
        afresh(self, line)
        sent = self.pieces(BITS.findall(text), many, lambda: self.cursor_in(r, mine), box=box)
        if self.signs and sent == len(text):    # it ended with a new line, and the editor began that one
            self.unsign(box)
        return sent

    @staticmethod
    def part_of(e, r):
        """Is e this box or a part of it? Where they are on the screen says nothing: one can lie over the other."""
        with contextlib.suppress(comtypes.COMError):            # the page can have taken it away
            for _ in range(12):
                if not e:
                    break
                if client().CompareElements(e, r["el"]):
                    return True
                e = client().RawViewWalker.GetParentElement(e)
        return False

    def strays(self, on, at):
        """Firefox, after a press on something that does not say whether it has the cursor, such as a cell: is that in a box away from what was pressed? It can be the one he was writing in, one he clicked into since,
        or one that opened by itself. on: the box that takes what is typed there, if it is known by now: writes_in() from a moment ago. at: that thing, or where it is.
        A page tells late where a box is that it has just moved, as a sheet does with its own from cell to cell. So it only counts if it stays like that. In no box is fine as well: a sheet takes the letters
        itself. But not in the address field."""
        end, seen = time.perf_counter() + .4, False
        try:
            while self.fox and not (on and on.CurrentHasKeyboardFocus):
                e = self.writes_in()
                if not e:
                    return seen and e is None or in_field(self.at["window_id"])
                if on and client().CompareElements(e, on) or not self.away(e, at):
                    return False
                if time.perf_counter() > end:
                    return True
                seen = True
                time.sleep(.03)
        except comtypes.COMError:
            return seen
        return False

    def near(self, spot):
        """Firefox, before a press on something painted: a function that says whether the cursor can be there, so not in a box away from it and not in another tab."""
        gone = self.leaving()
        return lambda: not gone() and not self.strays(None, spot) and not gone()         # the second takes a moment, if there is any doubt

    def away(self, e, at):
        """Is this a box that he can see, and somewhere else? A sheet's own box for its letters cannot be seen, or lies on the cell."""
        rect = lambda x: x if isinstance(x, tuple) else (lambda b: (b.left, b.top, b.right, b.bottom))(x.CurrentBoundingRectangle)
        over = lambda a, b: a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]
        box = rect(e)
        return box[2] - box[0] > 20 and box[3] - box[1] > 8 and not over(box, rect(at)) and (not self.doc or over(box, rect(self.doc)))

    def elsewhere(self, r, wait=1):
        """Did the cursor end up in another box than this one? A busy page is slow to say where it is; what is typed waits its turn there."""
        end = time.perf_counter() + wait
        try:
            while not r["el"].CurrentHasKeyboardFocus:
                at, b = self.steady().cursor(), r["el"].CurrentBoundingRectangle
                if not at or at["role"] != "Edit" or at["id"] == r["id"] or \
                        at["at"][0] >= b.left - 4 and at["at"][1] >= b.top - 4 and at["at"][2] <= b.right + 4 and at["at"][3] <= b.bottom + 4:       # the box inside this one
                    return False
                if time.perf_counter() > end:
                    return True
                time.sleep(.05)
        except (comtypes.COMError, Stop):
            pass
        return False

    def typing(self):
        """Is the cursor somewhere that takes letters? Editors that draw their text themselves keep a box for it that cannot be seen."""
        a = client()
        try:
            at = self.cursor() or self.doc and self.doc.FindFirst(4, a.CreatePropertyCondition(FOCUS, True))
            if not at and self.fox and (bar := field(self.at["window_id"])) and bar.CurrentHasKeyboardFocus:
                return True                     # he dictates into the address field
            return bool(at) and (isinstance(at, dict) or at.CurrentControlType == 50004 or editor(at) and at.CurrentControlType != 50030)
        except comtypes.COMError:
            return not self.fox                 # not known, so it is not held back; in Firefox it is

    def landed(self, box, had, text):
        """Did anything of what was typed arrive where the cursor was? A box may well write it in its own way, and one that stays empty may have drawn it somewhere else."""
        end = time.perf_counter() + .8
        while had and text.strip() and self.value_of(box) == had:
            if time.perf_counter() > end:
                raise Stop("the box with the cursor did not take what was typed. Look before anything is typed again")
            time.sleep(.03)

    def put(self, r, value):
        self.stir()
        try:
            r["el"].GetCurrentPattern(10002).QueryInterface(U.IUIAutomationValuePattern).SetValue(value)
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop(f"{r['label']!r} did not take the text")
        end = time.perf_counter() + .6
        while time.perf_counter() < end:
            time.sleep(.03)
            if self.value_of(r).casefold() == clean(value).casefold():
                return
        raise Stop(f"{r['label']!r} did not keep the text")

    def pick(self, r, value):
        """A drop-down of a page that is closed names no choices and has no text. With the keyboard on it, it goes to the choice whose name is typed."""
        value = " ".join(value.split())         # a line break would be enter, and that can send the form
        def focus():                            # returns seconds after the box has the keyboard
            comtypes.CoInitializeEx(0)
            try:
                r["el"].SetFocus()
            except comtypes.COMError:
                pass
        threading.Thread(target=focus, daemon=True).start()
        end = time.perf_counter() + 3
        while not r["el"].CurrentHasKeyboardFocus and time.perf_counter() < end:
            time.sleep(.02)
        if not r["el"].CurrentHasKeyboardFocus:
            raise Stop(f"{r['label']!r} cannot be reached")
        self.write(value, False, still=lambda: self.cursor_in(r, None))
        end = time.perf_counter() + .8
        while self.value_of(r).casefold() != value.casefold():
            if time.perf_counter() > end:
                raise Stop(f"{r['label']!r} says {self.value_of(r)[:60]!r}, not {value!r}")
            time.sleep(.02)

    def choose(self, r, value):
        self.stir()
        a = client()
        kids = r["el"].FindAllBuildCache(4, a.option, a.wanted)
        names = [kids.GetElement(i).CachedName for i in range(kids.Length)]
        hit = next((i for i, n in enumerate(names) if n.casefold() == value.casefold()), None)
        if hit is None:
            raise Stop(f"{value!r} is not one of the options")
        try:
            kids.GetElement(hit).GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop(f"{value!r} could not be chosen")
        if self.fox and not gecko.chosen(self, r, names[hit]):
            raise Stop(f"{r['label']!r} says {self.value_of(r)[:60]!r}, not {names[hit]!r}")

    @property
    def vivaldi(self):
        """It draws its own window, so it takes some things only the way a keyboard asks for them."""
        return bool(self.tabs) and str(getattr(self.tabs[0].get("el"), "CurrentClassName", "") or "").startswith("tab-wrapper")

    @property
    def failed(self):
        """Is this the browser's own page, because the one that was asked for did not come? Firefox leaves the address as it was and says so on the page."""
        if self.url.startswith(ERRORS) or not self.doc or not self.fox or not any(r["hint"] == "error-title" for r in self.body):
            return self.url.startswith(ERRORS)
        try:                                    # a site may call something that as well, but not this
            return bool(self.doc.FindFirst(4, client().CreatePropertyCondition(CLASS, "felt-privacy-container")))
        except comtypes.COMError:
            return False

    def travel(self, way):
        """Back, forward or reload, the way a keyboard's own buttons ask for it. Works in the background."""
        self.steady()
        self.stir()
        mark = lambda: (self.url, self.title, [r["id"] for r in self.body[:60]])      # an address alone can lag behind the page
        was, self.left = mark(), (self.url, self.loading(), overlay.waiting(self.body))
        if self.vivaldi:
            self.chord(dict(back="alt+left", forward="alt+right", reload="ctrl+r")[way])
        else:
            u.PostMessageW(self.at["window_id"], 0x319, self.at["window_id"], dict(back=1, forward=2, reload=3)[way] << 16)
        began = time.perf_counter()
        while time.perf_counter() < began + (2.5 if way != "reload" else .3) or way != "reload" and time.perf_counter() < began + 10 and self.coming():
            time.sleep(.04)
            try:
                self.steady()
            except Stop:
                continue
            if self.asks:
                raise Stop(f"the page asks something first: {self.asks[:160]!r}")
            if self.doc and mark() != was:
                return
        if way != "reload":
            raise Stop(f"there is no page to go {way} to")

    def which(self):
        """The page itself, not its address: loaded again it is another one."""
        try:
            return self.doc and tuple(self.doc.GetRuntimeId())
        except comtypes.COMError:
            return None

    @staticmethod
    def has_cursor(el, wait=.5):
        end = time.perf_counter() + wait
        while not el.CurrentHasKeyboardFocus:
            if time.perf_counter() > end:
                return False
            time.sleep(.02)
        return True

    def another(self, old):
        """Is it another page than that one? No as long as one of them cannot be told."""
        return bool(old) and self.which() not in (old, None)

    def staying(self):
        """See pilot.staying()."""
        gone = turned(self.at["window_id"])

        def still():
            if gone():
                raise Moved("you went to another tab, so I did not open the address there. Say it again where you want it")
        return still

    def visit(self, url, still=None):
        """Go to an address in the tab that is showing. True if it led to the very page he was on: then nothing on it will change any more. still: from staying(), asked for earlier."""
        still = still or self.staying()
        bars = list(filter(None, [field(self.at["window_id"])]))
        if not bars:
            raise NoBar("this window has no address bar")
        if self.apart():
            raise NoBar("he is in another window of Firefox, and that one gets everything that is typed")
        b, was, old = bars[0].CurrentBoundingRectangle, (self.url, self.title), self.which()
        if A_VIDEO.match(url):
            import deck
            deck.begun(self)
        there = lambda: url.split("//")[-1] in (bars[0].GetCurrentPropertyValue(VALUE) or "")

        def stays():
            """Before each thing that is typed: all tabs share this field, and he can have gone to another one meanwhile, or into the page. There enter could send what he writes."""
            still()
            return not self.fox or self.has_cursor(bars[0], 0)
        for again in (self.fox, False):         # Firefox can still be busy with the page before, and then the first press is lost
            stays()
            self.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2, top=True)
            time.sleep(.08)
            if self.fox and not self.has_cursor(bars[0]):       # all of it would go into what he was writing on the page
                stays()                         # gone to another tab: then it is not opened in a new one either, nor tried again
                if again:
                    continue
                raise NoBar("the address bar did not take the cursor")
            if not stays():
                if again:
                    continue
                raise NoBar("the cursor did not stay in the address bar")
            self.chord("ctrl+a")
            for part in url if self.fox else [url]:
                if not stays():
                    break
                self.chars(part)
            time.sleep(.05)
            end = time.perf_counter() + 1
            while stays() and not there() and time.perf_counter() < end:    # a busy PC needs a moment longer
                time.sleep(.02)
            if there() and stays():
                break
            stays() and self.key("escape")
            if not again:
                raise NoBar("the address bar did not take the address")
        for key in ("delete", "enter"):         # the first one drops what the browser would like to add to it
            if not stays():
                raise NoBar("the cursor did not stay in the address bar")
            self.key(key)
        began, came = time.perf_counter(), False
        while time.perf_counter() < began + 10 or time.perf_counter() < began + 25 and not self.quit() and self.loading():
            time.sleep(.05)
            try:
                self.steady()
            except Stop:
                continue
            if self.asks:
                raise Stop(f"the page asks something first: {self.asks[:160]!r}")
            if self.fox and old and not self.body and time.perf_counter() < began + 3:
                continue                        # it names the new page before there is anything on it, and that can be that it did not come
            if self.url.startswith("http") and ((self.url, self.title) != was or self.another(old)) and not self.failed:       # asked for the address that is showing already, or one that leads back to it, only the page itself is another one
                return
            if self.failed and (self.url.startswith(ERRORS) or (self.url, self.title) != was):
                raise Stop("the page did not load")
            on = self.loading()
            came = came or on
            try:
                came = came or time.perf_counter() > began + 1.5 and not there()        # it came so fast that nobody saw it: the bar shows the page's own address again
            except comtypes.COMError:
                pass
            if came and not on and self.failed:
                raise Stop("the page did not load")
            if came and not on and (self.url, self.title) == was and urlsplit(self.url).netloc == urlsplit(url if "//" in url else "//" + url).netloc:
                return True                     # it came, and it is the page he was on already, also where a page has no number of its own
        raise Stop("the page is taking too long to load")

    def leave_full(self, settle=True):
        """Out of a full screen video. Escape is what the browser itself offers for that, and it is only pressed while one is showing."""
        hwnd, few = self.at["window_id"], len(self.steady().body)
        for way in (lambda: self.key("escape"), lambda: self.chord("escape")):
            if pc.covers(hwnd):
                way()
                end = time.perf_counter() + 1.5
                while pc.covers(hwnd) and time.perf_counter() < end:
                    time.sleep(.03)
        if pc.covers(hwnd):
            raise Stop("it is still full screen")
        if not settle:                          # nothing else was asked
            return self
        end = time.perf_counter() + 1
        while not self.glance().tabs and time.perf_counter() < end:
            time.sleep(.04)
        end = time.perf_counter() + 1.2         # the rest of the page, its search box too, comes back a moment later
        while len(self.steady().body) < few + 12 and time.perf_counter() < end:
            time.sleep(.04)
        return self

    def links(self):
        return tuple(r["value"] for r in self.body if r["role"] == "Hyperlink" and r["value"])[:60]

    def arrived(self, before, wait=4):
        """A site can change its address at once and go on showing the old page for a second. Wait until what is on it has changed and stays, or it is another page
        altogether: that one can have the same links as the last. before: the links and which page it was."""
        end, last, (links, old) = time.perf_counter() + wait, None, before
        while time.perf_counter() < end:
            self.steady()
            now = self.links()
            if now and now == last and (now != links or self.another(old)):
                return True
            last = now
            time.sleep(.04)
        return False

    def covered(self, r, x, y):
        """Is a list that popped up, such as search suggestions, lying over this spot?"""
        a = r["at"]
        for o in self.body:
            b = o["at"]
            if o["role"] in ("ListItem", "MenuItem") and o["id"] != r["id"] and b[0] <= x <= b[2] and b[1] <= y <= b[3] and \
                    not (a[0] >= b[0] - 4 and a[1] >= b[1] - 4 and a[2] <= b[2] + 4 and a[3] <= b[3] + 4):
                return True
        return False

    def took_cursor(self, r, had, old):
        """Did the press on this box bring the cursor into it, or into one that came up in its place? In Firefox a press can be lost, and then the cursor is still where he was writing.
        had: where it was before; old: the numbers of what was on the page then. A box that lies under the search box is not meant, nor one that had the cursor already, nor one that came up by itself just now, such as
        one for his mail address. Gives the one that has it."""
        if self.fox and gecko.active(self.at["window_id"]) and self.holds_cursor(r):
            return r["el"]
        e = self.writes_in()
        if not self.fox:
            return e is not False               # there the keys wait behind the press, so one that nobody can tell is no danger
        try:
            if not e:
                return False
            new = lambda: not (had and client().CompareElements(e, had)) and self.known_page.number(tuple(e.GetRuntimeId())) not in old
            return e if self.part_of(e, r) or new() and self.instead(e, r) else False
        except comtypes.COMError:
            return False

    def instead(self, e, r):
        """Did this new box come up for the one that was pressed? Then the old one is gone, and the new one has its name, or its place if one of them has no name. Two boxes to search in are the same thing, wherever they are, but "Message the Research Team" is none."""
        name = e.CurrentName or ""
        if SEARCHY.search(f"{r['label']} {r.get('hint') or ''}") and looks_up(name, e.CurrentAutomationId or ""):
            return True
        mine, its = (" ".join(x.split()).casefold() for x in (r["label"], name))
        try:
            gone = bool(r["el"].CurrentIsOffscreen) or not r["el"].CurrentBoundingRectangle.right
        except comtypes.COMError:
            gone = True
        a, b = r["at"], e.CurrentBoundingRectangle
        return gone and (mine == its if mine and its else b.left < a[2] and a[0] < b.right and b.top < a[3] and a[1] < b.bottom)

    def seek(self, r, text):
        """Search with the page's own search box. Says whether it took the words; what came of it is for the caller to see."""
        spot, old = self.reach(r), {x["id"] for x in self.body}
        self.aimed()
        had, want = self.fox and self.writes_in(), " ".join(text.split()).casefold()

        def says(e):
            try:
                return bool(e) and " ".join((e.GetCurrentPropertyValue(VALUE) or "").split()).casefold() == want
            except comtypes.COMError:
                return False
        there = lambda: " ".join(self.value_of(r).split()).casefold() == want or says(self.writes_in())        # Wikipedia puts another box in the place of the one that was clicked
        for again in (True, False):             # a page that is still waking up can miss the first press, or put a new box there
            self.tap(*spot)
            end = time.perf_counter() + .6
            time.sleep(.07)
            while not (mine := self.took_cursor(r, had, old)) and time.perf_counter() < end:
                time.sleep(.02)
            if self.other_tab():
                raise Moved("you went to another tab, so I did not search there")
            if not mine:                        # never typed at the page itself: there every letter is a shortcut
                continue
            self.chord("ctrl+a")
            if self.letters(r, mine, text, False) < len(text):
                if again and self.took_cursor(r, had, old):         # the page put a new box there with the first letter
                    continue
                raise Moved("you went to another box, so I did not search there")
            end = time.perf_counter() + .8
            while not there():
                if time.perf_counter() > end:
                    break
                time.sleep(.02)
            else:
                break
        else:
            return False
        if self.fox and (not self.cursor_in(r, mine) and not says(self.took_cursor(r, had, old)) or self.other_tab()):        # enter would send what is in the box where he is now
            raise Moved("you went to another box, so I did not search there")
        self.key("enter")
        return True

    def at_end(self, where):
        """Does the page itself say that this is its top or its bottom?"""
        try:
            p = self.doc and scrolling(self.doc)
            return bool(p and p.CurrentVerticallyScrollable) and (p.CurrentVerticalScrollPercent < .01 if where in ("up", "top") else p.CurrentVerticalScrollPercent > 99.9)
        except (comtypes.COMError, AttributeError, ValueError):
            return False

    def scroll(self, where, row=None):
        """Scroll, and make sure something moved. With a row: the list that row is in."""
        gone = self.leaving()                   # for the tab he said it in, before it is read once more
        still = self.read().canvas and self.glimpse() == self.glimpse()        # on a page that paints itself the picture tells, unless it moves anyway
        mark = lambda: ([(r["id"], r["at"][1]) for r in self.read().body], still and self.glimpse())
        before = mark()
        for last in (False, True):
            self.wheel(where, row, gone)
            end = time.perf_counter() + .6
            while time.perf_counter() < end:
                time.sleep(.06)
                if mark() != before:
                    return
            if not last and row is None and self.at_end(where):
                break
            if not last:                        # a page that is still loading misses the first turn
                self.settle(3)
                before = mark()
        there = row is None and self.at_end(where)              # with a row it is about that list, and the page says nothing about it
        if there and where in ("top", "bottom"):
            return                              # it is there already, and that is what he wants
        raise Stop(f"this is already the {'top' if where == 'up' else 'bottom'}" if there else "it does not scroll any further that way")

    def glimpse(self):
        """What the painted part looks like, roughly."""
        from sight import Sight
        try:
            return (Sight.of(self).shot(self)[::6, ::6] >> 4).tobytes()
        except OSError:
            return time.perf_counter()          # no picture, so nothing to compare

    def parts(self, turned=False):
        """Every part of the window that scrolls by itself, the biggest first. turned: also long lists that only the wheel can move. In many apps
        nobody is told that something scrolls: it does so in a nameless box around the list, or by the app's own hand, as in VS Code."""
        a, root = client(), self.doc or client().ElementFromHandle(self.at["window_id"])
        all_ = lambda rule, most, view=None: (lambda f: [f.GetElement(i) for i in range(min(f.Length, most))])(root.FindAllBuildCache(4, rule, view) if view else root.FindAll(4, rule))
        size = lambda e: (lambda b: max(0, b[2] - b[0]) * max(0, b[3] - b[1]))(self.inside(e))
        if self.fox:
            found = ([self.doc] if self.doc and scrolling(self.doc) else []) + [e for e in all_(a.holders, 40) if scrolling(e)]
        else:
            found = ([self.doc] if self.doc and self.doc.GetCurrentPropertyValue(SCROLLS) else []) + all_(a.scrolls, 40)
        if not self.fox and (turned or not found or 2 * max(map(size, found)) < size(self.doc or root)):       # the nameless ones, which the usual view leaves out: in many chats the talk itself
            found += [e for e in all_(a.scrolls, 60, a.raw) if self.scroller(e) and not any(a.CompareElements(e, x) for x in found)]
        if turned:
            found = [e for e in found if self.scroller(e)]
            taken = [self.inside(e) for e in found]
            apart = lambda b: all(b[2] <= t[0] or b[0] >= t[2] or b[3] <= t[1] or b[1] >= t[3] for t in taken)
            found += [e for e in all_(a.lists, 20) if apart(self.inside(e)) and e.FindAll(2, a.visible).Length > 5]
        return sorted(found, key=size, reverse=True)

    def inside(self, part):
        """The part of it that is within the window. A long list says how tall it would be."""
        b, d = part.CurrentBoundingRectangle, (self.doc or part).CurrentBoundingRectangle
        return max(b.left, d.left), max(b.top, d.top), min(b.right, d.right), min(b.bottom, d.bottom)

    def scroller(self, part):
        """How to scroll this part by asking it, or nothing if it has to be the wheel."""
        p = scrolling(part, self.doc)
        return p if p and p.CurrentVerticallyScrollable and p.CurrentVerticalViewSize < 95 else None

    def find(self, what, check=lambda: None, wait=15, exact=False, test=None):
        """Bring into view what is further up or down in a list. Apps with long lists keep only the rows near those that can be seen, so it goes through them:
        small lists first, because they hold the names, and the big one last. Gives the row, or nothing, and then every list is where it was.
        If the time was not enough, self.far says how far it got; the next search goes on from there. test: which of the names that have it in them can be meant."""
        want = " ".join(words.clean(what))

        def best(rows):
            """The row that is called that, or says it; and one that only resembles it."""
            rows = [r for r in rows if r["label"] and r["role"] != "Edit" and (not test or test(r["label"]))]
            hit = next((r for r in rows if r["role"] != "Text" and want in (reflex.label(r), reflex.lead(r))), None)
            said = [r for r in rows if f" {want} " in f" {' '.join(words.clean(r['label']))} "]
            return hit or None if exact else hit or next((r for r in said if r["role"] == "Text"), None), None if exact else next(iter(said), None)
        self.passed, self.far = [], ""          # passed: buttons that came by meanwhile: the one that was meant may be called something else
        if not want:
            return None
        hit, close = best(self.read().body)
        here = {r["label"] for r in self.body}
        if hit:
            return hit
        end = time.perf_counter() + wait
        try:
            parts = self.parts(True)
        except (comtypes.COMError, ValueError):
            raise Stop("the lists of this window cannot be read right now")
        if self.told_of(want, what, len(parts) < 2 or bool(test), test) and (hit := best(self.steady().body)[0]):
            return hit
        big = parts.pop(0) if parts else None
        parts = parts[::-1] + ([big] if big and not (exact and parts) else [])     # for a name not the talk itself
        parts.sort(key=lambda p: (p is big and " " not in what.strip(), not self.scroller(p)))       # those that scroll when asked are the fastest. One word is rather a name than something that was said
        gone, once = [], len(parts)
        for n, part in enumerate(parts):
            if self.far and time.perf_counter() > end:
                self.far += "Other parts of the window are not looked through yet. "
                break
            until = time.perf_counter() + (end - time.perf_counter()) / (1 if n == len(parts) - 1 else 1.25 if part is big else 2)        # one endless list may not use up all the time
            lift = None
            try:
                lift, like, talk = Lift(self, part, check), None, not exact and part is big and self.talk(part)
                for rows in lift.all(talk, until, wait if part is big and not exact else 0, part is big and not exact):
                    self.passed += [r["label"] for r in rows if r["role"] == "Button" and r["label"] and r["label"] not in here and r["label"] not in self.passed]
                    for _ in range(5):
                        hit, near = best(rows)
                        if talk:
                            hit = hit or near       # nothing in a talk is called that
                        like = like or near and near["label"]
                        if not hit:
                            break
                        if there := self.stands(lift, hit, best):
                            return there
                        lift.recalled |= "seen" in hit          # it is gone by now, but there may be another one
                        rows = [r for r in rows if r is not hit]
                if like and not close:          # nothing is called exactly that, but this comes close
                    close = like
                self.far = lift.far if lift.far and (part is big or not self.far) else self.far
                lift.back()
                gone.append(lift)
                if n == len(parts) - 1:         # what was only remembered is looked through once more before it is called missing
                    parts += [x.forget() if x.recalled else x.part for x in gone if x.recalled and n < once or not exact and x.part is not big and x.longer()]
                    gone = []
            except (comtypes.COMError, ValueError):
                if not u.IsWindow(w.HWND(self.at["window_id"])):
                    raise Stop("the window is gone")
                self.far = self.far or "One of its lists could not be read to its end. "          # that part went away meanwhile
                with contextlib.suppress(comtypes.COMError, ValueError):
                    lift and lift.leave()
            except BaseException:                       # he said stop
                with contextlib.suppress(comtypes.COMError, ValueError):
                    lift and lift.leave()
                raise
        if isinstance(close, str):                      # further away: its full name finds it again
            return self.find(close, check, max(3, end - time.perf_counter()), test=test) if close != what else None
        return close

    def talk(self, part):
        """Is this a talk, the newest at its end? Then the box to write in is right under it, or it says that it is one."""
        x0, _, x1, y1 = self.inside(part)
        return part.CurrentAriaRole == "log" or any(r["role"] == "Edit" and y1 - 8 <= r["at"][1] <= y1 + 160 and min(x1, r["at"][2]) - max(x0, r["at"][0]) > (x1 - x0) / 2 for r in self.body)

    def told_of(self, want, what, said, test=None):
        """Many pages tell of things that cannot be seen right now, and show them when asked. That is much faster than looking screen by screen.
        said: also words that only occur in something, if there is no list in which something is called that."""
        a, near = client(), None
        try:
            found = (self.doc or a.ElementFromHandle(self.at["window_id"])).FindAll(4, a.CreatePropertyConditionEx(NAME, what, 3))        # 3: anywhere in the name, capitals or not
            for el in (found.GetElement(i) for i in range(min(found.Length, 200))):
                name = " ".join(words.clean(el.CurrentName or ""))
                if test and not test(el.CurrentName or ""):
                    continue
                if name == want and el.CurrentControlType != 50020:
                    near = el
                    break
                if said and f" {want} " in f" {name} " and (not near or len(name) < len(near.CurrentName)):
                    near = el
            p = near and near.GetCurrentPattern(10017)
            if p:
                p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                knobs.until(lambda: not near.CurrentIsOffscreen, .5)
            return bool(p)
        except (comtypes.COMError, ValueError):
            return False

    def stands(self, lift, r, best):
        """The row was seen while its list was moving. Once that stands still, the row has to be in view."""
        mid, high = (r["at"][1] + r["at"][3]) / 2 + (0 if r.get("seen") else lift.shift), lift.box[3] - lift.box[1]
        for _ in range(4):
            if not .2 * high < mid - lift.top < .8 * high:
                lift.go(mid - high / 2)
            lift.rest()
            now = min((x for x in lift.rows if x["label"] == r["label"]), key=lambda x: abs((x["at"][1] + x["at"][3]) / 2 + lift.shift - mid), default=None)
            if not now:
                return None                     # no longer there
            y = (now["at"][1] + now["at"][3]) / 2
            if lift.box[1] < y < lift.box[3]:
                hit, near = best([x for x in self.steady().body if x["at"][1] < y < x["at"][3] and lift.box[0] <= x["at"][0] < lift.box[2]])
                return hit or near
            mid = y + lift.shift
        return None

    def wheel(self, where, row=None, gone=None):
        """Ask the page itself, or the biggest part of it that scrolls. It works the same behind other windows. gone: from leaving(), asked for earlier."""
        gone = gone or self.leaving()
        if where not in ("down", "up", "top", "bottom"):
            raise Stop("scroll up, down, top or bottom")
        self.stir()
        mid = row and ((row["at"][0] + row["at"][2]) // 2, (row["at"][1] + row["at"][3]) // 2)
        try:
            p = self.doc and not row and scrolling(self.doc)
            spots = [self.doc] if p and p.CurrentVerticallyScrollable else self.parts()
            if spots[:1] == [self.doc]:         # a page that as good as fits, and is at its end: what still scrolls is a list on it
                p = scrolling(self.doc)
                if p.CurrentVerticalViewSize > 70 and (p.CurrentVerticalScrollPercent > 99.5 if where in ("down", "bottom") else p.CurrentVerticalScrollPercent < .5):
                    spots = [s for s in self.parts() if s is not self.doc]
            if row:                             # the smallest part around it
                spots = [s for s in spots for b in [s.CurrentBoundingRectangle] if b.left <= mid[0] <= b.right and b.top <= mid[1] <= b.bottom][::-1]
            for spot in spots[:1]:
                p = scrolling(spot, self.doc)
                now, seen = p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize
                page = 85 * seen / max(.5, 100 - seen)          # most of one screen, as a share of the whole way
                if gone():
                    raise Moved(ELSEWHERE)
                return p.SetScrollPercent(-1, dict(top=0, bottom=100, down=min(100, now + page), up=max(0, now - page))[where])
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        box = self.doc.CurrentBoundingRectangle if self.doc else None
        if not box:
            raise Stop("there is nothing to scroll here")
        (x, y), turn = mid or native.free(self.at["window_id"], (box.left, box.top, box.right, box.bottom), .5), self.turner(gone)
        turns = dict(down=-6, up=6, bottom=-60, top=60)[where]
        for _ in range(abs(turns)):
            turn(x, y, 120 if turns > 0 else -120)
            time.sleep(.01)

    def turner(self, gone=None):
        """A function that turns the wheel at a spot of this page. In Firefox no longer once he has gone to another tab, or another window lies there: it would move what he is reading."""
        h = self.at["window_id"]
        gone = gone or self.leaving()

        def turn(x, y, step):
            if gone():                          # this takes a moment, and the next question none. So nothing can come over it in between
                raise Moved(ELSEWHERE)
            if not turns_at(h, x, y):
                raise Stop(COVERED)
            u.PostMessageW(w.HWND(h), 0x20A, (step & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)
        return turn

    def gist(self):
        """How the page is now, for outdated()."""
        last = Known.of(self.at["window_id"]).last
        return last and last[1], (self.url, self.asks), wordings(self.body), Counter(r["label"] for r in self.body)

    def outdated(self, was, idle, done, check):
        """Did it turn into another page than it was when the brain was asked? A slow site may do so when the answer is under way already. was: its gist then; done: when something was done here last.
        idle: that had shown nothing at all by then, so the page gets a second in all to do something. Most brains take that long anyway.
        A clock that goes on or a message that fades away is no other page. What is new after a while, or where new things come all the time, need not have to do with what was done."""
        mark, was, known = was[0], was[1:], Known.of(self.at["window_id"])
        while True:
            check()
            now = changes.mark(self.at["window_id"])
            if now != mark or now is None:
                calm = time.perf_counter() - known.lively > LIVELY
                soon = calm and time.perf_counter() - done < 3
                where, rows, words = (self.settle(most=1) if calm else self.read()).gist()[1:]      # it had its time to load before the brain was asked, and one that never rests need not be waited for
                came, gone, more = (rows - was[1]).total(), (was[1] - rows).total(), 0 if soon else len(self.body) // 4
                if where != was[0] or came > more or gone > more + 4 or (words - was[2]).total() > more + 3:
                    return True
                mark = now
            if not idle or time.perf_counter() > done + 1:
                return False
            time.sleep(.015)

    def settle(self, wait=None, most=10):
        """After something was done the page changes a moment later, or the next one is on its way. Wait until it stands still, and have it read by then.
        It announces every change itself, so it need not be looked at again and again. What a press changes at once is announced up to 0.2 s later.
        A page that never rests, or one that is painted, counts as standing still when three looks agree."""
        hwnd, known, began = self.at["window_id"], Known.of(self.at["window_id"]), time.perf_counter()
        looked, last, same = began, None, 0
        new = wait or self.left and self.left[0] != self.url or began - known.lively < LIVELY       # a page that has only just come up fills itself in pieces
        while (now := time.perf_counter()) < began + min(wait or self.settle_for, most) or now < began + most and self.coming():
            since, calm, painted = now - known.stirred, changes.quiet(hwnd), self.canvas or self.blind       # calm: so long nothing was announced
            try:
                if now - looked > .12 if painted else (calm > .03 and (calm < since or since > .2) or now - began > .25 and now - looked > .12) and not self.still(4):
                    self.read()
                    looked, state = time.perf_counter(), (self.url, self.title, len(self.body))
                    same, last = same + 1 if state == last else 0, state
                    if same >= 2 and looked - began > .3 and (len(self.body) > 1 or self.canvas) and not self.coming():
                        if not painted:
                            known.lively = looked
                        break
                    continue
                if not painted and since > .25 and calm > (.35 if new or self.loading() else .12) and self.still(4) and len(self.body) > 1 and not self.coming():
                    break
            except Private:
                break
            except Stop:
                if not u.IsWindow(w.HWND(hwnd)):
                    break
            time.sleep(.015)
        return self


def without(box, rows, inside):
    """What a box says that nothing inside it says as well. If its words are listed as such, only a name before the first of them: "Ada" over her message."""
    left, rows = box["label"], [r for r in rows if inside(r["at"], box["at"]) and r["label"]]
    if any(r["role"] == "Text" for r in rows):
        left = left[:max(left.find(rows[0]["label"]), 0)].strip() if rows[0]["role"] == "Text" else ""
        return left if re.search(r"\w", left) and len(left) <= 80 else ""
    for r in sorted(rows, key=lambda r: -len(r["label"])):
        left = left.replace(r["label"], " ", 1)
    left = " ".join(left.split())
    return left[:200] if len(re.findall(r"\w", left)) > 2 else ""


def inside(a, b):
    return a[0] >= b[0] - 3 and a[1] >= b[1] - 3 and a[2] <= b[2] + 3 and a[3] <= b[3] + 3


def box_of(el):
    b = el.CurrentBoundingRectangle
    return b.left, b.top, b.right, b.bottom


def layer(got, holds):
    """What lies over a control, or nothing. got: what a press there arrives in; holds: what the control stands in. Both from the inside out, each with its box and whether it is a page.
    From the first that is in both on, it is what holds both. A dark layer over the whole page has the size of the page, so then there is one more of that size than the control has around it."""
    in_page = lambda those: those[:max((n for n, (_, page) in enumerate(those, 1) if page), default=len(those))]        # a frame in a page is a page as well. The window around the outermost one does not count
    alike = lambda q, those: sum(q[1] == h[1] and max(abs(m - n) for m, n in zip(q[0], h[0])) < 3 for h in in_page(those))
    over = None
    for q in got:
        if 0 < alike(q, holds) >= alike(q, got):
            break
        if min(q[0][2] - q[0][0], q[0][3] - q[0][1]) > 0 or not over:           # Firefox also tells of the box without a size that a floating layer is written in
            over = q[0]
    return over


def tidy(rows):
    """Drop boxes that only repeat what is inside them, and text that a control already carries."""
    out, open_ = [], []
    inside = lambda a, b: a[0] >= b[0] - 2 and a[1] >= b[1] - 2 and a[2] <= b[2] + 2 and a[3] <= b[3] + 2
    for n, r in enumerate(rows):
        x0, y0, x1, y1 = r["at"]
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        if r["role"] in WRAP:
            nearby = rows[n + 1:n + 4]
            if not r["label"] or r["selected"] is None and any(inside(k["at"], r["at"]) for k in nearby):
                more = without(r, rows[n + 1:n + 60], inside)
                if more:                                    # words that stand loose in a box are nowhere else: "Shop A" next to its "Unsubscribe"
                    out.append(dict(r, role="Text", label=more, value="", selected=None))
                continue                                    # its contents follow anyway
        if r["role"] == "Image" and not r["label"]:
            continue
        open_ = [o for o in open_[-6:] if inside(r["at"], o["at"])]
        if r["role"] in ("Text", "Image") and any(r["label"].casefold() in o["label"].casefold() for o in open_):
            continue
        if r["role"] == "Text" and any(o["role"] == "Edit" for o in open_):
            continue
        if any(o["role"] == r["role"] and o["label"] == r["label"] and r["role"] != "Text" for o in open_):
            continue                                        # the same link twice, one inside the other
        if r["role"] == "Text" and not r["label"]:
            continue
        out.append(r)
        if r["role"] != "Text":
            open_.append(r)
    return out
