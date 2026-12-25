"""The command `terppilot`. Without a word it starts the program, or brings up the one that runs. With one it only passes that on, and is quick about it."""
from __future__ import annotations

import json
import os
import sys

HELP = """terppilot                         start it, or show its window
  --quiet                         start without opening the window
  --no-window                     no window at all: for a server, or over SSH
terppilot talk                    start or end listening: for a key of your own
terppilot hold | release          push to talk, for a key that can tell when it is let go
terppilot stop                    end what it is doing
terppilot do "open Files"         a request. --wait: until it is done, --json: the whole answer
terppilot yes | no                answer the question that is open. Only by hand, in a terminal
terppilot type | settings         the box to type in, the settings
terppilot show PAGE               home, history, routines, memory, private, health ...
terppilot undo | mute | quit
terppilot status [--json]
terppilot doctor [--json]         is everything there that it needs?
terppilot bind                    how to bind a key by hand
terppilot mcp                     tools for other agents. Off until you allow it in the settings
terppilot version"""
PLAIN = ("talk", "hold", "release", "stop", "type", "undo", "mute", "quit")


def say(text: str, bad: bool = False) -> None:
    print(text, file=sys.stderr if bad else sys.stdout, flush=True)


def ask(message: dict, on=None, timeout: float | None = 5) -> dict | None:
    from . import ipc
    try:
        return ipc.call(message, on, timeout)
    except ipc.NotRunning as e:
        say(f"{e} Start it with: terppilot", bad=True)
        return None


def simple(message: dict) -> int:
    a = ask(message)
    if a is None:
        return 2
    if not a["ok"]:
        say(a["error"], bad=True)
    return 0 if a["ok"] else 1


def do(words: list[str]) -> int:
    wait, as_json = "--wait" in words, "--json" in words
    text = " ".join(w for w in words if w not in ("--wait", "--json")).strip()
    if text == "-":
        text = sys.stdin.read(20000).strip()
    if not text:
        say('Say what to do: terppilot do "open Files"', bad=True)
        return 1

    def on(m: dict) -> None:
        if as_json:
            return
        if m.get("event") == "hold":
            say(f"Terp asks: {m['question']}\nAnswer on the screen, or with `terppilot yes` or `terppilot no` in another terminal.", bad=True)
        elif m.get("event") == "waiting":
            say("Waiting for its turn", bad=True)
        elif m.get("event") == "step":
            say(("  " if m.get("ok", True) else "  not done: ") + str(m.get("text")), bad=True)
    try:
        a = ask(dict(cmd="do", text=text, wait=wait or as_json), on, timeout=7200 if wait or as_json else 10)
    except KeyboardInterrupt:                                       # the line is cut, so the program stops the job
        say("Stopped.", bad=True)
        return 1
    if a is None:
        return 2
    if as_json:
        say(json.dumps(a, ensure_ascii=False, indent=1))
    elif not a["ok"] and "outcome" not in a:
        say(a["error"], bad=True)
    elif "outcome" in a:
        say(a["outcome"]["say"])
    return 0 if a["ok"] else 1


def answer(yes: bool) -> int:
    from . import ipc
    try:
        with ipc.Line() as line:
            q = line.ask(dict(cmd="question"))
            if not q["ok"]:
                say(q["error"], bad=True)
                return 1
            say(q["question"])
            if yes and not q["seen"]:                               # nobody should agree to something that was not shown
                if input("Yes, do it? [y/N] ").strip().lower() not in ("y", "yes"):
                    yes = False
            a = line.ask(dict(cmd="yes" if yes else "no", asked=q["asked"]))
    except ipc.NotRunning as e:
        say(str(e), bad=True)
        return 2
    except (EOFError, KeyboardInterrupt):
        return 1
    say(a["error"] if not a["ok"] else "Yes." if yes else "No.", bad=not a["ok"])
    return 0 if a["ok"] else 1


def status(words: list[str]) -> int:
    from . import ipc
    try:
        a = ipc.call(dict(cmd="status"))
    except ipc.NotRunning as e:
        say(json.dumps(dict(ok=False, running=False)) if "--json" in words else str(e))
        return 2
    if "--json" in words:
        say(json.dumps(a, ensure_ascii=False, indent=1))
    else:
        s = a["state"]
        say({"asleep": "Ready", "opening": "One moment", "listening": "Listening", "working": "Working", "holding": f"Waiting for your yes: {s['question']}"}[s["phase"]] + f" (version {a['version']})")
        say(f"Key: {s['shortcut'] or 'none'}" + (f". {s['shortcut_note']}" if s["shortcut_note"] else ""))
        for name, got in a["parts"].items():
            say(f"{name}: {got}")
        for p in a["problems"]:
            say(f"{p['part']} is missing: {p['why']}")
    return 3 if a["state"]["phase"] == "holding" else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    word, more = (argv[0], argv[1:]) if argv and not argv[0].startswith("-") else ("", argv)
    if word in PLAIN and not more:
        return simple(dict(cmd=word))
    if word == "do":
        return do(more)
    if word in ("yes", "no") and not more:
        return answer(word == "yes")
    if word == "status":
        return status(more)
    if word == "settings" and not more:
        return simple(dict(cmd="show", page="settings"))
    if word == "show" and len(more) < 2:
        return simple(dict(cmd="show", page=(more or ["home"])[0]))
    if word == "say" and more:
        return simple(dict(cmd="say", text=" ".join(more)))
    if word == "mcp":
        from .mcp import main as run
        return run()
    if word == "doctor":
        try:
            from .doctor import main as run
        except ImportError:
            say("The check is not part of this copy.", bad=True)
            return 1
        return run(more) or 0
    if word == "bind":
        from . import hotkeys
        where = hotkeys.kind()
        say(hotkeys.advice(where))
        return 0
    if word == "version" or "--version" in argv:
        from . import __version__
        say(__version__)
        return 0
    if word == "help" or {"-h", "--help"} & set(argv):
        say(HELP)
        return 0
    if word not in ("", "start"):
        say(f"I don't know “{word[:40]}”.\n\n{HELP}", bad=True)
        return 1
    return start(more)


def start(words: list[str]) -> int:
    from . import ipc
    fake = words[words.index("--fake-brain") + 1:][:1] if "--fake-brain" in words else []
    unknown = [w for w in words if w not in ("--quiet", "--no-window", "--fake-brain", *fake)]
    if unknown or "--fake-brain" in words and not fake:
        say(f"I don't know “{(unknown or ['--fake-brain without a file'])[0][:40]}”.\n\n{HELP}", bad=True)
        return 1
    if os.geteuid() == 0 and not (fake or os.environ.get("TERPPILOT_HOME")):
        say("Start TerpPilot as yourself, not as root.", bad=True)
        return 1
    window = "--no-window" not in words
    if window and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        say("There is no screen here. Start it in your desktop, or with --no-window.", bad=True)
        return 1
    from .run import run
    try:
        return run(window=window, quiet="--quiet" in words, fake=fake[0] if fake else "")
    except ipc.Taken:
        if window and "--quiet" not in words:
            return simple(dict(cmd="show", page="home"))
        say("TerpPilot runs already.")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        os._exit(1)
