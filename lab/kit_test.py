"""Add-ons that others wrote: what the loader lets in, what it keeps out, and what an add-on gets. Nothing on the screen is touched.

    python lab/kit_test.py
"""
from here import LAB, ROOT, SCRATCH
import sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
sys.path.append(str(Path(__file__).resolve().parent.parent / "kit")); import elsewhere         # on a Mac or Linux it stands in for Windows, and all of this still holds
import page, extras, host, parts         # page: before anything else loads comtypes, see app.py
HOME = Path(tempfile.mkdtemp(prefix="kit-", dir=SCRATCH)); extras.PLACES = (HOME,); good = bad = 0
asked, logged = [], []
H = Fake(data=HOME / "data", approve=lambda what, item="", who="": asked.append((what, item, who)) or False, log=lambda k, **d: logged.append((k, d)), said="his words", talk=lambda: [], desktop="desktop",
         say=lambda *a: None, push=lambda **k: None, terppilot=Fake(act=lambda s, w: asked.append(("act", s))), hands="hands", notes="private")
CODE = "import re\nclass Addon:\n    DO = {'%s'}\n    PROMPT = '{\"do\":\"%s\"}   does it'\n    def __init__(self, host): self.host = host\n    def serve(self, step, window):\n        return %s\n"


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def put(name, body="'ok'", may="", more="", do=None):
    f = HOME / name; f.mkdir(exist_ok=True)
    (f / "addon.toml").write_text(f'name="{name}"\nabout="x"\nauthor="x"\nversion="1"\nmay=[{may}]\n', "utf-8")
    (f / "addon.py").write_text(more + CODE % (do or name, do or name, body), "utf-8")
    return name


def refused(name, says, taken=(), there=()):
    try: extras.load(H, name, taken, there); return "it was loaded"
    except extras.Bad as e: return "" if says in str(e) else str(e)


x = extras.load(H, put("fine"), ()); check("a plain one loads and works", x.serve(dict(do="fine"), "a window") == "ok")
for name, says, how in [("net", "network", dict(more="import urllib.request\n")), ("late", "files", dict(body="open('x').read()")), ("run", "programs", dict(more="import subprocess\n")), ("peek", "words", dict(body="self.host.said")),
                        ("see", "windows", dict(body="window.text"))]:
    check(f"uses {says} without asking for it", not (w := refused(put(name, **how), f"{says} (")), w); check(f"  and with asking it loads", bool(extras.load(H, put(name, may=f'"{says}"', **how), ())))
for name, body in [("ev", "eval('1')"), ("sub", "().__class__.__subclasses__()"), ("imp", "__import__('os')"), ("lum", "self.host.terppilot.act(step, window)"), ("und", "self.host._host"), ("hnd", "self.host.desktop.hands.call('click')"), ("prs", "window.click(5)"), ("nts", "self.host.notes")]:
    check(f"never, whatever it asks for: {body}", not (w := refused(put(name, body, '"windows","files","programs","network","words"'), f"{name}: addon.py")), w)
check("a package it brings along", not (w := refused(put("pkg", more="import evilpkg\n"), "cannot use")), w)
check("a step that exists", not (w := refused(put("clash", do="click"), "exists already", {"click"})), w); check("the name of a part that exists", not (w := refused(put("draw"), "already", (), {"draw"})), w)
put("odd"); (HOME / "odd" / "addon.toml").write_text('name="odd"\nabout="x"\nauthor="x"\nversion="1"\nmay=["everything"]\n'); check("a permission that does not exist", not (w := refused("odd", "asks for everything")), w)
check("one that is not there", not (w := refused("nobody", "no add-on called")), w); put("long"); p = HOME / "long" / "addon.py"; p.write_text(p.read_text().replace("does it", "word " * 300)); check("too much for the planner", not (w := refused("long", "250 is the most")), w)
x = extras.load(H, put("sly", "getattr(self.host, 'sa' + 'id')"), ())
try: x.serve(dict(do="sly"), None); why = "it got it"
except extras.Bad as e: why = str(e)
check("what it did not ask for is not there either", "did not ask for said" in why, why)
x = extras.load(H, put("ask", "str(self.host.approve('Delete a.txt', 'a.txt')) + str(self.host.data)"), ()); r = x.serve(dict(do="ask"), None)
check("its question carries its name, and it has a folder of its own", asked[-1] == ("Delete a.txt", "a.txt", "The add-on ask") and r.startswith("False") and r.endswith("ask") and "addons-data" in r, (asked, r))
x = extras.load(H, put("wins", "self.host.step(dict(do='click', id=1), window)", '"windows"'), ()); x.serve(dict(do="wins"), Fake()); check("pressing goes through the same gate as his own requests", asked[-1] == ("act", dict(do="click", id=1)), asked[-1])
class W:
    at, rows, pressed = {}, {1: dict(id=1, label="Send", el="handle")}, []
    def tap(s, i): s.pressed.append(i)
    def read(s): return s
