"""Make an add-on and check it.

    python kit/kit.py new NAME                 a small working add-on in data/addons/NAME, to change into yours
    python kit/kit.py new NAME --like clips    the same, from one of kit/examples. "new clips" takes the example as it is
    python kit/kit.py try NAME flip a coin     what it does with that sentence, and everything it asks TerpPilot for
    python kit/kit.py try NAME sides=6 n=2     the same with a step, as the planner would write it
    python kit/kit.py check NAME               everything that needs no model
    python kit/kit.py check NAME --live        and the real planner on the sentences in its addon.toml. Counts towards your plan
    python kit/kit.py check NAME --live --reps 3
    python kit/kit.py check all                every add-on there is, one after the other

The last lines are the score card that belongs in the pull request. Ends with 0 only when everything holds.
All of it works on a Mac or Linux PC too. Only the test of an add-on with "windows" or "programs" is left for a Windows PC, and the score card says so.
"""
import argparse
import ast
import importlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")
import elsewhere                                                # noqa: F401  before all of TerpPilot: on a Mac or Linux it stands in for Windows
import page                                                     # noqa: F401  first: it decides how COM runs in this program
import extras
import host as hosts
import pilot
import parts
import practice
import reflex

EXAMPLES, OWN = ROOT / "kit" / "examples", extras.PLACES
extras.PLACES += (EXAMPLES,)                                    # only here: TerpPilot itself never looks among the examples

# Things people say all day that belong to somebody else. An add-on that takes one of them is in the way.
ORDINARY = """open youtube|scroll down|go back|close this tab|what time is it|turn the volume down to thirty|pause it|click the subscribe button|what does this page say|post this for me
search for lofi hip hop|play the second one|set a timer for ten minutes|undo that|stop|yes|no leave it|full screen|open my downloads|copy that|read this out loud|explain this chart|what is on my screen
send that to sam|delete the second row|remember that my dog is called biscuit|open notepad and write hello|take a screenshot|switch to discord|make it a little bigger|thanks|never mind
next song|pause the music|turn it up|mute discord|paste that|what did i copy|start recording|dark mode|read this page to me|what are my agents doing|cancel the timer|how much battery is left
what does he say in this video|cut the first ten seconds|show me how to do that|draw me a diagram of that|when i say stream mode open obs|bring everything back|like this post|go home""".replace("\n", "|").split("|")


def new(name, like=""):
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
        better = re.sub(r"\W+", "_", name.casefold()).strip("_0123456789")[:24]
        sys.exit("The name has to be one word in small letters" + (f", such as {better}" if re.fullmatch(r"[a-z][a-z0-9_]{1,23}", better) else "") + ".")
    if any((p / name).exists() for p in OWN):
        sys.exit(f"There is an add-on called {name} already.")
    if name in hosts.ADDONS or name == "all":
        sys.exit(f"TerpPilot has a part called {name} of its own. Take another name.")
    ready = sorted(p.parent.name for p in EXAMPLES.glob("*/addon.toml"))
    like = like or (name if name in ready else "")
    if like and like not in ready:
        sys.exit(f"There is no example called {like}. There are {', '.join(ready)}.")
    to, old = OWN[-1] / name, like or "dice"
    shutil.copytree(EXAMPLES / like if like else ROOT / "kit" / "template", to, ignore=shutil.ignore_patterns("__pycache__"))
    for p in to.rglob("*.*"):
        p.write_text(p.read_text("utf-8").replace(f'"{old}"', f'"{name}"'), "utf-8", newline="\n")
    print(f"{to}\n" + (f"\n    python kit/kit.py check {name}      is all well?\n" if name == like else f"""
It works already. Change addon.toml, test.py and addon.py into yours; kit/GUIDE.md says how.

    python kit/kit.py try {name} words to say      what it does with a sentence
    python kit/kit.py check {name}                 is all well?
"""))


