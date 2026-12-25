"""Which key is chosen, what is taken already, and the lines for a config file. What needs a display starts one of its own."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import hotkeys as h  # noqa: E402
from terp.core import Trouble  # noqa: E402


@pytest.mark.parametrize("said, key", [("<Primary><Alt>l", "ctrl+alt+l"), ("Ctrl + Alt + L", "ctrl+alt+l"), ("Mod1+Control+l", "ctrl+alt+l"), ("<Super>l", "super+l"), ("Meta+L", "super+l"),
                                       ("<Control><Alt>Return", "ctrl+alt+enter"), ("F6", "f6"), ("Mod4+Shift+space", "shift+super+space"), ("", ""), ("banana split", "")])
def test_one_way_to_write_it(said, key):
    assert h.norm(said) == key


class Way:
    """A desktop's way to take keys. `gone`: what other programs hold."""
    releases = True

    def __init__(self, gone=(), broken=False):
        self.gone, self.broken, self.bound, self.esc, self.closed = gone, broken, {}, None, False

    def bind(self, name, combo):
        if self.broken:
            raise RuntimeError("no such interface")
        if combo in self.gone:
            raise Trouble("another program uses that key already")
        self.bound[name] = combo
        return combo

    def escapes(self, fn): self.esc = fn
    def close(self): self.closed = True


def keys(way, busy=None):
    return h.Hotkeys(lambda: None, lambda: None, lambda: None, taken=lambda: busy or {}, way=way)


def test_the_usual_key():
    k = keys(Way())
    assert k.use() == "ctrl+alt+l" and k.note == "" and k.shown == "Ctrl+Alt+L" and k.releases and k.way.esc


def test_where_it_locks_the_screen():
    k = keys(Way(), {"ctrl+alt+l": "locks the screen"})
    assert k.use() == "ctrl+alt+space" and k.note == "Ctrl+Alt+L locks the screen. I use Ctrl+Alt+Space instead."


def test_taken_by_another_program():
    k = keys(Way(gone=("ctrl+alt+l", "ctrl+alt+space")))
    assert k.use("Ctrl+Alt+L") == "alt+super+space" and "taken by another program" in k.note


def test_the_users_own_choice():
    k = keys(Way())
    assert k.use("F9") == "f9" and k.use("nonsense key") == "ctrl+alt+l" and "is no key I know" in k.note


def test_changing_it_keeps_the_way():
    k = keys(Way())
    k.use()
    assert k.use("ctrl+alt+j") == "ctrl+alt+j" and k.way.bound == {"talk": "ctrl+alt+j"}


def test_nothing_works(monkeypatch):
    monkeypatch.setattr(h, "kind", lambda: "niri")
    k = keys(Way(broken=True))
    assert k.use() == "" and "No key could be set up" in k.note and "config.kdl" in k.note


def test_config_of_sway():
    text = "set $mod Mod4\nset $lock swaylock -f\nbindsym $mod+Return exec foot\n  bindsym --to-code Ctrl+Mod1+l exec $lock\nbindsym --release Print exec grim\n# bindsym F6 exec no\n"
    got = h.config_keys(text)
    assert got["super+enter"].startswith("is in use") and got["ctrl+alt+l"] == "locks the screen" or "in use" in got["ctrl+alt+l"]
    assert "print" in got and "f6" not in got


def test_kde(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "kglobalshortcutsrc").write_text("[ksmserver]\n_k_friendly_name=Session Management\nLock Session=Meta+L\\tCtrl+Alt+L\\tScreensaver,Meta+L\\tScreensaver,Lock Session\n[kwin]\nOverview=Meta+W,Meta+W,Toggle Overview\n")
    got = h.used("kde")
    assert got["ctrl+alt+l"] == got["super+l"] == "locks the screen" and "super+w" in got


def fake(tmp_path, monkeypatch, name, out):
    f = tmp_path / name
    (tmp_path / (name + ".out")).write_text(out)
    f.write_text(f"#!/bin/sh\ncat '{tmp_path}/{name}.out'\n")
    f.chmod(0o700)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")


def test_xfce(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "xfconf-query", "/commands/custom/<Primary><Alt>l    xflock4\n/commands/custom/override  true\n/xfwm4/custom/<Alt>F4  close_window_key\n")
    got = h.used("xfce")
    assert got["ctrl+alt+l"] == "locks the screen" and "alt+f4" in got


def test_gnome_and_cinnamon(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "gsettings", "org.x screensaver ['<Control><Alt>l', 'XF86ScreenSaver']\norg.x switch-input-source ['<Super>space']\norg.x empty @as []\norg.x custom-keybindings ['/org/gnome/x/custom0/']\n")
    for where in ("gnome", "cinnamon"):
        got = h.used(where)
        assert got["ctrl+alt+l"] == "locks the screen" and "super+space" in got and len(got) < 6


