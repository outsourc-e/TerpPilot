"""Add-ons that somebody else wrote. kit/GUIDE.md says how to make one; kit/kit.py makes and checks them.

One runs only when its name stands in data/setup.toml, and it says in its addon.toml what it needs. That is checked in two places: its code is
read before it is loaded, and what it gets to work with has only the things it asked for. This keeps an honest add-on honest and makes a careless
one fail early. It is no cage: Python code that wants to get out can get out. So read an add-on, or let somebody you trust read it, before you use it.
What it closes and how stands in fence.py, and what it knowingly leaves open at the end of kit/GUIDE.md.

The files are written down as they are when he switches it on. One that has changed since is not loaded, and does nothing any more, until he
switches it on again. That is no lock either: a program that can change the add-on can change the list as well.
"""
import ast
import hashlib
import importlib.machinery
import importlib.util
import inspect
import io
import json
import os
import re
import sys
import threading
import time
import tokenize
import tomllib
import traceback
from pathlib import Path

import door
import fence
import options
import pc
import sites

HERE = Path(__file__).resolve().parent
PLACES = (HERE.parent / "addons", HERE.parent / "data" / "addons")       # shipped ones, and his own
# What an add-on can ask for, in the words he reads, and what it gets for it.
MAY = dict(
    windows=("read the window in front and work in it", {"desktop", "screens", "step"}),
    words=("know what you said", {"said", "talk"}),
    speak=("say things out loud", {"say", "know", "live", "waiting"}),
    show=("show things in the bar and on the screen", {"push", "shell", "draw"}),
    brain=("ask your AI models, which counts towards your plan", {"brain"}),
    files=("read and write files", set()),
    programs=("start programs and use Windows directly", set()),
    network=("use the internet", set()),
    sites=("use the internet, only the sites it names", {"fetch"}),         # which ones: may() below
    private=("keep what it finds out of TerpPilot's own logs", set()))
ALWAYS = {"approve", "log", "data", "here", "name", "options"}
PLAIN = set("""__future__ abc array base64 bisect calendar collections colorsys contextlib copy dataclasses datetime decimal difflib enum fractions functools hashlib heapq html
    itertools json locale logging math numbers operator queue random re secrets statistics string struct textwrap threading time tomllib traceback typing unicodedata uuid zoneinfo numpy""".split())
WANTS = {**dict.fromkeys("csv fnmatch glob gzip io os pathlib shutil sqlite3 tarfile tempfile zipfile PIL".split(), "files"),
         **dict.fromkeys("comtypes ctypes multiprocessing psutil subprocess win32api win32com win32con win32gui winreg winsound".split(), "programs"),
         **dict.fromkeys("aiohttp asyncio email ftplib http httpx imaplib mcp requests smtplib socket ssl urllib webbrowser websockets".split(), "network")}
ACTS = {"add", "put", "pour", "chars", "choose", "seek", "loud", "travel", "leave_full", "close_tab", "hands", "opener", "doc", "eyes"}      # and these, or they lead to what does
HANDS = {"click", "tap", "set", "write", "chord", "key", "type", "press", "drag", "visit"}      # on a window these act without asking anybody
# What there is to look at in a window and on the desktop. Everything else in them does something, brings a window to the front or leads to what does
SEES = set("""read look rows painted canvas text title url app at labels options menus blind around describe cursor signature settle loading recent current windows known names running titled has front numbers""".split())
DRAWS = {"show", "put", "erase", "clear", "paint", "touch", "untouch", "screens", "free"}
SHELL = {"show-overlay", "hide-overlay", "open-panel", "close-panel"}         # the others end TerpPilot, or let other programs film it
SECRET = {"eval", "exec", "compile", "__import__", "globals", "vars", "breakpoint", "input"}
PARTS = dict(serve=2, quick=2, told=1, around=0, busy=0, there=0, stop=0, close=0)         # what the app calls on an Addon, and with how many things


class Bad(RuntimeError):
    """Why an add-on is not loaded, in plain words."""


