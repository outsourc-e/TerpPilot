"""Controls that do not do what they are told the first time.

In normal windows: menus and right-click menus, dates and times, number boxes, sliders, trees, lists longer than the window.
On pages: drop-downs, dates, sliders, trees, menus that open in steps, lists that load while scrolling.
Everything happens in the window itself, by messages and Windows' accessibility: no window comes to the front, the keyboard and the mouse stay where they are.
Each change is read back. What did not take raises a ValueError with the reason in plain words, and gives nothing if a control is not of a kind it knows.
"""
import contextlib
import ctypes as c
import datetime
import json
import re
import threading
import time

from _ctypes import COMError                        # the window or the control went away meanwhile

import native
import words
from native import u, w

UP, DOWN, RIGHT, ENTER, ESCAPE = 38, 40, 39, 13, 27
MENUITEM, MENU, SPINNER, TREEITEM = 50011, 50009, 50016, 50024
OPEN = {"open": True, "opened": True, "expand": True, "expanded": True, "close": False, "closed": False, "collapse": False, "collapsed": False}
POPUP = "#32768"                                    # what Windows calls the window of its own menus
for f, args, back in ((u.GetMenu, [w.HWND], w.HMENU), (u.GetSubMenu, [w.HMENU, c.c_int], w.HMENU), (u.GetMenuItemCount, [w.HMENU], c.c_int), (u.GetMenuItemID, [w.HMENU, c.c_int], w.UINT),
                      (u.GetMenuState, [w.HMENU, w.UINT, w.UINT], w.UINT), (u.GetMenuStringW, [w.HMENU, w.UINT, w.LPWSTR, c.c_int, w.UINT], c.c_int), (u.GetParent, [w.HWND], w.HWND),
                      (u.PostMessageW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL), (u.ScreenToClient, [w.HWND, c.POINTER(w.POINT)], w.BOOL), (u.IsWindowVisible, [w.HWND], w.BOOL), (u.IsWindowEnabled, [w.HWND], w.BOOL)):
    f.argtypes, f.restype = args, back


def send(hwnd, message, a=0, b=0, wait=400):
    """Tell a control something and wait until it has done it."""
    out = c.c_size_t()
    if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, wait, c.byref(out)):
        raise ValueError("the window did not react")
    return out.value


def press(hwnd, code):
    send(hwnd, 0x100, code, 1)
    send(hwnd, 0x101, code, 1 | 3 << 30)


def text_of(hwnd):
    b = c.create_unicode_buffer(400)
    send(hwnd, 0xD, 400, c.addressof(b))
    return b.value


def flat(text):
    """A menu entry's or an option's words, without its shortcut, its underlined letter and its three dots."""
    return " ".join(re.sub(r"(?:\t.*|\.{3}|\u2026)$", "", str(text or "")).replace("&", "").split()).casefold()


# "Pin (Ctrl+Shift+P)", "Pin Ctrl+Shift+P": many programs that are made of a web page write the shortcut into the name. One key alone counts only if nobody would name a thing like that
MOD = r"(?:ctrl|control|strg|alt|altgr|option|shift|umschalt|maj|cmd|command|win|windows|super|meta)"
KEY = r"(?:\S|f\d{1,2}|enter|return|esc|escape|tab|space|spacebar|backspace|del|delete|ins|insert|home|end|pgup|pgdn|page ?(?:up|down)|(?:arrow ?)?(?:up|down|left|right)|plus|minus|entf|einfg|eingabe|leertaste|pos1|ende|suppr|entr\u00e9e)"
SHORTCUT = re.compile(rf"\s*(?:[(\[](?:(?:{MOD}\s?\+\s?)+{KEY}|f\d{{1,2}}|del|entf|suppr)[)\]]|\s(?:{MOD}\+)+{KEY})$")
bare = lambda name: name if re.search(r"(?:ctrl|control|strg)\s?\+\s?alt\s?\+\s?(?:del|entf)", name) else re.sub(r"(?:\.{3}|\u2026)$", "", SHORTCUT.sub("", name))       # "Send Ctrl+Alt+Del" sends just that


