"""Numbers on everything that can be pressed, and the grid for windows that paint themselves.

    python lab/digits_test.py                                    the words, and where the numbers are put
    python lab/aside.py lab/digits_test.py window [names]        on real practice windows and pages: what was pressed is told by the window itself, never by the add-on
"""
from here import LAB, ROOT, SCRATCH
import base64, json, os, random, statistics, sys, time, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import digits, host as hosting, pilot, tongue, words
from pc import Trouble
bad, clock, SHOTS = [], time.perf_counter, Path(SCRATCH)


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


def words_alone():
    d = digits.Digits(types.SimpleNamespace(said="")); q = lambda t: d.quick(t, None) or {}
    for t, n in {"14": 14, "fourteen": 14, "twenty three": 23, "one hundred and twelve": 112, "one twelve": 112, "a hundred": 100, "two hundred": 200, "one hundred twenty three": 123, "a": None, "hundred": None, "one two": None, "and": None}.items(): check(f"number {t}", digits.number(t) == n, digits.number(t))
    for t in ("Show numbers.", "show me numbers", "can you show the numbers please", "put numbers on everything", "numbers on"): check(t, q(t).get("act") == "show")
    for t in ("Show me the numbers.", "show the numbers for March", "what are the numbers", "click 14", "open 3", "4", "type hello into 7", "click"): check(f"nothing while no numbers are up: {t}", not q(t), q(t))
    for t in ("grid", "show the grid"): check(t, q(t).get("act") == "grid")
    s = d.shown = types.SimpleNamespace(grid=None, marks={i: 0 for i in range(1, 60)})
    for t, n in {"Click 14.": 14, "click fourteen": 14, "can you click on number 14 please": 14, "press 7": 7, "open 3": 3, "tick box 9": 9, "Go to number 21": 21}.items(): check(t, q(t).get("n") == n, q(t))
    for t, (n, v) in {"Type Hello World into 7": (7, "Hello World"), "Please type hello in number seven.": (7, "hello"), "choose High from 9": (9, "High"), "set 9 to Very High.": (9, "Very High"), "write see you at 5 into 12": (12, "see you at 5")}.items(): check(t, (q(t).get("n"), q(t).get("value")) == (n, v), q(t))
    for t in ("14", "don't click 14", "don't type hello into 7", "click the red button", "open 3 tabs", "what is 14", "press enter", "click", "scroll down", "I got 14 of them"): check(f"left alone: {t}", not q(t), q(t))
    check("click twenty waits for the three", q("click twenty").get("more") and q("click 1").get("more") and not q("click 23").get("more") and not q("click 7").get("more"))
    s.grid = [1]
    for t, a in {"4": ("in", "4"), "four two": ("in", "42"), "click": ("press", ""), "click five": ("press", "5"), "back": ("back", None)}.items(): check(f"grid: {t}", (q(t).get("act"), q(t).get("way")) == a, q(t))
    check("grid: the browser's go back stays that", not q("go back"))
    check("the same words twice are one press", words.same_request("click 14", "Click fourteen.") and not words.same_request("click 14", "click 40"))
    d.shown = None; d.gone = time.time(); check("click 14 is answered when they have just gone", q("click 14").get("n") == 14); d.gone -= 99; check("and not much later", not q("click 14"))
    for c, said in dict(es="Muestra los números", de="Zeig die Nummern", fr="Affiche les numéros", pt="Mostra os números", it="Mostra i numeri").items():
        if c in tongue.ALL: tongue.use(c); check(f"{c}: {said}", q(tongue.en(said)).get("act") == "show", tongue.en(said))
    tongue.use("de"); d.shown = s; s.grid = None; check("de: Klick auf 14", q(tongue.en("Klick auf 14")).get("n") == 14, tongue.en("Klick auf 14")); tongue.use("en")
    # where they are put, at every scale and on a second screen
    sent = []; screens = [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1.0, main=True), dict(id=1, x=-2560, y=-200, w=2560, h=1440, scale=1.5, main=False)]
    d.host = types.SimpleNamespace(screens=lambda: screens, shell=lambda *a, **k: None, push=lambda **m: sent.append(m), said="click 2"); d.sent = {}
    for k in (1, 1.25, 1.5, 2):
        marks = {n: dict(at=(round(k * (40 + 90 * (n % 9))), round(k * (40 + 30 * (n // 9))), round(k * (110 + 90 * (n % 9))), round(k * (62 + 30 * (n // 9))))) for n in range(1, 60)}
        out = digits.lay(marks, [], (0, 0, 1000 * k, 400 * k), k); far = max(max(marks[n]["at"][0] - x, y - marks[n]["at"][1] - (marks[n]["at"][3] - marks[n]["at"][1])) for n, x, y in out)
        apart = min(max(abs(a[1] - b[1]) / 7, abs(a[2] - b[2]) / 12) for a in out for b in out if a[0] < b[0]) / k
        check(f"each beside its own, none over another, at {round(100 * k)} percent", len(out) == 59 and far < 26 * k and apart >= .99, f"{far / k:.0f} px away at most, {apart:.1f} apart")
    s = digits.Shown.__new__(digits.Shown); s.__dict__.update(grid=None, laid=None, frame=(-2000, 100, -500, 900), marks={1: dict(at=(-1900, 200, -1800, 230), role="Button", label="Save"), 2: dict(at=(-1700, 200, -1600, 230), role="Button", label="")})
    d.shown = s; d.paint(s, types.SimpleNamespace(body=[])); m = sent[-1]; check("on the second screen, in its own pixels", m["screen"] == 1 and len(m["marks"]) == 2 and 635 < m["marks"][0][1] < 660 and 400 < m["marks"][0][2] < 430, m["marks"])
    check("the brain is told which one he means", "2 is button" in d.around() and "Save" not in d.around(), d.around())
    s.grid = [(-2000, 100, -500, 900)]; d.paint(s); check("the grid", len(sent[-1]["lines"]) == 8 and [x[0] for x in sent[-1]["marks"]] == list(range(1, 10)))
    d.hide(); check("hidden", sent[-1]["marks"] == [] and d.sent == {} and not d.busy())
    try: d.serve(dict(do="numbers", act="hide"), None); check("hide without any", False)
    except Trouble as e: check("hide without any", "no numbers" in str(e))


def windows_too(only):
    from hands import Hands
    from desk import Desk
    from draw_test import Stand
    import pages as lab, page, native
    SHOTS.mkdir(parents=True, exist_ok=True)
    h = Hands("digits"); h.call("set_agent_cursor_enabled", enabled=False); site = lab.Site(h); desks = []
    real = hosting.screens(); print("screens", real)
    stand = Stand(dict(real[0])); asked, yes, logs = [], [True], []

    def approve(what, chosen=()): asked.append(what); return yes[0]
    class Script:                               # no model may be asked for any of this
        saw = None
        def ask(self, text, on_text=None, picture=None): self.saw = text; on_text(json.dumps(dict(do="fail", say="the brain was asked")) + "\n")
        def drop(self): return True
    L = pilot.TerpPilot(h, Script(), approve); desk = types.SimpleNamespace(front=None, seen={}, elsewhere=lambda *a, **k: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", rolling=lambda: False)
    stand.terppilot, stand.approve, stand.desktop, stand.hands, stand.said = L, approve, desk, h, ""; stand.log = lambda *a, **k: logs.append((a, k))
    d = digits.Digits(stand); outlined = []; stand.draw = types.SimpleNamespace(clicked=d.clicked, touch=lambda at, **k: outlined.append(at), untouch=lambda: None, close=lambda: None); L.host = stand
    stand.quick, stand.owner = d.quick, lambda do: d if do == "numbers" else None
    glass = ThreadPoolExecutor(1); there = lambda f: glass.submit(f).result(); there(stand.open)           # the browser that shows the overlay keeps to a thread of its own

    def go(goal, g):
        asked.clear(); desk.front = g.at["window_id"]; t = clock(); r = L.run(goal, g, 3, desk, quick=True) or dict(status="to the brain", say="", quick=None); r["ms"] = round(1000 * (clock() - t)); return r
    see = lambda r, more="": f"{r['status']} in {r['ms']} ms: {r['say'][:120]} {more}"
    def on_glass():
        time.sleep(.03); return {n if n == "+" else int(n): (x, y) for n, x, y in there(lambda: stand.page.evaluate("() => [...document.querySelectorAll('#digits text')].map(t => [t.textContent, +t.getAttribute('x'), +t.getAttribute('y')])"))}
    def wait(test, most=2.5):
        end = clock() + most
        while not (ok := test()) and clock() < end: time.sleep(.03)
        return ok
    def look(name, g):                          # the window with its numbers, for a pair of eyes
        import cv2, sight
        image, (x, y), k, _ = sight.capture(g); there(lambda: (stand.behind(base64.b64encode(cv2.imencode(".png", image)[1]).decode(), x, y, round(image.shape[1] * k)), stand.page.screenshot(path=str(SHOTS / f"{name}.png"))))
    def corner(g):                              # from the page's points to the screen's
        r, z = page.box_of(g.steady().doc), site.js("devicePixelRatio"); return lambda x, y: (r[0] + x * z, r[1] + y * z)
    tally = dict(right=0, wrong=0, none=0)
    def other(name):                            # a practice page that lies one folder up
        site.tab.call("Page.navigate", url=Path(lab.lc.__file__).with_name(name).as_uri()); time.sleep(1.2); g = page.Page(h, site.pid, site.hwnd); g.app = lab.APP; return g.read()

    def page_run(name, url, zoom=1.0, tries=10):
        g = other(url) if url in ("social.html", "bulk.html") else site.show(url); site.js(f"document.body.style.zoom={zoom}"); time.sleep(.4)
        site.js("window.hit=[]; addEventListener('click', e => { const t = e.target.closest('button,a,input,select,textarea,summary,[role],[onclick],label') || e.target, r = t.getBoundingClientRect(); hit.push([r.left, r.top, r.right, r.bottom, t.tagName]); if (t.tagName === 'A') e.preventDefault() }, true)")
        r = go("Show numbers", g); glass = on_glass(); at = corner(g); n = [x for x, m in d.shown.marks.items() if m["web"] and m["role"] not in ("ComboBox",)] if d.shown else []
        check(f"{name}: numbers", r["status"] == "done" and len(glass) == len(d.shown.marks) > 5, see(r, len(glass))); look(name, g)
        got = dict(right=0, wrong=0, none=0)
        for x in random.Random(name).sample(n, min(tries, len(n))):
            if not d.shown or x not in d.shown.marks: go("Show numbers", g); x = x if x in d.shown.marks else random.choice(list(d.shown.marks))
            spot = wait(lambda: on_glass().get(x)); m = d.shown.marks[x]         # off for a moment while the page slides
            before = len(site.js("hit") or []); r = go(f"click {x}", g); hits = (site.js("hit") or [])[before:]; boxes = [(*at(b[0], b[1]), *at(b[2], b[3])) for b in hits]
            mid = digits.middle(m["at"]); fits = [b for b in boxes if b[0] - 4 <= mid[0] <= b[2] + 4 and b[1] - 4 <= mid[1] <= b[3] + 4]; near = spot and m["at"][0] - 34 * real[0]["scale"] <= spot[0] + real[0]["x"] <= m["at"][2] and m["at"][1] - 6 <= spot[1] + real[0]["y"] <= m["at"][3] + 14
            kind = "none" if not hits else "right" if fits and near else "wrong"; got[kind] += 1; tally[kind] += 1
            if kind != "right": print("     ", x, m["role"], repr(m["label"][:30]), m["at"], "pressed", boxes[:1], "number at", spot, see(r))
        check(f"{name}: ten numbers press ten right things", got["wrong"] == 0 and got["none"] == 0, got); go("hide numbers", g); return g

    def names():
        page_run("store", "numbers.html"); page_run("social", "social.html"); page_run("bulk", "bulk.html")
    def scales():
        for z in (1.25, 1.5, 2): page_run(f"store-{round(100 * z)}", "numbers.html?n=40", z, 6)
    def classic():
        x = Desk("numbers", "numbers.ps1"); desks.append(x); w = pilot.Window(h, x.pid, native_window(x.pid)); w.app = "pwsh.exe"; w.read()
        r = go("Show numbers", w); check("classic: numbers", r["status"] == "done" and len(d.shown.marks) >= 44, see(r, len(on_glass()))); look("classic", w)
        got, mid = dict(right=0, wrong=0, none=0), lambda q: digits.middle(q[3]["at"])[1]
        rows = [(m["at"][1], m["at"][0], n, m) for n, m in d.shown.marks.items() if m["role"] in ("Button", "CheckBox", "Edit")]; lines = []
        for q in sorted(rows, key=mid):         # the window's ten lines, from what is on the glass
            lines[-1].append(q) if lines and mid(q) - mid(lines[-1][0]) < 12 else lines.append([q])
        for _, _, n, m in random.Random(4).sample(rows, 10):
            i = next(i for i, line in enumerate(lines) if any(q[2] == n for q in line)); same = [q[2] for q in sorted(lines[i], key=lambda q: q[1])]
            want = dict(Button=f"b{i}{same.index(n)}", CheckBox=f"c{i}", Edit=f"t{i}")[m["role"]]; before = len(x.state()["did"]); r = go(f"click {n}", w); wait(lambda: len(x.state()["did"]) > before, 1); did = x.state()["did"][before:]
            kind = "right" if did == [want] else "wrong" if did else "none"; got[kind] += 1; tally[kind] += 1
            if kind != "right": print("     ", n, m["role"], want, did, see(r))
        check("classic: ten numbers press ten right things", got["right"] == 10, got)
        n = next(n for n, m in d.shown.marks.items() if m["role"] == "Edit"); r = go(f"Type Hello World into {n}", w); check("classic: type into a number", r["status"] == "done" and x.state()["text"][0] == "Hello World", see(r, x.state()["text"][:2]))
        takes = [n for n, m in d.shown.marks.items() if m["role"] == "ListItem"]; before = len(x.state()["did"]); r = go(f"click {takes[1]}", w); did = x.state()["did"][before:]; check("classic: the second of two rows with one name", did == ["l1"] or not did and r["status"] == "fail", see(r, did)); go("hide numbers", w)
        x = Desk("orders"); desks.append(x); x.hwnd = native_window(x.pid); w = pilot.Window(h, x.pid, native_window(x.pid)); w.app = "pwsh.exe"; w.read(); go("Show numbers", w); n = next(n for n, m in d.shown.marks.items() if m["label"] == "Delete order"); before = len(x.state()["orders"])
        yes[0] = False; r = go(f"click {n}", w); check("what asks by its name asks by its number", len(asked) == 1 and "Delete" in asked[0] and len(x.state()["orders"]) == before, see(r, asked)); yes[0] = True; go("hide numbers", w)
        over = digits.frame(x.hwnd); g = site.show("numbers.html"); r = go("Show numbers", g); under = [m for m in d.shown.marks.values() if over[0] < digits.middle(m["at"])[0] < over[2] and over[1] < digits.middle(m["at"])[1] < over[3]]
        check("what lies under another window gets none", not under and 5 < len(d.shown.marks) < 200, see(r, len(under))); go("hide numbers", g)
        while desks: desks.pop().close()
    def native_window(pid):
        end = clock() + 8
        while clock() < end:
            for hwnd, p, _ in native.titles():
                if p == pid: return hwnd
            time.sleep(.1)
    def slow():                                 # where the time goes
        import cProfile, pstats
        g = site.show("numbers.html"); go("Show numbers", g); n = {m["hint"]: n for n, m in d.shown.marks.items()}; q = cProfile.Profile(); q.enable()
        for i in range(4): go(f"click {n[f'e{i}']}", g)
        q.disable(); pstats.Stats(q).sort_stats("cumtime").print_stats(45)
        q = cProfile.Profile(); q.enable()
        for i in range(4): go("Show numbers", g)
        q.disable(); pstats.Stats(q).sort_stats("cumtime").print_stats(28)
    def fast():
        g = site.show("numbers.html"); times, painted = [], []
        for i in range(18):
            if i < 9: site.js(f"note.value={i}"); page.Known.of(site.hwnd).last = None; time.sleep(.2)
            t = clock(); r = go("Show numbers", g); times.append(r["ms"]); done = next(a for a, m in reversed(stand.logs) if m["t"] == "digits done"); painted.append(round(1000 * (done - t))); go("hide numbers", g); time.sleep(.3)
            if len(times) == 9: print("      nothing read before:", sorted(painted), "ms"); cold, painted = painted, []
            if len(times) >= 9: page.Page(h, site.pid, site.hwnd).recent(2)              # what desktop.prepare does while he is still talking
        for what, x in (("not read before", cold), ("read while he was talking", painted)): check(f"numbers on 200 controls, {what}", statistics.median(x) < 300, f"on the glass after {statistics.median(x)} ms in the middle of {len(x)}, {min(x)} to {max(x)}")
        go("Show numbers", g); n = {m["hint"]: n for n, m in d.shown.marks.items()}; print("      ", len(n), [x for x in (f"{a}{i}" for a in "clei" for i in range(50)) if x not in n]); times = [go(f"click {n[f'c{i}']}", g)["ms"] for i in range(7)]; check("a press by number", site.js("did").count("c3") == 1, f"{statistics.median(times)} ms in the middle, {min(times)} to {max(times)}")
    def stale():
        g = site.show("numbers.html"); go("Show numbers", g); n = {m["hint"]: n for n, m in d.shown.marks.items()}; did = lambda: site.js("did")
        r = go("click 900", g); check("no such number", r["status"] == "fail" and "no number 900" in r["say"] and not did(), see(r))
        site.js("e3.textContent='Remove'"); r = go(f"click {n['e3']}", g); check("the words on it changed just now: not pressed", r["status"] == "fail" and "say show numbers again" in r["say"] and not did(), see(r, did()))
        r = go(f"click {n['e4']}", g); check("its neighbour is still what it was", did() == ["e4"], see(r, did()))
        site.js("r5.before(r20)"); time.sleep(.5); r = go(f"click {n['e5']}", g); check("moved: the number went along", did() == ["e4", "e5"], see(r, did())); glass = on_glass(); check("and is seen there", d.shown.marks[n["e5"]]["at"][0] - 40 < glass[n["e5"]][0] < d.shown.marks[n["e5"]]["at"][2])
        site.js("r6.remove()"); r = go(f"click {n['e6']}", g); check("gone: refused", r["status"] == "fail" and "say show numbers again" in r["say"] and len(did()) == 2, see(r, did()))
        site.js("m.prepend(Object.assign(document.createElement('button'),{textContent:'New one',id:'new1'}))"); check("a new control gets a new number", wait(lambda: any(m["label"] == "New one" and k > max(n.values()) for k, m in d.shown.marks.items())))
        r = go(f"click {n['play']}", g); r = go(f"click {n['play']}", g); check("Play that says Pause since he pressed it", did()[-2:] == ["play", "play"], see(r, did()[-3:]))
        site.js("did.length=0"); r = go(f"Type two nuts into {n['part']}", g); check("type into a number", r["status"] == "done" and site.js("part.value") == "two nuts", see(r, site.js("part.value")))
        r = go(f"Type three bolts into {n['note']}", g); check("and into one with something in it", r["status"] == "done" and site.js("note.value") == "three bolts", see(r, site.js("note.value")))
        r = go(f"click {n['sort']}", g); check("a drop-down says what it has", "Say: set" in r["say"] and site.js("sort.value") == "Name", see(r)); r = go(f"set {n['sort']} to price", g); check("and takes one of it", site.js("sort.value") == "Price", see(r))
        r = go(f"tick {n['c9']}", g); r = go(f"tick {n['c9']}", g); check("tick twice is still ticked", site.js("c9.checked") is True and site.js("did").count("c9") == 1, see(r))
        yes[0] = False; site.js("did.length=0"); r = go(f"click {n['i7']}", g); check("one without a name asks", len(asked) == 1 and "without a name" in asked[0] and not did() and r["status"] == "declined", see(r, asked)); yes[0] = True; r = go(f"click {n['i7']}", g); check("and is pressed after a yes", did() == ["i7"], see(r, did()))
        site.js("document.body.style.height='4000px';e8.textContent='Delete part'"); time.sleep(2); yes[0] = False; site.js("did.length=0"); r = go(f"click {n['e8']}", g); check("a risky one asks", asked and "Delete" in asked[0] and not did(), see(r, asked)); yes[0] = True
        was = d.shown.marks[n["e30"]]["at"]; site.js("scrollTo(0,60)"); check("scrolled: off, and back in place", wait(lambda: (y := on_glass().get(n["e30"])) and (m := d.shown.marks.get(n["e30"])) and m["at"] != was and abs(y[1] - m["at"][3]) < 30)); r = go(f"click {n['e30']}", g); check("and right", did() == ["e30"], see(r, did()))
        desk.front = 1; check("another window in front: gone", wait(lambda: not d.shown and not on_glass())); r = go("click 14", g); check("and a number from before is refused", r["status"] == "fail" and "say show numbers again" in r["say"], see(r))
        go("Show numbers", g); site.tab.call("Page.navigate", url=lab.AT + "long.html"); check("another page: gone", wait(lambda: not d.shown and not on_glass(), 4))
        g = site.show("numbers.html"); go("Show numbers", g); d.stop(); check("stop takes them away", wait(lambda: not on_glass()) and not d.shown); r = go("hide numbers", g); check("nothing to hide is said", "no numbers" in r["say"], see(r))
        slow = digits.Digits.sight; digits.Digits.sight = lambda me, *a: (slow(me, *a), setattr(L, "halted", True), me.stop())[0]
        r = go("Show numbers", g); digits.Digits.sight = slow; time.sleep(.2); check("stop while the window is read: none come up", r["status"] == "stopped" and not d.shown and not on_glass(), see(r))
        r = go("Show numbers", g); chrome = [m for m in d.shown.marks.values() if not m["web"]]; check("the browser's own buttons have some too, after the page's", {"TabItem"} < {m["role"] for m in chrome} & {"TabItem", "Edit", "ComboBox"} and min(k for k, m in d.shown.marks.items() if not m["web"]) > max(k for k, m in d.shown.marks.items() if m["web"]), [m["label"][:20] for m in chrome]); go("hide numbers", g)
    def grid():
        from eyes import Eyes, Reader
        g = other("canvas.html"); g.eyes = Eyes(Reader()); g.look(); print("      painted", [(r["role"], r["label"]) for r in g.painted.values()][:20])
        r = go("grid", g); check("grid", r["status"] == "done" and len(on_glass()) == 9, see(r)); look("grid", g); go("hide numbers", g)
        r = go("show numbers", g); check("numbers on a page that paints itself is the grid", bool(d.shown.grid) and len(on_glass()) == 9, see(r)); at = corner(g)

        def aim(b):                             # the squares he would say, until the middle of one is on it
            way, box = [], d.shown.grid[0]
            while not (b[0] + 3 < digits.middle(box)[0] < b[2] - 3 and b[1] + 3 < digits.middle(box)[1] < b[3] - 3):
                k = next(k for k in range(1, 10) if (c := digits.cell(box, k))[0] <= digits.middle(b)[0] < c[2] and c[1] <= digits.middle(b)[1] < c[3]); way.append(str(k)); box = digits.cell(box, k)
            return way
        def press(name, answer):
            go("grid", g); x, y, w, h = next(p["at"] for p in site.js("places()") if p["name"] == name); way = aim((*at(x, y), *at(x + w, y + h))); yes[0] = answer; ms = [go(k, g)["ms"] for k in way]; r = go("click", g); yes[0] = True; print("      ", name, way, ms, see(r, list(asked))); return r
        names = [p["name"] for p in site.js("places()")]; print("      ", names)
        press("Save draft", True); check("grid: a painted button", wait(lambda: not on_glass()) and site.js("S.drafts") == 1 and not d.shown, (site.js("S.drafts"), on_glass()))
        press("Send", False); check("grid: Send asks, and a no presses nothing", len(asked) == 1 and site.js("S.sent") == 0, asked)
        press("Maya Costa", True); check("grid: a painted row", site.js("S.tab") == "Maya Costa", site.js("S.tab"))
        n = len(site.js("S.clicks")); press(next(x for x in names if x.lower().startswith("star")), False); check("grid: a picture without words asks", len(asked) == 1 and len(site.js("S.clicks")) == n, asked)
        go("grid", g); go("5", g); box = d.shown.grid[-1]; go("back", g); check("grid: in, and back", len(d.shown.grid) == 1 and box != d.shown.grid[0]); go("555", g); r = go("555", g); check("grid: the last square shows its middle and gets no smaller", "smaller" in r["say"] and list(on_glass()) in (["+"], list(range(1, 10))), see(r, list(on_glass()))); go("hide numbers", g)
        g = site.show("numbers.html"); go("grid", g); at = corner(g); b = site.js("(r => [r.left, r.top, r.right, r.bottom])(e7.getBoundingClientRect())"); [go(k, g) for k in aim((*at(*b[:2]), *at(*b[2:])))]; r = go("click", g); check("grid: a control that can be read is pressed as one", site.js("did") == ["e7"], see(r, site.js("did")))
    try:
        for f in (names, scales, classic, fast, stale, grid) + ((slow,) if "slow" in only else ()):
            if not only or f.__name__ in only: f()
        print("all presses by number:", tally); check("no press on the wrong thing", tally["wrong"] == 0 and (tally["right"] >= .95 * sum(tally.values())), tally); check("no brain was asked", L.brain.saw is None)
        if logs: print("log", logs[:5])
    finally:
        for x in desks: x.close()
        d.close(); there(lambda: (stand.b.close(), stand.p.stop())); lab.lc.stop(); h.close()


if __name__ == "__main__":
    windows_too(set(sys.argv[2:])) if sys.argv[1:2] == ["window"] else words_alone()
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
