"""Browsers that are not Chrome or Edge: what they are called, what their windows are made of, and Firefox, which describes itself in its own way.

    python lab/gecko_test.py                        names and window trees, without a window
    python lab/aside.py lab/gecko_test.py window    a stand-in for Firefox (gecko_stand.cs): Windows' own accessibility, real window messages, the real planner
The real browsers are tried by the part "browsers" of lab/real_test.py, on a machine of GitHub's.
"""
import contextlib, json, os, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import desktop, dictate, gaming, gecko, pilot, native, page, pickers, privacy, reflex, roll, sent, surf, system, words
bad = []


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:700]), flush=True); ok or bad.append(name)


# ---- names -----------------------------------------------------------------------
def names():
    for tail in (" - Google Chrome", " - Google Chrome for Testing", " - Brave", " - Vivaldi", " - Opera", " - Chromium", " - Personal - Microsoft\u200b Edge", " and 3 more pages - Work - Microsoft\u200b Edge", " \u2014 Mozilla Firefox",
                 " \u2014 Mozilla Firefox Private Browsing", " \u2014 Zen Browser", " \u2014 LibreWolf", " \u2014 Waterfox"):
        check(f"the page's own name is left: {tail}", words.site("Chase - Accounts" + tail) == "Chase - Accounts", words.site("Chase - Accounts" + tail))
    for title in ("How Firefox works", "Opera - Wikipedia", "Song - YouTube", "Brave New World", "Mozilla Firefox", "Notes - Notepad"): check(f"nothing is taken from {title!r}", words.site(title) == title, words.site(title))
    check("the title of a page is not cut for the sake of Edge", words.site("Song - YouTube - Microsoft\u200b Edge") == "Song - YouTube")
    for app in ("firefox.exe", "zen.exe", "librewolf.exe", "chromium.exe", "vivaldi.exe", "opera.exe"): check(f"{app} is a browser, and no game when a video fills the screen", app in reflex.BROWSERS and gaming.TOOLS.fullmatch(app[:-4]))
    for url in ("about:logins", "about:logins?filter=x", "vivaldi://settings/passwords", "opera://settings/passwords", "chrome://password-manager/passwords"): check(f"saved passwords are left alone: {url}", privacy.Names().hides("", "", url) == "a password manager")
    check("a page about logins is none of these", not privacy.Names().hides("", "about:logins explained", "https://example.com/about:logins"))
    for title in ("News \u2014 Mozilla Firefox Private Browsing", "News \u2014 Zen Browser Private Browsing", "News - Google Chrome (Incognito)"): check(f"music opens no tab in {title!r}", sent.WORDS.search(title))
    check("but in a usual one it does", not sent.WORDS.search("Private lessons \u2014 Mozilla Firefox") and not sent.WORDS.search("News - Brave"))
    for open_, want in ((["code", "brave", "chrome"], "brave"), (["firefox"], "firefox"), (["notepad"], "chrome")): check(f"\"my browser\" with {open_} open is {want}", system.meant("my browser", open_) == want)
    S = system.System.__new__(system.System); ran, was = [], (system.tidy.openers, system.starts, system.os.startfile); system.tidy.openers = lambda p: [(n, lambda n=n: ran.append(n)) for n in ("Google Chrome", "Microsoft Edge", "Brave Browser", "Firefox")]
    system.starts = lambda p: False
    try:
        for exe, want in (("firefox.exe", "Firefox"), ("msedge.exe", "Microsoft Edge"), ("brave.exe", "Brave Browser"), ("notepad.exe", "Google Chrome")):
            S.windows = lambda: [(1, 1, exe, "x")]; ran.clear()
            try: S.open("C:/nothing/a.pdf", "my browser")
            except Exception as e: ran.append(repr(e)) if not ran else None
            check(f"a file \"in my browser\" with {exe} open goes to {want}", ran == [want], ran)
    finally: system.tidy.openers, system.starts, system.os.startfile = was
    check("and Chrome said by name is Chrome", system.meant("google chrome", ["brave", "chrome"]) == "chrome")


# ---- did the address come up, in a browser that does not tell its tabs --------------
def filling():
    """What the real one did on 24 December 2026: the parts of a fresh page were named at once, and their places came one after the other within half a second, unannounced."""
    row = lambda i, at: dict(id=i, role="Text", label=f"Line {i}", value="", focused=False, selected=None, at=at)
    here = (0, 0, 9, 9); looks = []
    def reads(steps):
        P, left = page.Page.__new__(page.Page), list(steps); P.at, P.tabs, P.asks, P.doc, P.canvas, P.title, P.url, P.begun, P.blind = dict(window_id=77), [dict(id=1, selected=True)], "", 1, False, "News", "https://n.test/", (0,), False; P.keep = lambda _: None
        def steady(): body = left.pop(0) if len(left) > 1 else left[0]; looks.append(1); P.unplaced = sum(r["at"] == (0, 0, 0, 0) for r in body); P.body = page.tidy(body)
        P.steady = steady; return P
    was = page.gecko.ours, page.u.IsWindow, page.native.kind; page.gecko.ours, page.u.IsWindow, page.native.kind = lambda _: True, lambda _: 1, lambda _: "MozillaWindowClass"; page.Known.windows.pop(77, None)
    try:
        nowhere = (0, 0, 0, 0); P = reads([[row(1, nowhere), row(2, nowhere)] + [row(i, here) for i in range(3, 9)], [row(1, nowhere)] + [row(i, here) for i in range(2, 9)], [row(i, here) for i in range(1, 9)]])
        t = time.perf_counter(); P.read(); check("a page that is still being filled: the headline is waited for", [r["id"] for r in P.body] == list(range(1, 9)) and time.perf_counter() - t < .5, [r["id"] for r in P.body])
        P = reads([[row(1, nowhere)] + [row(i, here) for i in range(2, 9)]]); t = time.perf_counter(); P.read(); first = time.perf_counter() - t; t = time.perf_counter(); P.read()
        check("  a part that never gets a place is waited for once, not each time", 1.4 < first < 2.2 and time.perf_counter() - t < .1, (first, time.perf_counter() - t))
    finally: page.gecko.ours, page.u.IsWindow, page.native.kind = was; page.Known.windows.pop(77, None)


