"""appbook.py and every file in src/book: what they may hold, which words mean what, and how a step is done. No window, no model, no internet.

    python lab/appbook_test.py              all of it
    python lab/appbook_test.py slack        only this file, for whoever writes one. This part also works away from Windows
"""
import os, re, sys, time, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src")]; sys.stdout.reconfigure(encoding="utf-8")
if os.name == "nt": __import__("page")             # first: it decides how COM runs
import appbook, reflex
good = bad = 0
ONLY = sys.argv[1:]


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok or not name.startswith("  "): print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


# ---- the files -----------------------------------------------------------------
apps = {}
for f in sorted(appbook.BOOK.glob("*.toml")):
    if ONLY and f.stem not in ONLY: continue
    try: apps[f.stem] = tomllib.loads(f.read_text("utf-8"))
    except ValueError as e: check(f"{f.name} can be read", False, e); continue
    check(f"{f.name} holds only what it may", re.fullmatch(r"[a-z0-9-]+", f.stem) and not appbook.wrong(apps[f.stem], f.stem), appbook.wrong(apps[f.stem], f.stem))
check("there is something in it", apps)
book, clash = appbook.Book(list(apps.values())), {}
for stem, app in apps.items():
    for name in app.get("says", []):
        for sort in ("place", "find"):
            for x in app.get(sort, []):
                for s in x["say"]: clash.setdefault((sort, name, s), set()).add(stem)
        for x in app.get("place", []):
            for s in x["say"]:
                for text in (f"Open my {name} {s}.", f"Can you go to {s} on {name}, please?"):
                    hit = book.place(reflex.plain(text)); check(f"  {text}", hit and hit[1]["url"] == x["url"], (stem, text, reflex.plain(text), hit and hit[1]))
        for x in app.get("find", []):
            for s in x["say"]:
                text = f"Search {name} {s} for blue mugs"; hit = book.find(reflex.plain(text)); check(f"  {text}", hit and hit[1]["url"] == x["url"] and hit[2] == "blue mugs", (stem, text, hit))
    for x in app.get("do", []):
        for s in x["say"]:
            check(f"  {s!r} is not one of the commands that work everywhere", not any(rule.fullmatch(s) for rule, *_ in reflex.FIXED), (stem, s))
            where = [(e, "") for e in app.get("exe", [])] + [("chrome.exe", "https://" + h) for h in app.get("site", [])]
            where = [w for w in where if x.get("only") in (None, "site" if w[1] else "app")]
            for exe, url in where:
                hit = book.key(s, exe, lambda: url); check(f"  {s!r} in {exe} {url}", hit and hit[1]["keys"] == x["keys"], (stem, s, exe, hit and (hit[0]["name"], hit[1])))
    check(f"  what the planner is told about {stem} is short", len(appbook.about(app)) < 900, appbook.about(app))
check("no two files say the same", not [k for k, v in clash.items() if len(v) > 1], [(k, v) for k, v in clash.items() if len(v) > 1])
if ONLY: print(f"{good} good, {bad} bad"); sys.exit(bool(bad))

