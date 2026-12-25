"""Asks git about one repository without letting that repository start anything.

A repository can bring settings of its own, and git runs programs that stand in them: also for a plain "git status". So here:

    core.fsmonitor, hooks              switched off. Settings handed in with a call count for more than the repository's own
    filters (clean, process)           have names nobody knows before, so the settings are read first and every filter found is made empty
    gpg.program                        log never checks signatures
    a missing object git would fetch   no way to reach a server is allowed, also not "ext::" or a folder on this PC
    submodules                         left out: git would start itself in there, with their settings
    pager, diff programs, textconv     no pager, and nothing here shows a diff
    the index                          never written (optional locks off), so no hook about that either
    core.worktree, settings elsewhere  the folder itself is what is looked at. Settings that lead to other files or to the network are not read at all

Git's own check of who owns the folder (safe.directory) stays on, and nothing here adds an exception to it.
"""
import os
import re
import subprocess
import threading
import time
import unicodedata

WINDOWS = os.name == "nt"
OLDEST = (2, 35, 2)                             # before that, git does not check the owner everywhere
SECONDS, MOST, DRIVERS = 15, 4_000_000, 20_000  # for one call: how long, how many letters back, how many letters of settings to switch off
ADDRESS = {"url", "pushurl", "insteadof", "pushinsteadof"}      # a server's name may stand there: nothing here goes to it
INSIDE = ("", "config", "config.worktree", "commondir", "HEAD", "index", "info", "refs", "packed-refs", "objects", "objects/info", "objects/pack", "objects/info/alternates")


class Cannot(RuntimeError):
    """Why this repository was not looked at, in words for the user."""


def clean(text, n=70):
    """Somebody else's text on one line: no control letters, nothing that turns the writing around, not long."""
    text = " ".join("".join(" " if unicodedata.category(x)[0] == "C" or x in "\u2028\u2029" else "'" if x == '"' else x for x in text[:4000]).split())
    return text if len(text) <= n else text[:n - 1] + "…"


def network(path):
    """Is it on another PC? Only looking at such a path already greets that PC."""
    path = path.replace("/", "\\")
    return path[:8].casefold() == "\\\\?\\unc\\" or path[:2] == "\\\\" and path[:4] not in ("\\\\?\\", "\\\\.\\")


def find():
    """Where git is. Only from the PATH's full folders, never from the folder we happen to be in."""
    name = "git.exe" if WINDOWS else "git"
    places = [p.strip('"') for p in os.environ.get("PATH", "").split(os.pathsep)]
    if WINDOWS:
        places += [os.path.join(os.environ.get(k) or "C:\\Program Files", *more) for k, more in (("ProgramFiles", ("Git", "cmd")), ("LOCALAPPDATA", ("Programs", "Git", "cmd")))]
    return next((os.path.join(p, name) for p in places if os.path.isabs(p) and not network(p) and os.path.isfile(os.path.join(p, name))), None)


def small(path, most=1_000_000):
    """What is in a file of git's, or nothing when there is none."""
    if not os.path.lexists(path):
        return ""
    if not os.path.isfile(path):                # a pipe would never end
        raise Cannot("its .git folder is damaged")
    with open(path, "rb") as f:
        data = f.read(most + 1)
    if len(data) > most:
        raise Cannot("its settings are too long")
    return data.decode("utf-8", "replace")


def guard(folder):
    """Reads what git would follow, before git does. Raises when it leads to the network or to settings that lie elsewhere."""
    away = Cannot("it leads to another PC, and I stay on this one")

    def link(path):
        try:
            return os.readlink(path)
        except (OSError, ValueError):
            return ""                           # it is none
    at = os.path.join(folder, ".git")
    if network(link(at)):
        raise away
    if os.path.isfile(at):                      # a worktree or a submodule: the way to the real one stands in it
        to = small(at, 10_000).removeprefix("gitdir:").strip()
        if network(to):
            raise away
        at = os.path.join(folder, to)
    common = small(os.path.join(at, "commondir"), 10_000).strip()
    if network(common):
        raise away
    for base in {at, os.path.join(at, common)}:
        if any(network(link(os.path.join(base, x))) for x in INSIDE):
            raise away
        if any(network(x.strip(' \t"')) for x in small(os.path.join(base, "objects/info/alternates")).splitlines()):
            raise away
        for name in ("config", "config.worktree"):
            text = re.sub(r'\\\r?\n|"', "", small(os.path.join(base, name)))
            if re.search(r"\[\s*include", text, re.I):
                raise Cannot("its settings lead to other files, and I do not follow those")
            if any(m[1].casefold() not in ADDRESS for m in re.finditer(r"([\w-]+)[ \t]*=[ \t]*[\\/]{2}", text)):
                raise away


