"""How a routine is run, and everything he can do with one by voice. habits.py keeps them and has the rest; Habits is made of both.

  run      step by step. What became of each is written down (course.py), so that a run that stopped can be picked up at that step, also after a restart
  cues     steps that are no request: wait, wait until it says so, if, ask me first, say something (cues.py)
  long     "first open OBS, then start the recording, then open Twitch" is run the same way, without a name (split.py)
  edit     "move step three to the end", "add open Slack before the chat step" (amend.py)
  lesson   he says the steps one by one, each is done and noted (tutor.py)

Every request goes through the normal door, host.do, with all its questions. A window's text decides whether an "if" is true, and never what is done then: that is in his words, from when he saved it.
"""
import re
import secrets
import threading
import time

import amend
import course
import cues
import fields
import split
import tutor
import words
from pc import Declined, Trouble, news

LOOK, BLIND = .5, 4             # seconds between two looks at a window he waits for, and how often it may be unreadable in a row
ANSWER = 60                     # seconds "which one?" stays open
ONWARD = re.compile(r"\b(?:go|carry) on\b|\bcontinue\b|\bresume\b|\bkeep going\b")
FINE = ("done", "answer", "unproven")


def sentence(text):
    text = " ".join(str(text or "").split()).rstrip(".!")
    return text[:1].upper() + text[1:]


def trouble(e):
    """A sentence for him, as the reason why something was not done."""
    text = str(e).rstrip(".")
    return Trouble(text if text.startswith(("I ", "I'")) else text[:1].lower() + text[1:])


