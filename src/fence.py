"""What the Python of an add-on can reach. extras.py uses it twice: when it reads the code, and in what the running code gets.

Python's own modules hold more than their names say: random has os in it, json opens files through codecs, a method knows the object it belongs to.
So one rule holds in both places. A module gives what TerpPilot allows, whatever name it is reached by; anything else in it needs the permission
that it would need when it is imported; and names that lead from a thing to what is behind it are not there.

This stops tricks that are common, careless code and simple hiding. It is no cage. What it knowingly does not catch stands in kit/GUIDE.md.
"""
import builtins
import functools
import importlib
import importlib.util
import os
import re
import sys
from pathlib import Path, PurePath
from types import ModuleType


class Bad(RuntimeError):
    """Refused while the add-on runs, in plain words."""


# From a thing to what is behind it: the object of a method, the globals of a function, the frames of an error, the real host of a lent one.
LEADS = set("""__self__ __func__ __globals__ __closure__ __code__ __dict__ __class__ __base__ __bases__ __mro__ __subclasses__ __builtins__ __getattribute__ __setattr__ __delattr__
    __traceback__ __context__ __cause__ __wrapped__ __loader__ __spec__ __import__ __reduce__ __reduce_ex__ __getstate__ __setstate__ __match_args__ __annotations__ __annotate__
    __objclass__ __defaults__ __kwdefaults__ __thisclass__ __self_class__ __weakref__ mro cell_contents exc_traceback tb_frame tb_next f_globals f_locals f_builtins f_back f_code
    gi_frame gi_code gi_yieldfrom cr_frame cr_code cr_await ag_frame ag_code ag_await _ctypes _host _sites""".split())
# Inside a module that is allowed, these are something else: {module.name: what it needs}. For every module below the same one as well.
GIVES = {f"{top}.{x}": need for top, need, names in (
    ("numpy", "files", "load save savez savez_compressed loadtxt savetxt genfromtxt recfromtxt recfromcsv fromfile tofile dump memmap open_memmap fromregex DataSource"),
    ("logging", "files", "FileHandler handlers"),
    ("urllib", "files", "urlretrieve FileHandler"),
    ("os", "programs", "system popen startfile kill killpg abort _exit fork forkpty posix_spawn posix_spawnp add_dll_directory " + " ".join(f"{a}{b}" for a in ("exec", "spawn") for b in "l le lp lpe v ve vp vpe".split())),
    ("asyncio", "programs", "create_subprocess_exec create_subprocess_shell subprocess"),
    ("webbrowser", "programs", "get register GenericBrowser BackgroundBrowser"),
    ("mcp", "programs", "StdioServerParameters stdio_client stdio"),
    ("PIL", "windows", "ImageGrab")) for x in names.split()}
BARRED = {f"{top}.{x}": why for top, names, why in (
    ("typing", "get_type_hints ForwardRef evaluate_forward_ref", "which runs text as code. For the fields of a class use dataclasses.fields"),
    ("string", "Formatter", "which reaches into things by text. Use an f-string or \"...\".format"),
    ("logging", "basicConfig config disable shutdown", "which changes the log of all of TerpPilot. Use host.log"),
    ("threading", "settrace setprofile settrace_all_threads setprofile_all_threads", "which watches other people's code"),
    ("traceback", "walk_stack walk_tb StackSummary TracebackException", "which looks into other people's code. traceback.format_exc() gives the text of an error"),
    ("locale", "setlocale", "which changes the language of all of TerpPilot")) for x in names.split()}
SUBS = re.compile(r"collections\.abc|json\.(?:decoder|encoder)|html\.(?:parser|entities)|numpy\.(?:random|linalg|fft|ma|polynomial|char|strings|typing|dtypes|exceptions|emath|lib|lib\.stride_tricks|lib\.scimath)(?:\.[a-z]\w*)?")
PATHS = {"posixpath", "ntpath", "genericpath"}         # what os.path is really called


def hidden(name):
    return name in LEADS


def telling(text):
    """A text that is nothing but such a name, or that fetches one in "{0.name}".format: {name} or nothing."""
    plain = [text] if len(text) < 200 and re.fullmatch(r"[\w.]+", text) else re.findall(r"\{(\w*(?:\.\w+|\[[^\]{}]*\])+)", text)
    return next((x for t in plain for x in re.split(r"[.\[\]]+", t) if "_" in x and hidden(x)), "")


# ---- modules ---------------------------------------------------------------------
def module(name, via=""):
    """What it takes to have this module: ("", "") when anybody may, or (permission, ""), or ("never", why)."""
    from extras import PLAIN, WANTS             # they stand there, where people look for them
    top = name.split(".")[0]
    if top in WANTS or top in PATHS:
        return WANTS.get(top, "files"), ""
    if top in PLAIN and (name == top or SUBS.fullmatch(name)):
        return "", ""
    if via in WANTS and top not in sys.stdlib_module_names:        # a package with its own helpers
        return "", ""
    return "never", f"which leads to {name}. Add-ons cannot use that" + (f"; import what you need by its own name" if via else "")


