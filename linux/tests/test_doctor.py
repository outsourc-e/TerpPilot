import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terp import doctor as d  # noqa: E402


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path / "ada-lovelace"))
    monkeypatch.setenv("USER", "ada-lovelace")
    (tmp_path / "ada-lovelace").mkdir()
    for x in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "DBUS_SESSION_BUS_ADDRESS"):
        monkeypatch.delenv(x, raising=False)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent")


@pytest.fixture
def server():
    class H(BaseHTTPRequestHandler):
        seen = []

        def do_GET(self):
            H.seen.append(self.headers.get("Authorization"))
            body = json.dumps(dict(data=[dict(id="nomic-embed"), dict(id="qwen:8b")])).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/v1", H.seen
    s.shutdown()


def test_every_row_has_the_same_shape():
    rows = d.check()
    assert len(rows) > 5
    for r in rows:
        assert set(r) == {"name", "ok", "needed", "detail", "fix"}
        assert isinstance(r["ok"], bool) and r["name"] and bool(r["fix"]) != r["ok"]


def test_one_that_breaks_stops_nothing(monkeypatch):
    def broken():
        raise RuntimeError("no")
    monkeypatch.setattr(d, "CHECKS", (broken, d.system))
    rows = d.check()
    assert not rows[0]["ok"] and not rows[0]["needed"] and any(r["name"] == "Python" for r in rows)


def test_nothing_hangs():
    t = time.monotonic()
    with pytest.raises(TimeoutError):
        d.within(.1, lambda: time.sleep(5))
    assert time.monotonic() - t < 1


def test_json_and_exit_code(capsys, monkeypatch):
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Signed in to Claude", False, "", "sign in"), d.row("Tray", False, needed=False, fix="x")],))
    assert d.main(["--json"]) == 2
    got = json.loads(capsys.readouterr().out)
    assert got["ok"] is False and got["checks"][0]["name"] == "Signed in to Claude"
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Python", False, "", "x")],))
    assert d.main([]) == 1
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Python", True), d.row("Tray", False, needed=False, fix="x")],))
    assert d.main([]) == 0


@pytest.mark.parametrize("text", [
    "/home/ada-lovelace/.config/terppilot", "ada-lovelace said", "nothing answers at http://nas.fritz.box:11434/v1/x", "http://192.168.1.20:8080/v1", "https://models.secret-company.com/v1",
    "10.0.0.7 is down", "mail ada@lovelace.org", "Bearer abcdefg", "sk-ant-api03-abcdefghijklmnop", "fe80:0:0:0:1:2:3:4", "~/projects/terp", "/mnt/work/things", "workstation.local"])
def test_the_report_has_nothing_private(text):
    got = d.clean(text)
    assert not re.search(r"(?i)lovelace|192\.168|10\.0\.0|secret|nas\b|abcdefg|fe80|projects|/mnt|workstation", got), got


def test_the_report_keeps_what_helps(monkeypatch):
    monkeypatch.setenv("MY_API_KEY", "hunter2hunter2")
    for text in ("http://127.0.0.1:11434/v1", "Ubuntu 24.04.5 LTS, kernel 6.8.0-45-generic, x86_64", "RemoteDesktop 2, GlobalShortcuts 1", "https://code.claude.com/docs/en/setup", "Python 3.12.3"):
        assert d.clean(text) == text
    assert "hunter2" not in d.clean("it said hunter2hunter2")
    assert "/home" not in d.report([d.row("x", False, "/home/someone/x is broken", "")])


def test_server_brain(server):
    address, seen = server
    assert d.choose([f"address={address}", "brain=local", "model=", "voice=none", "key="]) == 0
    s = d.settings()
    assert (s.brain, s.server_model, s.server_address, s.ears) == ("server", "qwen:8b", address, "off")         # one that only makes vectors is not taken
    assert all(r["ok"] for r in d.brain())
    s.set(server_model="other")
    assert [r["ok"] for r in d.brain()] == [True, False]
    s.set(server_address="http://127.0.0.1:9/v1")
    assert "nothing answers" in d.brain()[0]["detail"]


def test_a_key_does_not_travel_in_the_open(server, monkeypatch):
    address, seen = server
    monkeypatch.setenv("SOME_KEY", "geheim-geheim")
    d.models_at(address, "SOME_KEY")
    assert seen[-1] == "Bearer geheim-geheim"                           # to this PC itself it may
    asked = []

    class No:
        def open(self, req, timeout):
            asked.append(req)
            raise OSError
    monkeypatch.setattr(d.urllib.request, "build_opener", lambda *a: No())
    d.models_at("http://example.com/v1", "SOME_KEY")
    d.models_at("https://example.com/v1", "SOME_KEY")
    d.models_at("http://localhost.example.com/v1", "SOME_KEY")
    assert [bool(r.headers) for r in asked] == [False, True, False]


def test_choose_api():
    assert d.choose(["brain=api", "address=https://api.anthropic.com", "model=m", "key=MY_KEY", "maker="]) == 0
    s = d.settings()
    assert (s.brain, s.anthropic_model, s.anthropic_key) == ("anthropic", "m", "MY_KEY")
    row = [r for r in d.brain() if r["name"].startswith("Key")][0]
    assert not row["ok"] and "MY_KEY" in row["name"]
    assert d.choose(["brain=api", "address=https://openrouter.ai/api/v1", "model=v/m", "key=sk-notaname"]) == 1


def test_no_brain_is_no_mistake():
    rows = d.brain()
    assert len(rows) == 1 and not rows[0]["ok"] and not rows[0]["needed"]
    assert d.choose(["brain=none", "voice=local"]) == 0 and not d.brain()[0]["needed"]


def test_the_list_of_packages():
    rows = d.listed()
    assert all(len(r) == 9 for r in rows)
    assert d.there("cmd:nothing-like-this,sh") and not d.there("cmd:nothing-like-this") and d.there("py:json,re") and not d.there("py:nothing_like_this") and not d.there("gi:Nothing-1.0")


def test_wanted_models_are_ones_everybody_may_use(monkeypatch):
    from terp.voice import models
    for lang in ("en_US.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "ja_JP.UTF-8"):
        monkeypatch.setenv("LANG", lang)
        monkeypatch.delenv("LC_ALL", raising=False)
        names = d.wanted()
        assert names[0] == "vad" and [models.CATALOG[n].use for n in names] == ["vad", "ears", "voice"]
        assert not {"lessac", "ryan", "amy"} & set(names)               # their recordings may not be used by everybody for everything
