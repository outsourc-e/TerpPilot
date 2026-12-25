"""Hearing and talking, without a microphone, a loudspeaker or a model. With real sound: lab/voice.py"""
import hashlib
import http.server
import io
import json
import tarfile
import threading
import time
import wave

import pytest

np = pytest.importorskip("numpy")

from terp import core
from terp.voice import aloud, ears, mic, models, talk, tongue


# ---- when is a sentence over ----

@pytest.mark.parametrize("text", ["Stop.", "Yes.", "Undo that.", "Open Firefox.", "What time is it?", "Turn it up.", "Play the next song.", "Send it to Priya.", "What's that for?", "Log in."])
def test_done_soon(text):
    assert ears.patience(text) <= .7


@pytest.mark.parametrize("text", ["Send it to the", "Open the mail and", "Remind me", "Search for", "Write a message to Priya that says", "Set a timer", "Tell Omar", "I want to,", "Rename the file"])
def test_more_to_come(text):
    assert ears.patience(text) >= 1.1


@pytest.mark.parametrize("text", ["Thank you.", "Thanks for watching!", "[Music]", "(static)", "you", "Mm-hmm.", "Uh, um.", "...", "♪ la la ♪", "Subtitles by the Amara.org community"])
def test_nothing_was_said(text):
    assert ears.tidy(text) == ""


@pytest.mark.parametrize("text", ["No.", "Yes.", "Okay.", "Thank you, now open the mail.", "Stop.", "You can close it."])
def test_something_was_said(text):
    assert ears.tidy(text) == text


def test_stuck_model():
    assert ears.tidy("go go go go go go go go") == "go"


@pytest.mark.parametrize("heard, meant", [("Top.", "Stop."), ("And do that.", "Undo that."), ("Go to git hub to morrow", "Go to GitHub tomorrow"), ("Scroll to the top.", "Scroll to the top.")])
def test_misheard(heard, meant):
    assert ears.tidy(heard) == meant


# ---- names ----

NAMES = ears.names_of(["Obsidian", "GitHub - Mozilla Firefox", "Kubek", "Claude", "Priya Nair", "Save", "KeePassXC", "12"])


@pytest.mark.parametrize("heard, meant", [("Open git hub.", "Open GitHub."), ("Open obsidean.", "Open Obsidian."), ("Click coobek.", "Click Kubek."), ("Message Prya Nair.", "Message Priya Nair."), ("open keepass xc", "open KeePassXC"),
                                          ("Close the window.", "Close the window."), ("Close it, please save the file.", "Close it, please save the file."), ("What a cloud.", "What a cloud."), ("Go to the next page.", "Go to the next page.")])
def test_names(heard, meant):
    assert ears.mend(heard, NAMES) == meant


# ---- the own voice in the microphone ----

SAID = "I looked through your mail. There are three new messages from Priya, and one of them is about the invoice."


@pytest.mark.parametrize("heard, left", [("I look", ""), ("There are 3 new messages from Priya", ""), ("three new messages from pre and one of them is", ""), ("Stop.", "Stop."), ("Open the calendar instead.", "Open the calendar instead."),
                                         ("new messages from Priya, and one of them stop", "stop"), ("one of them is about the invoice open the second one", "open the second one"), ("What about tomorrow?", "What about tomorrow?")])
def test_not_own(heard, left):
    assert talk.not_own(heard, SAID) == left


def test_echo_or_somebody():
    e, now, rng = talk.Echo(), time.monotonic(), np.random.default_rng(2)
    loud = np.abs(np.convolve(rng.normal(0, .15, 100), np.ones(4) / 2, "same"))
    played = [(now - 2 + i * .02, float(x)) for i, x in enumerate(loud)]
    e.mic.extend((now - 2 + i * .02 + .1, .2 * float(x) + .001) for i, x in enumerate(loud[:-5]))
    assert e.alike(played) > .9 and abs(e.gain - .2) < .05
    e.mic.clear()
    e.mic.extend((now - 2 + i * .02, float(x)) for i, x in enumerate(np.abs(np.convolve(rng.normal(0, .1, 100), np.ones(4) / 2, "same"))))
    assert e.alike(played) < .6
    assert not talk.Echo().somebody(played)


# ---- a phrase from beginning to end, with a model that is only pretended ----

class Reader:
    near, name = True, "fake"

    def __init__(self, said):
        self.said, self.asked = said, 0

    def read(self, sound, language=""):
        self.asked += 1
        return self.said(len(sound) / 16000)

    def close(self):
        pass


def sound(seconds, loud):
    n = round(seconds * 50)
    x = np.random.default_rng(0).normal(0, 1, 320) * loud * 32767
    return [np.clip(x, -32767, 32767).astype("<i2").tobytes()] * n