def attempt(name, words):
    """Run it once by hand. It really does what it does; only TerpPilot around it is pretend, and that says no to every question."""
    a, host = practice.load(extras.find(name))
    host.pretend = None                         # sites are really asked. Nothing is sent, for that needs a yes
    if all(re.match(r"\w+=", x) for x in words):
        step = dict(x.split("=", 1) for x in words)
        for k, v in step.items():
            try:
                step[k] = json.loads(v)
            except ValueError:
                pass                            # plain words
        if "do" not in step and len(a.DO) > 1:
            sys.exit(f"Say which step: do={' or do='.join(sorted(a.DO))}")
        step.setdefault("do", *a.DO)
        if step["do"] not in a.DO:
            sys.exit(f"{step['do']} is not one of its steps. It has {', '.join(sorted(a.DO))}")
    else:
        host.said = " ".join(words)
        step = a.quick(host.said if a.WHOLE else reflex.plain(host.said), None)
        if step is None:
            print(f"quick leaves it alone, so the planner decides. Hand in the step it should choose, such as: python kit/kit.py try {name} do={sorted(a.DO)[0]} ...")
            return True
    print("step       ", json.dumps(step, ensure_ascii=False))
    t, good = time.perf_counter(), True
    try:
        back = a.serve(step, None)
        print("told       ", back if isinstance(back, str) else "(nothing)" if back is None else f"(nothing: it gave back a {type(back).__name__}, and only a text is told)")
    except Exception as e:
        good = print("went wrong ", e)
    print("the bar    ", a.told(step))
    print("took       ", f"{1000 * (time.perf_counter() - t):.0f} ms")
    for what, seen in (("asked       (answered no here)", host.asked), ("said aloud ", host.aloud), ("told voice ", host.known), ("showed     ", host.shown), ("pressed     (not done here)", host.steps), ("asked model (nothing answers here)", host.minds), ("fetched    ", [f"{x['site']}: {x['came']}" for x in host.logged if x.get("what") == "fetch"])):
        for x in seen:
            print(what, x)
    if a.around():
        print("planner sees", a.around())
    return good is True


def taken():
    """Every step name that exists without it."""
    own = [getattr(importlib.import_module(n), c) for n, c in hosts.ADDONS.items()]
    return pilot.ACTIONS | pilot.MOVES | pilot.HOST | {"look", "done", "ask", "fail", "more"} | {d for a in own for d in a.DO}, own


def optional(folder, has):
    """Which options its code reads that addon.toml does not declare, and which are declared and never read. test.py does not count."""
    odd, read, words, whole = [], set(), set(), False
    for path in sorted(folder.rglob("*.py")):
        if path == folder / "test.py":
            continue
        tree = ast.parse(path.read_text("utf-8-sig"))
        called = lambda n: getattr(n, "attr", getattr(n, "id", ""))
        ours = lambda n: isinstance(n, ast.Attribute) and n.attr == "options" and called(n.value) == "host"
        names = {(type(t), called(t)) for n in ast.walk(tree) if isinstance(n, ast.Assign) and ours(n.value) for t in n.targets if isinstance(t, (ast.Name, ast.Attribute))}
        it = lambda n: ours(n) or isinstance(getattr(n, "ctx", None), ast.Load) and (type(n), called(n)) in names
        seen = set()                            # where it is read by name, or only given another one
        for n in ast.walk(tree):
            at = n.slice if isinstance(n, ast.Subscript) and it(n.value) else n.args[0] if isinstance(n, ast.Call) and n.args and called(n.func) == "get" and it(getattr(n.func, "value", None)) else None
            if isinstance(at, ast.Constant) and isinstance(at.value, str):
                seen.add(id(n.value if isinstance(n, ast.Subscript) else n.func.value))
                read.add(at.value)
                odd += [f"{path.name}:{n.lineno} reads {at.value}, which addon.toml does not declare"] * (at.value not in has)
            elif isinstance(n, ast.Assign) and ours(n.value) and all(isinstance(t, (ast.Name, ast.Attribute)) for t in n.targets):
                seen.add(id(n.value))
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                words.add(n.value)
        whole = whole or any(it(n) and id(n) not in seen for n in ast.walk(tree))
    return odd + [f"{k} is declared and never read" for k in has if k not in read and not (whole and k in words)]       # handed on whole, or read in a loop: then its name stands somewhere