for name, body in [("alias", "(lambda w: w.tap(1))(window)"), ("spelled", "getattr(window, 't' + 'ap')(1)"), ("again", "(lambda w: w.tap(1))(window.read())"), ("handle", "window.rows[1]['el']")]:
    x = extras.load(H, put(name, body, '"windows"'), ())
    try: why = f"it got {x.serve(dict(do=name), W())!r}"
    except (AttributeError, KeyError, RuntimeError, extras.Bad): why = ""
    check(f"it cannot press by itself either, under another name: {body}", not why and not W.pressed, why)
x = extras.load(H, put("looks", "window.rows[1]['label'] + str(len(window.read().rows))", '"windows"'), ()); check("and looking still works", x.serve(dict(do="looks"), W()) == "Send1")
got = []; x = extras.load(H, put("blind"), ()); x.real.serve = lambda s, w: got.append(w); x.serve(dict(do="blind"), "his window"); check("without windows it does not see one", got == [None], got)
x = extras.load(H, put("slow"), ()); n = []; x.real.quick = lambda t, w: n.append(1) or time.sleep(.01); [x.quick("a", None) for _ in range(20)]; check("a slow quick is not asked for long", len(n) == 4, len(n))
x.late = 0; x.real.quick = lambda t, w: dict(do="click", id=1); check("quick cannot hand in somebody else's step", x.quick("a", None) is None)
# mistakes say where they are, and what to write instead
def also(name, file, text): (HOME / name / file).write_text(text, "utf-8"); return name
check("a second file beside addon.py", (extras.load(H, also(put("two", "roll()", more="from .helper import roll\n"), "helper.py", "def roll(): return 'four'\n"), ()).serve(dict(do="two"), None)) == "four")
check("a second file is read as well", not (w := refused(also(put("two2", more="from . import helper\n"), "helper.py", "import socket\n"), "network (helper.py:1")), w)
check("the wrong way to import it says the right one", not (w := refused(also(put("two3", more="import helper\n"), "helper.py", ""), "from .helper import")), w)
for n, line in enumerate(("from .test import x", "from . import test")): check(f"test.py is not checked, so nothing may use it: {line}", not (w := refused(also(put(f"tst{n}", more=line + "\n"), "test.py", "x = 1"), "nobody checks")), w)
(HOME / "deep" / "sub").mkdir(parents=True); put("deep"); check("a test.py further down is read", not (w := refused(also("deep", "sub/test.py", "import socket\n"), "network (test.py:1")), w)
import py_compile
check("Test.py is read, whatever Windows thinks of its name", not (w := refused(also(put("caps", more="from .Test import x\n"), "Test.py", "import socket\nx = 1\n"), "network (Test.py:1")), w)
also(put("comp", more="from .helper import x\n"), "helper.py", "import socket\nx = 1\n"); py_compile.compile(str(HOME / "comp" / "helper.py"), str(HOME / "comp" / "helper.pyc")); (HOME / "comp" / "helper.py").unlink()
check("compiled Python cannot be read, so it is refused", not (w := refused("comp", "helper.pyc is Python that is not read")), w); check("nor .pyw, which Windows imports as well", not (w := refused(also(put("winpy", more="from .helper import x\n"), "helper.pyw", "import socket\nx = 1\n"), "helper.pyw is Python")), w)
check("nothing from outside its folder", not (w := refused(put("out", more="from ..extras import MAY\n"), "outside its own folder")), w)
check("the way out of its own folder is files", not (w := refused(put("up", "str(self.host.data.parent)"), "files (addon.py:7")), w)
check("a mistake at the start has its line", not (w := refused(put("key", more="x = {}['n']\n"), "addon.py line 1: KeyError: 'n'")), w); check("one that wants to end the program is only left out", not (w := refused(put("bye", more="raise SystemExit(3)\n"), "SystemExit")), w)
def says(f):
    try: return str(f())
    except Exception as e: return str(e)