def came():
    from urllib.parse import urlsplit
    came, want = desktop.Desktop.came, urlsplit("https://news.example.com/a")
    check("Vivaldi: his site is there now", came(want, "News - Vivaldi", "https://www.example.com/", ("Mail - Vivaldi", "https://mail.test/")))
    check("  another site came up, that is not it", not came(want, "Ads - Vivaldi", "https://ads.test/", ("Mail - Vivaldi", "https://mail.test/")))
    check("  it showed that already, so nothing new came", not came(want, "News - Vivaldi", "https://news.example.com/a", ("News - Vivaldi", "https://news.example.com/a")))
    check("  its page is not told yet", not came(want, "News - Vivaldi", "", ("Mail - Vivaldi", "https://mail.test/")))
    check("an older Firefox: a page with another name came up", came(want, "News \u2014 Mozilla Firefox", None, ("Mail \u2014 Mozilla Firefox", None)) and came(want, "News \u2014 Mozilla Firefox", None, None))
    check("  still the same one, or only an empty window", not came(want, "Mail \u2014 Mozilla Firefox", None, ("Mail \u2014 Mozilla Firefox", None)) and not came(want, "Mozilla Firefox", None, None))

    class Desk(desktop.Desktop):
        """Vivaldi as it shows itself: no tab is told, only the page. go() is the real one."""
        def __init__(self): self.title, self.url, self.front, self.opened = "Mail - Vivaldi", "https://mail.test/", None, []; self.opener = self.open_
        def open_(self, url): self.opened.append(url); self.title, self.url = "News - Vivaldi", url
        def windows(self): return [dict(window_id=7, pid=7, app_name="vivaldi.exe", title=self.title, minimized=False)]
        def front_of(self, x): d = self; m = Fake(url="", body=[1, 2], app="vivaldi.exe", visit=1); m.read = lambda: setattr(m, "url", d.url) or m; m.settle = lambda _: m; return m
    was = page.tabs, page.address, page.modern; d = Desk(); page.tabs, page.address, page.modern = lambda _: [], lambda _: d.url, lambda _: True; t = time.perf_counter()
    try: got = d.go("https://news.example.com/a")
    except pilot.Stop as e: got = Fake(url=str(e))
    finally: page.tabs, page.address, page.modern = was
    class Two(Desk):
        """Chrome with tabs, and a site opened as an app beside it, whose title changes in the meantime. The new tab counts, not the app."""
        def windows(self): return [dict(window_id=8, pid=8, app_name="chrome.exe", title="Song two" if self.opened else "Song one", minimized=False), dict(window_id=7, pid=7, app_name="chrome.exe", title=self.title, minimized=False)]
        def front_of(self, x): self.front = x["window_id"]; return Desk.front_of(self, x)
    e, tab = Two(), lambda i: dict(id=i, label="t", selected=True); page.tabs, page.address, page.modern = lambda h: [tab(1)] + [tab(2)] * bool(e.opened) if h == 7 else [], lambda _: "https://music.example.com/", lambda _: True
    try: e.go("https://news.example.com/a")
    except pilot.Stop as x: e.front = str(x)
    finally: page.tabs, page.address, page.modern = was
    check("an app window whose song changes is not taken for the new tab", e.front == 7, e.front)
    check("\"go to\" ends when the page is there, and it was opened once", got.url == "https://news.example.com/a" and len(d.opened) == 1 and time.perf_counter() - t < 3, (got.url, d.opened, time.perf_counter() - t))


# ---- an app made from Chrome that is still drawing itself, such as VS Code ------------
def patience():
    was = native.u.IsWindow, page.u.IsWindow; page.u.IsWindow = lambda _: 1
    def read(times, why):
        P, n, t = page.Page.__new__(page.Page), [], time.perf_counter(); P.at = dict(window_id=5); P.once = lambda: P if len(n) >= times else n.append(1) or (_ for _ in ()).throw(pilot.Stop(why))
        try: return P.steady() is P, len(n), time.perf_counter() - t
        except pilot.Stop: return False, len(n), time.perf_counter() - t
    try:
        gone = f"cannot read the window ({page.GONE})"; got = read(9, gone); check("parts that go away while they are read: it is asked again until it holds still", got[0], got)
        got = read(999, gone); check("  but not for ever", not got[0] and 2 < got[2] < 3.5, got); got = read(999, "cannot read the window (0x80004005)"); check("  and another fault is told soon", not got[0] and got[1] == 4, got)
    finally: page.u.IsWindow = was[1]


def first():
    """Firefox answers only once somebody has asked: the first look at one that has just started must not take it for a program without a description."""
    was = page.client, native.kind, privacy.program, page.u.GetWindowThreadProcessId; n = []
    page.client = lambda: Fake(ElementFromHandle=lambda _: Fake(GetCurrentPropertyValue=lambda _: n.append(1) or ("Gecko" if len(n) > late else "")))
    native.kind, privacy.program, page.u.GetWindowThreadProcessId = lambda _: gecko.KIND, lambda _: name, lambda *_: 1
    try:
        name, late = "firefox.exe", 4; t = time.perf_counter(); check("a Firefox that has just started is waited for", gecko.ours(71) and time.perf_counter() - t < 1, n); check("  and it is known from then on", gecko.ours(71) and len(n) == 5, n)
        late = 10 ** 6; t = time.perf_counter(); old = gecko.ours(72), time.perf_counter() - t; t = time.perf_counter(); check("  one that never says it is waited for once", not old[0] and 1.3 < old[1] < 2.2 and not gecko.ours(72) and time.perf_counter() - t < .1, old)
        name = "thunderbird.exe"; t = time.perf_counter(); check("  and Thunderbird not at all", not gecko.ours(73) and time.perf_counter() - t < .1)
    finally: (page.client, native.kind, privacy.program, page.u.GetWindowThreadProcessId) = was; gecko.known.clear()


def ways():
    """Back, forward and loading again: Vivaldi does not listen to the message that the others take."""
    was = page.u.PostMessageW; got = []; page.u.PostMessageW = lambda h, m, a, x: got.append((m, x >> 16)) or 1
    try:
        for cls, want in (("tab-wrapper active", ["alt+left", "ctrl+r"]), ("Tab", [(0x319, 1), (0x319, 3)])):
            P = page.Page.__new__(page.Page); got.clear(); P.at, P.tabs, P.url, P.title, P.body, P.asks, P.doc = dict(window_id=5), [dict(el=El(50019, cls=cls))], "https://news.test/", "News", [], "", 1; P.steady = lambda: P; P.stir = P.loading = P.coming = lambda: False
            P.chord = lambda keys: (got.append(keys), setattr(P, "url", "https://mail.test/")); real = page.u.PostMessageW; page.u.PostMessageW = lambda *a: (real(*a), setattr(P, "url", "https://mail.test/")); P.travel("back"); P.travel("reload"); page.u.PostMessageW = real
            check(f"back and loading again where a tab is a {cls.split()[0]!r}", got == want, got)
    finally: page.u.PostMessageW = was


# ---- window trees that are not Chrome's ----------------------------------------------
class Null:
    """What Windows gives when there is no such part: an empty pointer, and that is not None."""
    def __bool__(self): return False
    def __getattr__(self, name): raise ValueError("NULL COM pointer access")


class El:
    """A part of a window, as page.py asks for it."""
    def __init__(self, kind, name="", kids=(), url="", cls="", id="", off=False):
        self.CurrentControlType, self.CurrentName, self.kids, self.url, self.CurrentClassName, self.id, self.off, self.up, self.CurrentHasKeyboardFocus = kind, name, list(kids), url, cls, id, off, None, False
        for k in kids: k.up = self
    def GetCurrentPropertyValue(self, p): return self.url
    def every(self): return [x for k in self.kids for x in (k, *k.every())]
    def FindAll(self, how, rule): hits = [x for x in (self.kids if how == 2 else self.every()) if rule(x)]; return Fake(Length=len(hits), GetElement=hits.__getitem__)
    def FindFirst(self, how, rule): return next((x for x in self.every() if rule(x)), Null())
    def FindAllBuildCache(self, how, rule, _): return self.FindAll(how, rule)


