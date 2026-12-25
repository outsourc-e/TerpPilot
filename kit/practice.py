"""What an add-on's test works with: the add-on, loaded the way TerpPilot loads it, and a pretend TerpPilot that writes down what it is asked for.

    a, host = load(__file__)
    a.serve(dict(do="dice", sides=6), None)      what the planner would hand in
    a.quick("flip a coin", None)                 what the user would say
    host.asked, host.aloud, host.shown, host.steps, host.logged, host.known     what the add-on wanted from TerpPilot
    host.yes = True                              from now on every question is answered with yes. Without it every one is a no
    host.answer = "blue"                         what the pretend model says
    load(__file__, currency="USD")               the same with an option set, as the user would in data/setup.toml. Without it, each is what addon.toml says
    host.web["https://api.example.com/v1?q=a"] = {"n": 1}      what host.fetch gets there: a dict or list as JSON, a text, a number such as 404, or an error to raise
    host.web["POST https://api.example.com/v1"] = {}           the same for what is sent, once the answer to the question was yes
    host.fetched                                 every request that went out: dict(how="GET", url=..., send=None). One without an answer in host.web fails the test
    a.real, a.module                             the Addon itself and its addon.py, to put pretend things into them

Nothing here is real: no voice, no model, no window, and a folder that is gone afterwards.
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(next(p for p in (ROOT / "src", ROOT) if (p / "extras.py").is_file())))
sys.path.append(str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")
import elsewhere                                # before extras: on a Mac or Linux it stands in for what only Windows has
import extras

APART = "TERPPILOT_PRACTICE_CLIPBOARD"          # set in the second run: where the first one was

class Host:
    def __init__(self):
        atexit.register(self.settle)            # the first one in is the last to run
        self.data = Path(tempfile.mkdtemp(prefix="terppilot-practice-"))
        atexit.register(shutil.rmtree, self.data, True)
        self.yes, self.answer, self.said, self.live, self.waiting = False, "", "", False, False
        self.asked, self.aloud, self.known, self.shown, self.steps, self.logged, self.minds = [], [], [], [], [], [], []
        self.web, self.fetched, self.unknown, self.pretend = {}, [], [], self.internet
        self.desktop = self.draw = None
        self.terppilot = SimpleNamespace(act=lambda step, window: self.steps.append(step))

    def approve(self, what, item="", who=""):
        self.asked.append(what)
        return self.yes

    def say(self, text, exact=False):
        self.aloud.append(text)

    def know(self, text):
        self.known.append(text)

    def push(self, **what):
        self.shown.append(what)

    def shell(self, do, **more):
        self.shown.append(dict(more, t="shell", do=do))

    def log(self, kind, **data):
        self.logged.append(data)

    def brain(self, kind="fast"):
        return SimpleNamespace(ask=lambda text, *_: self.minds.append(text) or dict(text=self.answer))

    def talk(self):
        return []

    def screens(self):
        return [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1, main=True)]

    def private(self):
        pass

    def internet(self, rules, site, path, how, body, kind):
        """As much of it as the test wrote down."""
        url = f"{site}:{path}" if "address" in rules[site] else f"https://{site}{path}"
        text = body.decode() if body is not None else None
        self.fetched.append(dict(how=how, url=url, send=json.loads(text) if kind == "application/json" else text))
        key = url if how == "GET" else f"{how} {url}"
        if key not in self.web:
            self.unknown.append(key)
            raise AssertionError(f"the test has no answer for host.web[{key!r}]")
        got = self.web[key]
        if isinstance(got, Exception):
            raise got
        return (got, "", b"") if isinstance(got, int) else (200, "", (got if isinstance(got, str) else json.dumps(got)).encode())

    def settle(self):
        """An add-on can swallow the error above, so the test ends with it as well."""
        if self.unknown:
            print("FAIL it asked for what the test has no answer to:", ", ".join(dict.fromkeys(self.unknown)))
            sys.stdout.flush()
            os._exit(1)


def own_clipboard():
    """The clipboard belongs to everything the user has open, also on a hidden desktop. After this line the test works on another one.
    Windows gives all background programs of a user the same other one, so these tests take turns.
    It starts the test once more in a place nobody else is in, and ends the first one with what came of it. Call it before load."""
    if not elsewhere.WINDOWS:
        sys.exit("a test with a clipboard needs Windows")
    import msvcrt
    sys.path.append(str(ROOT / "lab"))
    from aside import Made, Startup, alone, c, k, u, w
    u.CreateWindowStationW.restype = u.CreateDesktopW.restype = u.GetProcessWindowStation.restype = w.HANDLE

    def here():
        name = c.create_unicode_buffer(200)
        u.GetUserObjectInformationW(w.HANDLE(u.GetProcessWindowStation()), 2, name, 400, None)
        return name.value
    if APART in os.environ:
        if here() == os.environ[APART]:         # still where the first one is
            sys.exit("no clipboard of its own, so nothing was tried")
        return
    alone(2)
    first, place = here(), u.CreateWindowStationW(None, 0, 0x37F, None)
    if not place or not u.SetProcessWindowStation(w.HANDLE(place)) or not u.CreateDesktopW("practice", None, None, 0, 0x10000000, None):
        sys.exit("Windows gives no second clipboard here")
    os.environ[APART] = first
    s, p, code = Startup(), Made(), w.DWORD(1)
    s.cb, s.desktop, s.flags = c.sizeof(s), here() + "\\practice", 0x100
    s.i, s.o, s.e = handles = [msvcrt.get_osfhandle(f.fileno()) for f in (sys.stdin, sys.stdout, sys.stderr)]
    for h in handles:
        k.SetHandleInformation(w.HANDLE(h), 1, 1)
    if k.CreateProcessW(None, c.create_unicode_buffer(subprocess.list2cmdline([sys.executable, *sys.argv])), None, None, True, 0x08000000, None, None, c.byref(s), c.byref(p)):
        k.WaitForSingleObject(w.HANDLE(p.process), 300_000)
        k.GetExitCodeProcess(w.HANDLE(p.process), c.byref(code))
    sys.exit(code.value)


def load(where, /, **options):
    """where: the add-on's folder, or a file in it. options: what the user set for it. Ends the test with the reason when TerpPilot would not take the add-on."""
    where, host = Path(where).resolve(), Host()
    try:
        a = extras.Extra(host, where if where.is_dir() else where.parent, options)
    except extras.Bad as e:
        sys.exit(f"TerpPilot would not load it: {e}")
    a.module = sys.modules[type(a.real).__module__]
    atexit.register(a.close)
    return a, host
