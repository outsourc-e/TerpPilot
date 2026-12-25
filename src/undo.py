"""What can be taken back. Everything done is written down with the way to put it back, or as something that cannot be.

"Undo that" takes back his last request, the last step of it first. Nothing goes back that is not as it was left: then he
changed it himself since, and it is his. What cannot be taken back is said, never passed over for something older.
"""
import bisect
import contextlib
import os
import re
import shutil
import threading
import time
from types import SimpleNamespace as Deed

import win32gui

import door
import knobs
import native
import pc
import small
import words

FRONT, END = r"^(?:(?:okay|ok|no|wait|stop|actually|ugh|shit|oh|and|now|please|yo|terp) )*", r"(?: (?:please|bro|man|again|now))*$"
WAS = r"(?: (?:how|the way|where|to what|to how|to the way|like) (?:it|they|that|things|everything) (?:all )?(?:was|were|looked))"
SAID = re.compile(rf"{FRONT}(?:undo(?: (?:that|it|this|what you (?:just )?did|all of (?:it|that)|that all of it|(?:the|your) last (?:thing|step|one|change)))?|(?:put|change|turn|set) (?:it|that|them) back{WAS}?(?: before)?|"
                  rf"go back to (?:what|how) (?:you had|it was|we had)(?: it)?(?: before)?(?: that)?|take (?:that|it) back|revert(?: (?:that|it))?|bring back (?:that|the) tab(?: i just closed| you just closed)?){END}")
SOME = re.compile(rf"{FRONT}(?:undo|take back|revert|reverse) (?:(?:the|your|my) )?(?:last |past )?(?:(two|three|four|five|six|seven|eight|nine|ten|[2-9]|10)|(?:a )?(couple|few))(?: of)?(?: (?:the|your|those|them|these))?(?: (?:last )?(?:things|steps|changes))?(?: (?:that )?you (?:just )?(?:did|made))?{END}")
ALL = re.compile(rf"{FRONT}(?:undo everything(?: (?:that )?(?:you|you've|you have) (?:just )?(?:did|done|changed|made))?|(?:undo|revert) all (?:your|the) (?:changes|steps)(?: you made)?|"
                 rf"(?:(?:put|change|set|get|bring) (?:it|that|them|things|everything|it all) (?:all )?back(?: to)?|go back(?: to)?){WAS}? before you (?:started|began|did (?:anything|that|it|all that)|touched (?:it|anything)|changed (?:it|anything|things))(?: (?:it|this|that|all this))?){END}")
ONE = {kind: re.compile(rf"{FRONT}(?:(?:undo|revert|take back) (?:the |that |your )?(?:last )?(?:{words})(?: change)?|(?:put|change|set|turn|take) (?:the |that )?(?:{words}) back{WAS}?){END}") for kind, words in {
    "text": "text|words|typing|what you (?:wrote|typed)", "files": "files?|folders?|rename|renaming|names?", "files window": "move|moving", "window": "window|snap", "sound": "volume|sound", "setting": "settings?|brightness|theme|dark mode|light mode"}.items()}
# Whose: "undo what Codex did". The name has to be one that is on the list
THEIRS = re.compile(rf"{FRONT}(?:undo|revert|reverse|take back|put back) (?:(?:what(?:ever)?|everything|all|the (?:thing|change|last thing))(?: that)? (?P<a>.+?)(?: has| have| had)?(?: just)? (?:did|done|changed|made|wrote|written|typed|moved|pressed)|(?P<b>.+?)s (?:last )?(?:changes?|steps?|work|things?))(?: there)?{END}")
MINE, BOTH = re.compile(r"(?:the first(?: one)?|mine|my own|my (?:one|thing|request)|yours|you|terp ?pilots?|what (?:i|you) .+)"), re.compile(r"(?:both|all|everything)(?: of (?:them|it|those))?")
NUMBERS = dict(zip("two three four five six seven eight nine ten".split(), range(2, 11)), couple=2, few=3)
AGE, DAY = 600, 86400           # after ten minutes "undo that" is about his own work. "The files" can be from today
LOUDNESS, MEDIA = {"volume", "louder", "quieter", "mute", "unmute"}, {"play": "pause", "pause": "play", "next": "previous", "previous": "next"}
FRAMES = {"minimize", "maximize", "restore", "move", "full screen"}
# After these nothing is different, so they are not what he means. None: whatever the step says.
QUIET = {"sys": {"find", "clipboard", "read", "pc", "power", "undo"}, "media": {"info", "stop", "undo"}, "obs": {"status"}, "agent": {"read", "status", "show", "watch", "drop", "waiting", "more", "yet"}, "work": {"open", "status"}, "habit": {"run", "list", "timers"}, "pick": {"download"}, "web": {"find"}, "privacy": {"have", "where", "list"}, "hello": None, "narrate": None,
         "drag": {"pan", "zoom", "hover", "undo", "redo", "double", "right"}, "pc": {"reload", "keep scrolling", "stop scrolling"}, "guide": None, "follow": None, "listen": None, "cells": None, "doc": None, "gsheet": None, "gdoc": None, "peek": None, "fill": None, "count": None, "space": None, "undo": None, "fix": None, "timer": None, "weather": None, "list": None, "remember": None, "forget": None, "recall": None, "page": None, "check": None, "papers": None, "tools": None, "tool": None, "teach": None, "rest": None, "agenda": None, "tweak": None, "skill": None, "pin": {"list", "there"}, "program": {"updates", "stop"}}