class Runs:
    def begun(self):
        """From Habits.__init__, before the file is read."""
        self.state["course"] = {}
        self.lesson, self.which, self.lately, self.sign = tutor.Lesson(), None, ("", 0), secrets.token_hex(8)
        self.pausing, self.since_run, self.own = False, False, False        # since_run: he asked for something else after the run. own: this request was about a routine

    # ---- his words ---------------------------------------------------------
    def sure(self, act, **more):
        """A step that this file made of his words itself. A model cannot make one, because it never sees the sign."""
        return dict(do="habit", act=act, sign=self.sign, **more)

    def certain(self, step):
        return step.pop("sign", None) == self.sign and bool(self.host.said)

    def plain(self):
        """The routines that are only words. One he showed by hand has its own way of being changed and run."""
        return {n: r["steps"] for n, r in self.state["routines"].items() if not r.get("taught")}

    def taking(self, raw):
        """What comes before everything else: an answer to a question of ours, and what he says to a lesson."""
        said = " ".join(words.clean(raw))
        if self.which and time.time() - self.which[1] < ANSWER and (edit := amend.pick(self.which[0], said)):
            return self.sure("edit", edit=edit, aloud=True)
        if self.lesson.open() and not self.running and (edit := self.lesson.take(said, raw)):
            return self.sure("lesson", edit=edit, aloud=True)

    def about(self, raw):
        """What he wants with a run or a routine, where no model is needed."""
        said, run = " ".join(words.clean(raw)), self.state["course"]
        going = bool(self.running)
        got = course.quick(said, run, going)
        if got and self.since_run and not going and not (got["act"] == "resume" and ONWARD.search(said)) and not course.quick(said, dict(run, when=run.get("when", 0) - course.SOON), False):
            got = None                          # "try again" is about what he asked for last, and that was something else
        if got:
            return self.sure("course", how=got["act"], aloud=True, **({"step": got["step"]} if "step" in got else {}))
        recent = self.lately[0] if time.time() - self.lately[1] < 300 else ""
        everything = {n: r["steps"] for n, r in self.state["routines"].items()}
        if edit := amend.quick(said, everything, raw, recent if recent in everything else ""):
            return self.sure("edit", edit=edit, aloud=True)
        if (new := tutor.start(said, raw)) is not None and not going:
            return self.sure("lesson", start=new["name"], aloud=True)
        for name, steps in self.plain().items():
            if (blanks := fields.names(steps)) and blanks != ["it"] and (values := fields.heard(said, name, steps, raw)) and not fields.missing(steps, values):
                return dict(do="habit", act="run", name=name, **{"with": values})
        return None

    def long(self, raw):
        """One request with at least three parts, done as a run. "more": he may not be done talking."""
        if not self.running and not self.lesson.open() and not tutor.SECRET.search(" ".join(words.clean(raw))) and (steps := split.steps(raw)):
            return self.sure("long", steps=steps, more=True)
        return None

    def whole(self, raw):
        """Is this for us in one piece? Asked before a request is cut in two at an "and"."""
        return self.taking(raw) or self.about(raw) or self.long(raw)

    # ---- starting ----------------------------------------------------------
    def prepare(self, steps, values, routines):
        """[(words, cue)]. What a step is gets decided before his words go into its blanks: a title with "then" in it changes nothing."""
        out, put = [], lambda text: fields.fill([text], values)[0] if fields.names([text]) else text
        for step in cues.flatten(steps, routines):
            cue = cues.parse(step)
            if cue:
                sides = {side: self.prepare([cue[side]], values, routines) if cue[side] else [] for side in ("then", "other")} if cue["kind"] == "if" else {}
                cue = {k: put(v) if isinstance(v, str) and k not in ("kind", *sides) else v for k, v in cue.items()} | sides
            out.append((put(step), cue))
        return out

    def begin(self, name, what=""):
        r = self.state["routines"][name]
        if name in self.running:
            raise Trouble(f"{name} is already running")
        if r.get("taught"):
            if self.blank(name) and not what:
                raise Trouble(f"{name} needs to know what for")
            if "teach" not in self.host.addons:
                raise Trouble(f"{name} was shown by hand, and that part is switched off in the setup")
            asks = [(ask, seen, None) for ask, seen in self.host.teach.ready(name, r, what)]
        else:
            blanks, plain = fields.names(r["steps"]), self.plain()
            if isinstance(what, dict) and (wrong := [k for k in what if k not in blanks]):
                raise Trouble(f"{name} has no blank called {wrong[0]!r}")
            if question := fields.missing(r["steps"], what):
                raise Trouble(f"{name} needs to know what for" if blanks == ["it"] else f"{name} needs to know more. Ask him: {question}")
            shown = [n for n in self.state["routines"] if n not in plain]
            for step in r["steps"]:
                if (cue := cues.parse(step, shown)) and cue["kind"] == "run":
                    raise Trouble(f"{cue['name']} was shown by hand, and such a routine cannot be a step of another one yet")
            try:
                asks = [(ask, None, cue) for ask, cue in self.prepare(r["steps"], what, plain)]
            except ValueError as e:
                raise trouble(e)
        self.start(name, asks, what)

    def start(self, name, asks, what=""):
        run = course.new(name, [ask for ask, _, _ in asks], what)
        run.update(cues=[cue for _, _, cue in asks], taught=any(seen for _, seen, _ in asks))
        self.state["course"] = run
        self.off(name, asks, list(range(len(asks))), run)

    def off(self, name, asks, todo, run):
        self.running.add(name)
        self.runs += 1
        self.pausing = self.since_run = False
        if name:
            self.lately = name, time.time()
        threading.Thread(target=self.go, args=(name, asks, self.turn, todo, run), daemon=True).start()

    # ---- running -----------------------------------------------------------
    def written(self, run):
        """After every step: this is what is left of it when the PC goes off."""
        if self.state["course"] is run:
            with self.lock:
                self.jot()
            self.followed()

    def followed(self):
        """Where the run stands, for the panel."""
        run = self.state["course"]
        s, going = course.look(run), bool(self.running)
        if not s:
            return self.host.push(t="habit", do="course", steps=[])
        self.host.push(t="habit", do="course", name=s["name"], steps=[dict(text=x, state=y or "todo") for x, y in zip(s["steps"], s["state"])], at=s["at"], how=s["how"], why=s["why"], going=going, can=course.can(run, going))

    def go(self, name, asks, turn, todo, run):
        """Every step is a request of its own, so each one is read back, and asked about if it sends or deletes something."""
        bad, start, shown, late, ask, n = [], time.perf_counter(), any(seen for _, seen, _ in asks), False, "", 0
        title, on = sentence(name) or "Your request", lambda: self.turn == turn and not self.closed
        try:
            for at in todo:
                ask, seen, cue = asks[at]
                n, r = at + 1, {}
                if on() and self.pausing:
                    course.stop(run, at, "paused")
                    self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{title} is paused before step {n} of {len(asks)}.")
                    return
                if on():
                    course.mark(run, at, "")
                    self.written(run)
                    self.host.push(t="habit", do="run", name=name, step=n, of=len(asks), text=ask)
                    if seen:                    # one he showed by hand: teach.py does exactly that
                        self.host.teach.armed, self.host.teach.rest = (ask, seen), [x for _, x, _ in asks[n:]]
                    r = (self.cue(cue, on) if cue else self.host.do(ask)) or {}
                if not on() or r.get("status") == "stopped":
                    course.stop(run, at, "closed" if self.closed else "stopped")
                    return self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{'I' if shown else title} stopped at step {n} of {len(asks)}.")
                if r.get("status") == "paused":
                    course.stop(run, at, "paused")
                    self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{title} is paused at step {n} of {len(asks)}.")
                    return news(self.host, course.tell(run))
                if r.get("status") in FINE:
                    course.mark(run, at, "done")
                    if not name:                # "save what I just did as ..." can keep it
                        self.recent = self.recent[-20:] + [(time.time(), ask, False)]
                else:
                    why = course.short(r.get("say") or "it did not work", 120)
                    bad.append((ask, why))
                    course.mark(run, at, "failed", why)
                    late = r.get("late")
                    if shown or late or cue or not name:        # each step counts on the one before it; and one that was given up may have left anything behind
                        course.stop(run, at, "late" if late else "failed", why)
                        break
            else:
                course.stop(run, len(asks) - 1, "finished")
        except Exception as e:
            self.host.log("habit", trouble=repr(e)[:200])
            bad.append((ask, "something broke on my side"))
            course.stop(run, max(n - 1, 0), "failed", "something broke on my side")
        finally:
            self.running.discard(name)
            self.pausing = False
            if shown:
                self.host.teach.armed = None    # a step that never got its turn must not wait for his next words
            self.written(run)
        text = f"{title} is ready." if not bad else f"{title}: {len(todo) - len(bad)} of {len(todo)} done. " + " ".join(f'"{course.short(a, 50)}" did not work: {s.rstrip(".")}.' for a, s in bad[:2])
        if not name and not bad:
            text = f"Done, all {len(asks)} steps." if len(todo) > 1 else "Done."
        broke = bool(bad) and run.get("how") in ("failed", "late")
        if shown or late or broke:
            text = (f"{title + ': ' if not shown else ''}I stopped at step {n} of {len(asks)}, {course.short(ask, 60)}: {bad[0][1].removeprefix('That did not work: ')}" if bad else
                    (f"Done, all {len(asks)} steps." if len(asks) > 1 else "Done.") + " I saw nothing change after the last one, so have a look." * self.host.teach.still)
        if bad:
            text = text.rstrip(".") + (". Say try again, or skip it." if broke else ". Say try again for what did not work.")
        self.host.push(t="habit", do="ran", name=name, ok=not bad, text=text, ms=round(1000 * (time.perf_counter() - start)))
        self.host.log("habit", ran=name, steps=len(todo), failed=len(bad))
        news(self.host, text)

    def cue(self, cue, on):
        """A step that is no request. Gives what host.do gives."""
        kind = cue["kind"]
        if kind == "wait":
            end = time.monotonic() + cue["seconds"]
            while on() and not self.pausing and (left := end - time.monotonic()) > 0:
                time.sleep(min(left, .1))
            return dict(status="paused" if self.pausing and time.monotonic() < end else "done")
        if kind == "say":
            self.host.say(cue["text"])
            return dict(status="done")
        if kind == "ask":
            return dict(status="done" if self.host.approve("Go on with the routine", cue["text"]) else "paused")
        if kind == "until":
            return self.until(cue, on)
        if kind == "if":
            try:
                true = cues.holds(cue, "" if cue.get("open") else self.shown(), self.programs() if cue.get("open") else ())
            except Trouble as e:
                return dict(status="failed", say=str(e))
            for ask, inner in cue["then" if true else "other"]:
                r = (self.cue(inner, on) if inner else self.host.do(ask)) or {}
                if not on() or r.get("status") not in FINE:
                    return r
            return dict(status="done")
        return dict(status="failed", say=f"I do not know the step {kind!r}")

    def until(self, cue, on):
        end, blind, hwnd = time.monotonic() + cue["most"], 0, self.front()
        while on():
            if self.pausing:
                return dict(status="paused")
            began = time.monotonic()
            try:
                if cues.holds(cue, self.shown(hwnd)):
                    return dict(status="done")
                blind = 0
            except Trouble as e:
                blind += 1
                if blind >= BLIND:
                    return dict(status="failed", say=str(e))
            if time.monotonic() > end:
                what = f"it did not say {cue['shows']}" if cue.get("shows") else f"it still says {cue['gone']}"
                return dict(status="failed", say=f"I waited {max(1, round(cue['most'] / 60))} minutes and {what}" if cue["most"] >= 90 else f"I waited {round(cue['most'])} seconds and {what}")
            time.sleep(max(LOOK, 10 * (time.monotonic() - began)))        # a window that is slow to read is read less often
        return dict(status="stopped")

    # ---- asked for by voice or in the panel ----------------------------------
    def picked(self, step, _=None):
        """The last run: go on, skip, again, over, from, where, pause, forget."""
        self.own = True
        run, how, at = self.state["course"], step.get("how"), step.get("step")
        s, sure = course.look(run), self.certain(step)
        if not s:
            raise Trouble("there is no run of a routine to go on with")
        if how == "where":
            return self.aloud(step, course.tell(run, bool(self.running)))
        if not sure and not self.host.approve(dict(pause="Pause the routine", forget="Forget the last run").get(how, "Go on with the last run"), course.tell(run, bool(self.running))):
            raise Declined("he said no")
        return self.pick_up(how, at)

    def pick_up(self, how, at=None):
        run = self.state["course"]
        if how == "pause":
            if not self.running:
                raise Trouble("no routine is running")
            self.pausing = True
            return None
        if self.running and how != "skip":
            raise Trouble("it is still running")
        if how == "forget":
            self.state["course"] = {}
            self.jot()
            self.followed()
            return None
        if self.running:
            raise Trouble("I can only leave out a step while the routine is paused. Say pause the routine first")
        s = course.look(run)
        if not s:
            raise Trouble("there is no run of a routine to go on with")
        name = s["name"]
        if s.get("taught"):
            r = self.state["routines"].get(name)
            if not r or not r.get("taught") or "teach" not in self.host.addons:
                raise Trouble(f"{name} is not there any more")
            asks = [(ask, seen, None) for ask, seen in self.host.teach.ready(name, r, s["what"])]
            if [ask for ask, _, _ in asks] != s["steps"]:
                raise Trouble(f"{name} was changed since, so it has to start from the beginning")
        else:
            had = s.get("cues") if isinstance(s.get("cues"), list) and len(s["cues"]) == len(s["steps"]) else [cues.parse(x) for x in s["steps"]]
            asks = [(ask, None, cue) for ask, cue in zip(s["steps"], had)]
        try:
            todo = course.take(run, how, at)
        except ValueError as e:
            raise trouble(e)
        if not todo:
            self.jot()
            self.followed()
            return f"That was the last step, so {name or 'it'} is done"
        self.off(name, asks, todo, run)

    def longer(self, step, _=None):
        """One long request of his, as a run without a name."""
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        if "" in self.running:
            raise Trouble("the request before this one is still running")
        self.start("", [(ask, None, cues.parse(ask)) if (cues.parse(ask) or {}).get("kind") in ("wait", "until") else (ask, None, None) for ask in step["steps"]])

    def edited(self, step, _=None):
        self.own, edit = True, step.get("edit")
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        self.which = None
        if edit["act"] == "which":
            self.which = edit, time.time()
            return self.aloud(step, edit["say"])
        name = edit["name"]
        if name not in self.state["routines"]:
            raise Trouble(f"there is no routine called {name}")
        steps, self.lately = self.steps(name), (name, time.time())
        if edit["act"] == "tell":
            return self.aloud(step, amend.told(name, steps))
        try:
            new = amend.apply(steps, edit, self.state["routines"])
        except ValueError as e:
            raise trouble(e)
        shown = {k: v for k, v in self.state["routines"][name].items() if k != "steps"}
        if edit["act"] in ("rename", "copy"):
            self.store(edit["new"], new, shown=shown, instead=name if edit["act"] == "rename" else None)
            self.lately = edit["new"], time.time()
            return self.aloud(step, f"Okay, it is called {edit['new']} now" if edit["act"] == "rename" else f"Okay, {edit['new']} has the same steps")
        self.store(name, new)
        return self.aloud(step, amend.told(name, new))

    def taught(self, step, _=None):
        """A lesson: begun, told something, or ended with a new routine."""
        self.own = True
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        if "start" in step:
            return self.aloud(step, self.lesson.begin(step["start"]))
        text = self.lesson.do(step["edit"])
        if self.lesson.state == "ready":
            name, steps = self.lesson.name, self.lesson.steps()
            try:
                self.replaces(name, steps)
                self.store(name, steps)
            except Declined:
                text = self.lesson.ask("The old one stays.")
            except Trouble as e:
                text = self.lesson.ask(sentence(e) + ".")
            else:
                self.lesson.end()
                self.lately, text = (name, time.time()), f"Saved. {amend.told(name, steps)}"
        return self.aloud(step, text)

    def lesson_noted(self, request, result, private):
        """A request is finished: is it a step of the lesson that is going on?"""
        if self.running:
            return
        if not self.own:
            self.since_run = True
            if not private and self.lesson.open():
                self.lesson.add(request, result)
                if self.lesson.why:
                    self.host.say(self.lesson.why)
        self.own = False
