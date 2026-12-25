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
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[:1500], flush=True)


def window(app, title, term=None):
    return Fake(app=app, title=title, term=term, rows={}, labels=[], text="", at=dict(pid=1, window_id=1), painted={}, options={}, url="", read=lambda: None)


def together():
    """Every sentence of every one of them, in front of each kind of window. Two may not take the same one: which is first would then be luck."""
    sys.path[:0] = [str(TOP / "kit"), str(TOP / "src")]
    import extras, practice, reflex
    folders = {n: TOP / "addons" / n for n in DEVELOPERS}
    all_ = {n: extras.Extra(practice.Host(), f) for n, f in folders.items()}
    steps = [d for a in all_.values() for d in a.DO]
    check("each has step names of its own", len(steps) == len(set(steps)), steps)
    said = [(n, t["say"], t.get("do", "")) for n, f in folders.items() for t in tomllib.loads((f / "addon.toml").read_text("utf-8")).get("try", [])]
    fronts = {"nothing": None, "an editor": window("Code.exe", "app.py - shop - Visual Studio Code"), "a browser": window("chrome.exe", "Inbox - Google Chrome")}
    for front, w in fronts.items():
        for owner, words, do in said:
            takers = []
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
    check(name, r.returncode == 0, "\n".join(rows or (r.stdout + r.stderr).splitlines()[-25:]) + "\n" + r.stdout[-1200:] if r.returncode else "")
sys.exit(1 if bad else 0)