def one(want, names, what="here", loose=False):
    """Which of these names is meant. Loose also takes the only one that begins with the words, holds them or is one of what they are many of: right for a list of countries, never for a menu,
    where he is asked about the words that were given and not about the entry they happen to fit."""
    want, have = flat(want), [flat(n) for n in names]
    for fits in (lambda n: n == want, lambda n: bare(n) == want, lambda n: n.startswith(want), lambda n: want in n, lambda n: words.stem(n) == words.stem(want) != [])[:5 if loose else 2]:
        hits = [i for i, n in enumerate(have) if want and n and fits(n)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise ValueError(f"{len(hits)} entries fit {want!r} {what}: " + ", ".join(names[i] for i in hits[:12]))
    if loose:                               # "Price: low to high" for "Price, low to high"
        only = lambda n: " ".join(re.sub(r"[,;:](?=\s|$)|\s[-\u2013\u2014](?=\s)", " ", n).split())        # only these: "A-" is not "A+", and "C" is not "C++"
        hits = [i for i, n in enumerate(have) if only(want) and only(n) == only(want)]
        if len(hits) == 1:
            return hits[0]
    raise ValueError(f"{want!r} is not {what}. There is: " + ", ".join(json.dumps(n, ensure_ascii=False) if "," in n else n for n in names if n)[:900])


def named(window, said, long=25):
    """What a long drop-down offers of the things he spoke of. The brain gets only the beginning of such a list, and then takes what comes closest in it."""
    out, spoken = [], " ".join(re.findall(r"\w+", said.casefold()))
    heard = {x for x in spoken.split() if len(x) > 3}
    for i, names in (getattr(window, "options", None) or {}).items():
        if len(names) > long:
            plain = [" ".join(re.findall(r"\w+", n.casefold())) for n in names]
            hits = [n for n, p in zip(names, plain) if p and (f" {p} " in f" {spoken} " or p in spoken and re.search(r"[^\x00-\u052f]", p))]        # some write without spaces
            hits = hits or [n for n, p in zip(names, plain) if heard & set(p.split())]
            if 0 < len(hits) < 9:
                out.append(f"\n{i} also offers " + ", ".join(json.dumps(n, ensure_ascii=False) for n in hits))
    return "".join(out)


def java(hwnd):
    """The part that knows Java programs, if this is one of them that can be read."""
    import java
    return java if java.ready(hwnd) else None


# ---- which window a control is ------------------------------------------------
def slider(hwnd):
    """Where it stands, and from where to where it goes. These can be below nothing, which comes back as a huge number."""
    return [c.c_int(send(hwnd, what)).value for what in (0x400, 0x401, 0x402)]


def children(hwnd):
    found = []
    u.EnumChildWindows(hwnd, native.PROC(lambda h, _: found.append(h) or True), 0)
    return found


def rect(hwnd):
    r = w.RECT()
    u.GetWindowRect(hwnd, c.byref(r))
    return r.left, r.top, r.right, r.bottom


def frame(row):
    f = row.get("frame") or {}
    return (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None


def near(a, b, by=4):
    return all(abs(p - q) <= by for p, q in zip(a, b))


def own(window, row, kind=""):
    """The control's own window, if it has one."""
    f = frame(row)
    return next((h for h in children(window.at["window_id"]) if f and kind in native.kind(h).casefold() and u.IsWindowVisible(h) and near(rect(h), f)), None)


def under(hwnd, x, y):
    """The innermost visible part of this window at a point, whatever lies over the window."""
    hits = [h for h in children(hwnd) if u.IsWindowVisible(h) and (lambda r: r[0] <= x < r[2] and r[1] <= y < r[3])(rect(h))]
    return min(hits, key=lambda h: (lambda r: (r[2] - r[0]) * (r[3] - r[1]))(rect(h)), default=hwnd)


def tap(hwnd, x, y):
    p = w.POINT(round(x), round(y))
    u.ScreenToClient(hwnd, c.byref(p))
    at = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF
    for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
        u.PostMessageW(hwnd, message, keys, at)


def uia():
    import page                                     # it reads terppilot, and terppilot reads this
    return page.client(), page.U


def pattern(el, number, kind):
    p = el.GetCurrentPattern(number)
    return p.QueryInterface(kind) if p else None


def opener(el):
    return pattern(el, 10005, uia()[1].IUIAutomationExpandCollapsePattern)


def elements(root, kind, scope=4):
    found = root.FindAll(scope, uia()[0].CreatePropertyCondition(30003, kind))
    return [found.GetElement(i) for i in range(found.Length)]


def element(window, row):
    """The accessible object behind a row, looked for in the smallest part of the window that holds it."""
    a, f = uia()[0], frame(row)
    if not f:
        return None
    named = a.CreatePropertyCondition(30005, row.get("label") or "")
    top = window.at["window_id"]
    for h in dict.fromkeys((under(top, (f[0] + f[2]) / 2, (f[1] + f[3]) / 2), top)):
        found = a.ElementFromHandle(h).FindAll(7, named)
        for i in range(found.Length):
            b = found.GetElement(i).CurrentBoundingRectangle
            if near((b.left, b.top, b.right, b.bottom), f):
                return found.GetElement(i)
    return None


def mixed(el):
    """Is there more in this box of Firefox's than one piece of bare text, such as a link, a picture or a bold word? Given its text anew it would lose all that."""
    walk = uia()[0].RawViewWalker
    kid = walk.GetFirstChildElement(el)
    return bool(kid) and bool(kid.CurrentControlType not in (50020, 50004) or walk.GetNextSiblingElement(kid) or walk.GetFirstChildElement(kid))


def rich(window, row):
    """The same for a Firefox that is worked through the driver. No if nobody can tell."""
    try:
        el = native.kind(window.at["window_id"]) == "MozillaWindowClass" and element(window, row)
        return bool(el) and mixed(el)
    except COMError:
        return False


# ---- reading ------------------------------------------------------------------
def fix(window):
    """What the driver does not tell about a window: what a slider really stands at, and which parts of a tree are open."""
    sliders, trees = [], []
    for i, e in window.rows.items():
        (sliders if e["role"] == "Slider" else trees if e["role"] == "TreeItem" else []).append(e)
    if not sliders and not trees:
        return
    try:
        for e in sliders:
            if h := own(window, e, "trackbar"):
                at, *ends = slider(h)
                e["value"], e["range"] = str(at), ends
        if trees:
            a, U = uia()
            want = a.CreateCacheRequest()
            for p in (30001, 30005, 30070):
                want.AddProperty(p)
            for h in [h for h in children(window.at["window_id"]) if "treeview" in native.kind(h).casefold() and u.IsWindowVisible(h)]:
                found = a.ElementFromHandle(h).FindAllBuildCache(4, a.CreatePropertyCondition(30003, TREEITEM), want)
                there = {(n.CachedName, n.CachedBoundingRectangle.top): n for n in (found.GetElement(i) for i in range(found.Length))}
                for e in trees:
                    n = there.get((e.get("label"), (e.get("frame") or {}).get("y")))
                    if n and (state := n.GetCachedPropertyValue(30070)) in (0, 1):
                        e["open"], e["node"] = bool(state), n
    except (ValueError, COMError):                   # only an extra: without it the window is as readable as before
        pass


def crowd(window, most=100):
    """Which rows not to tell, and which to tell first. Parts of scroll bars and the numbers beside a table are nothing to anybody, and of a long table or list
    the beginning is enough: every row costs reading time. What was looked for comes first, with the rest of its line."""
    skip, first, lines, count = set(), set(), set(), {}
    line = lambda e: (m := re.search(r"\bRow (\d+)\b", e.get("label") or "")) and m[1]
    for i, e in window.rows.items():
        if window.sought and window.sought in f"{e.get('label') or ''} {e.get('value') or ''}".casefold():
            first.add(i)
            lines.add(line(e))
    first |= {i for i, e in window.rows.items() if line(e) and line(e) in lines}
    for i, e in window.rows.items():
        if e["role"] in ("Thumb", "ScrollBar") or e["role"] == "Header" and re.fullmatch(r"Row \d+|Top Left Header Cell", e.get("label") or ""):
            skip.add(i)
        elif i not in first and (line(e) or e["role"] in ("DataItem", "ListItem", "TreeItem")):
            group = "table" if line(e) else (e.get("parent_index"), e["role"])
            count[group] = count.get(group, 0) + 1
            if count[group] > most and not e.get("selected"):
                skip.add(i)
    return skip, first, sum(max(0, n - most) for n in count.values())


# ---- setting a value ------------------------------------------------------------
def number(value):
    m = re.fullmatch(r"\s*(-?[\d.,]+)\s*(%?).*", str(value))
    if not m:
        raise ValueError(f"{value!r} is not a number")
    said = m[1].replace(",", "." if re.fullmatch(r"-?\d+,\d\d?", m[1]) else "")        # 3,5 is three and a half
    return float(said), bool(m[2])


def put(window, row, value):
    """Set one of the controls that need more than being told. Says whether it was one."""
    if java(window.at["window_id"]):
        return False                                # set_value knows how, see java.py
    if row["role"] == "TreeItem":
        want = OPEN.get(value.strip().casefold())
        if want is None:
            raise ValueError('an item of a tree can be set to "open" or "closed"')
        p = opener(row["node"]) if row.get("node") else None
        if not p:
            raise ValueError(f"there is nothing to open under {row.get('label')!r}")
        (p.Expand if want else p.Collapse)()
        end = time.perf_counter() + .8
        while bool(p.CurrentExpandCollapseState) != want:
            if time.perf_counter() > end:
                raise ValueError(f"{row.get('label')!r} did not {'open' if want else 'close'}")
            time.sleep(.02)
        return True
    if row["role"] == "Slider" and (h := own(window, row, "trackbar")):
        _, low, high = slider(h)
        goal, share = number(value)
        goal = round(low + goal / 100 * (high - low) if share else goal)
        if not low <= goal <= high:
            raise ValueError(f"this slider goes from {low} to {high}")
        send(h, 0x405, 1, goal)
        tall = u.GetWindowLongW(h, -16) & 2
        for what in (4 | (goal & 0xFFFF) << 16, 8):         # and tell the app, as a hand that lets go of it does
            send(u.GetParent(h), 0x115 if tall else 0x114, what, h)
        if slider(h)[0] != goal:
            raise ValueError(f"the slider stands at {slider(h)[0]}")
        return True
    if row["role"] in ("ComboBox", "Edit", "Pane", "DatePicker", "DateTimePicker", "Custom") and (h := own(window, row, "datetimepick")):
        date(h, value)
        return True
    if row["role"] in ("Edit", "Spinner") and (h := own(window, row, "edit")) and uia()[0].ElementFromHandle(u.GetParent(h)).CurrentControlType == SPINNER:
        r = window.hands.call("set_value", **window.at, element_token=f"{window.snapshot}:{row['element_index']}", value=value)
        if not r["ok"]:
            raise ValueError(r["text"][:240])
        send(h, 0x100, ENTER, 1)                    # sent to the box alone, so no button of the window hears it. Until then the app does not know the number
        if flat(text_of(h)) != flat(value) and number(text_of(h))[0] != number(value)[0]:       # some step through words instead
            raise ValueError(f"the box now says {text_of(h)!r}")
        return True
    cell = window.rows.get(row.get("parent_index")) if row["role"] == "Edit" else None
    if cell and cell["role"] == "DataItem":         # the box that opens in the cell of a table. What is typed there is not kept before enter, but what the cell itself is given is
        return bool(window.hands.call("set_value", **window.at, element_token=f"{window.snapshot}:{cell['element_index']}", value=value)["ok"])
    return False


PARTS = ("y", "m", "d", "h", "mi", "s", "pm")


def local(what):
    b = c.create_unicode_buffer(100)
    c.windll.kernel32.GetLocaleInfoEx(None, what, b, 100)
    return b.value.casefold()


def months():
    if not hasattr(months, "names"):
        english = "january february march april may june july august september october november december".split()
        months.names = {n: i + 1 for i, n in enumerate(english)} | {n[:3]: i + 1 for i, n in enumerate(english)} | {"sept": 9}
        for i in range(12):
            for what in (0x38 + i, 0x44 + i, 0x10000038 + i):       # long, short, and the form it has inside a date
                months.names[local(what).strip(".")] = i + 1
        months.names.pop("", None)
        months.day_first = (lambda s: s.find("d") < s.find("m"))(local(0x1F))
        months.noon = {"am": 0, "pm": 1, "a": 0, "p": 1, local(0x28): 0, local(0x29): 1}
        months.noon.pop("", None)
    return months.names


def when(text):
    """What a date or a time says, in parts. 3/4 is read the way this PC writes dates."""
    names, out, spare = months(), {}, []
    if m := re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", text):
        out.update({k: int(v) for k, v in zip(("h", "mi", "s"), m.groups()) if v})
        text = text[:m.start()] + " " + text[m.end():]
    before = None
    for word in re.findall(r"\d+|[^\W\d_]+", re.sub(r"(?<=\d)(?:st|nd|rd|th)\b|(?<=\d)T(?=\s|$)", " ", text)):
        key = word.casefold()
        if word.isdigit():
            spare.append(word)
        elif key in names and "m" not in out:
            out["m"] = names[key]
        elif key in months.noon and ("h" in out or before and before.isdigit()):
            out["pm"] = months.noon[key]
            if "h" not in out:                      # "3 PM"
                out["h"] = int(spare.pop())
        before = word
    year_first = bool(spare) and len(spare[0]) == 4
    for n in [n for n in spare if len(n) == 4][:1]:
        out["y"] = int(n)
        spare.remove(n)
    spare = [int(n) for n in spare]
    if "m" not in out and len(spare) > 1:
        a, b = spare[:2]
        first = not year_first and (a > 12 or b <= 12 and (months.day_first or re.search(r"\d\.\d", text)))
        out["d"], out["m"] = (a, b) if first else (b, a)
        spare = spare[2:]
    elif "m" in out and spare:
        out["d"] = spare.pop(0)
    elif len(spare) == 1 and "y" in out:                # 2027-03, for a box that only holds a month
        out["m"] = spare.pop()
    if spare and "y" not in out and "m" in out:         # a number alone is no year
        out["y"] = spare[0]
    return out


def wish(value):
    """The date or the time he wants. Looked at before anything is touched: a wrong one must not leave half a date behind."""
    want = when(value)
    if want.get("y", 100) < 100:
        want["y"] += 2000
    try:
        datetime.datetime(want.get("y", 2024), want.get("m", 1), want.get("d", 1), want.get("h", 0), want.get("mi", 0), want.get("s", 0))
    except ValueError:
        want = {}
    if not want:
        raise ValueError(f"{value!r} is not a date or a time I can read; write it like 2027-01-15 or 14:30")
    return want


def date(hwnd, value):
    """Windows' own box for a date or a time takes no text. Each of its fields goes up and down with the arrow keys, and what it shows tells which one that was."""
    want, have = wish(value), when(text_of(hwnd))
    if not set(want) & set(have):
        raise ValueError(f"this box only holds something like {text_of(hwnd)!r}")
    if "h" in want:                                 # with or without am and pm, as the box has it
        hour = want["h"] % 12 + 12 * want["pm"] if "pm" in want else want["h"]
        want.update(dict(h=hour % 12 or 12, pm=int(hour >= 12)) if "pm" in have else dict(h=hour))
        want.setdefault("mi", 0)
    goal = {p: want.get(p, have[p]) for p in PARTS if p in have}
    if have.get("y", 9999) < 100:
        goal["y"] %= 100
    now = lambda: when(text_of(hwnd))
    for order in (PARTS, ("d", "m", "y", "h", "mi", "s", "pm")):       # the other way round when an earliest or a latest day stood in between
        for part in [p for p in order if p in goal]:
            for turn in range(2 * len(PARTS)):
                was = now()
                if was[part] == goal[part]:
                    break
                press(hwnd, UP)
                new = now()
                field = next((p for p in PARTS if new.get(p) != was.get(p)), None)
                if field == part:
                    for _ in range(min(300, abs(goal[part] - new[part]))):
                        press(hwnd, UP if goal[part] > new[part] else DOWN)
                    break
                if field:
                    press(hwnd, DOWN)
                elif turn == len(PARTS):                # nothing moves at all: it wants to be clicked first
                    r = rect(hwnd)
                    tap(hwnd, r[0] + .4 * (r[2] - r[0]), (r[1] + r[3]) / 2)
                    time.sleep(.05)
                press(hwnd, RIGHT)
        if now() == goal | {p: v for p, v in now().items() if p not in goal}:
            return
    raise ValueError(f"the box shows {text_of(hwnd)!r}; it may not allow that date")


# ---- menus ------------------------------------------------------------------------
def entries(menu):
    """What is in one of Windows' own menus: name, may it be used, the menu behind it, its number."""
    out = []
    for i in range(max(0, u.GetMenuItemCount(menu))):
        b, state = c.create_unicode_buffer(300), u.GetMenuState(menu, i, 0x400)
        u.GetMenuStringW(menu, i, b, 300, 0x400)
        deep = u.GetSubMenu(menu, i)
        out.append((b.value.partition("\t")[0], not state & 3, deep, u.GetMenuItemID(menu, i)))
    return out


def commands(hwnd, most=60):
    """All commands of a window's own menu bar, read without opening anything. A big one is told only as far as its first level."""
    bar, out = u.GetMenu(hwnd), []
    if j := java(hwnd):
        all_ = [e[0] for e in j.entries(hwnd)]
        return all_ if len(all_) <= most else [[x] for x in dict.fromkeys(p[0] for p in all_)][:most]

    def walk(menu, path, depth):
        for name, _, deep, _ in entries(menu):
            name = re.sub(r"(?:\.{3}|\u2026)$", "", name.replace("&", "")).strip()
            if name:
                out.append(path + [name])
                if deep and depth and len(out) < 2000:
                    del out[-1]
                    walk(deep, path + [name], depth - 1)
    if bar and u.IsWindow(hwnd):
        walk(bar, [], 5)
        if len(out) > most:
            out.clear()
            walk(bar, [], 1)
    return out[:most]


def ticks(hwnd, path):
    """The menu this command stands in, read without opening it: every name, and whether it carries a tick. Empty if this menu bar cannot be read like that."""
    menu, out = u.GetMenu(hwnd), {}
    try:
        send(hwnd, 0x116, menu) if menu else None       # apps set their ticks when a menu is about to open
        for name in path:
            out, there = {}, entries(menu) if menu else []
            i = one(name, [x[0] for x in there])
            out = {flat(x[0]): bool(u.GetMenuState(menu, n, 0x400) & 8) for n, x in enumerate(there) if x[0] and not x[2]}
            menu = there[i][2]
            send(hwnd, 0x117, menu, i) if menu else None
    except ValueError:                              # no such name, or the window does not react
        return {}
    return {} if menu else out


def ticked(menu, i):
    """Does this entry of an open menu have a check mark, or the dot of one that was chosen from several?"""
    if isinstance(menu, int):                       # one of Windows' own
        return (state := u.GetMenuState(menu, i, 0x400)) not in (-1, 0xFFFFFFFF) and state & 8 > 0
    try:
        p = pattern(menu, 10018, uia()[1].IUIAutomationLegacyIAccessiblePattern)
        return bool(p and p.CurrentState & 0x10)
    except COMError:
        return False


def bar(hwnd, path, window=None):
    """A command of the window's own menu bar, given to it directly: the menu never opens. Gives nothing if this bar does not work that way."""
    menu, info = u.GetMenu(hwnd), (w.DWORD * 10)(40, 0x10)
    if not menu or u.GetMenuItemCount(menu) < 1 or u.GetMenuInfo(w.HMENU(menu), info) and info[2] & 0x08000000:
        return None
    send(hwnd, 0x116, menu)                         # apps bring their menus up to date when they are about to open
    for n, name in enumerate(path):
        there = entries(menu)
        if not any(x[0] for x in there):
            return None                             # it paints its own words
        i = one(name, [x[0] for x in there], f"in the menu {' > '.join(path[:n])}".rstrip() if n else "in the menu bar")
        _, usable, deep, number_ = there[i]
        if not usable:
            raise ValueError(f"{' > '.join(path[:n + 1])} is greyed out right now")
        if not deep:
            if n < len(path) - 1:
                raise ValueError(f"{name!r} has no menu behind it")
            u.PostMessageW(hwnd, 0x111, number_, 0)
            return []
        menu = deep
        send(hwnd, 0x117, menu, i)
    if window:
        window.ticks = {re.sub(r"(?:\.{3}|\u2026)$", "", x[0].replace("&", "")) for k, x in enumerate(entries(menu)) if ticked(menu, k)}
    return [path + [re.sub(r"(?:\.{3}|\u2026)$", "", x[0].replace("&", ""))] for x in entries(menu) if x[0]]


def tops(pid):
    found = []

    def visit(h, _):
        q = w.DWORD()
        u.GetWindowThreadProcessId(h, c.byref(q))
        if q.value == pid and u.IsWindowVisible(h):
            found.append(h)
        return True
    u.EnumWindows(native.PROC(visit), 0)
    return found


def menu(window, path, row=None, check=lambda: None):
    """Choose from the menu bar, or from the menu that belongs to a control. Gives [] when it is done, the names when the path only led to another menu,
    and nothing when this has to be done the old way, with the window in front.
    In window.ticks: which entries of the menu that was opened have a check mark. In window.had: whether the one that was chosen had one before."""
    window.ticks, window.had = set(), None
    top = window.at["window_id"]
    if row and "element_index" not in row:
        raise ValueError("this window tells nothing about its controls, so there is no menu of one")
    if not u.IsWindowEnabled(top) and u.IsWindow(top):      # a command given to it directly would still be carried out, behind the dialog
        raise ValueError("a dialog of this program is open and has to be answered first")
    if j := java(top):
        if row:
            raise ValueError("the right-click menus of a Java program cannot be opened from the background")
        return j.menu(top, path)
    if row is None and (done := bar(top, path, window)) is not None:
        return done
    before, shown = tops(window.at["pid"]), []

    def popped(wait=.8):
        """The menu that just came up: its window, and what is in it."""
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            for h in tops(window.at["pid"]):
                if h in before:
                    continue
                if native.kind(h) == POPUP:
                    got = entries(send(h, 0x1E1))
                else:
                    got = [(e.CurrentName or "", bool(e.CurrentIsEnabled), e) for e in elements(uia()[0].ElementFromHandle(h), MENUITEM)]
                if got:
                    before.append(h)
                    shown.append(h)
                    return h, got
            check()
            time.sleep(.015)
        return None, []

    def leave():
        for h in reversed(shown):
            for _ in range(20):
                if not u.IsWindowVisible(h):
                    break
                u.PostMessageW(h, 0x100, ESCAPE, 1)
                time.sleep(.02)
    f = frame(row) if row else None
    if row is None:
        items = [r for r in window.rows.values() if r["role"] == "MenuItem"]
        first = [r for r in items if flat(r.get("label")) == flat(path[0])]
        el = element(window, first[0]) if len(first) == 1 else None
        if not el or not opener(el):
            return None
        opener(el).Expand()
        left, said = path[1:], path[:1]
    else:
        if row["role"] in ("Button", "SplitButton") and "expand" in (row.get("actions") or []):       # the arrow is at its right end. Asking a split button to open can press it instead
            x, y = f[2] - 6, (f[1] + f[3]) / 2
            tap(under(top, x, y), x, y)
        else:
            r = window.hands.call("right_click", **window.at, element_token=f"{window.snapshot}:{row['element_index']}")
            if not r["ok"]:
                raise ValueError(r["text"][:240])
        left, said = list(path), []
    try:
        while True:
            h, got = popped()
            if not got:
                if row is None and len(said) == 1:
                    return None
                raise ValueError(f"no menu came up for {(row or {}).get('label') or said[-1]!r}")
            if not left:
                own = send(h, 0x1E1) if native.kind(h) == POPUP else 0
                window.ticks = {x[0] for k, x in enumerate(got) if ticked(own or x[2], k)}
                leave()
                return [said + [x[0]] for x in got if x[0]]
            name = left.pop(0)
            i = one(name, [x[0] for x in got], "in this menu")
            said.append(got[i][0])
            if not got[i][1]:
                raise ValueError(f"{got[i][0]!r} is greyed out right now")
            check()
            if native.kind(h) == POPUP:             # it listens to the keys its program gets, whichever window is in front
                deep, m = got[i][2], send(h, 0x1E1)
                had = ticked(m, i)
                send(h, 0x1E5, i)
                for _ in got:
                    if u.GetMenuState(m, i, 0x400) & 0x80:
                        break
                    u.PostMessageW(h, 0x100, DOWN, 1)
                    time.sleep(.02)
                else:
                    raise ValueError(f"{got[i][0]!r} could not be picked in this menu")
                u.PostMessageW(h, 0x100, RIGHT if deep else ENTER, 1)
            else:
                p = opener(got[i][2])
                deep, had = bool(p), None if p else ticked(got[i][2], i)
                p.Expand() if p else pointed(h, got[i][2]) or invoke(got[i][2])
            if not deep:
                if left:
                    raise ValueError(f"{said[-1]!r} has no menu behind it")
                window.had = had
                return []
    except BaseException:
        leave()
        raise


def pointed(menu, el):
    """Choose it in a WinForms menu the way the mouse does. Asked through accessibility, such a program hangs in the question until a dialog that this opens is closed again,
    and nobody can read or press anything in that dialog. Says whether this was such a menu."""
    if "WindowsForms" not in native.kind(menu):
        return False
    b, r, own = el.CurrentBoundingRectangle, w.RECT(), w.RECT()
    u.GetWindowRect(menu, c.byref(r))
    u.GetClientRect(menu, c.byref(own))
    if not (r.left <= b.left < b.right <= r.right and r.top <= b.top < b.bottom <= r.bottom and r.bottom - r.top - own.bottom < 9):       # further down in a long menu, or measured in other units: the press would hit another entry
        return False
    tap(menu, (b.left + b.right) / 2, (b.top + b.bottom) / 2)
    if not until(lambda: not u.IsWindowVisible(menu), 1.5):
        raise ValueError("the menu stayed open after that was chosen. Look whether it was done before you try it again")
    return True


def invoke(el):
    """Press it. If that opens a dialog, the app answers only when the dialog is closed again, so nobody waits for the answer."""
    bad = []

    def go():
        try:
            pattern(el, 10000, uia()[1].IUIAutomationInvokePattern).Invoke()
        except Exception as e:
            bad.append(e)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(.6)
    if bad:
        raise ValueError(f"it did not take the press ({bad[0]!r})"[:200])


# ---- going to something further down ----------------------------------------------------
def seek(window, words, check=lambda: None, wait=25):
    """Go on in this window until the words show. Lists tell what is in them before it can be seen; tables only when it can."""
    want = " ".join(words.split()).casefold()
    last, end = None, time.perf_counter() + wait
    while time.perf_counter() < end:
        check()
        r = window.hands.call("get_window_state", **window.at, include_screenshot=False, tree_format="elements", query=words, max_elements=60, timeout_ms=3000)
        window.snapshot = r["data"].get("snapshot_id", window.snapshot)
        hits = [e for e in r["data"].get("elements", []) if want in f"{e.get('label') or ''} {e.get('value') or ''}".casefold()]
        if hits:
            window.sought, window.most = want, 5000         # from now on it is read as far as that
            el = element(window, hits[0])
            p = pattern(el, 10017, uia()[1].IUIAutomationScrollItemPattern) if el else None
            if p:
                p.ScrollIntoView()
            return
        window.read()
        mark = [(e.get("label"), e.get("value")) for e in window.rows.values()]
        if mark == last:
            break
        last = mark
        spots = [i for i, e in window.rows.items() if "scroll" in (e.get("actions") or [])]
        window.hands.call("scroll", **window.at, direction="down", amount=1, by="page", **(dict(element_token=f"{window.snapshot}:{spots[0]}") if spots else {}))
        time.sleep(.05)
    if native.kind(window.at["window_id"]) == "MozillaWindowClass":       # it tells of the whole page at once, so that nothing new came is no sign of its end
        raise ValueError(f"{words!r} is not in what Firefox holds of this page right now. If it loads more further down, scroll down and look again")
    raise ValueError(f"I went down {'to the end' if time.perf_counter() < end else 'for a while'} and did not see {words!r}")


def scroller(window, id=None):
    """The part of the window that scrolls and can be asked to: the smallest one around this control, or else the largest. Nothing where the window does not tell,
    and nothing if the largest is only a small list at the side: some tables do not say that they scroll, and he may mean one of those."""
    f, size = frame(window.rows.get(id) or {}), lambda b: (b[2] - b[0]) * (b[3] - b[1])
    may = [(size(b), n, r) for n, r in enumerate(window.rows.values()) if (b := frame(r)) and "scroll" in (r.get("actions") or []) and
           (b[0] <= f[0] and b[1] <= f[1] and b[2] >= f[2] and b[3] >= f[3] if f else size(b) >= size(rect(window.at["window_id"])) / 3)]
    for *_, r in sorted(may, key=lambda x: x[:2], reverse=not f):       # the likeliest first, because looking one up takes a while in a long list
        try:
            el = element(window, r)
            p = el and pattern(el, 10004, uia()[1].IUIAutomationScrollPattern)
            if p and p.CurrentVerticallyScrollable:
                return p
        except COMError:
            continue
    return None


def scroll(part, way):
    """Most of one screen, or all the way, and it is seen to move."""
    was, seen = part.CurrentVerticalScrollPercent, part.CurrentVerticalViewSize
    page = 85 * seen / max(.5, 100 - seen)
    part.SetScrollPercent(-1, dict(top=0, bottom=100, up=max(0, was - page)).get(way, min(100, was + page)))
    if not until(lambda: part.CurrentVerticalScrollPercent != was, .6):
        raise ValueError("it does not scroll any further that way")


# ---- pages ------------------------------------------------------------------------------
def spot(r):
    """Where a tree item's own words are. Its box also holds everything that is open under it, so the middle of that is another item."""
    a, U = uia()
    text, inner = (r["el"].FindFirst(4, x) for x in (a.CreateAndCondition(a.CreatePropertyCondition(30003, 50020), a.CreatePropertyCondition(30005, r["label"])),
                                                     a.CreatePropertyCondition(30003, TREEITEM)))
    b = (text or r["el"]).CurrentBoundingRectangle
    if inner and not text:
        return b.left + min(40, (b.right - b.left) // 2), b.top + min(14, (b.bottom - b.top) // 2)
    return (b.left + b.right) // 2, (b.top + b.bottom) // 2


def until(test, wait):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end:
        time.sleep(.025)
    return ok


def page_put(page, r, value):
    """Set one of the controls of a page that need more than typing. Says whether it was one."""
    role = r["role"]
    if role == "TreeItem":
        return unfold(page, r, value)
    if role == "Slider":
        return turn(page, r, value)
    if role == "ComboBox":                          # what a search box suggests is a press that already goes there, so it is only typed into
        from pilot import SEARCHY
        return not SEARCHY.search(f"{r['label']} {r['hint']}") and choose(page, r, value)
    if role in ("Edit", "Spinner") and (fields := parts_of(page, r)):
        return fill(page, r, fields, value)
    return False


def unfold(page, r, value):
    want, p = OPEN.get(value.strip().casefold()), opener(r["el"])
    if want is None or not p or p.CurrentExpandCollapseState == 3:
        raise ValueError(f"there is nothing to open under {r['label']!r}" if want is not None else 'an item of a tree can be set to "open" or "closed"')
    right = lambda: bool(p.CurrentExpandCollapseState) == want
    x, y = page.point(r)
    b = r["el"].CurrentBoundingRectangle
    for way in (p.Expand if want else p.Collapse, lambda: page.tap(max(b.left + 6, x - 30), y) if x - 30 < b.left + 6 else page.tap(b.left + 6, y),
                lambda: (page.tap(x, y), time.sleep(.05), None if right() else page.key("right" if want else "left"))):
        if right():
            break
        way()
        until(right, .35)
    if not right():
        raise ValueError(f"{r['label']!r} did not {'open' if want else 'close'}")
    return True


def turn(page, r, value):
    """A slider, told in its own units or in percent. One that a page has drawn itself is pressed near the place and then moved with the arrow keys."""
    q = pattern(r["el"], 10003, uia()[1].IUIAutomationRangeValuePattern)
    low, high = (q.CurrentMinimum, q.CurrentMaximum) if q else (0, 0)
    if high <= low:
        return False
    goal, share = number(value)
    goal = low + goal / 100 * (high - low) if share else goal
    if not low <= goal <= high:
        raise ValueError(f"this slider goes from {low:g} to {high:g}")
    tick = max(0, q.CurrentSmallChange or 0)        # some say "not a number"
    there = lambda: abs(q.CurrentValue - goal) <= tick / 2 + 1e-9
    try:
        q.SetValue(goal)
    except COMError:
        pass
    if not until(there, .15):
        page.point(r)                               # brings it into view
        b, far = r["el"].CurrentBoundingRectangle, (goal - low) / (high - low)
        flat_ = b.right - b.left >= b.bottom - b.top
        page.tap(round(b.left + far * (b.right - b.left - 1)) if flat_ else (b.left + b.right) // 2, (b.top + b.bottom) // 2 if flat_ else round(b.bottom - 1 - far * (b.bottom - b.top - 1)))
        time.sleep(.08)
        for _ in range(4):
            left, was = goal - q.CurrentValue, q.CurrentValue
            if abs(left) <= tick / 2 + 1e-9:
                break
            page.key("right" if left > 0 else "left")       # one press shows how far a press goes, then the rest at once
            until(lambda: q.CurrentValue != was, .25)
            step = abs(q.CurrentValue - was)
            if not step or abs(goal - was) < step / 2:
                break
            for _ in range(min(400, round(abs(goal - q.CurrentValue) / step))):
                page.key("right" if goal > q.CurrentValue else "left")
                time.sleep(.004)
            until(there, .3)
            tick = tick or step
    if not there():
        raise ValueError(f"the slider stands at {q.CurrentValue:g}, not {goal:g}")
    return True


def inside(el, box):
    a = uia()[0]
    for _ in range(5):
        if not el or a.CompareElements(el, box):
            break
        el = a.RawViewWalker.GetParentElement(el)
    return bool(el) and bool(a.CompareElements(el, box))


def choose(page, r, value):
    """A drop-down: the browser's own, or one the page has made, with or without typing."""
    a, U = uia()
    typed = bool(r["el"].GetCurrentPattern(10014))
    said = lambda: flat(page.value_of(r)) == flat(value) and bool(flat(value))
    p = opener(r["el"])
    opened = lambda: bool(p) and p.CurrentExpandCollapseState == 1

    def shut():
        if opened():
            try:
                p.Collapse()
            except COMError:                        # it has closed by itself in the meantime, and Firefox calls that a mistake
                pass
            if not until(lambda: not opened(), .25):
                page.tap(*page.point(r))            # one that the page has made may only listen to a press
                until(lambda: not opened(), .4)
    if not typed:
        shut()                                      # an open one cannot be opened, and what is new in it could not be told
    had = {x["id"] for x in page.steady().body}
    if typed:                                       # typing narrows the list down, and what counts for the page is the entry that is picked
        page.set(dict(r, role="Edit"), value)
    elif said():
        return True
    else:
        p.Expand() if p and not opened() else page.tap(*page.point(r))

    def options():
        kids = elements(r["el"], 50007) or ([] if typed or not opened() else page.dropped())
        return [(e.CurrentName or "", e) for e in kids] if kids else [(x["label"], x) for x in page.steady().body if x["id"] not in had and x["role"] in ("ListItem", "MenuItem", "TreeItem", "RadioButton")]
    got, end = [], time.perf_counter() + (.7 if typed else 1.2)
    while time.perf_counter() < end:                # a long list comes in pieces: it is there when two looks agree
        try:
            last, got = got, options()
        except COMError:                            # it is being drawn right now
            last, got = got, []
        if got and [g[0] for g in got] == [g[0] for g in last]:
            break
        time.sleep(.025)
    if typed:
        got = [g for g in got if flat(g[0]) == flat(value)]
        if not got:
            return True                             # no such entry: what was typed stands there, and the page may take that too
        i = 0
    else:
        try:
            if not got:
                raise ValueError(f"the list of {r['label']!r} did not open")
            i = one(value, [g[0] for g in got], "one of the options", loose=True)
            from outside import FIRM
            from pilot import risky                # he was asked about the words that were given, so they must be all of it
            if flat(got[i][0]) != flat(value) and (risky(got[i][0]) or FIRM.search(got[i][0])):
                raise ValueError(f"write the whole name of the option: {got[i][0]!r}")
        except ValueError:
            with contextlib.suppress(Exception):    # which one was not there is what he should hear
                page.key("escape")
            until(lambda: not opened(), .2)
            shut()                                  # not every page listens to Escape
            raise
    name, hit = got[i]
    if isinstance(hit, dict) and inside(hit["el"], r["el"]):        # the browser's own list, which was a moment late. It lies in a window of its own: a press there would go through it to what is under it, "Save" for one
        hit = hit["el"]
    if isinstance(hit, dict):
        if hit["id"] not in page.steady().rows:     # the page has drawn its list anew
            hit = next((x for x in page.body if x["id"] not in had and x["label"] == name), hit)
        page.tap(*page.point(hit))
    else:
        pick = not page.fox and pattern(hit, 10010, U.IUIAutomationSelectionItemPattern)        # in Firefox that only marks it
        pick.Select() if pick else invoke(hit)
    done = lambda: flat(name) in (flat(page.value_of(r)), flat(r["el"].CurrentName)) or flat(name) in flat(r["el"].CurrentName)
    if not until(done, 1):
        raise ValueError(f"{r['label']!r} shows {page.value_of(r)!r}, not {name!r}")
    if not isinstance(hit, dict):
        shut()
    return True


def parts_of(page, r, spins=None):
    """The fields of a date or time box, from left to right: what each one is, and its row. spins: the fields of the whole page, where somebody has them already."""
    y, row = (r["at"][1] + r["at"][3]) / 2, []
    for x in page.body if spins is None else spins:
        if x["role"] == "Spinner" and x["at"][1] <= y <= x["at"][3] and (r["role"] == "Spinner" or r["at"][0] <= x["at"][0] <= r["at"][2]):
            row.append(x)
    row.sort(key=lambda x: x["at"][0])
    groups = [[]]                                   # two boxes can stand side by side
    for x in row:
        if groups[-1] and x["at"][0] - groups[-1][-1]["at"][2] > 16 * native.zoom(page.at["window_id"]):
            groups.append([])
        groups[-1].append(x)
    row = next((g for g in groups if r["role"] == "Edit" or any(x["id"] == r["id"] for x in g)), [])
    out, tops_ = [(x["part"], x) for x in row if "part" in x], []
    for x in [] if out else row:
        q = pattern(x["el"], 10003, uia()[1].IUIAutomationRangeValuePattern)
        tops_.append(q.CurrentMaximum if q else 0)
    for n, (x, most) in enumerate(zip(row, tops_)):
        after = tops_[n + 1] if n + 1 < len(tops_) else 0
        kind = ("y" if most >= 1000 else "mi" if most == 59 and "mi" not in dict(out) else "s" if most == 59 else "h" if after == 59 and most in (11, 12, 23, 24) else
                "m" if most == 12 else "d" if 28 <= most <= 31 else "pm" if most <= 2 else "")
        out.append((kind, x))
    kinds = [k for k, _ in out]
    return out if len(out) > 1 and all(kinds) and len(set(kinds)) == len(kinds) else []


MORNING = re.compile(r"a|오전|上午|午前|ص|π|पूर्व", re.I)        # AM, where the clock has twelve hours


def field(page, x):
    """The number in one field of such a box, also where it is written as December or in another language: AM is 1 and PM is 2. None while it is empty."""
    if "part" in x:                                 # Firefox gives no numbers, only what stands there
        now = page.value_of(x)
        return (1 if MORNING.match(now) else 2) if x["part"] == "pm" and re.search(r"\w", now) else int(now) if now.isdecimal() else None
    q = page.value_of(x) != "0" and pattern(x["el"], 10003, uia()[1].IUIAutomationRangeValuePattern)       # a filled one shows 00
    return int(q.CurrentValue) if q else None


def says(page, r, spins=None):
    """What the browser's own box for a date or a time holds, or None if it is no such box. The box itself goes on saying what it held when the page came up; only its fields know."""
    if r["role"] != "Edit" or not (fields := parts_of(page, r, spins)):
        return None
    n = {k: field(page, x) for k, x in fields}
    if None in n.values():
        return ""
    if "pm" in n and "h" in n:
        n["h"] = n["h"] % 12 + 12 * (n["pm"] - 1)
    day = "-".join(f"{n[k]:0{size}d}" for k, size in (("y", 4), ("m", 2), ("d", 2)) if k in n)
    return "T".join(x for x in (day, ":".join(f"{n[k]:02d}" for k in ("h", "mi", "s") if k in n)) if x)


def into(page, x):
    """Press on one field of a date. In Firefox a press can be lost, and the digits would go into what he is writing."""
    if page.fox:
        if not page.aim(x, page.point(x)):
            raise ValueError(f"{x['label']!r} did not take the cursor")
        return
    page.tap(*page.point(x))
    time.sleep(.05)


def fill(page, r, fields, value):
    """Type a date or a time into the browser's own box, one field after the other. Nothing at all empties it."""
    if not value.strip():
        for _, x in [f for f in fields if f[1]["id"] == r["id"]] or fields:        # one field, or the whole box
            into(page, x)
            page.key("backspace")
            if not until(lambda: field(page, x) is None, .5):
                raise ValueError(f"{x['label']!r} cannot be emptied")
        return True
    mine = next((k for k, x in fields if x["id"] == r["id"]), None)
    if mine and re.fullmatch(r"\s*(?:\d+|[apAP]\.?[mM]\.?)\s*", value):        # only this one field
        want = {mine: when("1 " + value)["pm"] if mine == "pm" else int(value) + 2000 * (mine == "y" and int(value) < 100)}
    else:
        want = wish(value)
        have = {k for k, _ in fields}
        if not set(want) & have:
            raise ValueError("this box holds a time" if "h" in have else "this box holds a date")
        if "h" in want and "h" in have:
            hour = want["h"] % 12 + 12 * want["pm"] if "pm" in want else want["h"]
            want.update(dict(h=hour % 12 or 12, pm=int(hour >= 12)) if "pm" in have else dict(h=hour))
            want.setdefault("mi", 0)
    for kind, x in fields:
        if kind not in want:
            continue
        goal = want[kind] + (kind == "pm")
        right = lambda: field(page, x) == goal
        if not right():
            into(page, x)
            page.key("up") if kind == "pm" else page.digits(f"{goal:0{4 if kind == 'y' else 2}d}")       # no letter means PM in every language, but there are only two
            if not until(right, .5) and not (kind == "pm" and (page.key("up"), until(right, .5))[1]):
                raise ValueError(f"{x['label']!r} shows {page.value_of(x)!r}, not {'PM' if goal == 2 else 'AM' if kind == 'pm' else goal}")
    return True


def clear_view(page, x, y):
    """A bubble that came up under the mouse can lie over the next button and take the press. Move away first, and it goes. Says whether there was one."""
    def over():
        return any(b.left <= x < b.right and b.top <= y < b.bottom for b in (e.CurrentBoundingRectangle for e in elements(page.doc, 50022)))
    if not page.doc or not over():
        return False
    b = page.doc.CurrentBoundingRectangle
    page.hover(b.right - 30, b.bottom - 8)
    return until(lambda: not over(), .4)


PICK = ("MenuItem", "ListItem", "Button", "Hyperlink", "RadioButton", "CheckBox")


def page_menu(page, path, r, check=lambda: None):
    """Open the menu of something on a page, a right-click menu or the one behind a button, and choose from it, one step into the next."""
    had, before = {x["id"] for x in page.steady().body}, tops(page.at["pid"])
    x, y = page.point(r)

    def popped(wait):
        last, end = None, time.perf_counter() + wait
        while time.perf_counter() < end:
            check()
            rows = [x for x in page.steady().body if x["id"] not in had and x["role"] in PICK and x["label"]]
            rows = [x for x in rows if x["role"] == "MenuItem"] or rows
            if rows and [x["id"] for x in rows] == last:
                had.update(last)
                return [(x["label"], x["enabled"], x) for x in rows]
            last = [x["id"] for x in rows]
            for h in [] if rows else tops(page.at["pid"]):         # the browser's own menu is a window of its own
                if h not in before and (items := elements(uia()[0].ElementFromHandle(h), MENUITEM)):
                    before.append(h)
                    return [(re.sub(r" (?:(?:Ctrl|Alt|Shift)\+\S.*|F\d+)$", "", e.CurrentName or ""), bool(e.CurrentIsEnabled), e) for e in items]
            time.sleep(.025)
        return []
    button = opener(r["el"]) if r["role"] in ("Button", "SplitButton", "MenuItem", "Hyperlink") else None
    if button:
        page.tap(x, y)
    else:
        page.hover(x, y)
        p = w.POINT(x, y)
        u.ScreenToClient(page.at["window_id"], c.byref(p))
        for message, keys in ((0x204, 2), (0x205, 0)):
            u.PostMessageW(page.at["window_id"], message, keys, (p.y & 0xFFFF) << 16 | p.x & 0xFFFF)
            native.FED.pop(page.at["window_id"], None)
            time.sleep(.012)
    try:
        got = popped(1.2)
        if not got and button and not button.CurrentExpandCollapseState:
            page.tap(x, y)                          # a page that is busy can miss the first press; this one says it is still closed
            got = popped(1.2)
        for n, name in enumerate(path):
            if not got:
                raise ValueError(f"no menu came up for {(path[n - 1] if n else r['label'])!r}")
            label, usable, hit = got[one(name, [g[0] for g in got], "in this menu")]
            if not usable:
                raise ValueError(f"{label!r} is greyed out right now")
            check()
            if n == len(path) - 1:
                page.tap(*page.point(hit)) if isinstance(hit, dict) else invoke(hit)
            elif isinstance(hit, dict):
                page.hover(*page.point(hit))
                got = popped(.45)
                if not got:                         # this one opens with a press
                    page.tap(*page.point(hit))
                    got = popped(1)
            else:
                opener(hit).Expand()
                got = popped(1)
        return [] if path else [[g[0]] for g in got]
    except BaseException:                           # a stop, too
        with contextlib.suppress(Exception):
            page.key("escape")
        raise