def check(name, live, reps):
    rows = []

    def row(what, ok, more=""):
        rows.append((what, bool(ok), more))
        print("PASS" if ok else "FAIL", what, more and f"| {more}", flush=True)
        return ok
    try:
        folder = extras.find(name)
        m = extras.manifest(folder)
        row("addon.toml", True, "may: " + (", ".join(m["may"]) or "nothing") + (f" ({', '.join(m['sites'])})" if "sites" in m else ""))
        used, never = extras.needs(folder)
        row("uses nothing that add-ons cannot use", not never, "; ".join(never[:4]))
        more = [f"{p}: {where}" for p, where in used.items() if p not in m["may"]]
        row("asks for everything it uses", not more, "; ".join(more))
        idle = [p for p in m["may"] if p not in used and p != "private"]
        code = "".join(p.read_text("utf-8-sig") for p in folder.glob("**/*.py") if p != folder / "test.py").casefold()
        idle += [s for s in m.get("sites", {}) if s not in code]
        row("asks for nothing it does not use", not idle, ", ".join(idle))
        odd = optional(folder, m.get("options", {}))
        if odd or m.get("options"):
            row("its options are declared and used", not odd, "; ".join(odd[:4]) or ", ".join(m["options"]))
        if never or more or odd:
            return card(name, rows, live)
        have, own = taken()
        t = time.perf_counter()
        x = extras.load(practice.Host(), name, have)
        took = 1000 * (time.perf_counter() - t)
        row("loads", took < 400, f"{took:.0f} ms, {len(x.PROMPT.split())} words for the planner")
        shown, wrong = set(), "" if '{"do"' in x.PROMPT else 'put each form on a line of its own: {"do":"%s"}' % sorted(x.DO)[0]
        for form in re.findall(r"^\s*(\{\"do\".*?\})(?:\s{2,}|\s*$)", x.PROMPT, re.M):
            try:
                shown.add(json.loads(form)["do"])
            except ValueError as e:
                wrong = f"{form} is not JSON: {e.msg} at letter {e.pos + 1}"
        wrong = wrong or ", ".join(f"{d} is no step" for d in sorted(shown - x.DO - have)) or ", ".join(f"{d} is in DO, but no line shows it" for d in sorted(x.DO - shown))
        row("PROMPT shows its steps as JSON", not wrong, wrong)
        slow, took_over = 0.0, []
        x.quick("hello", None)                  # Python prepares the patterns at the first call
        tries = m.get("try") or []
        for said in ORDINARY + [t["say"] for t in tries if not t.get("do")]:
            text, took3 = said if x.WHOLE else reflex.plain(said), []
            for _ in range(3):                  # the best of three, because the PC does other things as well
                t = time.perf_counter()
                step = x.quick(text, None)
                took3.append(1000 * (time.perf_counter() - t))
            if step:
                took_over.append(said)
            slow = max(slow, min(took3))
        row("quick leaves other people's sentences alone", not took_over, ", ".join(took_over))
        row("quick is quick", slow < 2, f"{slow:.2f} ms at most")
        x.close()
        run = [sys.executable, str(folder / "test.py")] if "windows" not in m["may"] else [sys.executable, str(ROOT / "lab" / "aside.py"), str(folder / "test.py")]
        there = row("has a test.py", (folder / "test.py").is_file())
        if there and not elsewhere.WINDOWS and {"windows", "programs"} & set(m["may"]):         # it says what it found out and what not, and never that all is well
            print("LEFT its own test | it uses Windows itself, so this one only counts on a Windows PC")
            rows.append(("its own test", None, "not run: it needs Windows"))
        elif there:
            r = subprocess.run(run, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, cwd=ROOT)
            row("its own test", r.returncode in (0, 75), "not tried: another test has the spare clipboard" if r.returncode == 75 else "\n".join((r.stdout + r.stderr).strip().splitlines()[-8:]).strip() if r.returncode else "")
        strange = sorted({str(t["do"]) for t in tries if t.get("do")} - x.DO)
        row("sentences to score it with", sum(bool(t.get("do")) for t in tries) >= 3 and sum(not t.get("do") for t in tries) >= 2 and not strange,
            f"{', '.join(strange)} is not one of its steps" if strange else f"{len(tries)}, at least 3 that are its own and 2 that are not")
        if live and all(ok is not False for _, ok, _ in rows):
            row(*score(x, own, tries, reps))
    except extras.Bad as e:
        row("loads", False, str(e))
    except Exception as e:
        row("runs without a mistake", False, str(e) if type(e) is RuntimeError else extras.place(e, folder))
    return card(name, rows, live)


