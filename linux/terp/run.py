"""The program itself: one of it at a time, the socket, and the window if there is one."""
from __future__ import annotations

import logging
import os
import signal
import sys
import threading
import time
from typing import Any, Callable

from . import __version__, ipc
from .app import Assistant, sentence
from .core import Outcome

log = logging.getLogger("terp")
OFF = "Other programs may not use this PC through TerpPilot. The user can allow it in the settings: Let other agents use this PC."
SHOWN = ("phase", "question", "asked", "source", "open", "muted", "quiet", "speaking", "dictating", "failed", "busy", "mood", "since", "shortcut", "shortcut_note", "voice", "voice_note", "ready", "locked")


class Desk:
    """What comes in over the socket. It never hands out what the user said, noted or wrote."""

    def __init__(self, app: Assistant, window: Callable[[], bool] = lambda: False):
        self.app, self.window, self.seen = app, window, 0.0

    def allowed(self, peer: ipc.Peer) -> bool:
        """May it start something? The user at a terminal may, and other programs if the user said so."""
        return bool(self.app.settings.get("agents")) or peer.by_hand()

    def handle(self, m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict:
        cmd, a = m["cmd"], self.app
        if cmd == "ping":
            return dict(ok=True)
        if m.get("agent") and not a.settings.get("agents"):
            return dict(ok=False, error=OFF)
        if cmd == "status":
            s = a.state()
            if m.get("agent"):
                return dict(ok=True, version=__version__, state=dict(phase=s["phase"], busy=s["busy"]))
            return dict(ok=True, version=__version__, pid=os.getpid(), state={k: s[k] for k in SHOWN}, parts=dict(a.parts.told(), window="yes" if self.window() else "no"),
                        took=a.parts.took, problems=[dict(part=p, why=sentence(w)) for p, w in list(a.parts.problems.items())])
        if cmd == "talk":
            a.toggle()
        elif cmd == "hold":
            a.key(True)
        elif cmd == "release":
            a.key(False)
        elif cmd == "stop":
            a.stop()
        elif cmd == "mute":
            a.mute()
        elif cmd == "quit":
            a.quit()
        elif cmd == "type":
            if not self.window():
                return dict(ok=False, error='There is no window to type in. Use: terppilot do "..."')
            a.show("type")
        elif cmd == "show":
            if not self.window():
                return dict(ok=False, error="There is no window.")
            a.show(str(m.get("page") or "home")[:20])
        elif cmd in ("do", "say", "undo"):
            return self.do(m, peer, tell)
        elif cmd in ("question", "yes", "no"):
            return self.answer(cmd, m, peer)
        else:
            return dict(ok=False, error="That is no command I know.")
        return dict(ok=True)

    def answer(self, cmd: str, m: dict, peer: ipc.Peer) -> dict:
        s = self.app.state()
        if s["phase"] != "holding":
            return dict(ok=False, error="There is no question open.")
        if not peer.by_hand():                              # not even with `agents` on: only the user says yes
            return dict(ok=False, error="Only you can answer that: by voice, with a click, or in a terminal of your own.")
        if cmd == "question":
            seen = self.window() or self.seen == s["asked"]
            self.seen = s["asked"]
            return dict(ok=True, question=s["question"], asked=s["asked"], seen=seen)
        if m.get("asked") != s["asked"]:
            return dict(ok=False, error="Another question has taken its place. Look at it first.")
        if cmd == "yes" and time.time() - s["asked"] < .6:
            return dict(ok=False, error="That question came up just now. Look at it first.")
        self.app.answer(cmd == "yes", s["asked"])
        return dict(ok=True)

    def do(self, m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict:
        if not self.allowed(peer):
            return dict(ok=False, error=OFF)
        text = "undo that" if m["cmd"] == "undo" else str(m.get("text") or "").strip()
        if not text:
            return dict(ok=False, error="There is nothing to do in that.")
        # "stop" is always understood. A yes is not: while a question is open, this waits its turn like anything else.
        from . import words
        hand = not m.get("agent") and peer.by_hand()
        if words.is_stop(text) and hand:
            self.app.stop()
            return dict(ok=True)
        v = words.verdict(text)                             # "undo that" is a no only where there is a question
        if v == "yes" or v and self.app.state()["phase"] == "holding":
            return dict(ok=False, error="An answer does not go this way. Say it, click it, or use `terppilot yes` in a terminal.")
        if not m.get("wait") and self.app.state()["phase"] == "holding":
            return dict(ok=False, error="TerpPilot waits for a yes or a no first.")
        source = "you" if hand else (str(m.get("source") or "")[:30] or "a script")
        over, got = threading.Event(), []

        def told(what: str, more: dict) -> None:
            tell(dict(event=what, **more))

        def done(o: Outcome) -> None:
            got.append(o)
            over.set()
        n = self.app.request(text, source=source, told=told if m.get("wait") else None, done=done if m.get("wait") else None)
        if not m.get("wait"):
            return dict(ok=True)
        while not over.wait(1):
            if not tell(dict(event="still")):               # whoever asked is gone
                self.app.cancel(n)
                over.wait(5)
                break
        o = got[0] if got else Outcome("stopped", "Stopped")
        return dict(ok=o.status in ("done", "answer"), outcome=dict(status=o.status, say=o.say, steps=o.steps, ms=o.ms, used_model=o.used_model))


def run(window: bool = True, quiet: bool = False, fake: str = "") -> int:
    from .wiring import Parts
    face: Any = None
    # The socket comes first: whoever finds it taken ends here, before anything has been touched.
    box: dict[str, Desk] = {}
    ready = threading.Event()

    def handle(m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict:
        if not ready.wait(10):
            return dict(ok=False, error="TerpPilot is still starting.")
        return box["desk"].handle(m, peer, tell)
    try:
        server = ipc.Server(handle)
    except OSError as e:
        print(sentence(str(e)), file=sys.stderr)
        return 1
    app = Assistant(Parts(fake=fake))
    box["desk"] = Desk(app, lambda: face is not None and face.up)
    log.info("start %s window=%s", __version__, window)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, lambda *_: app.quit())
    app.start()
    ready.set()
    try:
        if window:
            try:
                from .face import Face
                face = Face(app, quiet)
            except Exception as e:                          # no GTK, no display: the voice and the command line still work
                from .app import trace
                app.parts.problems["window"] = f"it did not start ({type(e).__name__})"
                log.error("window: %s", trace(e))
                print("There is no window: " + sentence(str(e)) + " TerpPilot goes on without it.", file=sys.stderr)
            if face:
                face.run()                                  # until quit
        while not app.over.wait(.5):                        # short waits, so that signals are heard
            pass
    finally:
        server.close()
        end = threading.Timer(8, lambda: os._exit(0))       # nothing may keep a closed program alive
        end.daemon = True
        end.start()
        app.close()
        log.info("end")
    return 0
