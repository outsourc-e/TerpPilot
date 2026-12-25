"""The program without a desktop, a microphone or a brain: what is said when, what waits, what a yes counts for."""
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fake import FakeDesktop, FakeScreen, row  # noqa: E402
from terp.app import Assistant, corrects  # noqa: E402
from terp.core import Outcome, Trouble  # noqa: E402
from terp.services import LinuxServices  # noqa: E402
from terp.wiring import Parts  # noqa: E402


class Pilot:
    """Does what the test says: `does` maps a goal to an Outcome, None, or a function(pilot, goal)."""

    def __init__(self):
        self.does, self.ran, self.quick, self.talk = {}, [], [], []
        self._halted = threading.Event()
        self.rolling, self.choice = False, False
        self.app = None

    halted = property(lambda s: s._halted.is_set())

    def run(self, goal, *, quick=False, armed=False, more=False, picture=None, talk=()):
        self.ran.append(goal)
        self.quick.append(quick)
        self.talk.append(talk)
        got = self.does.get(goal, None if quick else Outcome("done", f"Did {goal}"))
        got = got(self, goal) if callable(got) else got
        return Outcome("stopped", "Stopped") if self.halted else got

    def arm(self): self._halted.clear()
    def halt(self): self._halted.set()
    def stop_rolling(self): self.rolling = False
    def chooses(self, t): return False
    def may_choose(self, t): return False
    def drop_choice(self): pass
    def look_again(self): pass
    def keep(self, back): pass


class Voice:
    def __init__(self): self.said, self.did, self.trouble = [], [], ""
    def say(self, t): self.said.append(t)
    def __getattr__(self, name): return lambda *a, **k: self.did.append(name)


class Brains:
    resets = 0
    def reset(self): self.resets += 1
    def warm(self): pass


class Settings(dict):
    def set(self, **new): self.update(new)