def adding():
    """Only bare text may be put into a box anew. What has a link in it is written on at its end, and behind other windows it is left alone."""
    walk = Fake(GetFirstChildElement=lambda e: (e.kids + [Null()])[0], GetNextSiblingElement=lambda e: (e.up.kids[e.up.kids.index(e) + 1:] + [Null()])[0] if e.up else Null())
    was = page.gecko.ours, page.client, page.u.GetForegroundWindow; page.gecko.ours, page.client = lambda _: True, lambda: Fake(RawViewWalker=walk)
    text, link = lambda t="Hi Tom": El(50020, t), lambda: El(50005, "this", [El(50020, "this")])
    try:
        for what, front, kids, had, more, want in (
                ("a link in it", True, [text(), link()], "Hi Tom\nsee this", "see you", ["tap", "ctrl+end", ("\nsee you", True)]), ("the same, behind other windows", False, [text(), link()], "Hi Tom\nsee this", "see you", ["Stop"]),
                ("all of it in one paragraph", True, [El(50020, "", [text(), link()])], "Hi Tom, see this", "See you.", ["tap", "ctrl+end", (" See you.", False)]), ("more lines for it", True, [text(), link()], "see this", "one\ntwo", ["tap", "ctrl+end", ("\none\ntwo", True)]),
                ("bare text", True, [text()], "Hi Tom", "see you", ["anew Hi Tom see you"]), ("bare text, behind other windows", False, [text()], "Hi Tom", "see you", ["anew Hi Tom see you"]), ("only an empty line in it, behind other windows", False, [El(50026)], "\n", "see you", ["anew \nsee you"])):
            page.u.GetForegroundWindow = lambda: 5 if front else 6; did, now, P = [], [had], page.Page.__new__(page.Page); P.at = dict(window_id=5)
            P.value_of, P.pictures, P.lines, P.reach, P.tap, P.chord, P.set = lambda r: now[-1], lambda r: 0, lambda r: False, lambda r: (1, 1), lambda *_: did.append("tap"), did.append, lambda r, v: did.append("anew " + v)
            P.write = lambda v, many, **_: (did.append((v, many)), now.append(now[-1] + v))
            try: P.add(dict(id=1, role="Edit", label="Message", plain=False, el=El(50004, "Message", kids)), more)
            except pilot.Stop as e: did.append("Stop" if "front" in str(e) else str(e))
            check(f"words added to a box: {what}", did == want, did)
    finally: page.gecko.ours, page.client, page.u.GetForegroundWindow = was


def keys():
    """Firefox makes the letter of enter, tab, escape and backspace by itself, also when the key is handed over to it. With one beside it, enter sent a form twice."""
    was = page.gecko.ours, page.Page.held, page.u.SendMessageTimeoutW, page.Page.stir
    P = page.Page.__new__(page.Page); P.at, P.url, P.body, P.writes_in, P.loading = dict(window_id=5), "", [], lambda: None, lambda: False
    page.Page.held, page.Page.stir, page.u.SendMessageTimeoutW = lambda self, held=(): contextlib.nullcontext(), lambda self: None, lambda h, message, a, b, *_: message and did.append((message, a)) or 1
    try:
        for whose, own in (("Firefox", True), ("Chrome", False)):
            page.gecko.ours = lambda _: own
            for what, do, code, letter in (("enter", lambda: P.key("enter"), 13, 0 if own else 13), ("shift+enter", lambda: P.chord("shift+enter"), 13, 0 if own else 13), ("tab", lambda: P.key("tab"), 9, 0 if own else 9), ("backspace", lambda: P.key("backspace"), 8, 0 if own else 8),
                                           ("space", lambda: P.key("space"), 32, 32), ("a letter that is a shortcut", lambda: P.chord("j"), 74, 106), ("left", lambda: P.key("left"), 37, 0)):
                did = []; do(); check(f"{whose} gets {what} once", did == [(0x100, code), *[(0x102, letter)] * bool(letter), (0x101, code)], did)
    finally: page.gecko.ours, page.Page.held, page.u.SendMessageTimeoutW, page.Page.stir = was


def boxed(text="", high=20, front=True, aria="", keeps=True, **more):
    """A page with one box, with the real lines(), write() and undo around it. keeps: a shift+enter is a new line in there."""
    P, at = page.Page.__new__(page.Page), [text]; P.at, P.body, P.spaced, P.app, P.title, P.did, P.front = dict(window_id=5), [], False, "firefox.exe", "Forum", [], front
    el = Fake(CurrentAriaProperties=aria, GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(DocumentRange=Fake(Select=lambda: at.__setitem__(0, "")))))
    P.row = dict(id=1, role="Edit", label="Message", hint="", value=text, plain=False, is_password=False, at=(0, 0, 400, high), el=el) | more; P.rows = {1: P.row}
    def aimed():
        if not front: raise pilot.Stop("Use set with the number of the box")
    def chars(x, sure=False): aimed(); at[0] += x
    def chord(keys): P.did.append(keys); at[0] += dict([("shift+enter", "\n" if keeps else " "), ("ctrl+v", "1 Mill Lane\nOldtown")]).get(keys, "")
    def put(r, value): P.did.append("anew"); at[0] = value
    P.value_of, P.point, P.tap, P.quit, P.aimed, P.chars, P.chord, P.put, P.cursor, P.read = lambda r: at[0].strip(), lambda r: (1, 1), lambda *_: None, lambda: False, aimed, chars, chord, put, lambda: P.row, lambda: P
    return P