def test_hyprland(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([dict(modmask=12, key="L", dispatcher="exec", arg="hyprlock"), dict(modmask=64, key="Q", dispatcher="killactive", arg="")]))
    assert h.used("hyprland") == {"ctrl+alt+l": "locks the screen", "super+q": "is in use here already (killactive )"} or h.used("hyprland")["ctrl+alt+l"] == "locks the screen"


def test_lines_for_a_config_file():
    assert h.lines("sway", "ctrl+alt+l", "terppilot") == ["bindsym Ctrl+Mod1+l exec terppilot talk"]
    assert h.lines("i3", "ctrl+alt+space", "terppilot") == ["bindsym Ctrl+Mod1+space exec --no-startup-id terppilot talk"]
    assert h.lines("hyprland", "super+alt+space", "terppilot") == ["bind = SUPER ALT, space, exec, terppilot talk"]
    assert "Custom Shortcuts" in h.advice("gnome")


# ---- real desktops ----

@pytest.mark.skipif(not shutil.which("Xvfb"), reason="needs Xvfb")
def test_x11(tmp_path, monkeypatch):
    xtest = pytest.importorskip("Xlib.ext.xtest")
    from Xlib import X, display
    r, w = os.pipe()
    p = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "640x480x24", "-nolisten", "tcp"], pass_fds=(w,), stderr=subprocess.DEVNULL)
    try:
        monkeypatch.setenv("DISPLAY", ":" + os.read(r, 20).decode().strip())
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        got = []
        k = h.Hotkeys(lambda: got.append("down"), lambda: got.append("up"), lambda: got.append("escape"), taken=lambda: {})
        assert k.use() == "ctrl+alt+l" and k.name == "XKeys", k.why
        d = display.Display()

        def press(*names):
            codes = [d.keysym_to_keycode(n) for n in names]
            for c in codes:
                xtest.fake_input(d, X.KeyPress, c)
            for c in reversed(codes):
                xtest.fake_input(d, X.KeyRelease, c)
            d.sync()
            time.sleep(.15)
        press(0xffe3, 0xffe9, ord("l"))
        assert got == ["down", "up"]
        press(0xff1b), press(0xff1b)
        assert got.count("escape") == 2
        assert k.use("f9") == "f9"
        got.clear()
        press(0xffe3, 0xffe9, ord("l"))
        assert got == []
        press(0xffc6)
        assert got == ["down", "up"]
        other = h.Hotkeys(lambda: None, lambda: None, taken=lambda: {})
        assert other.use("f9") == "ctrl+alt+l" and "taken by another program" in other.note
        other.close(), k.close(), d.close()
    finally:
        p.terminate()
        p.wait(5)


@pytest.mark.skipif(not (shutil.which("sway") and shutil.which("wtype")), reason="needs sway and wtype")
def test_sway(tmp_path, monkeypatch):
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    (tmp_path / "config").write_text("bindsym Ctrl+Mod1+l exec swaylock\n")
    env = dict(os.environ, XDG_RUNTIME_DIR=str(run), WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1")
    env.pop("WAYLAND_DISPLAY", None), env.pop("DISPLAY", None)
    p = subprocess.Popen(["sway", "-c", str(tmp_path / "config"), "--unsupported-gpu"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            socks, ways = list(run.glob("sway-ipc.*.sock")), [f for f in run.glob("wayland-*") if f.suffix != ".lock"]
            if socks and ways:
                break
            time.sleep(.1)
        else:
            pytest.skip("sway does not start here")
        for n, v in dict(XDG_RUNTIME_DIR=str(run), SWAYSOCK=str(socks[0]), WAYLAND_DISPLAY=ways[0].name).items():
            monkeypatch.setenv(n, v)
        got = []
        k = h.Hotkeys(lambda: got.append("down"), lambda: got.append("up"))
        assert k.use() == "ctrl+alt+space" and k.name == "SwayKeys" and "locks the screen" in k.note, (k.note, k.why)
        time.sleep(.3)
        subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-P", "space", "-s", "300", "-p", "space", "-m", "alt", "-m", "ctrl"], timeout=10, check=True)
        time.sleep(.4)
        assert got == ["down", "up"]
        k.close()
        got.clear()
        subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-k", "space", "-m", "alt", "-m", "ctrl"], timeout=10, check=True)
        time.sleep(.3)
        assert got == []
    finally:
        p.terminate()
        p.wait(5)