def a_module(x):
    return isinstance(x, ModuleType) and (type(x) is ModuleType or x.__name__ in sys.modules)       # not what kit/elsewhere.py puts in the place of a package that this PC does not have


def judge(inside, name, got=None):
    """The same for one name in a module. inside: that module's name. got: what stands there, where that is known."""
    from extras import PLAIN, WANTS
    top = inside.split(".")[0]
    if (key := f"{top}.{name}") in BARRED:
        return "never", BARRED[key]
    if key in GIVES:
        return GIVES[key], ""
    if hidden(name):
        return "never", "which leads to what is behind it"
    if WANTS.get(top) == "programs":            # with that it can do anything already
        return "", ""
    if a_module(got) and (said := module(got.__name__, top))[0]:
        return said
    if top in PLAIN and name.startswith("_") and not name.startswith("__"):
        return "never", f"an inner part of {top}. Import what you need by its own name"
    return "", ""


def there(name):
    """Is there a file for this module?"""
    spec = importlib.util.find_spec(name)
    return bool(spec and spec.origin)


@functools.lru_cache(4096)
def found(dotted):
    """What stands under such a name, for reading code: only in Python's own modules and numpy, and only as far as anybody may go. Else None."""
    from extras import WANTS
    before, _, name = dotted.rpartition(".")
    if not before:
        if module(dotted)[0] == "never" or WANTS.get(dotted) == "programs" or dotted not in sys.stdlib_module_names | {"numpy"}:
            return None
        try:
            return importlib.import_module(dotted)
        except Exception:                       # not on this PC
            return None
    at = found(before)
    if at is None or hidden(name):
        return None
    got = getattr(at, name, None)
    if got is None and hasattr(at, "__path__") and module(dotted)[0] != "never":
        try:
            got = importlib.import_module(dotted) if there(dotted) else None
        except Exception:
            got = None
    return got


def read(dotted):
    """judge, for a name as it is written in the code: "random._os". Nothing to say about what is no part of a module."""
    before, _, name = dotted.rpartition(".")
    if not before:
        return module(dotted)
    at = found(before)
    if at is not None and not isinstance(at, ModuleType):
        return "", ""
    got, inside = found(dotted), at.__name__ if at is not None else before
    if got is None and at is not None and not hasattr(at, name) and hasattr(at, "__path__") and there(f"{inside}.{name}"):
        said = judge(inside, name)
        return said if said[0] else module(f"{inside}.{name}", inside)
    return judge(inside, name, got)


class Module:
    """A module as an add-on has it. What it puts into it stays with it: TerpPilot and other add-ons go on with the real one."""

    def __init__(self, real, room):
        object.__setattr__(self, "_host", (real, room))

    def __getattr__(self, name):
        real, room = self._host
        if hidden(name):                        # no more than "it has no such name": Python itself looks for some of them
            raise AttributeError(f"add-ons cannot use {name}")
        got = getattr(real, name)
        need, why = judge(real.__name__, name, got)
        if need == "never":
            raise Bad(f"add-ons cannot use {real.__name__}.{name}, {why}")
        if need and not {need, "programs"} & room.may:
            raise Bad(f"{real.__name__}.{name} needs \"{need}\" in addon.toml, under may")
        if a_module(got):
            return room.module(got)
        made = CAREFUL.get(f"{real.__name__}.{name}")
        return made(got, room) if made else got


def getter(real, room):
    def careful(*names, **more):
        for n in names[:1] if real.__name__ == "methodcaller" else names:
            for x in str(n).split("."):
                fair(x)
        return real(*names, **more)
    return careful


def opened(real, room):
    def careful(url, *a, **k):
        if not re.match(r"(?i)https?://|mailto:", str(url)) and "programs" not in room.may:       # to Windows this is "open it with whatever fits", a program as well
            raise Bad("webbrowser opens addresses that begin with https:// or http://. Anything else needs \"programs\" in addon.toml, under may")
        return real(str(url), *a, **k)
    return careful


def asked(real, room):
    def careful(url, *a, **k):
        if re.match(r"(?i)\s*(?:url:)?\s*(?:local_)?file:", str(getattr(url, "full_url", url))) and not {"files", "programs"} & room.may:
            raise Bad("an address that begins with file: is a file, and needs \"files\" in addon.toml, under may")
        return real(url, *a, **k)
    return careful


CAREFUL = {"operator.attrgetter": getter, "operator.methodcaller": getter, "webbrowser.open": opened, "webbrowser.open_new": opened, "webbrowser.open_new_tab": opened, "urllib.request.urlopen": asked}


# ---- what the running code gets ---------------------------------------------------
ROOMS = {}                                      # {name of the add-on's package: Room}


def fair(name):
    name = str.__str__(name) if isinstance(name, str) else name
    if hidden(name):
        raise Bad(f"add-ons cannot use {name}, which leads to what is behind a thing")
    return name