QUIET["drag"] |= {"middle", "pick", "let go"}
LOOSE = {"files", "files window", "window", "sound", "setting", "clipboard", "timer", "note", "list", "habit"}      # what goes back by itself, whatever was pressed after it
QUIET["pdf"] = None              # it notes its copies itself; without one nothing was changed
QUIET["backup"] = None           # it writes down itself what can go back
KEYS = re.compile(r"(?i)(?:shift\+)?(?:tab|escape|esc|home|end|page ?up|page ?down|(?:arrow)?(?:up|down|left|right))|ctrl\+(?:c|a|f|home|end)")
QUIET["onair"] = {"look", "chat", "listen", "check"}
QUIET["chore"] = None           # it writes down itself what can go back
QUIET["inbox"] = {"", "missed", "read", "from"}
QUIET["pointed"] = None         # pointat.py: what it does goes down by itself, and copying needs no way back
QUIET["gamefeed"] = None        # a connection to a game is noted by the part itself
QUIET |= dict(mail=None, event=None)        # mailweb.py says itself what it did
QUIET["lesson"] = None              # the file it makes is noted down by itself
QUIET["captions"] = {"", "on", "off", "bigger", "smaller", "higher", "lower", "top", "bottom", "both", "single", "place"}
PICKS = {"ListItem", "TabItem", "TreeItem", "DataItem", "RadioButton", "Text"}      # one of several: pressing it again changes nothing
# The two names of one switch. "Save" that became "Saved" is none: pressed again, it saves again.
QUIET["meter"] = {"used", "show"}; QUIET["work"].add("used")
SIDES = [("like", "liked"), ("follow", "following"), ("star", "starred"), ("bookmark", "bookmarked"), ("upvote", "upvoted"), ("show", "hide"), ("expand", "collapse"), ("play", "pause"), ("on", "off"), ("enable", "disable"), ("add", "remove")]


class Left(Exception):
    """It is not as it was left, so it stays. The message says why."""


class Held(Left):
    """Another program does not let go of it. "Undo that" once more tries it again."""


class Gone(Exception):
    """There is nothing to put back any more. With a message if he should hear that."""


def gone(text):
    """The way back for something that changed nothing: he hears that, and the next "undo that" is about what came before it."""
    def back():
        raise Gone(text)
    return back


def asked(text):
    """The step for his words, or nothing. n: how many requests, or "all"; what: only things of that kind."""
    if SAID.match(text):
        return dict(do="undo", what="tab") if re.search(r"\btab\b", text) else dict(do="undo")       # he names it: one that he closed himself is nothing of mine, and no file goes back for it
    if m := SOME.match(text):
        return dict(do="undo", n=NUMBERS.get(m[1] or m[2]) or int(m[1]))
    if ALL.match(text):
        return dict(do="undo", n="all")
    return next((dict(do="undo", what=kind) for kind, rule in ONE.items() if rule.match(text)), None)


def flat(text):
    return " ".join(str(text or "").split())


def short(text, most=40):
    text = flat(text)
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + "..."


def big(text):
    return text[:1].upper() + text[1:]


QUIET["numbers"] = None         # what was pressed by its number counts by itself


def until(test, wait, every=.02):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end:
        time.sleep(every)
    return ok


def routine(host):
    """The routine that is running, if one is."""
    return door.ask(host, "habits", "busy") and door.ask(host, "habits", "runs")


class Past:
    def __init__(self):
        self.done, self.busy, self.job, self.last, self.count, self.report, self.lock = [], False, 0, 0, 0, None, threading.Lock()
        self.hint = ""                  # what he can do about a press that stays, when he asked himself and nobody goes on with it
        self.going, self.who, self.names, self.asked = (None, 0), "", {}, None        # the routine that runs and its request; which program works right now, and which requests were a program's; what he was asked: when, the step, whose

    def begin(self, going=None, who=""):
        """A new request. going: which run of a routine it is a step of, if any; all steps of that go back together. who: the program that asked for it, if it was not him."""
        if going and going == self.going[0] and not who:
            self.job = self.going[1]        # another program can have been between two steps
        else:
            self.job = self.last = self.last + 1
        if who:
            self.names[self.job] = who
        else:
            self.going = going, self.job
        self.report, self.hint = None, ""

    def add(self, kind, said, back=None, job=None, **more):
        """said: what is put back ("the text in Notes"), or a sentence for when it is. Without back: what was done ("I pressed Send"), because then that is all there is to say."""
        if self.busy and job is None:
            return None                 # putting back is not one more thing to put back
        deed = Deed(at=time.time(), job=job or self.job, kind=kind, said=said, back=back, **{**dict(do=None, settle=None, waits=lambda: False), **more})
        with self.lock:                 # agents add theirs from the background
            self.count += 1
            deed.n = self.count
            self.done = self.done[-499:] + [deed]
            for d in self.done:
                if d.kind != "files" and deed.at - d.at > AGE:      # jobs() gives it no more, and the way back holds whole windows, documents and pictures
                    d.back = d.settle = d.was = None
                    d.waits = bool          # no longer
        return deed

    def drop(self, deed):
        with self.lock:
            self.done = [d for d in self.done if d is not deed]

    def forget(self, do, every=False):
        """An add-on took back its own last one, or wiped them all away."""
        for d in [d for d in reversed(self.done) if d.do == do][:None if every else 1]:
            self.drop(d)

    def jobs(self, what=None, who=None):
        """The requests, the newest first, each with what was done for it, the last step first. who: only those of one program, or with "" his own."""
        out, now, kinds = {}, time.time(), (what or "").split()
        for d in reversed(self.done):
            if now - d.at < (DAY if kinds and d.kind == "files" else AGE) and (d.kind in kinds if kinds else not d.waits()):
                out.setdefault(d.job, []).append(d)
        return [out[job] for job in sorted(out, reverse=True) if who in (None, self.names.get(job, ""))]      # what an agent did belongs to the request that started it

    def meant(self, text, goal):
        """The step for "undo what Codex did", or for his answer to which one he means. Nothing if it is neither."""
        (at, step, who, only), self.asked = self.asked or (0, None, "", False), None
        named, there = THEIRS.fullmatch(text), dict.fromkeys(self.names[d.job] for d in reversed(self.done) if d.job in self.names)
        def one(said):
            said = set(re.findall(r"\w+", said.casefold())) - {"the", "one", "what", "did", "s", "of", "from", "by"}
            return next((x for x in there if said and said <= set(re.findall(r"\w+", x.casefold())) | {"other", "program", "app"}), None)
        if named and (whose := one(named["a"] or named["b"])):
            return dict(do="undo", who=whose)
        if step and time.time() - at < 60:
            if only:                    # that was a question for a yes, and "undo that" once more is one
                return dict(step, who=who) if words.verdict(goal) is True or asked(re.sub("^(?:yes|yeah|yep|sure) ", "", text)) else None
            text = re.sub(r"^(?:(?:no|i mean|i meant|undo|just|only) )+|(?: (?:please|did|changed|wrote|one))+$", "", text)
            return dict(step, who=None, n=2) if BOTH.fullmatch(text) else dict(step, who="") if MINE.fullmatch(text) else dict(step, who=who) if one(text) == who or text in ("the second", "the last", "the other") else None


