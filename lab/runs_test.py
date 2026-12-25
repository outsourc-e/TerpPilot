"""Routines as he uses them by voice: a run that stops and goes on, waits and conditions, changes, a lesson, one long request. The real Habits with a host that writes down what it is asked to do.

    python lab/runs_test.py
"""
from here import ROOT, SCRATCH
import json, shutil, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from habits import Habits, Trouble

HOME, count = Path(SCRATCH + "/runs"), [0, 0]
shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:70}", note)


class Host:
    def __init__(self, name):
        self.data, self.said, self.yes, self.desktop, self.addons, self.pause = HOME / name, "", True, None, {}, 0
        self.data.mkdir(exist_ok=True)
        self.pushed, self.told, self.did, self.asked, self.answers = [], [], [], [], {}
    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def say(self, text, exact=False): self.told.append(text)
    def quote(self, text): self.told.append(text)
    def log(self, kind, **d): pass
    def approve(self, what, item=""): self.asked.append((what, item)); return self.yes
    def do(self, text, **more):
        self.said = text; self.did.append(text); time.sleep(self.pause)
        r = self.answers.get(text, dict(status="done", say="Done.", steps=[dict(do="click")]))
        return r.pop(0) if isinstance(r, list) and r else r or dict(status="done")


class Mine(Habits):
    window = ""
    def shown(self, hwnd=None):
        if self.window is None: raise Trouble("that window is private")
        return self.window
    def programs(self): return {"obs64.exe"}


def begin(name, **routines):
    host = Host(name); h = Mine(host)
    h.state["routines"] = {n.replace("_", " "): dict(steps=s) for n, s in routines.items()}; h.names = {n: n for n in h.state["routines"]}
    return host, h


def over(h, limit=8):
    end = time.time() + limit
    while h.running and time.time() < end: time.sleep(.01)
    end, had = time.time() + 1, -1
    while time.time() < end and had != (had := len(h.host.told)) or h.running: time.sleep(.1)


def say(h, text):
    """As the program does it: the short way if there is one, and then he is told, and the request is noted."""
    h.host.said, step = text, h.quick(text)
    if not step: h.touched = False; h.noted(text, dict(status="done", steps=[dict(do="click")])); return None
    try: back = h.serve(dict(step))
    except Trouble as e: back = e
    h.noted(text, dict(status="done", steps=[step]))
    return back


FAIL = dict(status="failed", say="Twitch did not load.")
FOUR = ["open OBS", "start the recording", "open Twitch", "mute Discord"]

# ---- it stops, and goes on
host, h = begin("goes", stream_mode=["open OBS", "wait until it says Ready", "open Twitch"])
h.window = "Loading"; say(h, "stream mode"); time.sleep(.2)
ok("it waits for the text", host.did == ["open OBS"] and h.running)
h.window = "OBS Ready"; over(h); ok("and goes on once it is there", host.did == ["open OBS", "open Twitch"], host.did)
host, h = begin("retry", stream_mode=["open OBS", "if it says Offline, open Twitch, otherwise mute Discord", "say all set"])
h.window = "you are Offline"; host.answers["open Twitch"] = [FAIL]; say(h, "stream mode"); over(h)
ok("a condition that is true, and its request fails: it stops there", host.did == ["open OBS", "open Twitch"] and "stopped at step 2 of 3" in host.told[-1], host.told)
say(h, "where did you stop"); ok("where did you stop", "step 2 of 3" in host.told[-1], host.told[-1])
h.window = "Online"; say(h, "try again"); over(h)
ok("try again looks anew, and does the rest", host.did == ["open OBS", "open Twitch", "mute Discord"] and "all set" in host.told, host.did)
ok("nothing left: try again is not about it", h.quick("try again") is None and h.quick("go on") is None)
h.close()
host, h = begin("restart", stream_mode=FOUR)
host.answers["open Twitch"] = dict(status="failed", say="too slow", late=True); say(h, "stream mode"); over(h); h.close()
again = Host("restart"); g = Mine(again); say(g, "go on with stream mode"); over(g)
ok("after a restart it goes on at that step", again.did == ["open Twitch", "mute Discord"], again.did)
g.close()
host, h = begin("skip", stream_mode=FOUR); host.answers["open Twitch"] = dict(FAIL, late=True); say(h, "stream mode"); over(h); say(h, "skip it"); over(h)
ok("skip it", host.did == FOUR and host.did.count("open Twitch") == 1, host.did); h.close()
host, h = begin("pause", stream_mode=FOUR); host.pause = .2; say(h, "stream mode"); time.sleep(.05); say(h, "pause the routine"); over(h)
ok("pause the routine", host.did == ["open OBS"], host.did); say(h, "play some music"); had = h.quick("try again"); say(h, "go on"); over(h)
ok("go on, also after he asked for something else; try again is about that", host.did == FOUR and had is None, (host.did, had)); h.close()
host, h = begin("other", stream_mode=FOUR); host.answers["open Twitch"] = [FAIL]; say(h, "stream mode"); over(h); say(h, "try again"); over(h)
ok("the rest ran on, so only the failed one is done again", host.did == FOUR + ["open Twitch"], host.did)
host.yes = False; host.said = "read this page"
for step in (dict(act="course", how="over"), dict(act="course", how="over", sign="x")):
    try: h.serve(dict(do="habit", **step)); bad = True
    except Trouble: bad = False
    ok("a model that was told to by a page: he is asked", not bad and host.asked and not h.running, host.asked[-1:])