class Room:
    """The builtins and the modules of one add-on, the same ones for all of its files."""

    def __init__(self, package, may, without):
        self.may, self.modules, self.package = set(may), {}, package
        keep = {k: v for k, v in vars(builtins).items() if k not in without and k != "help" and (k != "open" or {"files", "programs"} & self.may)}

        def get(thing, name, *other):
            return getattr(thing, fair(name), *other)

        def has(thing, name):
            return hasattr(thing, fair(name))

        def put(thing, name, value):
            setattr(self.own(thing), fair(name), value)

        def drop(thing, name):
            delattr(self.own(thing), fair(name))
        self.builtins = dict(keep, getattr=get, hasattr=has, setattr=put, delattr=drop, __import__=self.bring)

    def own(self, thing):
        if isinstance(thing, type) and str(thing.__module__).split(".")[0] != self.package:
            raise Bad(f"an add-on tried to change {thing.__name__}, which others use too")
        return thing

    def module(self, real):
        return self.modules.setdefault(real.__name__, Module(real, self))

    def bring(self, name, globals=None, locals=None, fromlist=(), level=0):
        if level:                               # a file of its own
            return builtins.__import__(name, globals, locals, fromlist, level)
        if isinstance(fromlist, list):          # not the add-on: Python itself fetches a part it needs, for strptime for one, and looks it up afterwards
            builtins.__import__(name, globals, locals, fromlist, level)
            return None
        need, why = module(name)
        if need == "never":
            raise Bad(f"add-ons cannot use {name}")
        if need and not {need, "programs"} & self.may:
            raise Bad(f"{name} needs \"{need}\" in addon.toml, under may")
        real = importlib.import_module(name)
        if need == "programs" or name == "__future__":
            return real if fromlist else sys.modules[name.split(".")[0]]
        return self.module(real if fromlist else sys.modules[name.split(".")[0]])


class Shut(type):
    """For classes whose things an add-on holds: through type(x) it could give all of them another inside."""

    def __setattr__(cls, name, value):
        raise Bad(f"an add-on tried to change {cls.__name__}")

    def __delattr__(cls, name):
        raise Bad(f"an add-on tried to change {cls.__name__}")


def flat(x):
    """The same as plain data. A dict or text of a class of its own could be one thing when it is checked and another when it is used."""
    if isinstance(x, dict):
        return {flat(k): flat(v) for k, v in dict.items(x)}
    if isinstance(x, (list, tuple)):
        return [flat(v) for v in list.__iter__(x)] if isinstance(x, list) else tuple(flat(v) for v in tuple.__iter__(x))
    if isinstance(x, bool):
        return x
    return next((plain(x) for kind, plain in ((str, str.__str__), (int, int.__int__), (float, float.__float__)) if isinstance(x, kind)), x)


@functools.lru_cache(64)
def folder(root):
    """A Path that stays in this folder, for an add-on that did not ask for files."""
    real = os.path.realpath(root)
    tops = {os.path.normcase(os.path.abspath(x)) for x in (root, real)}

    def inside(p):
        at = os.path.normcase(os.path.abspath(p))
        if not any(at == t or at.startswith(t.rstrip(os.sep) + os.sep) for t in tops):
            raise Bad("host.data is a folder of its own. What lies outside needs \"files\" in addon.toml, under may")
        return p

    class Folder(type(Path()), metaclass=Shut):
        def __init__(self, *parts):
            super().__init__(*(parts if sys.version_info >= (3, 12) else ()))
            inside(self)

        def __truediv__(self, other):           # up to Python 3.11 a new path does not come by __init__
            return inside(super().__truediv__(other))

        def joinpath(self, *parts):
            return inside(super().joinpath(*parts))

        def with_name(self, name):
            return inside(super().with_name(name))

        @property
        def parent(self):
            return inside(super().parent)

        @property
        def parents(self):
            return PurePath(self).parents

        def relative_to(self, *other, **more):
            return PurePath(self).relative_to(*other, **more)      # only a text then: opened from here it would be another file

        def glob(self, pattern, **more):
            return map(Folder, Path(self).glob(self.down(pattern), **more))

        def rglob(self, pattern, **more):
            return map(Folder, Path(self).rglob(self.down(pattern), **more))

        def down(self, pattern):
            inside(os.path.join(self, pattern))
            return pattern

        def rename(self, to):
            return super().rename(inside(to))

        def replace(self, to):
            return super().replace(inside(to))

        def copy(self, to, **more):
            return super().copy(inside(to), **more)

        def move(self, to):
            return super().move(inside(to))

        def copy_into(self, to, **more):
            return super().copy_into(inside(to), **more)

        def move_into(self, to):
            return super().move_into(inside(to))

        def symlink_to(self, *a, **k):
            raise Bad("a link to somewhere else needs \"files\" in addon.toml, under may")
        hardlink_to = link_to = symlink_to
    return Folder(root)