def past(host):
    return getattr(getattr(host, "terppilot", None), "past", None)


def note(host, kind, said, back=None, **more):
    """For the add-ons."""
    return past(host).add(kind, said, back, **more) if past(host) else None


def listed(things):
    things = list(dict.fromkeys(things))
    return ", ".join(things[:-1]) + " and " * (len(things) > 1) + things[-1] if len(things) < 4 else f"{len(things)} things"


# ---- taking back --------------------------------------------------------------
def take(me, step):
    """Put back his last request, the last few, or all of them. Gives whether everything went back, and what to tell him. Nothing if there is nothing."""
    import reflex
    from pilot import Halt
    if not step.get("what") and (kind := (asked(reflex.plain(getattr(me, "goal", "") or "")) or {}).get("what")):
        step = dict(step, what=kind)            # the brain writes only "undo", and he had said what of
    past, n, good, bad = me.past, step.get("n") or 1, [], []
    who = step["who"] if "who" in step else "" if n == "all" else None      # "everything" is his own: a program's work goes back only when he means it
    jobs = past.jobs(step.get("what"), who)
    if "who" not in step and n != "all" and jobs and (theirs := past.names.get(jobs[0][0].job)):
        # The newest is a program's, and he may not even have seen it. Only when it just happened and nothing of his own is near is it clear what "that" is
        own = past.jobs(step.get("what"), "")
        if time.time() - jobs[0][0].at > 60 or own and jobs[0][-1].at - own[0][0].at < 5:
            past.asked, what = (time.time(), step, theirs, not own), lambda deeds: next((f", {d.said}" for d in deeds if d.back and d.said and not d.said.endswith(".")), "")
            return False, f"Which one, what you asked me for last{what(own[0])}, or what {theirs} did{what(jobs[0])}?" if own else f"The last change was not yours but {theirs}'s{what(jobs[0])}. Should I put that back?"
    n = 1000 if n == "all" else max(1, int(n))
    for deeds in jobs:
        theirs, had = past.names.get(deeds[0].job, ""), (len(good), len(bad))
        before, away, stuck = len(good) + len(bad), False, False
        for d in deeds:
            me.check()
            if stuck and d.kind not in LOOSE:
                continue                # what is in the window may hang together with what was pressed there
            if d.kind == "went" and any(x.kind != "went" for x in deeds):
                past.drop(d)            # where he was matters only when going there was all of it
                continue
            if d.settle:
                d.settle(True)
            if d.waits():
                bad.append("The agent is still working on those; stop it first.")
                break
            if d.back is None:
                if d.kind in ("pick", "agent") and len(good) + len(bad) > before:
                    past.drop(d)        # picking a row on the way to it is not worth a word
                    continue
                bad.append(d.said if d.said.endswith(".") else d.said + ", and that cannot be taken back from here.")
                past.hint = getattr(d, "hint", "")
                stuck = True            # it stays on the list, so that "undo that" once more does not reach for something older
                continue
            try:
                bad += d.back() or []
                good.append(d.said)
                away = away or d.kind in ("page", "tab")
            except Halt:
                raise
            except Gone as e:
                bad += [str(e)] if str(e) else []
            except Held as e:
                bad.append(str(e))
                continue
            except Left as e:
                bad += [] if away else [str(e)]         # it was on the page that he has just left again
            except PermissionError:
                bad.append("You said no, so I left it.")
                continue                # he may still want it later, as after a stop in the middle
            except Exception as e:
                bad.append(f"I could not put back {'it' if d.said.endswith('.') else d.said}: {str(e).rstrip('.')[:160]}.")
            past.drop(d)
        if theirs:                      # he hears whose it was
            done, things = good[had[0]:], [x for x in good[had[0]:] if x and not x.endswith(".")]
            good[had[0]:] = [f"Put back what {theirs} changed: {listed(things)}." for _ in things[:1]] + [f"That was {theirs}'s. {x}" for x in done if x.endswith(".")] or done
            bad[had[1]:] = [re.sub("^I (?!could|cannot)", f"{theirs} ", x) for x in bad[had[1]:]]
        n -= len(good) + len(bad) > before
        if n < 1:
            break
    if not good and not bad:
        return None
    past.hint *= not good and len(bad) == 1
    bad = list(dict.fromkeys(bad))              # the same reason once, however many steps it holds for
    things = list(dict.fromkeys(x for x in good if x and not x.endswith(".")))
    told = list(dict.fromkeys(x for x in good if x.endswith(".")))
    if things:
        told.insert(0, f"Put back {listed(things)}.")
    return not bad, " ".join(told + bad[:3] + [f"{len(bad) - 3} more stay as they are."] * (len(bad) > 3)) or "Put it back."


# ---- the PC and the add-ons ---------------------------------------------------
def before(me, step, window):
    """What has to be known before such a step runs."""
    act, was = str(step.get("act") or "").replace("_", " "), None
    if step["do"] == "pc":
        if act in LOUDNESS:
            was = pc.volume()
            if window is not None:
                window.loudness = None      # page.loud fills it in: then it was the video, and not the PC
        elif window is not None:
            was = [look(window.at["window_id"])] if act in FRAMES else {t["id"] for t in getattr(window, "tabs", ())} if act == "close tab" else getattr(window, "title", "")
    return me.past.count, was


def after(me, step, window, known):
    """Write down what a step did, unless the part that did it has done so itself: those know best what was there before."""
    past, (count, was), do, act = me.past, known, step["do"], str(step.get("act") or "").replace("_", " ")
    if past.busy:
        return
    if do in ("draw", "media", "drag") and (act == "undo" or step.get("undo") or step.get("erase") or step.get("clear")):
        past.forget("sketch" if step.get("mine") else do, bool(step.get("clear")))
    elif past.count != count or do in QUIET and (QUIET[do] is None or act in QUIET[do]):
        pass
    elif do == "pc":
        on_pc(me, act, window, was)
    else:
        by_addon(me, step, window, do, act)