def newlines():
    """Firefox does not say whether a box has lines. No line break gets lost where that can be known, and shift+enter sends no form where it cannot."""
    import rewrite, undo
    was, scale, fox, now = (page.gecko.ours, page.u.GetDpiForWindow, page.u.GetForegroundWindow, page.knobs.mixed), [96], [True], [5]
    page.gecko.ours, page.u.GetDpiForWindow, page.u.GetForegroundWindow, page.knobs.mixed = lambda _: fox[0], lambda _: scale[0], lambda: now[0], lambda el: links
    letter, short, links = "Dear Ada,\n\nthe garden is ready.\n- roses\n- tulips\n\nYours, Tom", "Dear Ada, all is ready.", False
    try:
        for what, want, dpi, box in (("a line break in it", True, 96, boxed(letter)), ("a high empty one", True, 96, boxed(high=200)), ("a low empty one", False, 96, boxed(high=40)), ("a high one to search in", False, 96, boxed(high=200, label="Search the forum")),
                                     ("a password", False, 96, boxed(high=200, is_password=True)), ("one line on a screen with large letters", False, 192, boxed(high=120)), ("an editor of the page's own", True, 96, boxed(high=40, plain=True)), ("a drop-down", False, 96, boxed(high=200, role="ComboBox"))):
            scale[0] = dpi; check(f"does it take a new line: {what}: {want}", box.lines(box.row) is want, box.lines(box.row))
        fox[0], box, high = False, boxed(aria="multiline=true"), boxed(letter, high=200); check("  Chrome says it itself, and nothing is guessed there", box.lines(box.row) and not high.lines(high.row)); fox[0] = True

        def back(box, part, old, want):
            now[0] = 5 if box.front else 6
            try: undo.swap(box, box.row, part, old, want, False, want if part else None); return box.value_of(box.row)
            except Exception as e: return f"{type(e).__name__}: {e}"
        for what, box, part, old, want, how in (("all of it", boxed(short), None, letter, letter, "shift+enter"), ("behind other windows", boxed(short, front=False), None, letter, letter, "anew"), ("one line", boxed(short), None, "Dear Ada", "Dear Ada", ""),
                                                ("only my part, behind other windows", boxed("Hi.\n" + short, front=False), short, "", "Hi.\n", "anew")):
            got = back(box, part, old, want); check(f"\"undo that\" in Firefox, {what}: his text with its lines", got == want.strip() and set(box.did) == {how} - {""}, (got, box.did))
        links = True; box = boxed("Hi.\n" + short, front=False); got = back(box, short, "", "Hi.\n"); links = False; check("  where links would be lost it is left alone, and he is told what to do", got.startswith("Held") and "Go to Firefox" in got and not box.did, (got, box.did))
        fox[0] = False; got = back(boxed(short), None, letter, letter); check("  the words without their line breaks are not called back", "but not the line breaks" in got, got); fox[0] = True

        now[0], S, copied = 5, system.System.__new__(system.System), "1 Mill Lane\nOldtown"
        for what, text, box, did in (("two lines", copied, boxed(high=40), ["ctrl+v"]), ("one line and the end of it", "Oldtown\r\n", boxed(high=40), []), ("two lines, behind other windows", copied, boxed(high=40, front=False), ["Stop"])):
            S.clip, S.host = Fake(look=lambda t=text: ("text", t), past=[]), Fake(terppilot=Fake(risk=lambda *_: None, past=None))
            try: S.do_paste({}, box)
            except pilot.Stop: box.did.append("Stop")
            check(f"\"paste it here\" in Firefox, {what}", box.did == did and (did == ["Stop"] or box.value_of(box.row) == text.strip()), (box.did, box.value_of(box.row)))
        M = rewrite.Marked.__new__(rewrite.Marked); M.why, M.box = "", Fake(many=False, page=True, hwnd=None, window=boxed()); got = M.write("- one\n- two"); check("\"make it a list\" in a low box: not called a box of one line", "cannot tell" in got, got)
    finally: page.gecko.ours, page.u.GetDpiForWindow, page.u.GetForegroundWindow, page.knobs.mixed = was


def behind():
    """Firefox behind another window takes no address. No tab is opened for nothing: it comes to the front for that long, or he is told why not."""
    import gdocs, habits, onair, threading
    from contextlib import contextmanager
    was, now, did = (native.u.GetForegroundWindow, gaming.games.at, habits.by_hand), [6], []; native.u.GetForegroundWindow, gaming.games.at, habits.by_hand = lambda: now[0], lambda h: "Chess" * (h == 8), lambda *_: False
    class Desk:
        front, deaf = 6, False
        def windows(self): return [dict(window_id=h, app_name="") for h in (5, 6, 7, 8)]
        def front_of(self, x):
            did.append(f"up {x['window_id']}"); self.front = x["window_id"]
            if self.deaf: raise pilot.Stop("Windows kept another window in front")
            now[0] = x["window_id"]
    O, G = onair.Onair.__new__(onair.Onair), gdocs.Gdocs.__new__(gdocs.Gdocs); fox = Fake(fox=True, at=dict(window_id=5), url=gdocs.HOST + "/spreadsheets/d/abc/edit", doc=None, steady=lambda: None, glimpse=lambda: 1); chrome = Fake(**{**vars(fox), "fox": False})
    @contextmanager
    def aside(window, url):
        did.append("tab"); then()
        try: yield Fake()
        finally: did.append("shut")
    O.looks, O.window, O.aside, O.form, O.note, O.says = None, lambda site: browser, aside, lambda *_: "form", lambda **_: None, lambda *_: ("Title", "Chess"); O.lock = G.lock = threading.RLock(); O.state = dict(site="twitch", name="ada")
    G.wrote, G.fits, G.aside = (None, 0, {}), lambda _: (gdocs.HOST, "document", ""), lambda *_: did.append("tab") or then()
    ok, none = ["up 5", "tab", "shut", "up 6"], []
    try:
        for what, browser, start, live, deaf, then, want, end in (
                ("over his mail: up, and his mail comes back", fox, 6, "", False, lambda: None, ok, 6), ("over a game: said, and nothing opens", fox, 8, "", False, lambda: None, none, 8), ("while others see his screen: the same", fox, 6, "you are live", False, lambda: None, none, 6),
                ("he went somewhere else meanwhile: he stays there", fox, 6, "", False, lambda: now.__setitem__(0, 7), ok[:3], 7), ("Windows keeps another one in front: no tab", fox, 6, "", True, lambda: None, ["up 5", "up 6"], 6),
                ("it is in front already", fox, 5, "", False, lambda: None, ok[1:3], 5), ("Chrome stays behind, over a game as well", chrome, 8, "you are live", False, lambda: None, ok[1:3], 8)):
            for part, look in (("his stream title", lambda: O.look("twitch")), ("a Google document", lambda: G.whole(browser))):
                now[0], did[:], d, G.kept = start, [], Desk(), {}; d.front, d.deaf = start, deaf; O.host = G.host = Fake(desktop=d, addons=dict(veil=Fake(why=live)))
                try: look(); said = ""
                except onair.Trouble as e: said = str(e)
                wants = [x for x in want if x != "shut" or part != "a Google document"]
                check(f"{part}, Firefox {what}", did == wants and now[0] == end and ("in front" in said) == ("tab" not in want) and (d.front == start or end == 7), (did, now, said, d.front))
        now[0], did[:], browser, then = 6, [], fox, lambda: None; O.host = Fake(desktop=Desk(), addons={}, engaged=False, log=lambda *_, **k: None, push=lambda **_: did.append("told")); O.off = Fake(is_set=lambda: False, wait=lambda _: None); O.browsers = lambda: [fox]
        tabs, page.tabs = page.tabs, lambda _: [1]
        try: O.looks = t = threading.Thread(target=O.first_look, args=("twitch",)); t.start(); t.join(5)
        finally: page.tabs = tabs
        check("he goes live with Firefox behind OBS: nothing comes up and no tab opens, he did not ask for it", not did and not t.is_alive(), did)
    finally: native.u.GetForegroundWindow, gaming.games.at, habits.by_hand = was


