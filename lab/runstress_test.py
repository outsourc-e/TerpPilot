"""A run of a routine where it is hard: stopped, paused or closed in every kind of step, two at once, changed or forgotten while it runs, and a damaged file.
The real Habits and Teach with a host that writes down what it is asked to do. Nothing here goes by how fast the PC is: a step waits until the test lets it go.

    python lab/runstress_test.py
"""
from here import ROOT, SCRATCH
import ast, json, random, re, shutil, sys, threading, time, types
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
import course, door, extras, pc, privacy, runs, teach, words
from habits import Habits, Trouble

HOME, count = Path(SCRATCH + "/runstress"), [0, 0]
shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
runs.LOOK = .02


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:86}", "" if good else str(note)[:500])


def until(f, limit=8):
    end = time.monotonic() + limit
    while not (got := f()) and time.monotonic() < end: time.sleep(.005)
    return got


class Host:
    """gates: a step in here stands still until its gate is opened. began: it has got there."""
    def __init__(self, name):
        self.data, self.said, self.yes, self.desktop, self.addons = HOME / name, "", True, None, {}
        self.data.mkdir(exist_ok=True)
        self.pushed, self.told, self.did, self.asked, self.answers, self.gates, self.on_do = [], [], [], [], {}, {}, None
    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def say(self, text, exact=False): self.told.append(text)
    def quote(self, text): self.told.append(text)
    def log(self, kind, **d): pass
    def approve(self, what, item=""):
        self.asked.append((what, item))
        if gate := self.gates.get("approve"): gate.wait(8)
        return self.yes
    def do(self, text, **more):
        if self.on_do: self.on_do(text)
        self.did.append(text)
        if gate := self.gates.get(text): gate.wait(8)
        r = self.answers.get(text)
        return r.pop(0) if isinstance(r, list) and r else r or dict(status="done", steps=[dict(do="click")])


class Mine(Habits):
    window = ""
    def shown(self, hwnd=None): return self.window
    def programs(self): return set()


def begin(name, file=None, **routines):
    host = Host(name)
    if file is not None: (host.data / "habits.json").write_text(file if isinstance(file, str) else json.dumps(file), "utf-8")
    h = Mine(host)
    if routines:
        h.write({n.replace("_", " "): dict(steps=s) for n, s in routines.items()})
    return host, h


def over(h): return until(lambda: not h.running) and until(lambda: not any(t.name.endswith("(go)") for t in threading.enumerate()))


def say(h, text):
    h.host.said, step = text, h.quick(text)
    if not step: h.touched = False; h.noted(text, dict(status="done", steps=[dict(do="click")])); return None
    try: back = h.serve(dict(step))
    except Trouble as e: back = e
    h.noted(text, dict(status="done", steps=[step]))
    return back


def gives(f):
    """What it raises, or None."""
    try: f()
    except Exception as e: return e


FAIL = dict(status="failed", say="it did not load")
LATE = dict(FAIL, late=True)
FOUR = ["open OBS", "start the recording", "open Twitch", "mute Discord"]

# ---- stop and close, wherever it is
SLOW = dict(wait="wait 10 minutes", until="wait until it says Ready", ask="ask me before you go on", request="open Twitch", inner="if it says Offline, open Twitch, otherwise mute Discord")
for kind, step in SLOW.items():
    for how in ("stop", "close"):
        host, h = begin(f"{how}-{kind}", stream_mode=["open OBS", step, "say all set"]); h.window = "Offline"
        gate = threading.Event()
        if kind in ("ask", "request", "inner"): host.gates["approve" if kind == "ask" else "open Twitch"] = gate
        h.begin("stream mode"); until(lambda: h.state["course"]["at"] == 1 and (host.asked if kind == "ask" else "open Twitch" in host.did if kind in ("request", "inner") else True))
        host.yes = False; host.answers["open Twitch"] = dict(status="stopped"); h.stop() if how == "stop" else h.close(); gate.set(); done = over(h)
        run = json.loads((host.data / "habits.json").read_text("utf-8"))["course"]
        ok(f"{how} in the step {kind!r}: it ends there, and the file says so", done and run["how"] == ("stopped" if how == "stop" else "closed") and run["at"] == 1 and run["state"] == ["done", "", ""] and "all set" not in host.told, run)
        how == "stop" and h.close()
host, h = begin("busy", stream_mode=["wait 10 minutes", "open OBS"]); h.begin("stream mode")
ok("a long wait counts as busy, so that Escape and a typed stop reach it", h.busy() and h.running == {"stream mode"})
ok("another request of his in the meantime is an ordinary one", all(h.quick(x) is None for x in ("open Twitch", "try again", "go on", "skip it", "next song")))
say(h, "pause the routine"); over(h); ok("paused in a wait, and said so", h.state["course"]["how"] == "paused" and "paused" in host.told[-1], h.state["course"])
h.close()