def by_addon(me, step, window, do, act):
    add, again = me.past.add, lambda **back: lambda: me.serve(back, window)
    if do == "draw":
        def wipe():
            if not getattr(me.host.draw, "made", True):
                raise Gone("My drawing is gone already.")
            me.serve(dict(do="draw", undo=True), window)
        step.get("explain") or add("drawing", "Took my drawing away.", wipe, do=do)
    elif do == "sketch":
        add("drawing", "Took my drawing off the board.", again(do="drag", act="undo", mine=True), do=do)
    elif do == "drag" and not step.get("select"):
        canvas = door.ask(me.host, "strokes", "quick", "undo", window, part=me.host.owner("drag"))
        add("drawing", "what I dragged", again(**canvas), do=do) if canvas else add("click", "I held something down there" if act == "hold" else "I dragged something there")
    elif do == "media" and act == "rename":
        add("files", "the old file names", again(do="media", act="undo"), do=do)
    elif do == "media":
        add("files", "That made a new file; yours is as it was. Delete the new one if you do not want it.")
    elif do == "work" and act in ("start", ""):
        add("agent", "That went to an agent. Say stop the agent to end it.")
    elif do == "program":
        me.host.owner(do).begun and add("program", "That was about a program, and I do not turn that back by myself. Say install or uninstall with its name.")
    elif do == "feedback":
        add("note", "That is written down for whoever builds me, and stays there.")
    elif do != "drag":
        said = door.told(me.host, step)
        add("other", flat(said).rstrip(".") if said else f"I did that ({do})")


def on_pc(me, act, window, was):
    past, tabs = me.past, getattr(window, "tabs", None)
    if act in LOUDNESS and window is not None and window.loudness:
        level, now = window.loudness        # as page.loud left it: what it was and how to read it. A mute has neither
        left = now and now()

        def video():
            slider = window.player()
            if slider is None:
                raise Left("That video is not showing any more, so its sound stays.")
            if now and abs(now() - left) > 3:
                raise Left("You changed the video's volume since, so I left it.")
            window.loud(slider, *(("unmute" if act == "mute" else "mute",) if level is None else ("volume", level)))
        past.add("sound", "the video's sound", video)
    elif act in LOUDNESS:
        def write(old):
            if old[0] != pc.volume()[0]:
                pc.sound("volume", old[0])
            if old[1] != pc.volume()[1]:
                pc.sound("mute" if old[1] else "unmute")
        setting(me.host, "sound", "the volume", was, pc.volume, write, lambda a, b: a and b and abs(a[0] - b[0]) < 2 and a[1] == b[1])
    elif act in MEDIA:
        def play():
            import deck                         # here, because it needs the page, and the page needs this file
            if act in ("play", "pause") and deck.playing(window) not in (None, act == "play"):
                raise Gone("The music is as it was already.")
            deck.media(MEDIA[act], window)
        past.add("sound", "the song before" if act in ("next", "previous") else "the music", play)
    elif window is None:
        pass
    elif act == "full screen" and tabs is not None and pc.covers(window.at["window_id"]):
        past.add("window", "Left full screen again.", lambda: window.leave_full() and None)
    elif act in FRAMES:
        windows(me.host, was)
    elif act == "leave full screen":
        past.add("window", "I left full screen. Say full screen to have it again.")
    elif act == "close":
        past.add("window", f"I closed {short(was) or 'that window'}, and a closed window does not come back. I can open it again.")
    elif act == "close tab" and tabs is not None:
        left = {t["id"] for t in window.glance().tabs}

        def reopen():
            now = {t["id"] for t in window.glance().tabs}
            if left - now:              # the browser brings back the one that was closed last, and that is his
                raise Left("You closed another tab since, so I cannot tell which one would come back.")
            window.chord("ctrl+shift+t")
            if not until(lambda: {t["id"] for t in window.glance().tabs} - now, 3):
                raise pc.Trouble("the browser did not bring it back")
        past.add("tab", "the tab I closed", reopen)
    elif act in ("back", "forward") and tabs is not None:
        past.add("page", "Went to the page you had before.", travel(window, "forward" if act == "back" else "back", window.url))


def setting(host, kind, said, was, read, write, same=lambda a, b: a == b, now=None):
    """Something with one value. It goes back only while it still has the value it was given."""
    now = read() if now is None else now
    if was is None or now is None:
        return note(host, kind, f"I changed {said}")
    if same(now, was):
        return note(host, kind, said, gone(f"{big(said)} was like that already, so there is nothing to put back."))

    def back():
        if same(read(), was):
            raise Gone(f"{big(said)} is as it was already.")
        if not same(read(), now):
            raise Left(f"You changed {said} since, so I left it.")
        write(was)
        if not until(lambda: same(read(), was), 1):
            raise pc.Trouble("it did not change")
    note(host, kind, said, back)


# ---- windows ------------------------------------------------------------------
def there(h):
    return bool(native.u.IsWindow(native.w.HWND(h)))


def look(h):
    """How one window is: (handle, small, full or normal, where, where when it is normal)."""
    import system
    return h, "small" if native.u.IsIconic(native.w.HWND(h)) else "full" if native.u.IsZoomed(native.w.HWND(h)) else "normal", system.rect(h, True), win32gui.GetWindowPlacement(h)[4]


def windows(host, was, then=lambda: None, **more):
    """was: look() of each window before. Those that are different now were moved, and only what he left alone since goes back."""
    def name(h):
        text = native.c.create_unicode_buffer(300)
        native.u.GetWindowTextW(native.w.HWND(h), text, 300)
        return short(re.split(r" [-\u2013\u2014] ", text.value)[-1]) or "the window"
    home = lambda box: pc.screen_at(box)[0]
    # A window that fills its screen grows into it for a moment, so there only the screen counts.
    like = lambda a, b: a[1] == b[1] and (a[1] == "small" or a[1] == "full" and home(a[2]) == home(b[2]) or all(abs(x - y) < 16 for x, y in zip(a[2], b[2])))
    pairs = [(old, new) for old in was if there(old[0]) and not like(old, new := look(old[0]))]
    if not pairs:
        return note(host, "window", "", gone("The windows were like that already, so there is nothing to put back."), **more)

    def back():
        import system
        still = [(old, new) for old, new in pairs if there(old[0])]
        until(lambda: all(like(new, look(old[0])) for old, new in still), .5)      # what was put back a moment ago may still be on its way
        now = [(old, new, look(old[0])) for old, new in still]
        his = [name(old[0]) for old, new, at in now if not like(new, at) and not like(old, at)]
        mine = [old for old, new, at in now if like(new, at)]
        system.restore(mine)
        then()
        told = [f"You moved {his[0] if len(his) == 1 else f'{len(his)} windows'} since, so I left {'it' if len(his) == 1 else 'those'}."] if his else []
        if not mine:
            raise Left(told[0]) if told else Gone("The windows are as they were already.")
        return told
    note(host, "window", name(pairs[0][0][0]) if len(pairs) == 1 else f"{len(pairs)} windows", back, **more)


