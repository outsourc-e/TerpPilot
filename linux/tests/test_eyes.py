"""Pictures are drawn here, and read with the real text recognition where it is installed."""
import io
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
from PIL import ImageDraw, ImageFont

from terp import numbers, ocr
from terp.core import Rect, Row, Trouble, WindowInfo
from terp.eyes import SEEN, Eyes, Painted, Sight, compare, loose, plain, rows_from_picture

try:
    ocr.library()
    CAN = bool(ocr.installed())
except ocr.Missing:
    CAN = False
reads = pytest.mark.skipif(not CAN, reason="tesseract is not installed")
READER = ocr.Reader()
WORDS = "Settings Network Display Sound Privacy account message from the quick brown fox Invoice 2048 total 19.99 Save Cancel Apply Tuesday water is off until noon please keep door open".split()


def font(size, name="DejaVuSans.ttf"):
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        pytest.skip("no font to draw with")


def page(w=900, h=600, size=14, fg=(30, 30, 30), bg=(255, 255, 255), cols=1):
    im = Image.new("RGB", (w, h), bg)
    d, f, said, n = ImageDraw.Draw(im), font(size), [], 0
    for c in range(cols):
        for y in range(20, h - 2 * size, size * 2):
            line = [WORDS[(n + i) % len(WORDS)] for i in range(12)]
            while f.getlength(" ".join(line)) > w // cols - 60:
                line.pop()
            n += 7
            d.text((c * w // cols + 20, y), " ".join(line), font=f, fill=fg)
            said += line
    return im, said


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


class Desk:
    """`shots`: what it looks like, one picture after the other. The last one stays."""
    def __init__(self, *shots, at=Rect(100, 50, 900, 600), front=None, windows=()):
        self.shots, self.at, self.front, self.all = list(shots), at, front, list(windows)

    def picture(self, screen=None):
        return png(self.shots.pop(0) if len(self.shots) > 1 else self.shots[0]), self.at
    def windows(self): return self.all
    def current(self): return self.front
    def screens(self): return [("one", Rect(100, 50, 450, 600), 1.0), ("two", Rect(550, 50, 450, 600), 1.0)]


class Win:
    app, bundle, title, url, key, pid, is_browser, host = "Game", "game", "Game", "", 1, 5, False, ""
    def __init__(self, rows=(), frame=Rect(100, 50, 900, 600)): self.rows, self.frame, self.done = list(rows), frame, []
    def read(self): pass
    def touch(self, act): self.done.append(act)


def share(said, sight):
    a, b = Counter(said), Counter(w.text for l in sight.lines for w in l.words)
    return sum((a & b).values()) / len(said)


@reads
@pytest.mark.parametrize("look", [dict(), dict(fg=(230, 230, 230), bg=(32, 32, 36)), dict(size=10), dict(w=1400, h=900, size=28), dict(cols=2), dict(fg=(255, 255, 255), bg=(53, 132, 228)), dict(fg=(130, 130, 130))],
                         ids=["light", "dark", "small print", "200 percent", "two columns", "white on blue", "grey"])
def test_reads_words(look):
    im, said = page(**look)
    s = Sight(im, Rect(0, 0, *im.size), READER)
    assert share(said, s) >= .97
    if look.get("cols") == 2:
        assert not any(l.at.x < 400 and l.at.x + l.at.w > 480 for l in s.lines)          # no line goes over both


@reads
def test_places_and_words_there():
    im = Image.new("RGB", (900, 600), "white")
    ImageDraw.Draw(im).text((400, 300), "Harbour lights", font=font(20), fill="black")
    s = Eyes(Desk(im)).sight()
    x, y = s.lines[0].at.middle
    assert abs(x - (100 + 400 + 70)) < 12 and abs(y - (50 + 312)) < 8
    assert s.place(*s.spot(x, y)) == pytest.approx((x, y), abs=1)
    assert s.words_at(x, y) == ["Harbour lights"] and s.words_at(x + 30, y + 40, Rect(130, 90, 900, 600)) == ["Harbour lights"] and not s.words_at(x, y + 60)
    assert "Harbour lights" in s.told() and s.told().endswith(f"{s.spot(x, y)[0]},{s.spot(x, y)[1]}")
    (hit,) = s.find("lights")
    assert hit.text == "lights" and hit.at.x > s.lines[0].at.x + 50
    assert s.place(1000, 1000) == (999, 649)
    with pytest.raises(Trouble):
        s.place(1001, 5)


@reads
def test_double_size_picture_gives_places_of_the_desktop():
    im = Image.new("RGB", (1800, 1200), "white")
    ImageDraw.Draw(im).text((800, 600), "Harbour lights", font=font(40), fill="black")
    s = Eyes(Desk(im)).sight()
    assert abs(s.lines[0].at.x - 500) < 5 and abs(s.lines[0].at.middle[1] - 362) < 8


@reads
def test_buttons_are_guessed_and_keep_their_numbers():
    def draw(more=""):
        im = Image.new("RGB", (900, 600), (240, 240, 240))
        d, f = ImageDraw.Draw(im), font(15)
        d.rounded_rectangle((100, 100, 200, 134), 6, fill=(53, 132, 228))
        d.text((150, 117), "Save", font=f, fill="white", anchor="mm")
        d.rounded_rectangle((220, 100, 320, 134), 6, outline=(120, 120, 120), fill="white")
        d.text((270, 117), "Cancel", font=f, fill="black", anchor="mm")
        d.text((100, 200), "Nothing around this", font=f, fill="black")
        d.text((100, 40), more, font=f, fill="black")
        return im
    s = Sight(draw(), Rect(0, 0, 900, 600), READER)
    rows = {r.label: r for r in rows_from_picture(s)}
    assert {k: r.kind for k, r in rows.items()} == {"Save": "button", "Cancel": "button", "Nothing around this": "text"}
    assert all(r.hint == SEEN for r in rows.values()) and rows["Save"].frame.w >= 96
    again = {r.label: r.id for r in rows_from_picture(Sight(draw("New here"), Rect(0, 0, 900, 600), READER), list(rows.values()))}
    assert all(again[k] == r.id for k, r in rows.items()) and again["New here"] not in {r.id for r in rows.values()}

    w = Win()
    p = Painted(w, Eyes(Desk(draw(), draw(), Image.new("RGB", (900, 600), "white"))))
    p.read()
    save = next(r for r in p.rows if r.label == "Save")
    p.press(save)
    assert w.done[0]["do"] == "point" and abs(w.done[0]["x"] - 250) < 3 and abs(w.done[0]["y"] - 167) < 3
    with pytest.raises(Trouble):
        p.press(save)                   # it is gone
    assert len(w.done) == 1


@reads
def test_single_signs_on_tiles():
    im = Image.new("RGB", (640, 200), (250, 248, 239))
    d = ImageDraw.Draw(im)
    want = ["2", "7", "A", "K", "16"]
    for i, t in enumerate(want):
        d.rounded_rectangle((20 + 120 * i, 40, 120 + 120 * i, 140), 8, fill=(200, 90 + 20 * i, 60))
        d.text((70 + 120 * i, 90), t, font=font(44, "DejaVuSans-Bold.ttf"), fill="white", anchor="mm")
    got = [l.text for l in Sight(im, Rect(0, 0, 640, 200), READER).lines]
    assert sum(t in got for t in want) >= 4, got


def test_pictures_stay_here_unless_allowed():
    im, _ = page()
    yes = []
    e = Eyes(Desk(im), lambda: bool(yes))
    assert e.sight(words=False).image is None
    yes.append(1)
    data = e.sight(words=False).image
    assert data[:3] == b"\xff\xd8\xff" and max(Image.open(io.BytesIO(data)).size) <= 1280
    assert plain(1, 0, 0)[:3] == b"\xff\xd8\xff"


def black(im, x, y):
    return max(im.getpixel((x, y))) < 12


def test_password_boxes_and_private_windows_are_black():
    im = Image.new("RGB", (900, 600), "white")
    pw = Row(3, "field", "Password", secret=True, frame=Rect(200, 150, 100, 30))
    e = Eyes(Desk(im, front=Win([pw]), windows=[WindowInfo(2, "KeePassXC", "Passwords", bundle="org.keepassxc.KeePassXC", frame=Rect(700, 350, 200, 200)), WindowInfo(3, "Notes", "x", bundle="notes", frame=Rect(110, 350, 50, 50))]), lambda: True)
    shot = Image.open(io.BytesIO(e.sight(words=False).image))
    assert black(shot, 150, 115) and black(shot, 700, 400) and not black(shot, 30, 320)
    only = Image.open(io.BytesIO(e.sight(Win([pw]), words=False).image))
    assert black(only, 150, 115)
    lost = Eyes(Desk(im), lambda: True)
    assert lost.sight(Win([Row(3, "field", "Password", secret=True)])) is None and "password" in lost.why
    assert lost.sight(Win([pw], frame=None)) is None
    vault = Win()
    vault.app, vault.bundle, vault.title = "KeePassXC", "org.keepassxc.KeePassXC", "Passwords"
    assert lost.sight(vault) is None and lost.why
    e.desktop.all[0].frame = None
    assert e.sight() is None and "private" in e.why


def test_one_display():
    im = Image.new("RGB", (900, 600), "white")
    im.paste((10, 200, 10), (450, 0, 900, 600))
    e = Eyes(Desk(im), lambda: True)
    s = e.sight(display=2, words=False)
    assert s.frame == Rect(550, 50, 450, 600) and Image.open(io.BytesIO(s.image)).getpixel((5, 5))[1] > 180
    assert e.sight(display=3) is None and "no screen 3" in e.why


def test_compare_says_where():
    a, _ = page()
    b = a.copy()
    ImageDraw.Draw(b).rectangle((600, 400, 660, 430), fill=(200, 30, 30))
    f = Rect(100, 50, 900, 600)
    c = compare(Sight(a, f), Sight(b, f))
    assert c and len(c.where) == 1 and c.near(Rect(710, 460, 10, 10)) and not c.near(Rect(200, 100, 40, 40))
    x, y, w, h = c.where[0]
    assert abs(x - 700) < 3 and abs(y - 450) < 3 and w <= 62 and h <= 32
    assert not compare(Sight(a, f), Sight(a, f))
    cursor = a.copy()
    ImageDraw.Draw(cursor).line((890, 580, 890, 596), fill="black")
    assert not compare(Sight(a, f), Sight(cursor, f))


@reads
def test_compare_says_which_words():
    a = Image.new("RGB", (900, 600), "white")
    b = a.copy()
    ImageDraw.Draw(b).text((50, 50), "Saved just now", font=font(16), fill="black")
    f = Rect(0, 0, 900, 600)
    c = compare(Sight(a, f, READER), Sight(b, f, READER), words=True)
    assert c.new == ["Saved just now"] and not c.gone


@reads
def test_fast_enough():
    im, said = page(1920, 1080)
    desk = Desk(im, at=Rect(0, 0, 1920, 1080))
    e = Eyes(desk, lambda: True)
    e.warm()
    data = desk.picture()
    desk.picture = lambda screen=None: data
    best = min(_time(lambda: e.sight(words=False).image) for _ in range(4))
    assert best < .25                   # 100 ms on a machine with nothing else to do
    first = _time(lambda: e.sight())
    assert first < 5
    assert _time(lambda: e.sight()) < max(.4, first)        # nothing is read twice


def _time(f):
    t = time.perf_counter()
    f()
    return time.perf_counter() - t


def test_loose():
    assert loose("Morning, 100%") == loose("moming lOO") and loose("Save") != loose("Send")
    assert ocr.third("7 7 7") == "7" and ocr.third("161616") == "16" and ocr.third("717") is None


def test_empty_and_odd_pictures():
    for size in ((2, 2), (40, 9), (3000, 3)):
        im = Image.new("RGB", size, "black")
        s = Sight(im, Rect(0, 0, *size), READER if CAN else None)
        assert s.lines == [] and rows_from_picture(s) == []
    e = Eyes(Desk(Image.new("RGB", (5, 5))))
    e.desktop.picture = lambda s=None: (b"no picture", Rect(0, 0, 5, 5))
    assert e.sight() is None and e.why


# ---- numbers ----

def test_numbers_do_not_cover_each_other():
    frames = [Rect(10 + 18 * i, 10 + 16 * j, 16, 14) for j in range(8) for i in range(10)]
    at = numbers.place(frames, Rect(0, 0, 1000, 800))
    assert len(at) == 80 and all(r.x >= 0 and r.y >= 0 for r in at)
    for i, a in enumerate(at):
        assert not any(a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h for b in at[:i])
    one = numbers.place([Rect(300, 200, 100, 30)])[0]
    assert one.x < 300 < one.x + one.w and one.y >= 200          # on its left edge


def test_which_controls_get_a_number():
    f = lambda x, y, w=80, h=24: Rect(x, y, w, h)
    rows = [Row(1, "text", "Title", frame=f(0, 0)), Row(2, "button", "Save", frame=f(300, 101)), Row(3, "button", "Back", frame=f(10, 104)), Row(4, "button", "Off", enabled=False, frame=f(10, 50)),
            Row(5, "field", "Name", frame=f(10, 60)), Row(6, "row", "Inbox", frame=f(10, 200, 300, 40)), Row(7, "link", "Inbox", frame=f(20, 205)), Row(8, "row", "Tea", frame=f(10, 250, 300, 40)),
            Row(9, "checkbox", "Tea", frame=f(280, 255, 20, 20)), Row(10, "button", "Below", frame=f(10, 5000)), Row(11, "link", "gone"), Row(12, "tab", "x", frame=f(0, 0, 0, 0))]
    assert [r.id for r in numbers.choose(rows, Rect(0, 0, 800, 600))] == [5, 3, 2, 7, 8, 9]
    assert len(numbers.choose([Row(i, "button", str(i), frame=f(0, 30 * i)) for i in range(200)])) == numbers.MOST