# ---- a step that is still in line
host, h = begin("queue", stream_mode=FOUR); gate = host.gates["start the recording"] = threading.Event(); host.answers["start the recording"] = [dict(status="stopped")]
h.begin("stream mode"); until(lambda: len(host.did) == 2); h.stop(); why = say(h, "go on with stream mode")
ok("stopped, but its step has not come back: it does not run twice", h.running == {"stream mode"} and (why is None or "running" in str(why)) and len(host.did) == 2, (why, host.did))
gate.set(); over(h); say(h, "go on with stream mode"); over(h)
ok("and goes on once it has", host.did == ["open OBS", "start the recording", *FOUR[1:]], host.did); h.close()

# ---- the end of a run, and the next one at once
host, h = begin("end", stream_mode=FOUR); host.answers["open Twitch"] = [LATE]
seen, real = [], h.jot
def slow_jot():
    if not h.running and not seen: seen.append(h.state["course"]["how"]); h.pick_up("resume")
    real()
h.jot = slow_jot; h.begin("stream mode"); over(h); until(lambda: host.pushed[-1].get("do") == "ran"); h.jot = real; until(lambda: len(host.did) == 5); over(h)
until(lambda: any("stopped at step 3" in x for x in host.told), 2)
ok("picked up the moment it ends: what is said about the first one still fits", seen == [] or any("stopped at step 3 of 4" in x and "Say try again, or skip it" in x for x in host.told), (seen, host.told)); h.close()

# ---- two at once
host, h = begin("two", stream_mode=FOUR, focus=["close Discord", "close Twitch"]); gate = host.gates["start the recording"] = threading.Event(); host.answers["start the recording"] = [LATE]
h.begin("stream mode"); until(lambda: len(host.did) == 2); h.begin("focus"); until(lambda: h.running == {"stream mode"})
until(lambda: h.state["course"]["how"] == "finished")
look = host.pushed[-1]; h.show(); look = [x for x in host.pushed if x.get("do") == "course"][-1]
ok("one is through while the other runs: it is not shown as going", not (look["name"] == "focus" and look["going"]), look)
gate.set(); over(h); until(lambda: any("Say try again" in x for x in host.told)); had = say(h, "try again"); over(h)
ok("'say try again' is about the one that stopped, not the one that came between", host.did[-3:] == FOUR[1:] and not had, (had, host.told, host.did)); h.close()

# ---- changed, deleted or forgotten
host, h = begin("changed", stream_mode=FOUR); host.answers["open Twitch"] = LATE; h.begin("stream mode"); over(h)
h.store("stream mode", ["open OBS", "start the recording", "open YouTube", "mute Discord"]); had = len(host.did); say(h, "go on with stream mode"); over(h)
ok("changed since it stopped: the old step is not done any more", "open Twitch" not in host.did[had:], host.did[had:])
del host.answers["open Twitch"]; had = len(host.did); say(h, "start stream mode over"); over(h)
ok("and 'start over' does it as it is now", host.did[had:] == ["open OBS", "start the recording", "open YouTube", "mute Discord"], host.did[had:]); h.close()
host, h = begin("deleted", stream_mode=FOUR); gate = host.gates["open OBS"] = threading.Event(); h.begin("stream mode"); until(lambda: host.did); h.write({"stream mode": None}); h.show(); gate.set(); over(h)
ok("deleted while it runs: it goes to its end", host.did == FOUR and h.state["course"]["how"] == "finished", host.did); h.close()
host, h = begin("deleted2", stream_mode=FOUR); host.answers["open Twitch"] = LATE; h.begin("stream mode"); over(h); h.write({"stream mode": None}); had = len(host.did); say(h, "go on with stream mode"); over(h)
ok("deleted after it stopped: nothing of it is done any more", len(host.did) == had, host.did[had:]); h.close()


def method(file, cls, *names, **world):
    """Functions of a class in a file that cannot be loaded everywhere, on their own."""
    tree = ast.parse(Path(ROOT, file).read_text("utf-8"))
    body = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == cls and all(any(getattr(y, "name", "") == n for y in x.body) for n in names)).body
    code = ast.Module([x for x in body if getattr(x, "name", "") in names], [])
    exec(compile(code, file, "exec"), world)
    return [world[n] for n in names]


class Any:
    """Whatever it is asked for, there is nothing there."""
    def __init__(self, **d): self.__dict__.update(d)
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Any()
    def __call__(self, *a, **k): return None
    def __bool__(self): return False
    def __enter__(self): return self
    def __exit__(self, *a): return False