# ---- where he was -------------------------------------------------------------
def travel(window, way, url):
    def back():
        if window.read().url != url:
            raise Left("You went on to another page since, so I stay here.")
        window.travel(way)
    return back


def spot(window):
    """The window, its tab and its address."""
    return window and (window.at["window_id"], next((t["id"] for t in getattr(window, "tabs", ()) if t["selected"]), None), getattr(window, "url", "").split("?")[0])


def same_page(window, was):
    """Does it still show the tab and the site it showed then?"""
    try:
        now = spot(window.read())
    except Exception:                   # closed, or not to be read
        return False
    site = lambda at: re.sub(r"^\w+://(?:www\.)?|/.*", "", at[2])
    return now[1] == was[1] and site(now) == site(was)


def went(me, desktop, was):
    """He was brought somewhere else."""
    now = spot(me.window)
    if not was or not now or was == now:
        return

    def back():
        here = desktop.current()
        at = here and spot(here.read())
        if not at or at[0] != now[0] or now[1] and at[1] != now[1] or was[:2] == now[:2] and at != now:
            raise Left("You have gone somewhere else since, so I stay here.")
        if was[:2] == now[:2]:
            here.travel("back")
        elif not there(was[0]):
            raise Left("The window you came from is closed.")
        else:
            here = desktop.tab(desktop.numbers.get(was[0]), was[1], here, False) if was[1] else desktop.view(desktop.numbers.get(was[0]), True)
        me.window = here
    me.past.add("went", "Went back to where you were.", back)


# ---- controls -----------------------------------------------------------------
def key(row):
    return row["role"], row.get("label") or "", row.get("automation_id") or row.get("hint") or ""


def find(window, row, id, url, read=True):
    """(number, row) of the same control as it is now. The numbers of a page are never used twice; those of an app are counted anew each time."""
    if not there(window.at["window_id"]):
        raise Left("That window is closed.")
    rows = window.read().rows if read else window.rows
    if hasattr(window, "tap"):
        if id in rows:
            return id, rows[id]
        if window.url != url:
            raise Left(f"{short(row.get('label')) or 'That'} was on another page, so I left it.")
    if id in rows and key(rows[id]) == key(row):
        return id, rows[id]
    same = [x for x in rows.items() if key(x[1]) == key(row)]
    return same[0] if len(same) == 1 else (None, None)


def full(window, row):
    """All that is in a box, right now if it is on a page. The rows of a page hold only the first 4000 characters of a long text."""
    if row.get("is_password"):
        return ""
    if row["role"] == "TreeItem":       # set opens and closes it
        return "open" if row.get("open") else "closed"
    if row.get("plain"):
        import page
        try:
            return page.clean(page.paragraphs(row["el"].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange))
        except (page.comtypes.COMError, ValueError, AttributeError):
            pass
    return window.value_of(row) if hasattr(window, "tap") else str(row.get("value") or "")


def cell(window, row):
    """The cell of a table in which this box is open."""
    c = window.rows.get(row.get("parent_index")) if row and row["role"] == "Edit" and not hasattr(window, "tap") else None
    return c if c and c["role"] == "DataItem" else None


def stands(window, row):
    """The cell of a table whose names are only a heading and the number of a row: its heading, the first heading, and what stands in its row. Nothing for any other control."""
    if not row or row["role"] != "DataItem" or hasattr(window, "tap"):
        return None
    heads, lines = small.table(list(window.rows.values()))
    return next(((h, heads[0], dict(line)) for n, line in lines.items() for h in line if h + n == small.bare(row.get("label"))), None)


def moved(window, place, label, ours):
    """The name of that cell as it is now, see small.bare. Tables get sorted, and a cell written into can do that by itself: then another row has its number."""
    head, name, was = place
    lines, same = small.table(list(window.rows.values()))[1], lambda a, b: flat(a).casefold() == flat(b).casefold()
    beside = lambda line: {h: flat(v) for h, v in line.items() if h != head}
    near = [n for n, line in lines.items() if head in line and (same(line.get(name), was.get(name)) if head != name else beside(line) == beside(was))]
    for more in (lambda line: beside(line) == beside(was), lambda line: same(line[head], ours)):         # two rows can have the same name
        near = near if len(near) < 2 else [n for n in near if more(lines[n])] or near
    if not near:
        raise Left("I cannot find that row of the table any more, so I left it.")
    if len(near) > 1 and label not in [head + n for n in near]:
        raise Left("The table has changed since, and I cannot tell which row it was, so I left it.")
    return label if label in [head + n for n in near] else head + near[0]


def boxes(window):
    """What every box of an app says, for when text goes to its cursor: nobody knows beforehand which one that is."""
    out = {}
    for r in window.rows.values():
        if r["role"] in ("Edit", "Document"):
            out.setdefault(key(r), []).append(str(r.get("value") or ""))      # in some programs several have no name, and only their order tells them apart
    return out