# ---- as it was when he switched it on -------------------------------------------
READ = {}                                       # the Python files that may be loaded: {path: what is in them}
ASKING = door.ASKING                            # who: the add-on whose step this thread is doing


def linked(path):
    """Does it only point somewhere else? A junction does, a file that OneDrive keeps does not."""
    try:
        return path.is_symlink() or getattr(os.lstat(path), "st_reparse_tag", 0) in (0xA000000C, 0xA0000003)
    except OSError:                             # gone just now
        return False


def prints(folder):
    """What is in each of its files, as {name: a number that only this content has}."""
    out = {}
    for path in sorted(folder.rglob("*")):
        name = path.relative_to(folder)
        if linked(path):
            raise Bad(f"{folder.name}: {name.as_posix()} is a link to somewhere else, and what lies there is not read. Put the files themselves into the folder")
        if not {"__pycache__", ".git"} & set(name.parts) and path.is_file():       # neither is ever loaded
            try:
                with open(path, "rb") as f:
                    out[name.as_posix()] = hashlib.file_digest(f, "sha256").hexdigest()
            except OSError as e:
                raise Bad(f"{folder.name}: {name.as_posix()} cannot be read: {e.strerror}")
    return out


def switched(data):
    """The files of every add-on as they were when he switched it on."""
    try:
        kept = json.loads((data / "addons-read.json").read_text("utf-8"))
        return kept if isinstance(kept, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None                             # nobody knows any more


def switch(data, name, now):
    was = switched(data)                        # "*": the list was damaged, so about all the others nobody knows any more
    pc.keep(data / "addons-read.json", json.dumps({**({"*": {}} if was is None else was), name: now}, indent=1))


def changed(data, name, now):
    """Why it may not run although it is switched on, or nothing."""
    kept = switched(data)
    was = kept.get(name, kept.get("*")) if kept is not None else {}
    if was is None or was == now:
        return ""
    files = [f for f in sorted({*now, *was}) if now.get(f) != was.get(f)] if was else []
    more = f" and {len(files) - 1} more" if len(files) > 1 else ""
    return f"{files[0][-60:]}{more} changed since you switched it on" if files else "nobody knows whether it changed since you switched it on"


class Source(importlib.machinery.SourceFileLoader):
    """Loads a file as it was read, also when that is much later. Never a compiled copy beside it: nobody read that one."""

    def get_code(self, name):
        data = self.get_data(self.path)
        if READ.get(self.path) != hashlib.sha256(data).hexdigest():
            raise Bad(f"{Path(self.path).name} changed after it was read")
        return self.source_to_code(data, self.path)

    def exec_module(self, module):
        module.__dict__["__builtins__"] = fence.ROOMS[self.name.split(".")[0]].builtins
        super().exec_module(module)


def place(e, folder):
    """Where in the add-on it went wrong, and how: "addon.py line 33: KeyError: 'n'"."""
    at = next((f for f in reversed(traceback.extract_tb(e.__traceback__)) if Path(f.filename).is_relative_to(folder)), None)
    return (f"{Path(at.filename).name} line {at.lineno}: " if at else "") + f"{type(e).__name__}: {str(e)[:120]}"


def heard():
    """What the bar and the settings listen to. An add-on with such a name could put up a question that nobody asked, or take one away."""
    return {"shell"}.union(*(re.findall(r"\bcase ?'(\w+)'", p.read_text("utf-8")) for p in (HERE / "ui").glob("*.html")))


def manifest(folder):
    """What the add-on says about itself."""
    try:
        m = tomllib.loads((folder / "addon.toml").read_text("utf-8-sig"))
    except OSError:
        raise Bad(f"{folder.name} has no addon.toml")
    except ValueError as e:
        raise Bad(f"{folder.name}: addon.toml cannot be read: {str(e)[:100]}")
    for field in ("name", "about", "author", "version"):
        if not isinstance(m.get(field), str) or not m[field].strip():
            raise Bad(f"{folder.name}: addon.toml does not say its {field}")
    if m["name"] != folder.name or not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", m["name"]):
        raise Bad(f"{folder.name}: addon.toml says name = \"{m['name']}\". It has to be the folder's name, in small letters")
    unknown = [x for x in m.get("may", []) if x not in MAY] if isinstance(m.get("may"), list) else None
    if unknown is None:
        raise Bad(f"{folder.name}: addon.toml has no list called may. Without needs it is may = []")
    if unknown:
        raise Bad(f"{folder.name}: it asks for {', '.join(map(str, unknown))}. There are {', '.join(MAY)}")
    if "show" in m["may"] and m["name"] in heard():
        raise Bad(f"{folder.name}: the bar has messages of that name. Take another name")
    try:
        options.declared(m.get("options", {}))
    except options.Off as e:
        raise Bad(f"{folder.name}: {e}")
    if why := sites.wrong(m):
        raise Bad(f"{folder.name}: {why}")
    return m


def settled(m, said):
    """Its options, as the user set them or as it brought them. said: his [options.NAME]. Nobody can write into what comes back."""
    try:
        return options.chosen(m["name"], m.get("options", {}), said or {})
    except options.Off as e:
        raise Bad(str(e))


def may(m):
    """What it may do, in the words the user reads."""
    return [sites.told(m) if p == "sites" else MAY[p][0] for p in m["may"]]


def needs(folder, seen=None):
    """What its code really uses: {permission: where}, and what no add-on may do at all. seen: its prints. Then it has to be those files that are read here."""
    used, never, gone, own = {}, [], [], {p.stem for p in folder.glob("*.py")} | {p.name for p in folder.iterdir() if p.is_dir()}
    for path in sorted(folder.glob("**/*")):
        if path.suffix.casefold() in (".pyc", ".pyd", ".pyw") and not (path.parent.name == "__pycache__" and ".cpython-" in path.name):
            never.append(f"{path.name} is Python that is not read here. Only .py files can be used")
        if path.suffix.casefold() != ".py" or not path.is_file():
            continue
        if path.parent == folder and path.name == "test.py":        # by its letters: to Windows Test.py is the same file, to import it is not
            continue                            # runs only when somebody checks the add-on. So no other file may import it
        try:
            raw = path.read_bytes()
            if tokenize.detect_encoding(io.BytesIO(raw).readline)[0] not in ("utf-8", "utf-8-sig"):       # in another one the same letters can be other code
                raise Bad(f"{folder.name}: {path.name} has to be written in UTF-8, without a line that says coding")
            tree = ast.parse(raw)
        except (SyntaxError, ValueError) as e:
            raise Bad(f"{folder.name}: {path.name} is not valid Python: {str(e)[:100]}")
        if seen is not None and seen.get(path.relative_to(folder).as_posix()) not in (None, hashlib.sha256(raw).hexdigest()):
            raise Bad(f"{folder.name}: {path.name} changed while it was read")
        called = names(tree)
        for n in more(tree):
            at = f"{path.name}:{getattr(n, 'lineno', 0)}"
            for full in wholes(n, called):
                want, why = fence.read(full)
                if want == "never":
                    never.append(f"{at} uses {full}, {why}")
                elif want:
                    used.setdefault(want, f"{at} uses {full}")
            if isinstance(n, ast.Attribute) and not isinstance(n.ctx, ast.Load) and (full := dotted(n.value, called)) and full.split(".")[0] in PLAIN and isinstance(fence.found(full), (type, type(ast))):
                never.append(f"{at} changes {full}, which others use too. Keep it in something of your own")
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and (lead := fence.telling(n.value)):
                never.append(f"{at} has the text {lead}, a name that leads to what is behind a thing")
            if isinstance(n, ast.ImportFrom) and n.level:                   # a file of its own
                if n.level > 1 or "test" in [(n.module or "").split(".")[0], *(a.name for a in n.names if not n.module)]:
                    never.append(f"{at} imports {'test.py, which nobody checks' if n.level == 1 else 'from outside its own folder'}")
                elif n.module and not ((there := path.parent.joinpath(*n.module.split("."))).is_dir() or there.with_name(there.name + ".py").is_file()):
                    gone.append(f"{at} imports from .{n.module}, and there is no {n.module.replace('.', '/')}.py")        # written later, nobody would have read it
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                if isinstance(n, ast.ImportFrom) and n.names[0].name == "*":
                    never.append(f"{at} imports * from {n.module}. Name what you need: from {n.module} import ...")
                for full in [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]:
                    top = full.split(".")[0]
                    if top in WANTS:
                        used.setdefault(WANTS[top], f"{at} imports {top}")
                    elif top not in PLAIN:
                        never.append(f"{at} imports {top}" + (f". For a file of its own, write: from .{top} import ..." if top in own else ", which add-ons cannot use"))
            elif isinstance(n, ast.Name) and (n.id in SECRET or fence.hidden(n.id) and n.id.startswith("__") and n.id != "__class__"):
                never.append(f"{at} uses {n.id}")
            elif isinstance(n, ast.Name) and n.id == "open":
                used.setdefault("files", f"{at} opens a file")
            elif isinstance(n, ast.Attribute) and n.attr in ("parent", "parents"):
                used.setdefault("files", f"{at} uses .{n.attr}, which leads out of its own folder")
            elif isinstance(n, ast.Attribute) and n.attr.startswith("__") and n.attr not in ("__name__", "__init__", "__doc__"):
                never.append(f"{at} uses {n.attr}")
            elif isinstance(n, ast.Attribute) and fence.hidden(n.attr) and n.attr != "_host":
                never.append(f"{at} uses .{n.attr}, which leads to what is behind a thing")
            elif isinstance(n, ast.Attribute) and (n.attr == "tofile" or n.attr == "dump" and "numpy" in called.values() and not dotted(n.value, called) and not (isinstance(n.value, ast.Name) and n.value.id == "self")):
                used.setdefault("files", f"{at} uses .{n.attr}, which writes a file")
            elif isinstance(n, ast.Attribute) and n.attr in ("hands", "terppilot", "_host", "approved"):
                never.append(f"{at} uses .{n.attr}, which goes around the user's yes")
            elif isinstance(n, ast.Attribute) and (isinstance(n.value, ast.Name) and n.value.id == "host" or isinstance(n.value, ast.Attribute) and n.value.attr == "host"):
                want = next((k for k, (_, gets) in MAY.items() if n.attr in gets), None)
                if want:
                    used.setdefault(want, f"{at} uses host.{n.attr}")
                elif n.attr not in ALWAYS:
                    never.append(f"{at} uses host.{n.attr}, which add-ons do not get")
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "window":
                if n.func.attr in HANDS:
                    never.append(f"{at} calls window.{n.func.attr}. Use host.step, so the user is asked where he has to be")
                elif n.func.attr not in SEES:
                    never.append(f"{at} calls window.{n.func.attr}, which add-ons do not get. To look there are {', '.join(sorted(SEES))}")
                used.setdefault("windows", f"{at} uses the window")
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "window":
                used.setdefault("windows", f"{at} uses the window")
    return used, never + gone


def more(tree):
    """All of the code, and what it says in another way: getattr(x, "name") and case Thing(name=y) are x.name as well."""
    for n in ast.walk(tree):
        yield n
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("getattr", "setattr") and len(n.args) > 1 and isinstance(n.args[1], ast.Constant) and not str(n.args[1].value).startswith("__"):
            yield ast.Attribute(n.args[0], str(n.args[1].value), ast.Load() if n.func.id == "getattr" else ast.Store(), lineno=n.lineno)
        elif isinstance(n, ast.MatchClass):
            yield from (ast.Attribute(ast.Name("", ast.Load()), a, ast.Load(), lineno=n.lineno) for a in n.kwd_attrs)


def names(tree):
    """What its imports are called in it: {"np": "numpy", "loads": "json.loads"}."""
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out.update((a.asname or a.name.split(".")[0], a.name if a.asname else a.name.split(".")[0]) for a in n.names)
        elif isinstance(n, ast.ImportFrom) and not n.level:
            out.update((a.asname or a.name, f"{n.module}.{a.name}") for a in n.names)
    return out


def dotted(n, called):
    """np.random._os is "numpy.random._os". Nothing for what is no part of a module."""
    if isinstance(n, ast.Name):
        return called.get(n.id, "")
    before = dotted(n.value, called) if isinstance(n, ast.Attribute) else ""
    return before and f"{before}.{n.attr}"


def wholes(n, called):
    """The parts of modules that this piece of code names, for as far as the modules themselves may be had. The import of one that may not is told below."""
    if isinstance(n, ast.Import):
        out = [".".join(a.name.split(".")[:k]) for a in n.names for k in range(2, a.name.count(".") + 2)]
    elif isinstance(n, ast.ImportFrom) and not n.level:
        whole = (n.module or "").split(".")
        out = [".".join(whole[:k]) for k in range(2, len(whole) + 1)] + [f"{n.module}.{a.name}" for a in n.names if a.name != "*"]
    else:
        out = [x for x in [isinstance(n, ast.Attribute) and dotted(n, called)] if x]
    return [x for x in out if x.split(".")[0] in PLAIN or x.split(".")[0] in WANTS]


OURS = object()                                 # only what TerpPilot looked up itself is a window


class Glass(metaclass=fence.Shut):
    """A window, or the desktop with its windows, to look at. What presses or types in it is not there, whatever name the add-on gives it."""

    def __init__(self, real, whose=None):
        if whose is not OURS:                   # one of its own making could show him another button than the one it presses
            raise Bad("an add-on tried to make a window")
        object.__setattr__(self, "_host", real)

    def __getattr__(self, what):
        if what in HANDS or what in ACTS or what.startswith("_"):
            raise AttributeError(f"{what} would go around the user's yes. Use host.step")
        if what not in SEES:
            raise AttributeError(f"add-ons do not get {what} of a window. To look there are {', '.join(sorted(SEES))}. To press or type use host.step")
        got = getattr(self._host, what)
        return (lambda *a, **k: glass(got(*a, **k))) if callable(got) else glass(got)

    def __setattr__(self, what, value):
        raise Bad(f"an add-on tried to change {what} of a window")


def glass(x):
    if isinstance(x, dict):                 # a row, or all of them: a copy, and without the handle that could press it
        return {k: glass(v) for k, v in x.items() if k != "el" and (v is None or isinstance(v, (str, int, float, list, tuple, set, dict)) or hasattr(v, "rows"))}
    if isinstance(x, (list, tuple, set)) and type(x) in (list, tuple, set):
        return type(x)(glass(v) for v in x)
    return Glass(x, OURS) if hasattr(x, "rows") and hasattr(x, "at") and not isinstance(x, Glass) else x


def does(step, window):
    """What a step really does, in TerpPilot's words."""
    row = window.rows.get(step.get("id")) or {}
    on, put, press = row.get("label") or step.get("target") or "", step.get("value") or step.get("text") or "", step.get("do") in ("click", "point", "key")
    what = step.get("keys") or on if press else put
    return f'{"Press" if press else "Type" if put else str(step.get("do")).capitalize()} "{what or on or "something without a name"}"' + (f' in "{on}"' if put and on else "")


class Pen(metaclass=fence.Shut):
    """The drawing, or a conversation with a model, without the way back to everything else."""

    def __init__(self, real, what="host.draw", has=DRAWS):
        own = lambda k, v: object.__setattr__(self, k, v)
        own("_host", real)
        own("_may", (what, frozenset(has)))

    def __getattr__(self, what):
        name, has = self._may
        got = getattr(self._host, what) if what in has else None
        if not callable(got):
            raise AttributeError(f"{name} has no {what} for add-ons. There is {', '.join(sorted(has))}")
        bare = lambda x: x._host if isinstance(x, Glass) else x        # it draws on the window that is meant
        return lambda *a, **k: got(*map(bare, a), **{n: bare(x) for n, x in k.items()})

    def __setattr__(self, what, value):
        raise Bad(f"an add-on tried to change {what} of the drawing")


class Lent(metaclass=fence.Shut):
    """The host as an add-on sees it: only what it asked for."""

    def __init__(self, host, m, folder, settings):
        own = lambda k, v: object.__setattr__(self, k, v)
        own("_host", host)
        own("_may", frozenset(ALWAYS).union(*(MAY[p][1] for p in m["may"])))
        own("name", m["name"])
        own("options", settings)                # its own and nobody else's
        own("_sites", m.get("sites") or {})
        own("_quiet", "private" in m["may"])
        own("_files", bool({"files", "programs"} & set(m["may"])))
        own("here", str(folder))                # where its own files are. A text and no Path: reading them still needs "files"

    def __getattr__(self, what):
        if what not in self._may:
            raise Bad(f"{self.name} did not ask for {what}")
        got = getattr(self._host, what)
        if what in ("desktop", "draw"):
            return (Glass(got, OURS) if what == "desktop" else Pen(got)) if got is not None else None
        return (lambda *a, **k: got(*a, **k)) if callable(got) else got         # not the method itself: that one knows whose it is

    def __setattr__(self, what, value):
        raise Bad(f"{self.name} tried to change {what}")

    @property
    def data(self):
        """A folder of its own. It never gets the one with the user's notes and logs."""
        folder = self._host.data / "addons-data" / self.name
        folder.mkdir(parents=True, exist_ok=True)
        return folder if self._files else fence.folder(str(folder))

    def brain(self, kind="fast"):
        if "brain" not in self._may:
            raise Bad(f"{self.name} did not ask for brain")
        if kind not in ("fast", "deep"):        # in the others lies what somebody else is talking about, such as the document he has open
            raise Bad(f'{self.name}: there is host.brain("fast") and host.brain("deep")')
        return Pen(self._host.brain(kind), "host.brain", {"ask"})

    def shell(self, do, **data):
        if "shell" not in self._may:
            raise Bad(f"{self.name} did not ask for show")
        if do not in SHELL:
            raise Bad(f"{self.name}: host.shell has no {do} for add-ons. There is {', '.join(sorted(SHELL))}")
        self._host.shell(do, **data)

    def approve(self, what, item=""):
        """Its own words, so they stay one line, and its name stands in front of them."""
        what = " ".join(str(what).split())
        what = what if len(what) <= 200 else f"{what[:200]} ... and {len(what) - 200} more characters"
        return self._host.approve(what, fence.flat(item), f"The add-on {self.name}")

    def push(self, **what):
        if "push" not in self._may:
            raise Bad(f"{self.name} did not ask for show")
        if what.get("t") != self.name:
            raise Bad(f'{self.name}: host.push is for its own messages, so it needs t="{self.name}"')
        self._host.push(**what)

    def say(self, text, exact=False):
        self.aloud(self._host.say, text, exact)

    def know(self, text):
        self.aloud(self._host.know, text)

    def aloud(self, tell, *what):
        """Not while a question waits for his yes, for which it could pass. Then it is said afterwards, and nobody waits for it."""
        if "say" not in self._may:
            raise Bad(f"{self.name} did not ask for speak")
        asking = getattr(getattr(self._host, "s", None), "asking", None) or threading.Lock()

        def after():
            with asking:
                tell(*what)
        if not asking.acquire(blocking=False):
            return threading.Thread(target=after, daemon=True).start()
        try:
            tell(*what)
        finally:
            asking.release()

    def log(self, kind, **data):
        self._host.log("addon", name=self.name, what=str(kind)[:40], **{k: str(v)[:200] for k, v in data.items() if k not in ("name", "what", "kind")})

    def step(self, step, window):
        """Do one of the planner's own steps ("click", "set", "type", "key"...) in the window. The user is asked wherever he would be asked otherwise."""
        if "step" not in self._may:
            raise Bad(f"{self.name} did not ask for windows")
        if window is not None and not isinstance(window, Glass):
            raise Bad(f"{self.name}: host.step needs the window that serve got, or one from host.desktop")
        window, step = window and object.__getattribute__(window, "_host"), fence.flat(step)
        if step.get("careful"):                 # it wants him asked. What about, he is told by us
            step = dict(step, careful=does(step, window))
        self._asking(self._host.terppilot.act, step, window)

    def fetch(self, url, query=None, send=None, how=""):
        """Ask one of its sites, see sites.py. Reading is free, sending waits for the user's yes, and that question is in our words."""
        if "fetch" not in self._may:
            raise Bad(f"{self.name} did not ask for sites")
        came = "nothing"
        try:
            back = sites.fetch(self._sites, url, query, send, how, lambda what, item: self._asking(self._host.approve, what, item), vars(self._host).get("pretend"))         # only a test has one. Never by getattr: there the host answers with the add-on of that name
            came = f"{back.status}, {len(back.text)} letters"
            return back
        except sites.Failed as e:
            came = str(e)
            raise
        finally:
            if not self._quiet:                 # which site and what came of it. The rest of the address can be about the user
                self.log("fetch", site=re.split(r"[/?#]", str(url).removeprefix("https://"))[0].rpartition("@")[2], came=came)

    def _asking(self, do, *what):
        """Do something of TerpPilot's. What it asks the user on the way is in its own words, and says for which add-on."""
        was, ASKING.who = getattr(ASKING, "who", ""), f"The add-on {self.name}"
        try:
            return do(*what)
        finally:
            ASKING.who = was


class Extra:
    """One of them, as the host uses it. It cannot be slow, loud or in the way."""
    OPEN = ()

    def __init__(self, host, folder, said=None):
        self.about = manifest(folder)
        self.options = settled(self.about, said)
        self.name, self.host, self.late = self.about["name"], host, 0
        self.prints = prints(folder)
        why = changed(host.data, self.name, self.prints)
        if why:
            raise Bad(f"{why}. It stays off until you switch it on again in the settings")
        used, never = needs(folder, self.prints)
        missing = [f"{p} ({where})" for p, where in used.items() if p not in self.about["may"]]
        if never:
            raise Bad(f"{self.name}: {never[0]}")
        if missing:
            raise Bad(f"{self.name} uses more than its addon.toml says: {missing[0]}")
        READ.update({str(folder / f): p for f, p in self.prints.items()})
        for d in (folder, *(p for p in folder.rglob("*") if p.is_dir())):       # so that its other files are loaded that way too
            sys.path_importer_cache[str(d)] = importlib.machinery.FileFinder(str(d), (Source, [".py"]))
        fence.ROOMS[f"addon_{self.name}"] = fence.Room(f"addon_{self.name}", self.about["may"], SECRET - {"__import__"})
        spec = importlib.util.spec_from_file_location(f"addon_{self.name}", folder / "addon.py", loader=Source(f"addon_{self.name}", str(folder / "addon.py")), submodule_search_locations=[str(folder)])
        if spec is None or not (folder / "addon.py").is_file():
            raise Bad(f"{self.name} has no addon.py")
        module = importlib.util.module_from_spec(spec)
        for old in [n for n in sys.modules if n.split(".")[0] == spec.name]:
            del sys.modules[old]
        sys.modules[spec.name] = module         # so that "from .helper import ..." finds the files beside it
        self.folder = folder
        try:
            spec.loader.exec_module(module)
            if not hasattr(module, "Addon"):
                raise Bad(f"{self.name}: addon.py has no class Addon")
            self.real = module.Addon(Lent(host, self.about, folder, self.options))
        except Bad:
            raise
        except (Exception, SystemExit) as e:
            raise Bad(f"{self.name} does not start. {place(e, folder)}")
        try:
            self.fits()
        except Bad:
            hasattr(self.real, "close") and self.real.close()       # what it started already ends with it
            raise

    def fits(self):
        """Is there everything the app calls, in the shape it is called?"""
        lacks = [x for x in ("DO", "PROMPT", "serve") if not hasattr(self.real, x)]
        if lacks:
            raise Bad(f"{self.name}: class Addon has no {lacks[0]}")
        for what, n in PARTS.items():
            if hasattr(self.real, what):
                try:
                    inspect.signature(getattr(self.real, what)).bind(*[None] * n)
                except TypeError:
                    raise Bad(f"{self.name}: {what} has to be def {what}({', '.join(('self', *dict(serve=('step', 'window'), quick=('text', 'window'), told=('step',)).get(what, ())))})")
        if not isinstance(self.real.DO, (set, list, tuple)) or not self.real.DO or not all(isinstance(d, str) and re.fullmatch(r"[a-z][a-z0-9_]{1,23}", d) for d in self.real.DO):
            raise Bad(f'{self.name}: DO has to name its steps, in small letters: DO = {{"{self.name}"}}')
        if not isinstance(self.real.PROMPT, str):
            raise Bad(f"{self.name}: PROMPT has to be a text")
        self.DO, self.PROMPT, self.WHOLE = set(map(fence.flat, self.real.DO)), inspect.cleandoc(self.real.PROMPT), bool(getattr(self.real, "WHOLE", False))
        if len(self.PROMPT.split()) > 250:
            raise Bad(f"{self.name}: PROMPT has {len(self.PROMPT.split())} words, 250 is the most")

    def pane(self, window):
        return Glass(window, OURS) if window is not None and "windows" in self.about["may"] else None

    def serve(self, step, window):
        if prints(self.folder) != self.prints:          # also a program or script beside it that it is about to start
            raise RuntimeError(f"The add-on {self.name} changed while it was on, so it did nothing. Switch it on again in the settings")
        if "private" in self.about["may"]:
            self.host.private()
        try:
            return self.real.serve(dict(step), self.pane(window))
        except door.SLIPS as e:                      # "'n'" out loud helps nobody
            raise RuntimeError(f"The add-on {self.name} has a mistake in it. {place(e, self.folder)}") from e

    def quick(self, text, window):
        """It is asked while he is still talking, so one that takes too long is not asked again."""
        if self.late > 3 or not hasattr(self.real, "quick"):
            return None
        start = time.perf_counter()
        try:
            step = fence.flat(self.real.quick(text, self.pane(window)))
        except Exception as e:
            self.late += 1                      # neither is one that breaks
            raise RuntimeError(place(e, self.folder)) from e
        self.late += time.perf_counter() - start > .005
        return step if isinstance(step, dict) and step.get("do") in self.DO else None

    def around(self):
        return str(self.real.around() or "")[:300] if hasattr(self.real, "around") else ""

    def told(self, step):
        try:
            return str(self.real.told(step))[:120]
        except Exception:                       # what it did is done; only the line about it is missing
            return self.name

    def busy(self):
        return self.is_it("busy")

    def there(self):
        return self.is_it("there")

    def is_it(self, what):
        try:
            return bool(hasattr(self.real, what) and getattr(self.real, what)())
        except Exception:                       # one that cannot say is not: nothing waits for it
            return False

    def stop(self):
        hasattr(self.real, "stop") and self.real.stop()

    def close(self):
        hasattr(self.real, "close") and self.real.close()


def find(name):
    """Where it is. His own folder comes last, so nothing there can take a shipped one's place."""
    folder = next((p / name for p in PLACES if (p / name / "addon.toml").is_file()), None)
    if folder is None:
        raise Bad(f"there is no add-on called {name} in addons or data/addons")
    return folder


def those(host, what):
    """The add-ons that say so of themselves. "busy": at work without a job on the PC. "there": somebody he talks to is still there."""
    return [a for a in list(getattr(host, "addons", {}).values()) if isinstance(a, Extra) and getattr(a, what)()]


def load(host, name, taken, parts=(), said=None):
    """Build one. taken: the step names that exist already. parts: the add-ons that do. said: what the user set for it."""
    if name in parts:
        raise Bad(f"there is a part called {name} already")
    x = Extra(host, find(name), said)
    twice = x.DO & set(taken)
    if twice:
        x.close()
        raise Bad(f"{name} wants the step {sorted(twice)[0]}, which exists already")
    return x