def honest():
    """What Firefox does not tell is not said to him as a fact, and no wheel is turned for it: that would go to whatever lies under his own pointer."""
    was, did = (page.gecko.ours, page.u.PostMessageW), []; page.gecko.ours, page.u.PostMessageW = lambda _: True, lambda *a: did.append("wheel") or 1
    try:
        S = surf.Surf(Fake(desktop=None)); W = Fake(tap=1, app="firefox.exe", fox=True, doc=1, at=dict(window_id=1), chord=did.append); S.level, S.notch = lambda _: None, lambda *_: did.append("wheel")
        for said in ("reset the zoom", "zoom in", "zoom to 150 percent"):
            did.clear()
            try: S.zoom(W, S.quick(said, W)["to"]); got = "said: Zoomed to " + S.where
            except Exception as e: got = type(e).__name__
            check(f"it does not say its size: {said!r} goes on to the brain, and nothing was pressed", got == "Unsure" and not did, (got, did))
        rows = [dict(id=n, label=x, selected=not n, el=Fake(CachedName=x)) for n, x in enumerate(("Mail", "Song - YouTube"))]; W.glance = lambda: Fake(tabs=rows)
        try: S.tab("playing music", W); got = None
        except Exception as e: got = e
        check("it does not say which tab makes sound: nobody claims that none does", isinstance(got, pilot.Unsure), repr(got))
        P, asked = page.Page.__new__(page.Page), []; P.at, P.doc, P.body = dict(window_id=5), None, [dict(id=1, role="Text", label="Ada", at=(0, 0, 9, 9))]; P.read = P.steady = lambda: P; P.told_of = lambda *_: False; P.parts = lambda *_: asked.append(1) or []
        got = P.find("Theo"); check("what is not loaded yet is not called missing, and nothing is scrolled for it", got is None and "Firefox" in P.far and not asked, (got, P.far, asked))
        W.steady, W.url, real, surf.places = lambda: W, "https://news.test/", surf.places, lambda *_: []; S.further = lambda *_: []
        try: S.find(dict(text="Theo"), W); got = ""
        except surf.Trouble as e: got = str(e)
        finally: surf.places = real
        check("  nor when it is looked for by its words", "as far as Firefox has loaded it" in got, got)
        did.clear(); R = roll.Roll(); F = Fake(fox=True, at=dict(window_id=5), body=[dict(id=1, at=(0, 0, 9, 9))], doc=Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=900, bottom=600))); F.steady = lambda: F
        try: R.start(F); got = ""
        except RuntimeError as e: got = str(e)
        finally: R.stop()
        check("\"keep scrolling\" says that it cannot do that there", "Firefox" in got and not did and not R.on, (got, len(did)))
    finally: time.sleep(.05); page.gecko.ours, page.u.PostMessageW = was