def about(me, step, window, row, held=False):
    """The hands are about to do this. held: he had to say yes to it. Gives what to call afterwards, with the step as it really was, or nothing if it failed."""
    do, label, deed = step["do"], short((row or {}).get("label")) or "that", None
    painted = do == "point" or bool((row or {}).get("seen"))
    if me.past.busy or do == "click" and row["role"] in ("Edit", "ComboBox") and not painted or do == "key" and KEYS.fullmatch(step["keys"]) or do == "menu" and len(step["path"]) < 2 and step.get("id") is None:
        pass
    elif do in ("click", "key", "menu", "point"):
        deed = pressed(me, window, "I pressed " + label if do == "click" else f"I pressed {step['keys']}" if do == "key" else f"I chose {short(' > '.join(step['path']))}" if do == "menu" else f"I pressed {short(step['target'])}", None if painted else row, step.get("id"))        # a painted thing is not pressed a second time to undo the first
        if held:                        # what he was asked about has happened now, whatever the button says next
            deed.settle = None
        elif deed and do == "click":
            deed.hint = " Say how it should be and I change it."
    elif painted:
        deed = me.past.add("text", "I wrote that into something that only exists as a picture, so taking it out again is up to you.")
    elif do == "set":
        at = row["parent_index"] if cell(window, row) else step["id"]           # it goes into the cell, see knobs.put, and the box that is open there now can be in another row later
        row = window.rows[at] if at != step["id"] else row
        deed = wrote(me, window, row, at, full(window, row), step["value"], "add" if step.get("add") else "set")
    elif do == "type":
        deed = wrote(me, window, row, row and row["id"], full(window, row) if row else boxes(window), step["text"], "type")

    def done(step):
        if deed and not step:           # it failed, but a box may have made something else of the text, or got a part of it
            now = full(window, row) if row and deed.kind == "text" and deed.back else None
            if now is not None and flat(now) != flat(deed.was):
                deed.ours, deed.whole = now, True
            else:
                me.past.drop(deed)
        elif deed and not painted:
            deed.ours = str(step.get("value", step.get("text")))
            if do == "set" and row["role"] == "TreeItem":
                deed.ours = "open" if knobs.OPEN.get(flat(deed.ours).casefold()) else "closed"
            elif do == "set" and hasattr(window, "tap") and (now := full(window, row)) and flat(deed.ours).casefold() not in flat(now).casefold():
                deed.ours, deed.whole = now, True       # a date, a slider, a drop-down: it says it in its own words
    return done


def wrote(me, window, row, id, was, ours, way="set"):
    """Text goes into a box. way: set (instead of what was there), add (behind it, with a space) or type (at the cursor, over what was marked). Without a row, was is boxes()."""
    from pilot import SHELL_APP, SHELL_BOX, SHELL_WINDOW
    name, url, before = short((row or {}).get("label")) or "the box", getattr(window, "url", ""), was
    if not getattr(me, "past", None):
        return None
    if SHELL_WINDOW.search(native.kind(window.at["window_id"])) or SHELL_APP.search(window.app) or SHELL_BOX.search((row or {}).get("label") or ""):
        return me.past.add("text", "I typed that into a terminal")
    if row and row.get("is_password"):
        return me.past.add("text", "I typed into a password box")
    place = stands(window, row)
    open_in = [(c, stands(window, c)) for r in window.rows.values() if (c := cell(window, r))] if not row else []

    def back():
        ours, how = getattr(deed.ours, "text", deed.ours), "set" if deed.whole else way
        if row:
            at, now = find(window, row, id, url)
            if place:
                label = moved(window, place, small.bare(row["label"]), ours)
                at, now = next(((i, x) for i, x in window.rows.items() if x["role"] == "DataItem" and small.bare(x.get("label")) == label), (None, None))
        elif not there(window.at["window_id"]):
            raise Left("That window is closed.")
        else:                           # the one box that has these words
            hits = [x for x in window.read().rows.items() if x[1]["role"] in ("Edit", "Document") and flat(ours)[:9] in flat(x[1].get("value"))]
            at, now = hits[0] if len(hits) == 1 else (None, None)
            if (c := cell(window, now)) and not any(small.bare(c.get("label")) == (moved(window, p, small.bare(o["label"]), ours) if p else small.bare(o.get("label"))) for o, p in open_in):
                raise Left("That went into another row of the table, so I left it.")
        if now is None:
            raise Left(f"I cannot find {name} any more, so I left it.")
        if now["role"] not in ("Edit", "Document") or hasattr(window, "tap") and knobs.says(window, now) is not None:
            return value(at, now)
        have, was = full(window, now), before
        if not row:
            same, had = [i for i, x in window.rows.items() if x["role"] in ("Edit", "Document") and key(x) == key(now)], before.get(key(now), [""])
            if len(same) != len(had):
                raise Left("There are several boxes like that one, and I cannot tell what stood in it, so I left it.")
            was = had[same.index(at)]
        cut = ours is not deed.ours     # he said stop while it was being written: as much of it as is there
        if cut:
            start = "" if how == "set" else flat(was)
            tail = flat(have)[len(start):].strip() if flat(have).startswith(start) else ""
            n = bisect.bisect(range(len(ours)), -1, key=lambda n: -(ours[:n + 1] in have))
            ours = tail if tail and flat(ours).startswith(tail) else ours[:n] if n > 7 else ours
        mine = list(re.finditer(r"\s+".join(map(re.escape, ours.split())), have)) if ours.strip() else []
        if how != "set":                # the same words may have been there before: mine are those without which it is as it was
            mine = [m for m in mine if flat(have[:m.start()] + have[m.end():]) == flat(was)][-1:] or mine
        if flat(have) == flat(was):
            raise Gone(f"{big(name)} is as it was already.")
        if flat(have) == flat(ours):
            part, instead, want = None, was, was
        elif len(mine) == 1:            # he wrote on, or it stands beside his own words: only my part goes
            part, left, right = mine[0][0], have[:mine[0].start()], have[mine[0].end():]
            marked = was.startswith(left) and was.endswith(right) and was[len(left):len(was) - len(right)]
            if how == "type" and not marked and flat(was) not in flat(left + right):
                raise Left(f"You changed {name} since, so I left it.")
            if cut and how == "add" and flat(was) not in flat(left + right):
                raise Left(f"I cannot tell which part of {name} is mine, so I left it.")
            instead = was if how == "set" else how == "type" and marked or ""
            want = left + instead + (right[1:] if not instead and left[-1:] == right[:1] == " " else right)
            want = was if flat(want) == flat(was) else want
        else:
            raise Left(f"I cannot tell which part of {name} is mine, so I left it." if mine else f"You changed {name} since, so I left it.")
        if hasattr(window, "tap"):
            swap(window, now, part, instead, want, how == "add", part and left)
        else:
            me.act(dict(do="set", id=at, value=want), window)

    def value(at, now):                 # a drop-down, a slider, a number: it may have rounded what it was given
        have, new, old = (flat(x).casefold() for x in (full(window, now), getattr(deed.ours, "text", deed.ours), before))
        try:
            mine = abs(float(have) - float(new)) <= abs(float(have) - float(old)) / 4
        except ValueError:
            mine = have == new
        if have == old:
            raise Gone(f"{big(name)} is as it was already.")
        if not mine:
            raise Left(f"You changed {name} since, so I left it.")
        me.act(dict(do="set", id=at, value=before), window)

    deed = me.past.add("text", name if row and row["role"] not in ("Edit", "Document") else f"the text in {name}", back, ours=ours if hasattr(ours, "text") else str(ours), was=was, whole=False)
    return deed