host, h = begin("forget", stream_mode=["open OBS", "wait 10 minutes", "open Twitch"]); host.addons["habits"] = h
say(h, "Let me teach you a routine called Podcast Setup"); say(h, "open Audacity"); h.begin("stream mode"); until(lambda: h.state["course"]["at"] == 1)
forget, found = method("privacy.py", "Privacy", "wipe", "found", re=re, Path=Path, pc=pc, FILES=[x for x in privacy.FILES if x[0] == "habits.json"], Trouble=Trouble)
timers = types.SimpleNamespace(ringing=[], list=[], put=lambda x: None); host.s = types.SimpleNamespace(timers=timers, notes=types.SimpleNamespace(all=list), terppilot=Any())
me = types.SimpleNamespace(host=host, found=lambda: [], lately=lambda n: None, agents=lambda n: ("", 0), notes=lambda n: [], gone=lambda p: p.unlink(missing_ok=True) or True, elsewhere=lambda: "")
bad = gives(lambda: forget(me, {}, None)); until(lambda: not h.running, 2)
ok("forget everything: the run ends", bad is None and not h.running, (bad, h.running)); h.stop(); over(h)
ok("nothing of it is left, in the file either", not h.state["course"] and "OBS" not in "".join(p.read_text("utf-8") for p in host.data.glob("*.json")))
ok("and the lesson is gone too", not h.lesson.open() and not h.lesson.steps(), h.lesson.steps())
h.state["course"] = course.new("", ["message Sam", "open Twitch"]); h.save()
ok("one long request is kept as well, so he is told that there is something", found(me), found(me)); h.close()

# ---- the file
for name, bad in dict(null=None, text="x", list=[1], empty={}).items():
    host, h = begin(f"file-{name}", dict(routines={"stream mode": dict(steps=FOUR)}, course=bad))
    ok(f"a damaged run ({name}) does not cost him his routines", "stream mode" in h.state["routines"] and h.quick("open Twitch") is None and h.around() is not None, h.state); h.close()
RUN = course.new("stream mode", FOUR)
for name, more in dict(at=dict(at="2"), state=dict(state=["done", 7]), when=dict(when="now"), cues=dict(cues=[1, 2, 3, 4]), what=dict(what=[1]), steps=dict(steps="open OBS"), how=dict(how=5), taught=dict(taught=True)).items():
    host, h = begin(f"run-{name}", dict(routines={"stream mode": dict(steps=FOUR)}, course=dict(RUN, **more)))
    e = gives(lambda: (h.whole("open Twitch"), h.around(), h.show(), say(h, "where did stream mode stop"), h.clicked(dict(do="course", act="resume")), over(h)))
    ok(f"a run with a wrong {name!r} breaks nothing", e is None and not h.running, repr(e)); h.close()
host, h = begin("old", dict(routines={"stream mode": dict(steps=FOUR)}, watchers=[], schedules=[], missed=[], late=[], next=3))
ok("a file from before there were runs", h.state["course"] == {} and h.state["next"] == 3 and gives(h.show) is None); h.begin("stream mode"); over(h); ok("and it runs", host.did == FOUR); h.close()
host, h = begin("odd", dict(routines={"stream mode": dict(steps=FOUR), "bad": dict(), "worse": "open OBS", "none": dict(steps=[None, 3])}))
e = gives(lambda: h.whole("open Twitch")) if hasattr(h, "whole") else None
ok("one damaged routine does not break every other request (pilot.py asks whole() without door.py)", e is None, repr(e))
e = gives(lambda: say(h, "stream mode")); over(h); ok("and the sound one still runs", e is None and host.did == FOUR, (repr(e), host.did)); h.close()

# ---- one he showed by hand
FIELD = dict(do="set", name="To", label="To", role="Edit", app="chrome.exe", title="Mail", url="", side=[], near=[], other=False, asks=False, text="Sam Lee", add=False, empty=True, on=None, of=1, keys="", path=[])
PUT = "type Sam Lee into To"
SHOWN = dict(steps=[PUT, "click Next", "click Send"], order=["sam lee"], blanks={"sam lee": "Sam Lee"},
             taught={PUT: dict(FIELD, **{"as": "to"}), "click Next": dict(FIELD, do="click", name="Next", role="Button", **{"as": ""}), "click Send": dict(FIELD, do="click", name="Send", role="Button", asks=True, **{"as": ""})})
def by_hand(name):
    host, h = begin(name); h.write({"send the report to ...": json.loads(json.dumps(SHOWN))}); t = teach.Teach(host); host.teach, host.addons["teach"], host.habits, host.addons["habits"] = t, t, h, h
    host.took = []
    def step(text):                             # as teach.step does it: what was made ready is used up
        host.took.append(t.armed and t.armed[1]); t.armed = None
    host.on_do = step
    return host, h, t