def trees():
    rule = lambda p, v: {page.CLASS: lambda e: e.CurrentClassName == v, page.KIND: lambda e: e.CurrentControlType == v, gecko.ID: lambda e: e.id == v, gecko.OFF: lambda e: e.off == v}[p]
    a = Fake(CreatePropertyCondition=rule, CreateAndCondition=lambda x, y: lambda e: x(e) and y(e), document=rule(page.KIND, 50030), tab=rule(page.KIND, 50019), edit=rule(page.KIND, 50004), CompareElements=lambda x, y: x is y, wanted=None, ControlViewWalker=Fake(GetParentElement=lambda e: e.up), RawViewWalker=Fake(GetParentElement=lambda e: e.up), CreateTrueCondition=lambda: lambda e: True, raw=None, showing=lambda e: True, visible=lambda e: True)
    doc = lambda name, url, *kids, **k: El(50030, name, kids, url, **k)

    def ask(root, call, fox=False, kind="Chrome_WidgetWin_1"):
        a.ElementFromHandle = lambda _: root; was = page.client, page.panes, native.kind, gecko.ours, page.rows_of, page.frame_of; page.Known.windows.pop(5, None)
        page.client, page.panes, native.kind, gecko.ours, page.frame_of = lambda: a, lambda _: [], lambda _: kind, lambda _: fox, lambda _: (0, 0, 9, 9)
        try: return call(root)
        finally: page.client, page.panes, native.kind, gecko.ours, page.rows_of, page.frame_of = was

    def tabs_of(root):
        page.rows_of = lambda *_: []; page.tabs(5); return page.Known.of(5).strip
    mail, news = doc("Mail", "https://mail.test/"), doc("News", "https://news.test/", El(50019, "Overview", cls="MuiTab-root Tab"), El(50019, "Prices", cls="MuiTab-root Tab"))
    # Vivaldi: its own window is a page with the title of the window, and the page he sees stands in it
    side, frame_ = doc("News", "https://news.test/panel"), doc("Ad", "https://ad.test/"); news.kids.append(frame_); frame_.up = news
    row = El(50018, "Tabs", [El(50019, "News", cls="tab-wrapper active"), El(50019, "Mail", cls="tab-wrapper")], cls="tab-strip"); at = El(50004, "Address", url="https://news.test/", cls="UrlBar-UrlField url", id="urlFieldInput")
    ui = lambda *parts: El(50032, "News - Vivaldi", [doc("News - Vivaldi", page.VIVALDI + "window.html", *parts)]); deck_ = El(50030, "", [El(50030, "", [news], id="17")], id="webview-container")
    check("Vivaldi: the page is taken and not the window around it, nor a page at its side", ask(ui(row, side, deck_), lambda r: page.showing(r, 5)) is news)
    check("Vivaldi: its page is not there yet, so there is none", ask(ui(row), lambda r: page.showing(r, 5)) is None)
    check("Vivaldi: its tabs are the browser's", ask(ui(row, deck_), tabs_of) is row and ask(ui(deck_, row), tabs_of) is row)
    check("Vivaldi: tabs on the page he reads are not", ask(ui(deck_), tabs_of) is None)
    def slow(root):
        """The first look comes before the window has described its tabs."""
        page.rows_of = lambda found, *_: [dict(label=e.CurrentName, selected=False) for e in map(found.GetElement, range(found.Length))]
        kids = root.kids[0].kids; tabs, root.kids[0].kids = kids[0], kids[1:]; one = page.tabs(5); root.kids[0].kids = kids; return one, [t["label"] for t in page.tabs(5)]
    got = ask(ui(row, deck_), slow); check("Vivaldi: tabs that come up a moment later are found by the next look", got == ([], ["News", "Mail"]), got)
    P, gaps = page.Page.__new__(page.Page), []; P.at = dict(window_id=5); P.tap = lambda x, y, hwnd=None, pause=.012: gaps.append((x, y, pause)); P.click(dict(web=False, role="TabItem", selected=True, el=Fake(CurrentBoundingRectangle=Fake(left=100, top=6, right=280, bottom=36), CurrentIsOffscreen=False)))
    check("a tab is pressed without a pause, or a mouse that moves meanwhile drags it out of the window", gaps == [(182, 21, 0)], gaps)
    def read(root):
        """A whole look at the window, as each request takes it."""
        P = page.Page.__new__(page.Page); P.at = dict(window_id=5); P.allow = lambda *_: None; P.now = lambda: 0; P.paints_in = lambda _: False; P.choices, P.painted = lambda: [], {}
        page.rows_of = lambda found, *_: [dict(id=i, role="Button", label=e.CurrentName, value="", focused=False, selected=False, at=(0, 0, 9, 9), el=e) for i, e in enumerate(map(found.GetElement, range(found.Length)))]
        real, page.tidy, page.bubbles = (page.tidy, page.bubbles), lambda rows: rows, lambda _: []
        try: P.once(); return P.url, [r["label"] for r in P.body]
        finally: page.tidy, page.bubbles = real
    note, panel = doc("Note", "https://note.test/", El(50000, "Milk")), doc("Search", "https://search.test/", *[El(50000, f"Hit {i}") for i in range(9)])
    for x in (note, panel): x.CurrentBoundingRectangle = Fake(left=0, top=0, right=9, bottom=9)
    got = ask(ui(row, panel, El(50030, "", [note], id="webview-container")), read); check("Vivaldi: a page with next to nothing on it is not swapped for a panel at its side", got == ("https://note.test/", ["Milk"]), got)
    empty, full = doc("", "https://app.test/"), doc("Board", "https://app.test/board", *[El(50000, f"Card {i}") for i in range(9)])
    for x in (empty, full): x.CurrentBoundingRectangle = Fake(left=0, top=0, right=9, bottom=9)
    got = ask(El(50032, "Board", [empty, full]), read); check("an app that stacks its pages: the one with something on it", got[0] == "https://app.test/board" and len(got[1]) == 9, got)
    fake = El(50004, "Search", cls="UrlBar-UrlField Omnibox"); page_ = doc("News", "https://news.test/", fake)
    check("Vivaldi: its address field, and never a field on a page", ask(ui(deck_, at), lambda r: page.field(5)) is at and ask(ui(El(50030, "", [page_], id="webview-container")), lambda r: page.field(5)) is None)
    for name, cls in (("Opera", "AddressTextfieldView"), ("Brave", "BraveOmniboxViewViews"), ("Chrome", "OmniboxViewViews")):
        el = El(50004, url="https://news.test/", cls=cls); check(f"{name}: its address field", ask(El(50032, "News", [doc("News", "https://news.test/", El(50004, cls=cls)), El(50021, "", [el])]), lambda r: page.field(5)) is el)
    # Opera: the first tab can stand in a group
    corner = El(50019, "GX Corner", cls="TabGx"); bar = El(50018, "", [El(50026, "", [corner], cls="TabGroupViewGx"), El(50019, "News", cls="TabGx")], cls="TabBarGx")
    check("Opera: all of its tabs and not only those of the first group", ask(El(50032, "News", [bar, news2 := doc("News", "https://news.test/")]), tabs_of) is bar)
    check("a browser whose row of tabs is no such part: what they stand in", ask(El(50032, "News", [inner := El(50033, "", [El(50019, "News", cls="Tab")])]), tabs_of) is inner)
    # Opera shows its own list of files before the window of Windows
    def all_files(*kids):
        real, w_ = (pickers.u.EnumWindows, pickers.u.GetWindow, pickers.u.IsWindowVisible), El(50032, "", kids); pickers.u.EnumWindows, pickers.u.GetWindow, pickers.u.IsWindowVisible = lambda f, _: f(9, 0), lambda h, _: 5, lambda _: 1
        try: return ask(w_, lambda _: pickers.all_files(5))
        finally: pickers.u.EnumWindows, pickers.u.GetWindow, pickers.u.IsWindowVisible = real
    tile, gx = El(50026, cls="Tile_tile__x App_showAllTile__+R"), El(50000, "Show all files", cls="GxButton")
    check("Opera: its own list of files leads to all files", all_files(El(50032, cls="EasyFilesViewWebPopup", kids=[El(50026, cls="Tile_tile__x"), tile])) is tile and all_files(El(50033, cls="EasyFilesViewGx", kids=[gx, El(50000, "Close this popup", cls="GxButton")])) is gx)
    check("  and nothing is pressed in another window of Opera's", all_files(El(50033, cls="SomethingGx", kids=[gx])) is None)
    # private windows: each browser says it in its own way
    def shut(app, *kids, name="x"):
        was = privacy.program, page.modern, page.wake, time.sleep; privacy.program, page.modern, page.wake, time.sleep = lambda _: app, lambda _: True, lambda _: None, lambda _: None
        real, native.u.GetWindowThreadProcessId = native.u.GetWindowThreadProcessId, lambda *_: 1
        try: return ask(El(50032, name, kids), lambda r: sent.veiled(5))
        finally: (privacy.program, page.modern, page.wake, time.sleep), native.u.GetWindowThreadProcessId = was, real
    for app, cls, tail, more in (("chrome.exe", "BrowserRootView", " - Google Chrome", " (Incognito)"), ("msedge.exe", "BrowserRootView", " - [InPrivate] - Microsoft\u200b Edge", ""), ("brave.exe", "BraveBrowserRootView", " - Brave", " (Private)"), ("opera.exe", "RootView", " - Opera", " (Private)")):
        check(f"{app}: a usual window is none, a private one is", (more == "" or shut(app, El(50033, "News" + tail, cls=cls)) is False) and shut(app, El(50033, "News" + tail + more, cls=cls)) is True)
    check("Opera: a window that is not known to be a usual one counts as private", shut("opera.exe", El(50033, "Easy Files view", cls="RootView")) and shut("opera.exe"))
    field = lambda *more: doc("News", page.VIVALDI + "window.html", El(50021, "", [El(50026, "", [at], cls="UrlField"), *more], cls="toolbar toolbar-mainbar")); badge = El(50026, cls="UrlBar-PrivateWindowIndicator")
    check("Vivaldi: the badge beside its address field", shut("vivaldi.exe", field()) is False and shut("vivaldi.exe", field(badge)) is True); check("  no field to be seen: it counts as private", shut("vivaldi.exe", doc("News", page.VIVALDI + "window.html")) is True)
    check("  a badge on a page he reads says nothing", shut("vivaldi.exe", field(), El(50032, "", [doc("News", "https://news.test/", El(50026, cls="UrlBar-PrivateWindowIndicator"))])) is False)
    # a tab strip behind the page, as with tabs on the side, and a page with tabs of its own
    side = El(50019, "News", cls="EdgeTab"); pane = El(50018, "", [side]); news2 = doc("News", "https://news.test/", El(50019, "Prices", cls="MuiTab-root Tab"))
    check("tabs on the side: the browser's own are found behind the page", ask(El(50032, "News - Brave", [news2, pane]), tabs_of) is pane)
    news3 = doc("News", "https://news.test/", El(50019, "Prices", cls="MuiTab-root Tab"))
    check("an app window without tabs has none, whatever the page calls its own", ask(El(50032, "News", [news3]), tabs_of) is None)
    # Firefox: pages behind are all there, first ones first
    question = doc("", gecko.QUESTION + ".xhtml"); tabs = El(50018, id="tabbrowser-tabs", kids=[El(50026, id="pinned-tabs-container", kids=[El(50019, "Mail")]), El(50019, "News")]); other = doc("News", "https://news.test/2")
    deck = lambda *panels: El(50032, "News \u2014 Mozilla Firefox", [tabs, El(50033, id="tabbrowser-tabpanels", kids=panels)])
    both = deck(El(50033, kids=[mail], off=True), El(50033, kids=[doc("News", "https://news.test/", doc("Ad", "https://ad.test/")), question]))
    got = ask(both, lambda r: page.showing(r, 5), True, gecko.KIND); check("Firefox: the page he sees, not the first one and not a frame in it", got.url == "https://news.test/", got.url)
    over = ask(both, lambda r: gecko.pages(a, r), True)[1]; check("  and the question that lies over it", over == [question], over)
    check("  its tabs, pinned ones too", ask(both, tabs_of, True, gecko.KIND) is tabs)
    check("  a window of its bookmarks has none, and that is no fault", ask(El(50032, "Library", [El(50023, "History")]), tabs_of, True, gecko.KIND) is None)
    split = deck(El(50033, kids=[mail]), El(50033, kids=[other])); check("  two side by side: the one that the title names", ask(split, lambda r: page.showing(r, 5), True, gecko.KIND) is other)
    bare = El(50032, "News \u2014 Mozilla Firefox", [doc("Mail", "https://mail.test/", off=True), other]); check("  without the stack of pages: the one that is on the screen", ask(bare, lambda r: page.showing(r, 5), True, gecko.KIND) is other)
    check("  nothing on the screen: no page, and not one from behind", ask(El(50032, "x", [doc("Mail", "https://mail.test/", off=True)]), lambda r: page.showing(r, 5), True, gecko.KIND) is None)