def swap(window, row, part, instead, want, gap, left):
    """In a box of a page: mark my part of the text, or all of it, and type over it what was there before. The rest keeps its looks."""
    import page
    fox = getattr(window, "fox", False)

    def shows():
        now = full(window, row)
        return "".join(now.split()) == "".join(want.split()) and ("\n" in now or "\n" not in want.strip())

    def anew():                         # Firefox: the box is given all of its text, line breaks and all
        with contextlib.suppress(page.Stop):        # an editor may keep one line break more or less, and what counts is looked at here
            window.put(row, want)
        if not until(shows, 1.5):
            raise pc.Trouble("the box does not show it")
    if fox and not page.gecko.wake(window.at["window_id"]):         # he is in another window of it, and that one gets everything that is typed
        if part is not None and window.mixed(row):
            raise Held("While you are in another window of Firefox I can only replace all of that text, and its links and pictures would be lost. Go to the one with the text and say it again.")
        return anew()
    if fox and not (mine := window.aim(row, window.point(row))):              # the press was lost, and the cursor is still where he was writing
        if part is not None and window.mixed(row):
            raise Held(f"{short(row['label']) or 'The box'} did not take the cursor, so I left it as it is. Say it again.")
        return anew()
    if not fox:
        window.tap(*window.point(row))
        time.sleep(.06)
    try:
        doc = row["el"].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange
        mark = doc
        if part is not None:
            lines = [x.strip() for x in part.split("\n") if x.strip()]
            mark, rest = doc.FindText(lines[0], False, False), doc.Clone()
            for _ in range(left.count(lines[0])):       # the same words stand before mine
                rest.MoveEndpointByRange(0, mark, 1)
                mark = rest.FindText(lines[0], False, False)
            if len(lines) > 1:
                rest = doc.Clone()
                rest.MoveEndpointByRange(0, mark, 1)
                mark.MoveEndpointByRange(1, rest.FindText(lines[-1], False, False), 1)
            if gap:
                wider = mark.Clone()
                wider.MoveEndpointByUnit(0, 0, -1)
                mark = wider if flat(wider.GetText(-1)) == flat(part) else mark
            if flat(mark.GetText(-1)) != flat(part):
                raise ValueError
        mark.Select()
        time.sleep(.2)                  # some editors notice a selection only a moment later
    except (page.comtypes.COMError, ValueError, AttributeError):
        if part is not None:
            raise Left(f"I cannot take just my part out of {short(row['label']) or 'the box'}, so I left it.")
        return anew() if fox else window.set(row, instead)
    many, there = window.lines(row) or fox and "\n" in instead, lambda: not fox or window.cursor_in(row, mine)          # a text with line breaks can only have stood in a box that has lines
    if not there():
        raise Held(f"You went to another box meanwhile, so I left {short(row['label']) or 'that one'} as it is. Say it again.")
    window.write(instead, many, **dict(still=there) if fox else {}) if instead else window.key("backspace")
    if not until(shows, 1.5 + len(instead) / 500):
        raise pc.Trouble("the words are back, but not the line breaks between them" if "".join(full(window, row).split()) == "".join(want.split()) else "the box does not show it")


def pressed(me, window, said, row=None, id=None):
    """A button, a link, a tick or a key is about to be pressed. What that does can only be seen a moment later, so settle() decides then how it goes back."""
    state = lambda r: (re.sub(r"\d+", "", r.get("label") or ""), r.get("selected"))
    url, web, was = getattr(window, "url", ""), hasattr(window, "tap"), row and state(row)
    pick = bool(row) and row["role"] in PICKS
    chosen = [(i, key(r)) for i, r in window.rows.items() if pick and r["role"] == row["role"] and r.get("selected")]
    deed = me.past.add("pick" if pick else "click", said)
    if deed is None:
        return None

    def settle(late=False):
        if web and not late and window.url != url:
            deed.kind, deed.said, deed.back, deed.settle = "page", "Went back to the page before.", travel(window, "back", window.url), None
            return
        try:
            at, now = find(window, row, id, url, late) if row else (None, None)
            if row and now is None and web:         # the page drew it anew, with its other name on it
                same = [x for x in window.rows.items() if x[1]["role"] == row["role"] and x[1]["at"][:2] == row["at"][:2]]
                at, now = same[0] if len(same) == 1 else (None, None)
        except Exception:
            return
        if now is None or state(now) == was:
            return
        old = [(i, k) for i, k in chosen if (r := window.rows.get(i)) and key(r) == k and not r.get("selected")]
        if pick and len(old) != 1 or not pick and now.get("selected") == was[1] and not switch(was[0], now["label"]):
            return
        (target, name), left = old[0] if pick else (at, None), state(now)

        def back():
            n, r = find(window, now, at, url)
            if r is None or state(r) != left:
                raise Gone(f"{big(short(row['label']))} is as it was already.") if r and state(r) == was else Left(f"{big(short(row['label']))} is different again since, so I left it.")
            if pick:
                n = target if key(window.rows.get(target) or r) == name else next((i for i, x in window.rows.items() if key(x) == name), None)
            me.act(dict(do="click", id=n), window)
            if not until(lambda: (r := find(window, now, at, url)[1]) is None or state(r) == was, 1.5):
                raise Left(f"I pressed {short(now['label'])} again, but it did not go back. It may be asking you something.")
        deed.kind, deed.said, deed.back, deed.settle = "click", short(row["label"]), back, None
    deed.settle = settle
    return deed


def switch(a, b):
    a, b = set(re.findall(r"\w+", a.casefold())), set(re.findall(r"\w+", b.casefold()))
    gone, come = a - b, b - a
    return any(x in gone and y in come or y in gone and x in come for x, y in SIDES) or any("un" + x in come for x in gone) or any("un" + x in gone for x in come)