@pytest.fixture
def hearing(monkeypatch):
    monkeypatch.setattr(models, "have", lambda what: False)
    made = []

    def make(said, **settings):
        monkeypatch.setattr(ears, "load", lambda s: Reader(said))
        got = []
        e = ears.Ears(lambda t, final: got.append((t, final)), settings, nothing=lambda: got.append(("", None)))
        made.append(e)
        e.warm()
        assert e.ready.wait(5)
        return e, got
    yield make
    for e in made:
        e.close()


def feed(e, frames):
    for f in frames:
        e.feed(f)
        time.sleep(.002)


def until(test, wait=5):
    end = time.monotonic() + wait
    while not test() and time.monotonic() < end:
        time.sleep(.01)
    return test()


def test_phrase(hearing):
    e, got = hearing(lambda s: "Open Firefox.")
    feed(e, sound(1, .0005) + sound(1, .1) + sound(1.5, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Open Firefox.", True)]


def test_waits_when_it_trails_off(hearing):
    e, got = hearing(lambda s: "Send it to the" if s < 2 else "Send it to the printer.")
    feed(e, sound(1, .0005) + sound(1, .1) + sound(.9, .0005) + sound(.8, .1) + sound(1.5, .0005))
    assert until(lambda: [x for x in got if x[1]]) == [("Send it to the printer.", True)]


def test_only_noise_in_it(hearing):
    e, got = hearing(lambda s: "Thanks for watching!")
    feed(e, sound(1, .0005) + sound(1, .1) + sound(2, .0005))
    assert until(lambda: ("", None) in got) and not [x for x in got if x[1]]


def test_held_key_ignores_pauses(hearing):
    e, got = hearing(lambda s: "Open Firefox.")
    e.hold(True)
    feed(e, sound(.5, .1) + sound(2, .0005) + sound(.5, .1))
    assert not [x for x in got if x[1]]
    e.hold(False)
    assert until(lambda: [x for x in got if x[1]]) == [("Open Firefox.", True)]


def test_a_very_long_one_is_whole(hearing):
    e, got = hearing(lambda s: f"part{round(s)}")
    feed(e, sound(1, .0005) + (sound(.2, .1) + sound(.1, .001)) * 95 + sound(2.5, .0005))        # with the small gaps that speech has
    final = until(lambda: [x for x in got if x[1]], 8)
    assert len(final) == 1 and len(final[0][0].split()) == 2


def test_nobody_to_ask(monkeypatch, tmp_path):
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path))
    with pytest.raises(core.Down, match="no speech model"):
        ears.load({})


# ---- a speech server ----

@pytest.fixture
def server():
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            seen.append((self.path, body, self.headers.get("Authorization")))
            if "speech" in self.path:
                f = io.BytesIO()
                with wave.open(f, "wb") as w:
                    w.setparams((2, 2, 24000, 0, "NONE", ""))
                    w.writeframes(np.full(4800, 1000, "<i2").tobytes())
                out = f.getvalue()
            else:
                out = json.dumps(dict(text=" Open the mail.")).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/v1", seen
    s.shutdown()


def test_server(server, monkeypatch):
    at, seen = server
    monkeypatch.setenv("MY_KEY", "abc")
    r = ears.load(dict(ears="server", ears_address=at, ears_server_model="parakeet", ears_key="MY_KEY"))
    assert r.read(np.zeros(1600, np.float32), "en").strip() == "Open the mail."
    assert seen[0][0] == "/v1/audio/transcriptions" and b"parakeet" in seen[0][1] and b"RIFF" in seen[0][1] and seen[0][2] == "Bearer abc"
    raw, rate = tongue.Server(at, "kokoro").sound("Hello.", 1)
    assert rate == 24000 and len(raw) == 4800 and set(np.frombuffer(raw, "<i2")) == {1000}


def test_server_is_away():
    with pytest.raises(core.Down, match="nobody answers"):
        ears.Server("http://127.0.0.1:9/v1").read(np.zeros(1600, np.float32))
    with pytest.raises(core.Down, match="not a web address"):
        ears.Server("file:///etc/passwd")


# ---- talking ----

def test_clauses():
    assert tongue.clauses("Hello, Priya. It is 5.5 or so? Yes") == [("Hello", ","), ("Priya", "."), ("It is 5.5 or so", "?"), ("Yes", ".")]


@pytest.mark.skipif(not tongue.shutil.which("espeak-ng"), reason="no espeak-ng")
def test_last_letter_is_said():
    assert tongue.phonemes("Stop.", "en-us").endswith("p.") and tongue.phonemes("Play it, then stop!", "en-us").count(",") == 1