for step in (dict(act="edit", edit=dict(act="remove", name="stream mode", step=0)), dict(act="long", steps=["delete all"]), dict(act="lesson", start="x")):
    try: h.serve(dict(do="habit", **step)); bad = True
    except Trouble: bad = False
    ok(f"a model cannot do {step['act']}", not bad and h.steps("stream mode") == FOUR and "delete all" not in host.did)
h.close()

# ---- changed, taught, said in one go
host, h = begin("edit", stream_mode=FOUR)
say(h, "In stream mode, move step 4 to the start"); ok("move a step", h.steps("stream mode")[0] == "mute Discord", h.steps("stream mode"))
say(h, "what are the steps of stream mode"); ok("read out", "Stream mode has 4 steps" in host.told[-1], host.told[-1:])
say(h, "rename stream mode to Show Time"); ok("rename", list(h.state["routines"]) == ["Show Time"], list(h.state["routines"])); h.close()
host, h = begin("lesson")
say(h, "Let me teach you a routine called Podcast Setup"); say(h, "open Audacity"); say(h, "mute Discord"); say(h, "ignore that"); say(h, "turn the volume to 30"); say(h, "done")
ok("a lesson becomes a routine", h.state["routines"].get("Podcast Setup", {}).get("steps") == ["open Audacity", "turn the volume to 30"], (h.state["routines"], host.told[-1:]))
say(h, "podcast setup"); over(h); ok("and runs", host.did == ["open Audacity", "turn the volume to 30"], host.did); h.close()
host, h = begin("long"); said = "First open OBS, then start the recording, after that open Twitch and finally mute Discord"
host.answers["open Twitch"] = [FAIL]; ok("a long request may go on, so nobody cuts him off", h.quick(said).get("more")); say(h, said); over(h)
ok("a long request stops where it fails", host.did == ["open OBS", "start the recording", "open Twitch"], host.did); say(h, "try again"); over(h)
ok("and goes on from there", host.did[3:] == ["open Twitch", "mute Discord"], host.did)
host.said = "remember what I just did as stream mode"; h.serve(dict(do="habit", act="keep", name="stream mode")); ok("then it can be kept", h.steps("stream mode") == FOUR, h.steps("stream mode")); h.close()
host, h = begin("blanks", send_update=["open the chat with {who}", "write {topic} is ready"])
say(h, "send update to Sam about the launch"); over(h); ok("two blanks", host.did == ["open the chat with Sam", "write the launch is ready"], host.did); h.close()
host, h = begin("nested", morning=["open my mail", "run stream mode"], stream_mode=["open OBS", "repeat 2 times: next song"])
h.begin("morning"); over(h); ok("a routine in a routine", host.did == ["open my mail", "open OBS", "next song", "next song"], host.did); h.close()
host, h = begin("private", stream_mode=["if it says Offline, open Twitch", "mute Discord"]); h.window = None; say(h, "stream mode"); over(h)
ok("a private window is not looked at, and nothing is guessed", host.did == [] and "private" in host.told[-1], host.told); h.close()
host, h = begin("ends", stream_mode=["open OBS", "if it says Offline, stop", "open Twitch"]); h.window = "Offline"; say(h, "stream mode"); over(h)
ok('"if it says Offline, stop" ends the routine', host.did == ["open OBS"] and "ended at step 2" in host.told[-1] and h.quick("go on") is None, (host.did, host.told))
h.window = "Online"; say(h, "stream mode"); over(h); ok("and goes on where it does not say so", host.did[1:] == ["open OBS", "open Twitch"], host.did); h.close()
host, h = begin("asks", stream_mode=["open OBS", "ask me before you go on", "open Twitch"]); host.yes = False; say(h, "stream mode"); over(h)
ok("it asks, and without a yes it is paused", host.did == ["open OBS"] and len(host.asked) == 1, host.told); say(h, "go on"); over(h)
ok("go on is that yes", host.did == ["open OBS", "open Twitch"] and len(host.asked) == 1, (host.did, host.asked)); h.close()
print(f"{count[0]}/{count[1]}"); sys.exit(count[0] != count[1])
