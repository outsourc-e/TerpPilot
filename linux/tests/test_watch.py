"""Waiting for something in a window, and what reads like a no."""
import pytest
from fake import FakeScreen, form, row

from terp.core import Trouble
from terp.watch import Watch, bad


def bar(v): return FakeScreen([row(9, "progress", "Copying", v)])


def test_a_bar():
    s = bar("40%")
    w = Watch(s)
    assert w.what == "Copying in Notes" and w.look()[0] == "nothing"
    s.swap(9, value="100%")
    assert w.look()[0] == "nothing"                 # once may be a window being drawn anew
    assert w.look() == ("happened", "It's done in Notes")


def test_gone_too_early():
    s = bar("12%")
    w = Watch(s)
    s.rows = []
    w.look()
    what, t = w.look()
    assert what == "happened" and "12%" in t and "check" in t and "done" not in t


def test_only_for_a_moment():
    s = bar("90%")
    w, old = Watch(s), s.rows
    for rows in ([], old, []):
        s.rows = rows
        assert w.look()[0] == "nothing"


def test_words():
    s = FakeScreen(form())
    with pytest.raises(Trouble):
        Watch(s, shows="Save draft")
    with pytest.raises(Trouble):
        Watch(s, gone="nowhere")
    with pytest.raises(Trouble):
        Watch(s)
    w = Watch(s, shows="Build complete")
    for label, what in (("Build not complete.", "nothing"), ("Build completed", "nothing"), ("Build complete.", "happened")):
        s.rows = form() + [row(7, "text", label)]
        w.look()
        assert w.look()[0] == what
    w = Watch(s, gone="Build complete")
    s.rows = form()
    s.partial = True
    w.whole -= 99
    w.look()
    assert w.look()[0] == "nothing"                 # it may only not have been read
    s.partial = False
    w.look()
    assert w.look()[0] == "happened"


def test_own_typing_is_no_news():
    s = FakeScreen(form())
    w = Watch(s, shows="Build complete")
    s.swap(1, value="Build complete")
    w.look()
    assert w.look()[0] == "nothing"


def test_a_window_that_is_gone():
    s = FakeScreen(form())
    w = Watch(s, shows="Ready")
    s.gone = Trouble("gone")
    assert [w.look()[0] for _ in range(5)] == ["nothing"] * 4 + ["lost"]


@pytest.mark.parametrize("t", ["Invalid date", "The name is already taken", "Could not be sent", "Bitte geben Sie einen Namen ein", "Must be a number"])
def test_a_no(t): assert bad(t)


@pytest.mark.parametrize("t", ["Saved", "No errors", "0 problems found", "Without any issues", "3 orders", "Ada, Brass gear, 2"])
def test_no_no(t): assert not bad(t)