host, h, t = by_hand("shown"); host.said = "Send the report to Priya Shah"; NAME = "send the report to ..."
e = gives(lambda: h.begin(NAME, {"sam lee": "priya shah"})); over(h)
ok("a routine he showed: every step is made ready", e is None and len(host.took) == 3 and all(host.took), (repr(e), host.took))
asks = list(host.did); host.did.clear(); host.took.clear(); send = asks[-1] if asks else ""
host.answers[send] = [FAIL]; host.said = "Send the report to Priya Shah"; h.begin(NAME, {"sam lee": "priya shah"}); over(h); until(lambda: t.armed is None)
host.said = "try again"; t.filled, t.typed = {}, None; had, e = len(host.took), gives(lambda: h.pick_up("resume")); over(h)
ok("it stopped, and is picked up at that step, with his capitals", e is None and host.did[-1] == send and len(host.took) == had + 1 and host.took[-1], (repr(e), host.did))
ok("before Send he still hears who it goes to", "Priya Shah" in str(t.filled) or "Priya Shah" in str(t.typed), (t.filled, t.typed))
ok("nothing stays made ready for his next words", t.armed is None)
h.close()

# ---- what app.py does while a step waits. It cannot be loaded everywhere, so its own functions are taken out of it
host, h = begin("app", stream_mode=["wait 10 minutes", "open OBS"]); host.addons["habits"] = h; h.begin("stream mode")
hung = []
host.busy, host.stop = h.busy, lambda *a, **k: h.stop()


class App(Any):
    """What these functions ask of the rest of the app: a small one about the routines is the real one, wherever it is, and of all else there is nothing."""
    def __getattr__(self, name):
        try: f, = method("app.py", "Session", name, door=door, words=words)
        except StopIteration: return super().__getattr__(name)
        return types.MethodType(f, self) if "habits" in f.__code__.co_consts and f.__code__.co_argcount == 1 else super().__getattr__(name)


app = App(host=host, terppilot=Any(roll=Any(on=False)), followed=lambda: None, his_part=lambda: "", active=None, pending=None)
running, = method("app.py", "Session", "running", words=words, extras=extras, door=door)
ok("he says 'stop' while a routine waits: there is something to stop", running(app, "stop") and running(app, "stop it"))
ok("but 'cancel that, open Twitch' and other words are not about it", not running(app, "open Twitch"))
limits, end, finish = method("app.py", "Session", "limits", "end", "finish", time=time, extras=extras, door=door, COMPANY=7200, threading=threading, held=Any(), silent=Any(), ASLEEP="",
                             meter=types.SimpleNamespace(limit=lambda data, name: dict(silence=3, longest=0)[name], book=Any()))
app = App(host=host, state="live", call=1, data=host.data, mode="", idle=0, wrote=time.perf_counter() - 400, moved=time.time() - 400, his=time.time() - 400, counted=time.monotonic(), warned=0, door=threading.RLock(),
          desktop=Any(eager=True), stop=lambda **k: h.stop(), his_part=lambda: "", active=None, pending=None, speaking=False)
app.end = lambda *a, **k: (hung.append(1), end(app, *a, **k)); app.finish = lambda *a, **k: finish(app, *a, **k)
e = gives(lambda: limits(app)); time.sleep(.3)
ok("nobody speaks for three minutes: the call hangs up, and the waiting routine goes on", e is None and hung and app.state == "idle" and h.running == {"stream mode"}, (repr(e), hung, h.state["course"]))
h.stop(); over(h); h.close()

# ---- how long it takes. door.py gives quick() half a second while he speaks, and four otherwise
draw = random.Random(3); pool = "open the chat with recording stream mode step move wait until says and then after to Sam Twitch Discord volume first second add remove".split()
host, h = begin("many", **{f"routine number {n}": [" ".join(draw.choices(pool, k=8)) + (" {who}" if n % 3 == 0 else "") for _ in range(25)] for n in range(100)})
h.state["course"] = dict(course.new("routine number 7", h.steps("routine number 7")), how="failed", at=3)
slowest = ("", 0)
for text in ["open Twitch", "in routine number 7 move step 4 to the start", "routine number 9 for Sam", " ".join(draw.choices(pool, k=60)), " ".join(draw.choices(pool, k=1000)), "First " + ", then ".join(["open Twitch"] * 200)]:
    took = min((lambda t: (h.quick(text), time.thread_time() - t)[1])(time.thread_time()) for _ in range(2)); slowest = max(slowest, (text[:40], took), key=lambda x: x[1])
print("slowest", slowest); ok("quick() with a hundred routines of 25 steps is far from the time limit", slowest[1] < .5, slowest); h.close()
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