# ---- what a file may not do -------------------------------------------------------
base = dict(name="Thing", says=["thing"], site=["thing.com"], tried=False, sources=["https://thing.com/keys"])
do = lambda **k: dict(base, do=[dict(dict(say=["open the search"], keys="ctrl+k", told="Opened the search"), **k)])
place = lambda url: dict(base, place=[dict(say=["orders"], url=url)])
check("a good one is good", not appbook.wrong(do()) and not appbook.wrong(place("https://www.thing.com/orders")), appbook.wrong(do()))
for name, app in {"a letter alone types": do(keys="e"), "enter sends": do(keys="ctrl+enter"), "delete deletes": do(keys="ctrl+delete"), "alt and a letter presses any button": do(keys="alt+s"), "ctrl+w closes": do(keys="ctrl+w"),
                  "ctrl+v pastes": do(keys="ctrl+v"), "alt+f4 closes": do(keys="alt+f4"), "ctrl+n is the browser's own": do(keys="ctrl+n"), "only without two places": do(only="app"), "a question of one word": dict(base, find=[dict(say=["orders"], url="https://thing.com/{}", asks=["orders {}"])]), "a sign does not arrive on a page": do(keys="ctrl+/"), "archiving is for the planner": do(say=["archive this mail"]), "so is what it tells": do(told="Sent the message"),
                  "a call": do(say=["start a call"]), "one word": do(say=["search"]), "a toggle has no direction": do(say=["mute the track"], told="Muted", toggle=True), "another site": place("https://evil.com/orders"), "a site that only ends like it": place("https://notthing.com/"),
                  "a name before the site": place("https://thing.com@evil.com/"), "not encrypted": place("http://thing.com/"), "an address that signs out": place("https://thing.com/logout"), "a hole in a place": place("https://thing.com/{}"),
                  "a search without one": dict(base, find=[dict(say=["orders"], url="https://thing.com/s")]), "a search that chooses the site": dict(base, find=[dict(say=["orders"], url="https://{}.thing.com/")]), "a browser": dict(base, exe=["chrome.exe"]),
                  "no source": dict(do(), sources=[]), "not said whether it was tried": {k: v for k, v in do().items() if k != "tried"}, "a long note": dict(do(), note="x" * 601), "something unknown": dict(do(), run="calc")}.items():
    check("refused: " + name, appbook.wrong(app), app)
check("a part of a site", appbook.on("https://www.google.com/maps/@1,2", "google.com/maps") and not appbook.on("https://www.google.com/mapsevil", "google.com/maps") and not appbook.on("https://google.com/", "google.com/maps"))

# ---- his words ----------------------------------------------------------------------
github, slack = (tomllib.loads((appbook.BOOK / f"{n}.toml").read_text("utf-8")) for n in ("github", "slack"))
acts, went, notes = [], [], []
class Window:
    def __init__(self, app, url="", works=True, web=True):
        self.app, self.url, self.title, self.text, self.works, self.at = app, url, "a", "b", works, dict(window_id=1)
        if web: self.tap = True
    def read(self): return self
    def describe(self): return self.text
def act(step, window): acts.append(step); window.text += "!" * window.works
H = Fake(asked="", log=lambda *a, **k: notes.append(k), desktop=Fake(go=lambda url, stay, w: went.append(url) or "new page"), terppilot=Fake(act=act, check=lambda: None, window=None))
A = appbook.Appbook(H); A.book = appbook.Book([github, slack])
def says(text, window=None): H.asked = text; return A.quick(text, window)
GH, SL, PAD = Window("chrome.exe", "https://github.com/a/b"), Window("Slack.exe"), Window("notepad.exe", web=False)
check("a page from anywhere", says("Can you open my GitHub pull requests?", PAD)["go"] == "https://github.com/pulls")
check("the other way round", says("Show me the notifications on GitHub")["go"] == "https://github.com/notifications")
check("a search keeps its signs", says("Search GitHub code for memory leak in C++")["go"].endswith("q=memory+leak+in+C%2B%2B"), says("Search GitHub code for memory leak in C++"))
check("and the other way round", says("look for blue mugs in github issues")["go"].endswith("q=blue+mugs"))
for text in ("open github", "open my pull requests", "github pull requests are slow", "open the github pull requests and merge the first", "search github for it", "search github issues for that", "delete my github notifications", "don't open my github issues"):
    check(f"nothing for {text!r}", not says(text, GH), says(text, GH))