def until(fn, seconds=4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if fn():
            return True
        time.sleep(.01)
    return False


def hold(seconds=5):
    """A job that lasts until somebody halts it."""
    def go(p, goal):
        p._halted.wait(seconds)
        return Outcome("stopped", "Stopped")
    return go


@pytest.fixture
def terp(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    s = Settings(ready=True, speaks=True, ears="local", hotkey="", sounds=False, history=True, history_days=30)
    p, v = Pilot(), Voice()
    d = FakeDesktop(FakeScreen([row(1, "area", "Message"), row(2, "field", "Password", secret=True)]))
    d.s.at = 1

    def typed(screen, text):
        r = screen.row(screen.at)
        screen.swap(r.id, value=r.value + text)
    d.s.on_type = typed
    parts = Parts(s, made=dict(services=LinuxServices(settings=s, practice=True), desktop=d, pilot=p, voice=v, keys=None, brains=Brains()), tests=True)
    a = Assistant(parts)
    a.pilot, a.v, a.d = p, v, d
    a.start()
    assert until(lambda: all(e.is_set() for e in parts.events.values()))
    yield a
    a.close()


def idle(a): return until(lambda: not a.job and not a.waiting and a.state()["phase"] in ("asleep", "listening"))
def say(a, text, voice=True):
    """As the voice brings it."""
    a.voice_is("hearing")
    a.heard(text, False)
    a.voice_is("reading")
    a.heard(text, True)
    a.voice_is("listening")


def call(a):
    a.talk()
    assert until(lambda: a.state()["open"])


def test_typed(terp):
    terp.said("rename the file")
    assert until(lambda: terp.pilot.ran) and idle(terp)
    assert terp.state()["line"] == "Did rename the file" and terp.v.said == ["Did rename the file"]
    assert until(lambda: [h["goal"] for h in terp.history()] == ["rename the file"])


def test_one_at_a_time(terp):
    terp.pilot.does["first"] = lambda p, g: time.sleep(.2) or Outcome("done", "One")
    terp.said("first")
    terp.said("second")
    assert until(lambda: terp.state()["next"] == ["second"])
    assert idle(terp) and terp.pilot.ran == ["first", "second"]


def test_correction(terp):
    terp.pilot.does["press the red button"] = hold()
    terp.pilot.does["press the red button\n(Corrected by the user: no, the blue one)"] = Outcome("done", "Pressed blue")
    terp.said("press the red button")
    assert until(lambda: terp.pilot.ran)
    terp.tell("step", text="Opened the page", ok=True)
    began = time.monotonic()
    terp.said("no, the blue one")
    assert until(lambda: len(terp.pilot.ran) == 3)                          # "the blue one" by itself is tried first, as a short command
    assert time.monotonic() - began < 1
    assert terp.pilot.ran[1:] == ["the blue one", "press the red button\n(Corrected by the user: no, the blue one)"]
    assert "Opened the page" in terp.pilot.talk[2][-1]                      # what was done goes along as talk, not as the user's words
    assert "Opened the page" not in terp.pilot.ran[2]


@pytest.mark.parametrize("text, is_", [("no, the blue one", True), ("actually make it four", True), ("I meant Bob", True), ("not that one", True), ("open Firefox", False), ("and then send it", False),
                                       ("what is the time", False), ("no wait, make that four", True), ("put it in the red folder instead", True), ("note that down", False), ("nothing else", False)])
def test_what_corrects(text, is_):
    assert corrects(text) is is_


def test_stop(terp):
    terp.pilot.does["long one"] = hold()
    terp.said("long one")
    terp.said("after that")
    assert until(lambda: terp.pilot.ran and terp.waiting)
    began = time.monotonic()
    terp.said("stop")
    assert idle(terp) and time.monotonic() - began < .5
    assert terp.pilot.ran == ["long one"] and terp.pilot.halted


def test_stop_by_partial_words(terp):
    terp.pilot.does["long one"] = hold()
    call(terp)
    say(terp, "long one")
    assert until(lambda: terp.pilot.ran == ["long one"])
    terp.voice_is("hearing")
    terp.heard("stop", False)                                               # no waiting for the pause
    assert idle(terp) and terp.pilot.halted
    terp.heard("stop", True)
    time.sleep(.05)
    assert terp.pilot.ran == ["long one"]


def asks(q="Send the message to Ada: “See you”", then="Sent"):
    def go(p, goal):
        return Outcome("done", then) if p.app.approve(q) else Outcome("declined", "I left it")
    return go


def held(terp, goal="send it", **k):
    terp.pilot.app = terp
    terp.pilot.does[goal] = asks(**k)
    terp.said(goal)
    assert until(lambda: terp.state()["phase"] == "holding")


def test_yes_by_voice(terp):
    call(terp)
    held(terp)
    assert terp.v.said[-1].endswith("Should I?")
    say(terp, "yes")
    assert idle(terp) and terp.state()["line"] == "Sent"


def test_a_yes_that_began_before_the_question(terp):
    call(terp)
    terp.pilot.app = terp
    terp.pilot.does["send it"] = asks()
    terp.voice_is("hearing")
    terp.said("send it")
    assert until(lambda: terp.state()["phase"] == "holding")
    terp.heard("yes", True)
    time.sleep(.1)
    assert terp.state()["phase"] == "holding"
    say(terp, "yes")
    assert idle(terp) and terp.state()["line"] == "Sent"


def test_terp_hears_itself(terp):
    call(terp)
    held(terp, q="Send “yes” to Ada")
    terp.voice_is("speaking")
    terp.heard("yes", True)
    time.sleep(.1)
    assert terp.state()["phase"] == "holding"


def test_yes_to_something_else(terp):
    held(terp, q="Delete the folder Photos")
    time.sleep(.65)
    terp.said("send it")
    time.sleep(.1)
    assert terp.state()["phase"] == "holding" and terp.state()["sub"] == "Please say yes or no"
    terp.said("yes")
    assert idle(terp) and terp.state()["line"] == "Sent"


def test_click(terp):
    held(terp)
    asked = terp.state()["asked"]
    terp.answer(True, asked)                                                # it was on its way when the question came up
    terp.answer(True, asked - 5)                                            # to an older question
    time.sleep(.1)
    assert terp.state()["phase"] == "holding"
    time.sleep(.6)
    terp.answer(True, asked)
    assert idle(terp) and terp.state()["line"] == "Sent"


def test_no_and_something_else(terp):
    held(terp)
    terp.said("no, send it to Bob instead")
    assert until(lambda: len(terp.pilot.ran) >= 3) and idle(terp)
    assert terp.pilot.ran[-1] == "send it\n(Corrected by the user: no, send it to Bob instead)"


def test_an_old_question_ends(terp, monkeypatch):
    monkeypatch.setattr("terp.app.STALE", .3)
    held(terp)
    assert idle(terp) and terp.state()["line"] == "I left it"


def test_a_button_never_answers(terp):
    held(terp)
    time.sleep(.65)
    terp.request("yes")
    time.sleep(.1)
    assert terp.state()["phase"] == "holding"


def test_routine(terp):
    terp.parts.services.routines.add("stream mode", ["open OBS", "mute the sound"])
    terp.said("stream mode")
    assert until(lambda: len(terp.pilot.ran) == 2) and idle(terp)
    assert terp.pilot.ran == ["open OBS", "mute the sound"]


def test_routine_ends_with_what_fails(terp):
    terp.parts.services.routines.add("stream mode", ["open OBS", "mute the sound"])
    terp.pilot.does["open OBS"] = Outcome("fail", "There is no OBS")
    terp.said("stream mode")
    assert until(lambda: terp.pilot.ran) and idle(terp)
    assert terp.pilot.ran == ["open OBS"]


def test_half_a_sentence_is_done_early_and_once(terp):
    terp.pilot.does["scroll down"] = Outcome("done", "Scrolled")
    call(terp)
    terp.voice_is("hearing")
    terp.heard("scroll down", False)
    terp.half("scroll down")
    assert until(lambda: terp.pilot.ran == ["scroll down"]) and terp.pilot.quick == [True]
    terp.heard("Scroll down.", True)
    time.sleep(.1)
    assert terp.pilot.ran == ["scroll down"]


def test_the_rest_after_a_short_command(terp):
    terp.pilot.does["scroll down"] = lambda p, g: time.sleep(.1) or Outcome("done", "Scrolled")
    call(terp)
    terp.half("scroll down")
    terp.heard("scroll down and write a letter", True)
    assert until(lambda: len(terp.pilot.ran) == 2) and terp.pilot.ran[1] == "write a letter"


def test_no_short_command_after_all(terp):
    call(terp)
    terp.half("close the big window")
    terp.heard("close the big window that is on the left", True)
    assert until(lambda: "close the big window that is on the left" in terp.pilot.ran) and idle(terp)


def test_push_to_talk(terp):
    terp.key(True)
    assert until(lambda: terp.state()["open"])
    time.sleep(.45)
    terp.voice_is("hearing")
    terp.heard("write a", False)
    terp.key(False)
    time.sleep(.1)
    terp.heard("write a letter", True)
    terp.voice_is("listening")
    assert until(lambda: not terp.state()["open"]) and terp.pilot.ran == ["write a letter"]
    assert terp.state()["line"] == "Did write a letter"                     # what came of it stays to be read


def test_tap(terp):
    terp.key(True), terp.key(False)
    time.sleep(.5)
    assert terp.state()["open"]
    terp.key(True), terp.key(False)
    assert until(lambda: not terp.state()["open"])


def test_goodbye(terp):
    call(terp)
    say(terp, "thanks, bye")
    assert until(lambda: not terp.state()["open"]) and terp.pilot.ran == []


def test_dictation(terp):
    call(terp)
    say(terp, "start dictation")
    assert until(lambda: terp.state()["dictating"])
    say(terp, "Dear Ada")
    say(terp, "see you soon")
    assert until(lambda: terp.d.s.row(1).value == "Dear Ada see you soon ")
    say(terp, "scratch that")
    assert until(lambda: terp.d.s.row(1).value == "Dear Ada ")
    say(terp, "done")
    assert until(lambda: not terp.state()["dictating"]) and terp.pilot.ran == []


def test_no_dictation_into_a_password(terp):
    terp.d.s.at = 2
    call(terp)
    say(terp, "start dictation")
    say(terp, "hello there")
    assert until(lambda: terp.state()["failed"]) and terp.d.s.did == [] and not terp.state()["dictating"]


def test_another_program(terp):
    got = []
    terp.pilot.does["job of theirs"] = hold()
    terp.request("job of theirs", source="codex", done=got.append)
    assert until(lambda: terp.pilot.ran)
    terp.said("mine")                                                       # the user comes first
    assert until(lambda: "mine" in terp.pilot.ran) and idle(terp)
    assert got and got[0].status == "stopped"


def test_the_question_says_who_asked(terp):
    terp.pilot.app = terp
    terp.pilot.does["x"] = asks()
    terp.request("x", source="codex")
    assert until(lambda: terp.state()["phase"] == "holding") and "codex" in terp.state()["question"]


def test_timer_waits_for_the_job(terp):
    terp.pilot.does["long"] = lambda p, g: time.sleep(.3) or Outcome("done", "Over")
    terp.said("long")
    assert until(lambda: terp.pilot.ran)
    terp.ring(type("R", (), dict(words="The pasta is ready")))
    time.sleep(.05)
    assert terp.state()["line"] != "The pasta is ready"
    assert until(lambda: terp.state()["line"] == "The pasta is ready") and terp.v.said[-1] == "The pasta is ready"


def test_locked_screen(terp):
    call(terp)
    held(terp)
    terp.away(True)
    assert until(lambda: not terp.state()["open"] and terp.state()["phase"] == "asleep")
    assert terp.pilot.ran == ["send it"] and terp.state()["locked"]


def test_escape_twice(terp):
    terp.pilot.does["long"] = hold()
    terp.said("long")
    assert until(lambda: terp.pilot.ran)
    terp.escape()
    time.sleep(.05)
    assert terp.busy
    terp.escape()
    assert idle(terp) and terp.pilot.halted


def test_errors_are_sentences_and_the_log_keeps_no_words(terp, tmp_path):
    def boom(p, g):
        raise ValueError("the secret letter")
    terp.pilot.does["break"] = boom
    terp.said("break")
    assert until(lambda: terp.state()["failed"]) and "secret" not in terp.state()["line"]
    terp.pilot.does["refuse"] = lambda p, g: (_ for _ in ()).throw(Trouble("there is no window here"))
    terp.said("refuse")
    assert until(lambda: terp.state()["line"] == "There is no window here.")


def test_without_a_voice(terp):
    terp.parts.voice = None
    pages = []
    terp.on_show(pages.append)
    terp.toggle()
    assert until(lambda: pages == ["type"]) and not terp.state()["open"]
    terp.said("still works")
    assert until(lambda: terp.pilot.ran == ["still works"])


def test_watch(terp):
    class W:
        what = "the build"
        looks = [("nothing", ""), ("happened", "it's done in Terminal")]
        def look(self): return self.looks.pop(0) if self.looks else ("nothing", "")
        def same(self, o): return o is self
    terp.tell("watch", watch=W())
    assert until(lambda: terp.state()["watches"])
    assert until(lambda: terp.state()["line"] == "It's done in Terminal.", 7) and terp.state()["watches"] == []


def test_quiet(terp):
    terp.said("be quiet")
    terp.said("do a thing")
    assert until(lambda: terp.pilot.ran) and idle(terp) and terp.v.said == []


def test_no_pilot_says_why(terp):
    terp.parts.pilot = None
    terp.parts.problems["pilot"] = "this desktop does not let me see windows"
    terp.said("anything")
    assert until(lambda: terp.state()["line"] == "This desktop does not let me see windows.")


# ---- the window ----

class Ui:
    """Writes down what it is told."""

    def __init__(self): self.told = []
    def __getattr__(self, name): return lambda *a, **k: self.told.append((name, a, k))
    def named(self, name): return [(a, k) for n, a, k in self.told if n == name]


@pytest.fixture
def face(terp):
    from terp.face import Face
    return Face(terp, True, Ui())


def test_window_shows_a_job(terp, face):
    terp.pilot.does["long"] = lambda p, g: time.sleep(.15) or Outcome("done", "Over", ms=1500)
    terp.said("long")
    assert until(lambda: terp.pilot.ran)
    terp.tell("step", text="Pressed Save", ok=True)
    assert idle(terp)
    shown = [a[0] for a, k in face.ui.named("show")]
    assert shown == ["working", "done"] and face.ui.named("show")[0][1]["goal"] == "long" and face.ui.named("step")[0][0] == ("Pressed Save",)
    assert face.ui.named("show")[1][1]["took"] == 1.5


def test_window_asks(terp, face):
    held(terp)
    assert until(lambda: face.ui.named("ask"))
    (question, answer), _ = face.ui.named("ask")[0]
    assert question.startswith("Send the message")
    answer(None)                                                            # another card took its place: that is no answer
    time.sleep(.65)
    assert terp.state()["phase"] == "holding"
    answer(True)
    assert idle(terp) and terp.state()["line"] == "Sent" and face.ui.named("answered") == [((True,), {})]


def test_window_listens(terp, face):
    call(terp)
    terp.heard("write a", False)
    assert until(lambda: ("words", ("write a",), {}) in face.ui.told)
    terp.level(.5)
    assert ("level", (.5,), {}) in face.ui.told
    terp.hang_up()
    assert until(lambda: face.ui.named("show")[-1][0] == ("hidden",))


def test_names_of_settings(tmp_path, monkeypatch):
    from terp.face import Names
    from terp.services.store import Settings as Real
    from terp.wiring import brain_settings, voice_settings
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    s = Real()
    n = Names(s, lambda: "ctrl+alt+space")
    assert n.get("hotkey") == "ctrl+alt+space"
    for k, v in dict(brain="server", server_address="http://10.0.0.5:8000/v1", server_model="qwen", ears="off", mic="usb", login=False, spots={"a": 1}, speaks=False, agents=True).items():
        n.set(k, v)
        assert n.get(k) == v, k
    b = brain_settings(s)
    assert b["brain"]["use"] == b["thinker"]["use"] == "local" and b["thinker"]["model"] == "qwen" and b["brain"]["address"] == "http://10.0.0.5:8000/v1"
    assert voice_settings(s)["ears"] == "off" and voice_settings(s)["mic"] == "usb"
    n.set("brain", "anthropic")
    assert brain_settings(s)["brain"] == dict(use="api", model="", key="ANTHROPIC_API_KEY")
    n.set("ears", "parakeet")
    assert voice_settings(s)["ears"] == "local" and voice_settings(s)["ears_model"] == "parakeet"
    from terp import brains
    for brain in ("claude", "chatgpt", "server", "anthropic"):
        n.set("brain", brain)
        for role in ("planner", "thinker"):
            brains.pick(brain_settings(s), role).close()


def test_what_the_window_can_do(terp, face):
    assert face.do("routine_save", name="stream mode", goals=["open OBS"], old="") == "" and face.look("routines") == [dict(name="stream mode", goals=["open OBS"])]
    assert face.do("private_add", name="Chase") == "" and face.look("private")
    assert face.do("private_remove", name="Chase") == "" and not face.look("private")
    assert face.do("nonsense") and face.do("routine_remove", name="no such").endswith(".")
    assert any(r["name"] == "The key that works now" for r in face.look("health")) and len(face.look("brains")) == 4
    assert {"parakeet", "off"} <= {e["id"].removeprefix("download:") for e in face.look("ears")}
