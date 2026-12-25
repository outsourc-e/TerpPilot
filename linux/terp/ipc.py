"""How `terppilot talk` and the like reach the program that runs: a socket in the user's own runtime folder, one JSON object on each line.

Only the same user gets in: the folder is 0700, the socket 0600, and the kernel says who is calling. A yes has rules of its own, see `by_hand`."""
from __future__ import annotations

import fcntl
import json
import os
import re
import socket
import stat
import struct
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

from . import core

MOST = 256 * 1024                       # the longest line that is read
GUESTS = 32                             # connections at once


class NotRunning(Exception):
    """TerpPilot does not run, or does not answer."""


class Taken(Exception):
    """It runs already."""


def path() -> Path:
    return core.runtime() / "terppilot.sock"


# ---- who is calling ----

@dataclass
class Peer:
    pid: int = 0
    uid: int = -1

    def by_hand(self) -> bool:
        """Did somebody type this in a terminal? A yes needs that. It keeps out key bindings, scripts and the commands that a coding agent runs, which have no terminal
        of their own. It is no wall against a hostile program of the same user: that one can press the keys itself."""
        return by_hand(self.pid)


AGENTS = re.compile(r"claude|codex|gemini|agy|aider|goose|opencode|cursor-agent|copilot|qwen|crush|amp", re.I)


def _stat(pid: int) -> list[str]:
    """What /proc says about a process: state, parent, group, session, terminal, the group in front there."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(errors="replace").rpartition(")")[2].split()
    except OSError:
        return []


def _args(pid: int) -> list[str]:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
    except OSError:
        return []


def agent(args: list[str]) -> bool:
    """Is that the command line of a coding agent, or of an MCP server?"""
    return any(AGENTS.fullmatch(re.sub(r"\.(js|mjs|py|exe)$", "", os.path.basename(a))) for a in args[:3]) or "mcp" in args[1:5]


def by_hand(pid: int) -> bool:
    s = _stat(pid)
    if len(s) < 6 or s[4] == "0" or s[2] != s[5]:                       # no terminal, or not the program in front in it
        return False
    try:
        if not stat.S_ISCHR(os.stat(f"/proc/{pid}/fd/0").st_mode) or not re.match(r"/dev/(pts/|tty)", os.readlink(f"/proc/{pid}/fd/0")):
            return False
    except OSError:
        return False
    for _ in range(40):                                                 # nor may an agent or TerpPilot's own MCP server stand behind it
        up = _stat(pid)
        pid = int(up[1]) if len(up) > 1 else 0
        if pid <= 1:
            return True
        if agent(_args(pid)):
            return False
    return False


# ---- the side that runs ----

class Server:
    """`handle(message, peer, tell)` gives the answer. It runs on a thread for each caller, so it may wait. `tell(dict)` sends something before the answer and gives
    False once the caller is gone."""

    def __init__(self, handle: Callable[[dict, Peer, Callable[[dict], bool]], dict], at: Path | None = None):
        self.handle, self.at = handle, at or path()
        self.at.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        where = os.lstat(self.at.parent)
        if where.st_uid != os.getuid() or stat.S_IMODE(where.st_mode) & 0o022:
            raise OSError(f"{self.at.parent} is open to others, so it is no place for a socket")
        self.lock = os.open(self.at.with_suffix(".lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # gone with the process, however that ends
        except OSError:
            os.close(self.lock)
            raise Taken("TerpPilot runs already") from None
        self.at.unlink(missing_ok=True)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        old = os.umask(0o177)
        try:
            self.sock.bind(str(self.at))
        finally:
            os.umask(old)
        os.chmod(self.at, 0o600)
        self.sock.listen(16)
        self.room, self.open = threading.Semaphore(GUESTS), True
        threading.Thread(target=self._listen, name="ipc", daemon=True).start()

    def _listen(self) -> None:
        while self.open:
            try:
                c, _ = self.sock.accept()
            except OSError:
                if not self.open:
                    return
                time.sleep(.1)
                continue
            if not self.room.acquire(blocking=False):
                c.close()
                continue
            threading.Thread(target=self._guest, args=(c,), name="ipc-guest", daemon=True).start()

    def _guest(self, c: socket.socket) -> None:
        try:
            pid, uid, _ = struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != os.getuid():
                return
            peer, busy = Peer(pid, uid), threading.Lock()

            def tell(m: dict) -> bool:
                try:
                    with busy:
                        c.sendall(json.dumps(m, ensure_ascii=False, default=str).encode() + b"\n")
                    return True
                except OSError:
                    return False
            for line in lines(c, 600):
                try:
                    m = json.loads(line)
                    if not isinstance(m, dict) or not isinstance(m.get("cmd"), str):
                        raise ValueError
                except (ValueError, RecursionError):
                    tell(dict(ok=False, error="That is no command I know."))
                    continue
                try:
                    answer = self.handle(m, peer, tell)
                except Exception as e:                      # one bad call never ends the program
                    answer = dict(ok=False, error=f"Something went wrong inside TerpPilot ({type(e).__name__}).")
                if not tell(answer):
                    return
        except (OSError, ValueError):
            pass
        finally:
            c.close()
            self.room.release()

    def close(self) -> None:
        if not self.open:
            return
        self.open = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
        self.at.unlink(missing_ok=True)
        os.close(self.lock)


def lines(c: socket.socket, timeout: float | None) -> Iterator[bytes]:
    c.settimeout(timeout)
    kept = b""
    while True:
        at = kept.find(b"\n")
        if at >= 0:
            line, kept = kept[:at], kept[at + 1:]
            if line.strip():
                yield line
            continue
        if len(kept) > MOST:
            raise ValueError("too long")
        more = c.recv(65536)
        if not more:
            return
        kept += more


# ---- the side that calls ----

@dataclass
class Line:
    """An open line to the program that runs."""
    at: Path = field(default_factory=path)

    def __post_init__(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        self.sock.settimeout(3)
        try:
            self.sock.connect(str(self.at))
        except OSError:
            self.sock.close()
            raise NotRunning("TerpPilot is not running.") from None

    def ask(self, message: dict, on: Callable[[dict], None] | None = None, timeout: float | None = 5) -> dict:
        """Sends one message and gives the answer to it. `on` gets what comes before that."""
        try:
            self.sock.settimeout(5)
            self.sock.sendall(json.dumps(message, ensure_ascii=False).encode() + b"\n")
            for line in lines(self.sock, timeout):
                m = json.loads(line)
                if "ok" in m and "event" not in m:
                    return m
                if on:
                    on(m)
        except (OSError, ValueError):
            pass
        raise NotRunning("TerpPilot did not answer.")

    def close(self) -> None:
        try:
            self.sock.shutdown(socket.SHUT_RDWR)                    # wakes whoever waits for an answer on it
        except OSError:
            pass
        self.sock.close()

    def __enter__(self) -> "Line":
        return self

    def __exit__(self, *_) -> None:
        self.close()


def call(message: dict, on: Callable[[dict], None] | None = None, timeout: float | None = 5) -> dict:
    with Line() as l:
        return l.ask(message, on, timeout)


def running() -> bool:
    try:
        return call(dict(cmd="ping"), timeout=2).get("ok", False)
    except NotRunning:
        return False