class Voice:
    routed, languages, name = True, (), "fake"

    def __init__(self):
        self.said = []

    def sound(self, text, speed):
        self.said.append(text)
        return b"\x10\x10" * 3200, 16000


@pytest.fixture
def talking(monkeypatch):
    v = Voice()
    monkeypatch.setattr(tongue, "pick", lambda settings, note=None: v)
    monkeypatch.setattr(tongue, "player", lambda rate, sink="": ["cat"])
    t = tongue.Tongue()
    yield t, v
    t.close()


def test_sentence_by_sentence(talking):
    t, v = talking
    add = t.flow()
    add("First one. Sec")
    assert until(lambda: "First one." in v.said) and not any("Sec" in x for x in v.said)
    add("ond one. And the")
    add.end("First one. Second one. And the last.")
    assert until(lambda: not t.waiting and not t.speaking) and [x for x in v.said if x != "Ready."] == ["First one.", "Second one.", "And the last."]


def test_hush(talking):
    t, v = talking
    add = t.flow()
    add("First one. Second one. Third one. ")
    assert until(lambda: t.speaking)
    start = time.monotonic()
    said, rest = t.hush()
    assert time.monotonic() - start < .05 and rest.endswith("Third one.")
    add("Fourth one. ")                                 # the rest of an answer that was cut off stays unsaid
    add.end()
    assert until(lambda: not t.speaking) and not t.waiting and not any("Fourth" in x for x in v.said)
    t.say("Something new.")
    assert until(lambda: "Something new." in v.said)


def test_pause_goes_on(talking):
    t, v = talking
    t.say("First one. Second one.")
    assert until(lambda: t.speaking)
    t.pause(True)
    time.sleep(.5)
    assert t.waiting
    t.pause(False)
    assert until(lambda: not t.waiting)


def test_read_out():
    assert aloud.spoken("It is $5.50 at 9:30.") == "It is 5 dollars and 50 cents at 9 30."


# ---- models ----

def test_fetch(monkeypatch, tmp_path):
    f = io.BytesIO()
    with tarfile.open(fileobj=f, mode="w:bz2") as t:
        for name in ("voice/a.onnx", "voice/test_wavs/x.wav", "voice/../../evil"):
            x = tarfile.TarInfo(name)
            x.size = 3
            t.addfile(x, io.BytesIO(b"abc"))
    data = f.getvalue()
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path / "m"))
    monkeypatch.setattr(models.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(data))
    m = models.Model("voice", "x", len(data), hashlib.sha256(data).hexdigest(), "x", "piper")
    monkeypatch.setitem(models.CATALOG, "x", m)
    monkeypatch.setitem(models.CATALOG, "bad", models.Model("voice", "x", len(data), "0" * 64, "x", "piper"))
    told = []
    at = models.fetch("x", lambda *a: told.append(a))
    assert models.have("x") and told[-1] == (len(data), len(data)) and sorted(p.name for p in at.rglob("*")) == [".whole", "a.onnx"]
    with pytest.raises(core.Trouble, match="threw it away"):
        models.fetch("bad")
    assert not models.have("bad") and [p.name for p in at.parent.iterdir()] == ["x"] and not (tmp_path / "evil").exists()


# ---- the microphone ----

def test_no_tool(monkeypatch):
    monkeypatch.setattr(mic, "tool", lambda: "")
    monkeypatch.setattr(mic, "AGAIN", (.01,))
    told = []
    m = mic.Mic(lambda f: None, lambda *a: told.append(a))
    m.start()
    assert until(lambda: told) and told[0][0] == "none" and until(lambda: not m.open)


def test_frames_and_silence(monkeypatch):
    monkeypatch.setattr(mic, "tool", lambda: "arecord")
    monkeypatch.setattr(mic, "is_muted", lambda d="": True)
    monkeypatch.setattr(mic.Mic, "command", lambda self, how, device: ["cat", "/dev/zero"])
    frames, told = [], []
    m = mic.Mic(frames.append, lambda *a: told.append(a[0]))
    m.start()
    assert until(lambda: "muted" in told) and len(frames[0]) == 640
    m.stop()
    n = len(frames)
    time.sleep(.05)
    assert len(frames) == n and not m.open


def test_call_without_ears(monkeypatch, tmp_path):
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path))
    opened, notes = [], []
    monkeypatch.setattr(mic.Mic, "start", lambda self: opened.append(1))
    t = talk.Talk(dict(voice="off", echo="off"), note=notes.append)
    t.start()
    assert until(lambda: notes) and "no speech model" in notes[0]
    t.close()