class Git:
    def __init__(self, data):
        self.data, self.halt, self.exe, self.old = str(data), threading.Event(), None, False

    def ready(self):
        """Raises when there is no git to work with."""
        self.exe = self.exe if self.exe and os.path.isfile(self.exe) else None
        if self.exe is None:
            self.exe = find()
            if self.exe is None:
                raise RuntimeError("Git is not installed on this PC, so I cannot look at repositories")
            m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", self.run(["--version"], {})[1])
            self.old = not m or tuple(int(x or 0) for x in m.groups()) < OLDEST
        if self.old:
            self.exe = None                     # looked at again next time: they may have updated it
            raise RuntimeError("The Git on this PC is too old to look at repositories safely. Please update it")

    def around(self, folder, more):
        """What git gets to know. Nothing it was told by whoever started TerpPilot, and our settings over the repository's."""
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env |= dict(LC_ALL="C", LANGUAGE="C", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="", SSH_ASKPASS="", GIT_PAGER="cat",
                    GIT_ALLOW_PROTOCOL="none", GIT_NO_LAZY_FETCH="1", GIT_CEILING_DIRECTORIES=os.path.dirname(folder) if folder else "")
        ours = {"core.fsmonitor": "false", "core.hooksPath": os.path.join(self.data, "no-hooks"), "log.showSignature": "false", "status.submoduleSummary": "false",
                "credential.helper": "", "protocol.allow": "never"} | more
        env["GIT_CONFIG_COUNT"] = str(len(ours))
        for n, (key, value) in enumerate(ours.items()):
            env[f"GIT_CONFIG_KEY_{n}"], env[f"GIT_CONFIG_VALUE_{n}"] = key, value
        return env

    def run(self, words, more, folder=""):
        """One call. Gives (did it work, what it wrote, was that cut off)."""
        call = [self.exe, "--no-pager", "--no-optional-locks"] + (["-C", folder, "--work-tree", folder] if folder else []) + words
        try:
            p = subprocess.Popen(call, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.data, env=self.around(folder, more),
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), start_new_session=not WINDOWS)
        except (OSError, ValueError):
            raise Cannot("git did not start")
        out, err = bytearray(), bytearray()

        def read(pipe, to, most):
            while len(to) <= most and (part := pipe.read1(65536)):
                to += part
        threads = [threading.Thread(target=read, args=x, daemon=True) for x in ((p.stdout, out, MOST), (p.stderr, err, 20_000))]
        [t.start() for t in threads]
        end = time.monotonic() + SECONDS
        try:
            while p.poll() is None or any(t.is_alive() for t in threads):
                next((t for t in threads if t.is_alive()), threads[0]).join(.02)
                if self.halt.is_set():
                    raise Cannot("you said stop")
                if len(out) > MOST or len(err) > 20_000:
                    break
                if time.monotonic() > end:
                    raise Cannot(f"git took longer than {SECONDS} seconds")
        finally:
            if p.poll() is None:
                self.kill(p)
        if len(out) > MOST:
            return True, out[:MOST].decode("utf-8", "replace"), True
        good = p.returncode == 0
        return good, (out if good else err).decode("utf-8", "replace"), False

    def kill(self, p):
        """With everything it started: git.exe on the PATH is only a small one that starts the real one."""
        try:
            if WINDOWS:
                subprocess.run([os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "taskkill.exe"), "/F", "/T", "/PID", str(p.pid)], timeout=5,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                os.killpg(p.pid, 9)
        except (OSError, subprocess.SubprocessError):
            pass
        p.kill()

    def ask(self, folder, words, more):
        ok, text, cut = self.run(words, more, folder)
        if not ok:
            if "dubious ownership" in text:
                raise Cannot("its folder belongs to somebody else, so Git does not trust it")
            if "not a git repository" in text:
                raise Cannot("its .git folder is damaged")
            line = next((x for x in text.splitlines() if x.startswith(("fatal:", "error:"))), "")
            raise Cannot(f"git says {clean(line.split(':', 1)[1], 100)}" if line else "git gave no answer")
        return text, cut

    def settings(self, folder):
        """What has to be switched off in this one, and the user's own address for its commits."""
        text, cut = self.ask(folder, ["config", "--list", "-z"], {})
        off, email = {}, ""
        for x in text.split("\0"):
            key, _, value = x.partition("\n")
            low = key.casefold()
            if low == "user.email":
                email = value
            if low.startswith("filter.") and low.count(".") > 1:
                name = key[:key.rindex(".")]
                off |= {name + ".clean": "", name + ".smudge": "", name + ".process": "", name + ".required": "false"}
            if low.startswith("hook.") and low.count(".") > 1:              # newer gits have hooks in the settings as well
                off[key[:key.rindex(".")] + ".enabled"] = "false"
        if cut or sum(map(len, off)) > DRIVERS or any("\ufffd" in k for k in off):       # one that is not switched off could run
            raise Cannot("its settings are too odd to look at it safely")
        return off, email

    def state(self, folder):
        """Branch, what is changed, and how far it is from its server's branch as of the last contact."""
        guard(folder)
        off, email = self.settings(folder)
        text, cut = self.ask(folder, ["status", "--porcelain=v2", "-z", "--branch", "--show-stash", "--ahead-behind", "--untracked-files=normal", "--ignore-submodules=all"], off)
        s = dict(folder=folder, off=off, email=email, cut=cut, files=[], branch="", first=False, upstream="", ahead=0, behind=0, stash=0, submodules=os.path.lexists(os.path.join(folder, ".gitmodules")))
        parts = iter(text.split("\0")[:-1])     # the last one is empty, or cut off half way
        for x in parts:
            kind, _, rest = x.partition(" ")
            if kind == "#":
                what, _, value = rest.partition(" ")
                if what == "branch.head":
                    s["branch"] = "" if value == "(detached)" else value
                elif what == "branch.oid":
                    s["first"], s["at"] = value == "(initial)", value[:7]
                elif what == "branch.upstream":
                    s["upstream"] = value
                elif what == "branch.ab":
                    s["ahead"], s["behind"] = (abs(int(n)) for n in value.split())
                elif what == "stash":
                    s["stash"] = int(value)
            elif kind == "?":
                s["files"].append(("new", rest))
            elif kind in ("1", "2", "u"):
                xy, path = rest[:2], rest.split(" ", {"1": 7, "2": 8, "u": 9}[kind])[-1]
                if kind == "2":
                    next(parts, "")             # what it was called before
                s["files"].append(("in conflict" if kind == "u" else "deleted" if "D" in xy else "new" if "A" in xy else "renamed" if "R" in xy else "changed", path))
        if s["first"] and s["branch"] == "(null)":              # what git writes when HEAD names no branch at all
            raise Cannot("its .git folder is damaged")
        s["filtered"] = self.filtered(folder, off, [p for how, p in s["files"] if how == "changed"][:100])
        return s

    def filtered(self, folder, off, paths):
        """How many of them only a filter such as Git LFS could compare. They may look changed and not be."""
        names = {k[7:-6] for k in off if k.startswith("filter.") and k.endswith(".clean")}
        if not names or not paths:
            return 0
        got = self.ask(folder, ["check-attr", "-z", "filter", "--", *paths], off)[0].split("\0")
        return sum(x in names for x in got[2::3])

    def commits(self, s, *which):
        """The newest that fit: [(when, branch, first line)], and whether there are more. which: more words for git log."""
        starts = ["--branches"] + ["HEAD"] * (not s["branch"] and not s["first"])
        text, cut = self.ask(s["folder"], ["log", "-z", "-n", "201", "--no-show-signature", "--no-ext-diff", "--no-textconv", "--no-patch", "--no-color", "--no-decorate", "--no-mailmap", "--encoding=UTF-8",
                                           "--format=%ct%x09%S%x09%s", *starts, *which, "--"], s["off"])
        rows = [x.split("\t", 2) for x in text.split("\0") if x.count("\t") >= 2]
        return [(int(at), ref.removeprefix("refs/heads/"), line) for at, ref, line in rows[:200]], cut or len(rows) > 200

    def remotes(self, s):
        return bool(self.ask(s["folder"], ["for-each-ref", "--count=1", "--format=x", "refs/remotes"], s["off"])[0].strip())