x = extras.load(H, put("slip", "step['n']"), ()); w = says(lambda: x.serve(dict(do="slip"), None)); check("one while it works is said in words, with its line", w == "The add-on slip has a mistake in it. addon.py line 7: KeyError: 'n'", w)
def broken(t, w): raise KeyError("q")
x = extras.load(H, put("quik"), ()); x.real.quick = broken; w = [says(lambda: x.quick("a", None)) for _ in range(6)]; check("a quick that breaks is not asked for long", w[-1] == "None" and "KeyError" in w[0], w)
x.real.told = lambda s: s["nothing"]; check("a told that breaks does not undo what was done", x.told(dict(do="quik")) == "quik")
p = HOME / put("args") / "addon.py"; p.write_text(p.read_text().replace("(self, step, window)", "(self, step)")); check("serve without the window", not (w := refused("args", "serve has to be def serve(self, step, window)")), w)
p = HOME / put("text") / "addon.py"; p.write_text(p.read_text().replace("{'text'}", "'text'")); check("DO as a plain text", not (w := refused("text", 'DO = {"text"}')), w)
p = HOME / put("gone") / "addon.py"; p.write_text(p.read_text().replace("DO = {'gone'}", "DO = {'X'}") + "    def close(self): self.host.log('closed')\n"); w = refused("gone", "DO has to"); check("one that is refused after it began is closed", not w and logged[-1][1].get("what") == "closed", (w, logged[-1:]))
kept = []; H.private = lambda: kept.append(1); extras.load(H, put("open"), ()).serve(dict(do="open"), None); check("only one that says so keeps out of the logs", not kept); extras.load(H, put("shy", may='"private"'), ()).serve(dict(do="shy"), None); check("  and the user reads that it does", kept == [1] and "logs" in extras.MAY["private"][0])
x = extras.load(H, put("here", "self.host.here"), ()); check("it knows its own folder, as a text", x.serve(dict(do="here"), None) == str(HOME / "here"))

# the kit itself: from nothing to a checked add-on, and the examples
import contextlib, io, shutil
TOP = Path(__file__).resolve().parent.parent; import kit
(TOP / "data").mkdir(exist_ok=True); NEW = Path(tempfile.mkdtemp(prefix="kit-", dir=TOP / "data")); kit.OWN = (NEW,); extras.PLACES = (NEW, kit.EXAMPLES)       # beside kit, where the real ones are
def run(f, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try: r = f(*a)
        except SystemExit as e: r, _ = False, print(e)
    return r, out.getvalue()
r, w = run(kit.new, "Focus Timer"); check("a name that cannot be gets a better one", "such as focus_timer" in w, w); r, w = run(kit.new, "media"); check("nor the name of a part", "of its own" in w, w); r, w = run(kit.new, "x1", "nothing"); check("an example that is not there", "There are clips, focus, player" in w, w)
run(kit.new, "coin2"); r, w = run(kit.check, "coin2", False, 1); check("a name with a number in it works too", r, w[-600:])
run(kit.new, "coin"); r, w = run(kit.check, "coin", False, 1); check("new makes one that passes at once, and says how to switch it on", r and "[addons]" in w and '"coin"]' in w, w)
r, w = run(kit.attempt, "coin", ["Flip", "a", "coin,", "please."]); check("try: a sentence", '"sides": 2' in w and ("Heads" in w or "Tails" in w), w)
r, w = run(kit.attempt, "coin", ["sides=20", "n=3"]); check("try: a step", "together" in w and r, w); r, w = run(kit.attempt, "coin", ["sides=5000"]); check("  and what goes wrong", "went wrong  that is not a roll" in w and not r, w); r, w = run(kit.attempt, "coin", ["open", "the", "door"]); check("  and what it leaves alone", "the planner decides" in w, w)
p = NEW / "coin" / "addon.py"; p.write_text(p.read_text("utf-8").replace('"n":2}', '"n":2,}'), "utf-8"); r, w = run(kit.check, "coin", False, 1); check("a comma too many in the PROMPT is shown", not r and "is not JSON" in w and '"n":2,}' in w, w)
run(kit.new, "pomo", "focus"); r, w = run(kit.check, "pomo", False, 1); check("new --like: the example under another name", r and '"do":"pomo"' in (NEW / "pomo" / "addon.py").read_text("utf-8"), w)
for name in ("player", "clips", "focus"): r, w = run(kit.check, name, False, 1); check(f"the example {name} holds", r, w[-1500:])

shutil.rmtree(NEW, True); extras.PLACES = (HOME,)
parts.NOW = dict(parts.read("none"), addons=dict(extra=["fine", "net2", "draw"], leave_out=[n for n in host.ADDONS if n != "draw"])); put("net2", more="import socket\n"); put("draw")
class S: pass
s = S(); s.push = lambda **k: got.append(k); s.log = lambda *a, **k: None; s.approve = None; s.hands = None; s.desktop = None; s.data = HOME
h = host.Host(s).load(); check("the app takes the good one, leaves the bad ones out and says so", list(h.addons) == ["draw", "fine"] and type(h.addons["draw"]).__name__ == "Draw" and set(h.failed) == {"net2", "draw"} and any("net2 was left out" in str(g) for g in got), (list(h.addons), h.failed))
check("and the planner hears of it", '{"do":"fine"}' in h.prompt() and h.owner("fine").name == "fine")
print(f"{good}/{good + bad}", flush=True); __import__("atexit")._run_exitfuncs(); __import__("os")._exit(bad > 0)