def everyone():
    """Each in a program of its own, so that none can lean on what another one loaded."""
    bad = []
    for name in sorted({p.parent.name for place in extras.PLACES for p in place.glob("*/addon.toml")}):
        r = subprocess.run([sys.executable, __file__, "check", name], capture_output=True, text=True, encoding="utf-8", errors="replace")
        wrong = [x for x in r.stdout.split("\n###")[0].splitlines() if not x.startswith("PASS")]
        print("PASS" if not r.returncode else "FAIL", name, *("\n     " + x for x in wrong + r.stderr.splitlines() * bool(r.returncode)), flush=True)
        bad += [name] * bool(r.returncode)
    print(f"\n{', '.join(bad)} did not pass" if bad else "\nall of them hold")
    return not bad


def card(name, rows, live):
    """What belongs in the pull request, and what comes next."""
    good = all(ok is not False for _, ok, _ in rows)
    print(f"\n### {name}\n\n| Check | | |\n|---|---|---|")
    for what, ok, more in rows:
        print(f"| {what} | {'yes' if ok else 'later' if ok is None else '**no**'} | {' '.join(more.split())[:200].replace('|', '/')} |")
    if not live:
        print("\nNot scored with a real planner yet: add --live.")
    if good and any((p / name).is_dir() for p in OWN):
        on = parts.read()["addons"].get("extra", [])
        if name not in on:
            print(f"\nThe user switches it on, in data/setup.toml (setup.example.toml is the pattern), then starts TerpPilot again:\n\n[addons]\nextra = {json.dumps(on + [name])}")
    return good


def score(x, own, tries, reps):
    """Does the planner choose it when it should, and leave it alone when it should not?"""
    import brain
    system = hosts.instructions(dict(enumerate([*own, x])))
    right, wrong, total = 0, [], 0
    for _ in range(reps):
        b = brain.make("brain", system).warm('Warm up. Reply with {"do":"look"} only.')
        try:
            for t in tries:
                r = b.ask(f'Goal: {json.dumps(t["say"])}\n\nNo window is open in front.\nOpen windows:\n{{"window": 1, "app": "chrome.exe", "title": "New Tab"}}\nNow: Tuesday, 2:10 PM')
                step = next((json.loads(line) for line in r["text"].splitlines() if line.strip().startswith("{")), {})
                ok = step.get("do") == t["do"] if t["do"] else step.get("do") not in x.DO
                right, total = right + ok, total + 1
                if not ok:
                    wrong.append(f'"{t["say"]}" gave {step.get("do")}')
        finally:
            b.kill()
    return f"{parts.told()['brain']} chooses right", not wrong, f"{right}/{total}" + ("; " + "; ".join(dict.fromkeys(wrong)) if wrong else "")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["new", "try", "check"])
    p.add_argument("name")
    p.add_argument("words", nargs="*", help="for try: a sentence, or a step as key=value")
    p.add_argument("--like", default="", help="for new: which example to start from")
    p.add_argument("--live", action="store_true")
    p.add_argument("--reps", type=int, default=1)
    a = p.parse_args()
    if a.do == "try" and not a.words:
        p.error('try needs a sentence or a step, such as: try dice "flip a coin", or: try dice sides=6')
    try:
        done = new(a.name, a.like) if a.do == "new" else attempt(a.name, a.words) if a.do == "try" else everyone() if a.name == "all" else check(a.name, a.live, a.reps)
    except (extras.Bad, parts.Wrong) as e:
        sys.exit(str(e))
    sys.stdout.flush()
    sys.exit(0 if done in (None, True) else 1)