def calls():
    """Firefox has the page of the first tab first, also while he sees another one: the buttons of a call, and the chat of a stream."""
    import meetings, onair
    button = lambda name: Fake(CachedIsEnabled=True, CachedName=name, GetCachedPropertyValue=lambda _: None)
    doc = lambda url, *names: Fake(GetCurrentPropertyValue=lambda _: url, FindFirst=lambda *_: None, FindAllBuildCache=lambda *_: Fake(Length=len(names), GetElement=[button(n) for n in names].__getitem__))
    mail, meet, chat = doc("https://mail.test/", "Compose"), doc("https://meet.google.com/abc", "Turn off microphone (ctrl + d)", "Leave call"), doc("https://www.twitch.tv/popout/ada/chat")
    a = Fake(document=1, wanted=1, RawViewCondition=1, CreateCacheRequest=lambda: Fake(AddProperty=lambda _: None), CreatePropertyCondition=lambda *_: 1, CreatePropertyConditionEx=lambda *_: 1, ElementFromHandle=lambda _: Fake(FindFirst=lambda *_: mail))
    was = page.client, page.showing, meetings.buttons; page.client, page.showing, meetings.buttons = lambda: a, lambda root, h: meet, lambda a: 1
    try:
        call = meetings.Call("Meet", 5, 1, True).look(); check("the buttons of a call are looked for on the page he sees", call.joined, call.parts); page.showing = lambda root, h: chat
        try: got = onair.Onair.seen(5, "twitch")
        except onair.Trouble as e: got = str(e)
        check("and the chat of a stream as well", got == [], got)
    finally: page.client, page.showing, meetings.buttons = was


# ---- the stand-in -------------------------------------------------------------------
NET = Path(os.environ.get("SystemRoot", "C:/Windows"), "Microsoft.NET/Framework64/v4.0.30319")


