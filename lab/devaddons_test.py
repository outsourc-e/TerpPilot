"""The add-ons for people who write code, as kit/kit.py checks them, and all of them side by side: no sentence may belong to two. On Windows, without a model.

    python lab/devaddons_test.py              all of them, one after the other
    python lab/devaddons_test.py git shell    only these
    python lab/devaddons_test.py together     only whether they get along
"""
from here import ROOT
import subprocess, sys, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
TOP = Path(ROOT).parent if Path(ROOT).name == "src" else Path(ROOT)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DEVELOPERS = "code snippets editor git review codefind build shell pair hub trace ports".split()
picked, bad = sys.argv[1:] or [*DEVELOPERS, "together"], 0


def check(name, ok, seen=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[:6000], flush=True)


def window(app, title, term=None):
    return Fake(app=app, title=title, term=term, rows={}, labels=[], text="", at=dict(pid=1, window_id=1), painted={}, options={}, url="", read=lambda: None)


def together():
    """Every sentence of every one of them, in front of each kind of window. Two may not take the same one: which is first would then be luck."""
    sys.path[:0] = [str(TOP / "kit"), str(TOP / "src")]
    import extras, practice, reflex, terminal
    folders = {n: TOP / "addons" / n for n in DEVELOPERS}
    all_ = {n: extras.Extra(practice.Host(), f) for n, f in folders.items()}
    steps = [d for a in all_.values() for d in a.DO]
    check("each has step names of its own", len(steps) == len(set(steps)), steps)
    said = [(n, t["say"], t.get("do", "")) for n, f in folders.items() for t in tomllib.loads((f / "addon.toml").read_text("utf-8")).get("try", [])]
    said += [("code", x, "code") for x in ("type code if x equals five colon", "camel case user name", "snake case load config")]
    said += [("git", x, "git") for x in ("what did i change", "which branch am i on")] + [("build", x, "build") for x in ("run the tests", "run only the failed ones", "what failed")] + [("trace", x, "trace") for x in ("what went wrong", "where did it crash")]
    said += [("shell", x, "shell") for x in ("git status", "npm run dev", "git push", "npm test")]        # without a terminal in front the two of Git are for the add-on git
    said += [("review", "walk me through my changes", "review"), ("hub", "why did the checks fail", "hub")]
    fronts = {"nothing": None, "an editor": window("Code.exe", "app.py - shop - Visual Studio Code"), "a terminal": window("WindowsTerminal.exe", "PowerShell", terminal.Shown("PS C:\\work\\shop> ")), "a browser": window("chrome.exe", "Inbox - Google Chrome")}
    for front, w in fronts.items():
        for owner, words, do in said:
            takers, owner = [], "git" if words.startswith("git ") and front != "a terminal" else owner
            do = do and owner
            for n, a in all_.items():
                try:
                    step = a.quick(words if a.WHOLE else reflex.plain(words), w)
                except RuntimeError as e:
                    check(f"{n} hears {words!r} with {front} in front", False, e)
                    continue
                if step:
                    takers.append(n)
            check(f"{front}: {words}", len(takers) < 2 and (not takers or do != owner or takers == [owner]), f"{owner} means {do or 'nobody of its own'}, and {', '.join(takers)} took it")
    print(sum(len(a.PROMPT.split()) for a in all_.values()), "words for the planner, if somebody has all of them on")
    for a in all_.values():
        a.close()


for name in picked:
    if name == "together":
        together()
        continue
    r = subprocess.run([sys.executable, str(TOP / "kit" / "kit.py"), "check", name], cwd=TOP, capture_output=True, text=True, encoding="utf-8", errors="replace")
    rows = [x for x in r.stdout.splitlines() if x.startswith("FAIL")]
    if any("its own test" in x for x in rows):          # kit.py tells only the end of it
        own = subprocess.run([sys.executable, *([str(TOP / "lab" / "aside.py")] if "windows" in tomllib.loads((TOP / "addons" / name / "addon.toml").read_text("utf-8"))["may"] else []), str(TOP / "addons" / name / "test.py")],
                             cwd=TOP, capture_output=True, text=True, encoding="utf-8", errors="replace")
        rows += [x for x in own.stdout.splitlines() if x.lstrip().startswith("FAIL")][:40] + own.stderr.splitlines()[-25:]
    check(name, r.returncode == 0)
    if r.returncode:
        print("\n".join("FAIL  " + x.strip() for x in rows or (r.stdout + r.stderr).splitlines()[-25:]))
sys.exit(1 if bad else 0)