check("a shortcut in its own app", says("Open my threads", SL)["keys"] == "ctrl+shift+t")
both = appbook.Book([dict(do(only="app", keys="ctrl+n"), exe=["thing.exe"])]); check("only in the program, not on its site", both.key("open the search", "thing.exe", str) and not both.key("open the search", "chrome.exe", lambda: "https://thing.com/"))
check("on a site only at its address", appbook.Book([do()]).key("open the search", "chrome.exe", lambda: "https://www.thing.com/a") and not appbook.Book([do()]).key("open the search", "chrome.exe", lambda: "https://other.com/thing.com"))
check("not in another one", not says("open my threads", PAD) and not says("open my threads", GH) and not says("open my threads"))
check("not on a site that only has its name in it", not says("open my threads", Window("chrome.exe", "https://evil.com/app.slack.com")))
t = time.perf_counter()
for _ in range(200): A.quick("so then I told her that we could maybe do it on thursday", PAD)
check("a look costs less than 2 ms", (time.perf_counter() - t) / 200 < .002, (time.perf_counter() - t) / 200)

maps = appbook.Book([dict(base, says=["google maps"], site=["www.google.com/maps"], find=[dict(say=["directions"], asks=["directions to {}"], url="https://www.google.com/maps/dir/?api=1&destination={}")])])
check("directions without the name of a site", maps.find("give me directions to the airport")[2] == "the airport" and maps.find("directions to the airport on google maps")[2] == "the airport" and not maps.find("directions to it"))
check("a space in a path and behind the question mark", appbook.filled("https://a.com/s/{}", "a b/c") == "https://a.com/s/a%20b%2Fc" and appbook.filled("https://a.com/s?q={}", "a b") == "https://a.com/s?q=a+b")
G = "https://mail.google.com/mail/u/"; check("the account that is in front stays", appbook.account(G + "0/#sent", G + "1/#inbox") == G + "1/#sent" and appbook.account(G + "0/#sent", "https://evil.com/mail/u/3/") == G + "0/#sent")

shop = appbook.Book([dict(base, find=[dict(say=["orders"], url="https://thing.com/s?q={}", main=True)])]); check("a whole site", shop.find("search thing for blue mugs")[2] == "blue mugs" and shop.find("look for blue mugs on thing")[2] == "blue mugs" and not shop.find("search thing for it"))
check("not two main searches", appbook.wrong(dict(base, find=[dict(say=[x], url="https://thing.com/{}", main=True) for x in ("a", "b")])))

# ---- doing it, and telling the planner --------------------------------------------------
def fails(f):
    try: f(); return ""
    except Exception as e: return str(e)
if os.name == "nt":
    A.serve(says("open my github issues"), PAD); check("the page is opened in his browser", went == ["https://github.com/issues"] and H.terppilot.window == "new page")
    A.serve(says("open my threads", SL), SL); check("the key goes through the pilot, which asks where it has to", acts == [dict(do="key", keys="ctrl+shift+t")], acts)
    check("nothing changed: then it does not say that it worked", "nothing changed" in fails(lambda: A.serve(dict(do="appbook", keys="ctrl+k"), Window("slack.exe", works=False))))
    n = len(acts); check("no other key", "no such shortcut" in fails(lambda: A.serve(dict(do="appbook", keys="ctrl+w"), SL)) and len(acts) == n)
    check("no other address", "not in the book" in fails(lambda: A.serve(dict(do="appbook", go="https://evil.com/"), SL)) and len(went) == 1)
H.terppilot.window = GH; check("the planner hears about the app in front", "About GitHub" in A.around() and "ctrl+k" in A.around() and "Slack" not in A.around())
H.terppilot.window = PAD; check("and nothing about any other", A.around() == "")
H.terppilot.window = None; check("nor without a window", A.around() == "")
import tempfile
with tempfile.TemporaryDirectory() as d:
    Path(d, "ok.toml").write_bytes((appbook.BOOK / "slack.toml").read_bytes()); Path(d, "bad.toml").write_text('name = "x"\n', "utf-8"); Path(d, "worse.toml").write_text("not toml", "utf-8")
    check("a broken file leaves the others alone", [a["name"] for a in appbook.load(d, notes.append)] == ["Slack"] and len(notes) == 2, notes)
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