def finished(me):
    """A request is over, and the window was just read: what its presses did can be seen in it."""
    for d in me.past.done:
        if d.settle and d.job == me.past.job:
            d.settle()


# ---- files --------------------------------------------------------------------
WORDS = re.compile(r"(?i)\b(?:undo|revert|reverse|restore|(?:put|bring|get|take|move|change|set)\b.{0,60}\bback|go back to (?:how|what|the way))\b")


def his_order(host, what):
    """He asked for it in his own words, or he says yes now."""
    if not WORDS.search(getattr(host, "said", "") or "") and not host.approve(what):
        raise PermissionError(what)


def known(host, moved, folders):
    """The files he found keep their numbers, and these folders are looked through again."""
    if s := (getattr(host, "addons", None) or {}).get("system"):
        s.found = [moved.get(os.path.normcase(p), p) for p in s.found]
        s.files.dirty |= set(folders)


def files(host, pairs, said, ask=None, **more):
    """Moved or renamed: [(from, to)]. ask: the question for files that he did not move himself."""
    pairs = [(str(a), str(b)) for a, b in pairs]
    name, place = os.path.basename, lambda p: os.path.basename(os.path.dirname(p)) or p

    def back():
        if not ask:
            his_order(host, f"Put back {said}")
        elif not host.approve(ask, ", ".join(sorted({place(b) for _, b in pairs}))[:180]):
            raise PermissionError(said)
        bad, moved = [], {}
        for a, b in reversed(pairs):
            if not os.path.exists(b):
                bad += [] if os.path.exists(a) else [f"{name(b)} is not in {place(b)} any more."]
            elif os.path.exists(a) and os.path.normcase(a) != os.path.normcase(b):
                bad.append(f"There is another {name(a)} in {place(a)} now, so I left both.")
            else:
                try:
                    os.makedirs(os.path.dirname(a), exist_ok=True)
                    shutil.move(b, a)
                    moved[os.path.normcase(b)] = a
                except OSError as e:
                    bad.append(f"{name(b)} stays in {place(b)}: " + ("it is open in another program." if getattr(e, "winerror", 0) == 32 else f"Windows said no, {e.strerror or e}."))
        known(host, moved, {os.path.dirname(p) for pair in pairs for p in pair})
        if not moved:
            raise Left(" ".join(bad[:3])) if bad else Gone(f"{big(said)} {'is' if len(pairs) == 1 else 'are'} back already.")
        return bad
    note(host, "files", said, back, **more)


def folder(host, path):
    """A folder made for a move. It goes again, if nothing else is in it."""
    def back():
        try:
            os.rmdir(path)
        except OSError:
            raise Gone
    note(host, "files", "", back)


def recycled(host, paths, **more):
    """Put into the Recycle Bin, and out of it again."""
    paths = [str(p) for p in paths]
    said, at = os.path.basename(paths[0]) if len(paths) == 1 else f"{len(paths)} files", time.time() - 60
    import system                               # which ones they are is looked up now: later there can be others from the same place
    at_ = {p: system.really_at(p) for p in paths}
    now = {d: system.bin_notes(d, 100 + len(paths)) for d in {os.path.splitdrive(x)[0] for x in at_.values()}}
    notes = {p: n.name for p, x in at_.items() if (n := now[os.path.splitdrive(x)[0]].get(x.casefold()))}

    def back():
        his_order(host, f"Take {said} out of the Recycle Bin")
        bad, held, count = [], [], len(paths)
        for path in paths:
            name = os.path.basename(path)
            try:
                info = system.binned(path, notes.get(path), at)
                if info and os.path.lexists(path):
                    bad.append(f"There is another {name} there now. The old one is still in the Recycle Bin.")
                elif not system.unbin(path, info):
                    bad.append(f"{name} is not in the Recycle Bin any more.")
            except OSError:                         # the others come back all the same
                bad.append(f"{name} is still in the Recycle Bin. Windows did not let me take it out.")
                held.append(path)
        known(host, {}, {os.path.dirname(p) for p in paths})
        if held:
            paths[:] = held                         # only these are left to do
            raise Held((f"Put back {count - len(bad)} of {count} files. " if len(bad) < count else "") + " ".join(bad[:3]))
        if len(bad) == len(paths):
            raise Left(" ".join(bad[:3]))
        return bad
    note(host, "files", said, back, **more)


def made(host, path, what):
    """New files. Taking that back means deleting them, so that asks."""
    paths = [str(p) for p in (path if isinstance(path, (list, tuple)) else [path])]
    base = os.path.basename

    def state(p):
        inside = set()                          # stays empty for a file. A folder itself does not tell that a file in it was saved again
        for at, folders, some in os.walk(p):
            inside.update((at, x) for x in folders)
            for x in some:
                try:
                    s = os.lstat(os.path.join(at, x))
                    inside.add((at, x, s.st_size, s.st_mtime_ns))
                except OSError:                 # its path is too long for Windows, or it is just going
                    inside.add((at, x))
        return os.path.getsize(p), os.path.getmtime(p), hash(frozenset(inside))
    was, name, it = {p: state(p) for p in paths}, base(paths[0]) if len(paths) == 1 else f"{len(paths)} files", "it" if len(paths) == 1 else "them"

    def back():
        import system
        here = [p for p in paths if os.path.exists(p)]
        if not here:
            raise Gone(f"{name} {'is' if it == 'it' else 'are'} gone already.")
        mine = [p for p in here if state(p) == was[p]]
        if not mine:
            raise Left(f"You changed {name} since, so I left {it}.")
        system.bin_takes(mine)
        if not host.approve(f"Move {base(mine[0]) if len(mine) == 1 else f'{len(mine)} files'} to the Recycle Bin", f"{what}, in {base(os.path.dirname(mine[0]))}" + (": " + ", ".join(map(base, mine)) if len(mine) > 1 else "")):
            raise PermissionError(name)
        system.recycle(*mine)
        known(host, {}, {os.path.dirname(p) for p in mine})
        return [f"You changed {base(p)} since, so I left it." for p in here if p not in mine]
    note(host, "files", f"Put {what} in the Recycle Bin.", back)