def window():
    import byname_test
    from hands import Hands
    home = Path(tempfile.mkdtemp(prefix="gecko-")); exe = home / "firefox.exe"
    made = subprocess.run([str(NET / "csc.exe"), "/nologo", "/target:winexe", f"/out:{exe}", f"/lib:{NET / 'WPF'}", "/r:UIAutomationProvider.dll", "/r:UIAutomationTypes.dll", "/r:WindowsBase.dll", str(Path(__file__).with_name("gecko_stand.cs"))], capture_output=True, text=True, creationflags=0x08000000)
    if not exe.exists(): return check("the stand-in was built", False, made.stdout)
    h, started = Hands("gecko"), []; h.call("set_agent_cursor_enabled", enabled=False)

    def start(name, *more):
        p = subprocess.Popen([str(exe), str(home / name), *more]); started.append(p); end = time.time() + 15
        while time.time() < end:
            try: return p, json.loads((home / name).read_text("utf-8"))["window"]
            except (OSError, ValueError): time.sleep(.05)
        raise SystemExit("the stand-in did not start")
    p, hwnd = start("a.json")

    def now(key=None):
        for _ in range(40):
            try: d = json.loads((home / "a.json").read_text("utf-8")); return d if key is None else d[key]
            except (OSError, ValueError): time.sleep(.02)
    try:
        q, over = start("b.json", "private"); native.u.SetForegroundWindow(native.w.HWND(over)); time.sleep(.3)          # another window lies over it, as while he works
        print("in front is", "the other window" if native.u.GetForegroundWindow() == over else "none of the two or the first", flush=True)
        check("it is known as a Firefox that describes itself", gecko.ours(hwnd) and page.modern(hwnd)); D = desktop.Desktop(h, only={p.pid}); D.front = hwnd
        W = D.current(); check("and worked like a page", isinstance(W, page.Page) and W.fox, type(W)); t = time.perf_counter(); W.read(); print(f"      read in {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
        check("which page this is", (W.url, W.title) == ("https://notes.example.com/", "Notes \u2014 Mozilla Firefox"), (W.url, W.title)); check("its text, and not that of a tab behind", "This is Notes" in W.text and "This is Mail" not in W.text and "This is Shop" not in W.text, W.text[:300])
        check("its tabs, the pinned one too", [(t["label"], t["selected"]) for t in W.tabs] == [("Mail", False), ("Notes", True), ("Shop", False)], [(t["label"], t["selected"]) for t in W.tabs])
        check("the numbers are all different", len(W.rows) == len({r["id"] for r in W.rows.values()}) > 10, len(W.rows))
        row = lambda name: next(r for r in W.read().body if r["label"] == name and r["role"] != "Text")

        def job(answer, yes=True, then='done'): return byname_test.job(D.current(), h, answer, yes, D, then)
        id = lambda name: row(name)["id"]
        r, asked, b, said = job(f'set {id("Your name")} "Ada Lovelace"\nset {id("Message")} "one\\ntwo"\nclick {id("Only Notes")}\ndone')
        d = now(); check("the planner fills two boxes and presses, in the background", d["did"][-1] == "pressed Only Notes" and "Ada Lovelace" in str(d["did"]) and native.u.GetForegroundWindow() != hwnd, (r, said, d["did"])); check("  a message keeps its lines", "set Message=one\ntwo" in d["did"], d["did"])
        check("  each once, and nothing was typed blindly", d["did"].count("pressed Only Notes") == 1 and not [x for x in d["did"] if x.startswith(("key", "wheel", "asked"))], d["did"])
        r, asked, b, said = job(f'set {id("Colour")} "blue"\ndone'); check("a drop-down", now("did")[-1] == "chose blue", (r, said, now("did")))
        W = D.current().read()
        try: W.set(row("Shouts"), "quiet"); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("a page that changes what is put in: it does not say done", "quiet" not in wrong and "Shouts" in wrong, wrong)
        try: W.write("secret words", False); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("letters without a box are not sent anywhere", wrong and "secret" not in json.dumps(now()), wrong)
        W.add(row("Your name"), "and Charles"); check("something is added behind a text", W.value_of(row("Your name")) == "Ada Lovelace and Charles", W.value_of(row("Your name")))
        n = len(now("did"))
        try: W.write("\nx", True); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("  and no new line in front of them either", wrong and now("did")[n:] == [], (wrong, now("did")[n:]))
        try: W.chars("x"); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("  by nobody who types without write() either", "nothing was typed" in wrong, wrong)
        r, asked, b, said = job('key "space"\ndone', yes=False); check("the space bar is asked about while Firefox does not say what it would press", asked and "space" in asked[0] and "key 32" not in now("did"), (r, asked, now("did")[-2:]))
        # scrolling: the wheel would go to where his pointer is
        W.scroll("down"); one = now("rolled")[1]; check("scroll goes down most of a screen", 300 < one <= 640 and now("list") == 0, now()["rolled"])
        W.scroll("up"); check("and up again", now("rolled")[1] < one / 3, now("rolled")); W.scroll("bottom"); far = now("rolled")[1]; check("to the end", far > 1500, far)
        try: W.scroll("down"); wrong = ""
        except pilot.Stop as e: wrong = str(e)
        check("at the end it says so", "further" in wrong, wrong); W.scroll("top"); check("to the top, where its first line can be seen", now("rolled")[1] <= 10, now("rolled")); check("the pages behind and the wheel were left alone", now("rolled")[0] == now("rolled")[2] == 0 and "wheel" not in now("did"), now("rolled"))
        W.scroll("down", next(r for r in W.read().body if r["label"] == "Row 2")); check("a list on the page scrolls by itself", now("rolled")[1] <= 10 and now("list") > 100, (now("rolled"), now("list"))); W.read(); check("  and shows what comes next", any(r["label"] == "Row 9" for r in W.body), [r["label"] for r in W.body if "Row" in r["label"]]); W.scroll("top", next(r for r in W.body if r["label"].startswith("Row")))
        hit = W.find("Line 40 of Notes"); check("find brings a line into view", hit and hit["label"] == "Line 40 of Notes" and now("rolled")[1] > 800, (hit and hit["label"], now("rolled"))); W.scroll("top")
        # a question of the page
        n = len(now("did")); r, asked, b, said = job(f'click {id("Ask me")}\nlook', then='fail "stop"'); W = D.current().read(); check("a question over the page is read", "Really delete the whole folder?" in W.asks, W.asks)
        r, asked, b, said = job(f'click {next(r["id"] for r in W.body if r["label"] == "OK")}\ndone', yes=False); check("its OK says what it is about, and a no leaves it", asked and "Really delete" in asked[0] and "answered OK" not in now("did"), (asked, now("did")[n:]))
        r, asked, b, said = job(f'click {next(r["id"] for r in W.read().body if r["label"] == "OK")}\ndone'); check("a yes presses it once", now("did").count("answered OK") == 1 and not D.current().read().asks, (asked, now("did")[n:]))
        # tabs
        r, asked, b, said = job(f'tab {next(t["id"] for t in D.current().read().tabs if t["label"] == "Shop")}\ndone'); W = D.current().read(); check("another tab, and its page", now("tab") == 2 and "This is Shop" in W.text and W.url.endswith("/cart"), (r, said, now("tab"), W.url))
        W.click(row("Order")); check("a button that all pages have is pressed on this one", now("did")[-1] == "pressed Order")
        W.close_tab(); check("closing a tab closes it, and does not press the button for its sound", now("tabs") == 2 and "closed Shop" in now("did") and "muted Shop" not in now("did"), now("did")[-3:])
        # addresses
        opened = []; D.opener = lambda url: opened.append(url); at = D.current().read(); want = at.url + "week"
        n = len(now("did"))         # behind another window it cannot see whether the letters would go into the address field
        try: at.visit(want); wrong = ""
        except page.NoBar as e: wrong = str(e)
        check("behind another window no address is typed: that goes into a new tab", wrong and now("did")[n:] == [] and now("tabs") == 2, (wrong, now("did")[n:]))
        real, page.u.GetForegroundWindow = page.u.GetForegroundWindow, lambda: hwnd; dictate.focused = lambda h: h; page.u.SendMessageW(native.w.HWND(hwnd), 0x8001, 1, 0)          # now it is in front, which cannot really be on a hidden desktop
        try: got = D.go(want, False, at)
        except pilot.Stop as e: got = Fake(url=str(e))
        check("in front, an address on the same site goes into the same tab", now("did")[-1] == "went " + want and got.url == want and not opened and now("tabs") == 2, (got.url, opened, now("did")[-2:], now("boxes").get("Search or enter address")))
        W = D.current().read(); b = gecko.bar(page.client(), page.client().ElementFromHandle(hwnd)).CurrentBoundingRectangle; W.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2); time.sleep(.2)
        check("he can dictate into the address field, and it is known where that goes", dictate.Box.bar(W) and W.typing(), (dictate.Box.bar(W), W.typing()))
        try: D.go(at.url + "blank", False, D.current().read()); W = D.current().read()
        except pilot.Stop as e: W = Fake(url=str(e), body=[])
        check("an empty page stays the page, and the list beside it is not taken for it", W.url.endswith("blank") and not any("Visited" in r["label"] for r in W.body), (W.url, [r["label"] for r in W.body][:9]))
        page.u.GetForegroundWindow = real; page.u.SendMessageW(native.w.HWND(hwnd), 0x8001, 0, 0)
        privacy.names.list, was = ["example.com"], (privacy.names.list, privacy.names.tests); privacy.names.tests = [("example.com", *privacy.Names.test("example.com"))]
        try: D.current().read(); wrong = ""
        except pilot.Private as e: wrong = str(e)
        finally: privacy.names.list, privacy.names.tests = was
        check("a site he wants left alone is left alone in Firefox, though its title does not say its name", "private" in wrong, wrong)
        check("a private window counts as one, and the other does not", sent.veiled(over) and not sent.veiled(hwnd), (sent.veiled(over), sent.veiled(hwnd)))
    finally:
        for x in started: x.kill(); x.wait()
        h.close(); __import__("shutil").rmtree(home, ignore_errors=True)


if "window" in sys.argv: window()
else: names(); filling(); came(); patience(); first(); ways(); adding(); keys(); newlines(); behind(); honest(); trees(); calls()
print(f"{len(bad)} wrong: {bad}" if bad else "gecko: all good"); sys.stdout.flush(); os._exit(bool(bad))
