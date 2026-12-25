"""Finding, naming and starting apps, with .desktop files made here. Nothing opens a window."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from terp import apps as A
from terp.apps import Ambiguous, App, Apps, address, plain, program, split_exec
from terp.core import Trouble


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """A PC with nothing on it. pc(id, "Name=…", …) installs an app."""
    home, share, prog = tmp_path / "home", tmp_path / "share", tmp_path / "bin"
    for d in (home / ".local/share/applications", share / "applications", prog):
        d.mkdir(parents=True)
    for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "BROWSER", "XDG_SESSION_DESKTOP", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        monkeypatch.delenv(k, raising=False)
    for k, v in dict(HOME=home, XDG_DATA_DIRS=share, XDG_CONFIG_DIRS=tmp_path / "etc", TERPPILOT_APPS_ONLY="1", LANG="C.UTF-8", XDG_CURRENT_DESKTOP="", PATH=f"{prog}:/usr/bin:/bin").items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setattr(A.os.path, "realpath", lambda p, real=os.path.realpath: "/usr/bin/none" if "x-terminal-emulator" in str(p) else real(p))

    def add(id, *lines, user=False, exec=None):
        run = prog / (exec or id.rsplit(".", 1)[-1].lower())
        if not run.exists():
            run.write_text("#!/bin/sh\nexit 0\n")
            run.chmod(0o755)
        text = "\n".join(lines)
        if "Exec=" not in text:
            text += f"\nExec={run.name} %U"
        at = (home / ".local/share" if user else share) / "applications" / f"{id}.desktop"
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text("# made by a test\n[Desktop Entry]\nType=Application\n" + text + "\n\n[Desktop Action x]\nName=Not this\nExec=nor-this\n")
        return at
    add.home, add.bin, add.share = home, prog, share
    return add


@pytest.fixture
def full(pc):
    web = "MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;"
    pc("firefox", "Name=Firefox Web Browser", "GenericName=Web Browser", "Categories=Network;WebBrowser;", web)
    pc("google-chrome", "Name=Google Chrome", "GenericName=Web Browser", "Categories=Network;WebBrowser;", web, "StartupWMClass=Google-chrome")
    pc("code", "Name=Visual Studio Code", "Categories=Development;IDE;", "Keywords=vscode;", "StartupWMClass=Code")
    pc("org.gnome.Nautilus", "Name=Files", "Categories=GNOME;FileManager;", "MimeType=inode/directory;", "Exec=nautilus --new-window %U", exec="nautilus")
    pc("org.gnome.Calculator", "Name=Calculator", "Categories=Calculator;", "Exec=gnome-calculator", exec="gnome-calculator")
    pc("org.kde.kcalc", "Name=KCalc", "GenericName=Scientific Calculator", "Categories=Calculator;")
    pc("org.kde.kate", "Name=Kate", "GenericName=Advanced Text Editor", "Categories=TextEditor;")
    pc("org.gnome.Terminal", "Name=Terminal", "Categories=TerminalEmulator;", "Exec=gnome-terminal", exec="gnome-terminal")
    pc("libreoffice-writer", "Name=LibreOffice Writer", "Exec=libreoffice --writer %U", exec="libreoffice")
    pc("libreoffice-calc", "Name=LibreOffice Calc", "Keywords=spreadsheet;sheet;", "Exec=libreoffice --calc %U", exec="libreoffice")
    pc("org.gnome.Settings", "Name=Settings", "OnlyShowIn=GNOME;", "Categories=Settings;", exec="settings")
    pc("systemsettings", "Name=System Settings", "OnlyShowIn=KDE;", "Categories=Settings;")
    return Apps()


@pytest.mark.parametrize("said, id", [
    ("Firefox", "firefox"), ("the firefox app", "firefox"), ("chrome", "google-chrome"), ("Google Chrome", "google-chrome"), ("vs code", "code"), ("VSCode", "code"), ("V S Code", "code"), ("visual studio code", "code"),
    ("files", "org.gnome.Nautilus"), ("file manager", "org.gnome.Nautilus"), ("nautilus", "org.gnome.Nautilus"), ("no till us", "org.gnome.Nautilus"), ("the calculator", "org.gnome.Calculator"), ("k calc", "org.kde.kcalc"),
    ("Cate", "org.kde.kate"), ("terminal", "org.gnome.Terminal"), ("console", "org.gnome.Terminal"), ("word", "libreoffice-writer"), ("libra office writer", "libreoffice-writer"), ("calc", "libreoffice-calc"), ("spreadsheet", "libreoffice-calc"),
    ("fire fox", "firefox"), ("text editor", "org.kde.kate"), ("scientific calculator", "org.kde.kcalc")])
def test_names(full, said, id):
    assert full.find(said).id == id


@pytest.mark.parametrize("said", ["", "google", "app", "the", "flying carpet", "send", "text", "xx", "../../bin/sh", "/usr/bin/kate", "sh -c ls", "settings", "a" * 200, "http://firefox"])
def test_no_app(full, said):
    assert full.find(said) is None


def test_two_equal_ones_are_asked_about(full):
    with pytest.raises(Ambiguous) as e:
        full.find("browser")
    assert "Firefox Web Browser" in str(e.value) and "Google Chrome" in str(e.value) and "—" not in str(e.value)
    with pytest.raises(Trouble):
        full.browse("https://example.com")
    with pytest.raises(Ambiguous):
        full.find("libreoffice")


def test_the_open_one_decides(full):
    full.running = lambda: [full.get("google-chrome"), None]
    assert full.find("browser").id == "google-chrome"
    full.running = lambda: [full.get("firefox")]
    assert full.find("browser").id == "firefox"             # not remembered from before
    assert full.find("Fire Web Br").id == "firefox"         # half heard


def test_default_browser(full, pc, monkeypatch):
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text("[Added Associations]\nx-scheme-handler/https=firefox.desktop;\n[Default Applications]\nx-scheme-handler/https=gone.desktop;google-chrome.desktop;\n")
    assert full.browser().id == full.find("the browser").id == "google-chrome"
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    (conf / "kde-mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=firefox.desktop\n")
    assert full.browser().id == "firefox" and full.find("browser").id == "firefox"


def test_settings_belong_to_the_desktop(full, monkeypatch):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
    assert full.find("settings").id == "org.gnome.Settings"
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    assert full.find("settings").id == "systemsettings"
    assert full.find("system preferences").id == "systemsettings"


def test_what_is_not_shown(pc):
    pc("a", "Name=Alpha Tool", "NoDisplay=true")
    pc("b", "Name=Beta Tool", "Hidden=true")
    pc("c", "Name=Gamma Tool", "TryExec=not-there-at-all")
    pc("d", "Name=Delta Tool", "Exec=not-there-either")
    pc("e", "Name=Epsilon Tool", "OnlyShowIn=KDE;")
    pc("g", "Name=Zeta Tool", "Exec=env A=1 not-there")
    pc("f", "Name=Omega Tool")
    a = Apps()
    assert [x.id for x in a.all()] == ["f"]
    assert a.get("a").hidden and a.owner(0, "a").id == "a"  # but its window is still known


def test_the_users_own_wins(pc):
    pc("x", "Name=From The System")
    pc("x", "Name=My Own", user=True)
    pc("y", "Name=Taken Away")
    pc("y", "Name=Taken Away", "Hidden=true", user=True)
    pc("kde/deep", "Name=Deep One", exec="deep")
    assert sorted((x.id, x.name) for x in Apps().all()) == [("kde-deep", "Deep One"), ("x", "My Own")]


def test_same_app_twice(pc):
    pc("firefox", "Name=Firefox", exec="firefox")
    pc("org.mozilla.firefox", "Name=Firefox", "Exec=flatpak run --command=firefox org.mozilla.firefox @@u %u @@", exec="flatpak")
    a = Apps()
    assert a.find("firefox").name == "Firefox"
    a.running = lambda: [a.get("org.mozilla.firefox")]
    assert a.find("firefox").id == "org.mozilla.firefox"


def test_other_languages(pc, monkeypatch):
    monkeypatch.setenv("LANG", "de_AT.UTF-8")
    pc("org.gnome.Calculator", "Name=Calculator", "Name[de]=Taschenrechner", "Name[fr]=Calculatrice", exec="gnome-calculator")
    pc("m", "Name=Music", "Name[de]=Müsik Spieler")
    a = Apps()
    assert a.find("Taschenrechner").name == "Taschenrechner" and a.find("calculator").id == "org.gnome.Calculator" and a.find("Calculatrice") is None and a.find("musik spieler").id == "m"


def test_new_and_removed_apps_are_seen_at_once(pc):
    a = Apps()
    assert a.find("newcomer") is None
    at = pc("new", "Name=Newcomer")
    assert a.find("newcomer").id == "new"
    at.unlink()
    assert a.find("newcomer") is None


def test_fast(full, pc):
    for n in range(300):
        pc(f"filler{n}", f"Name=Filler Program {n}", exec="filler")
    full.find("firefox")
    for name in ("firefox", "no till us", "flying carpet"):
        full.find(name)
        t = time.perf_counter()
        for _ in range(20):
            full.find(name)
        assert (time.perf_counter() - t) / 20 < .005


def test_exec_words():
    assert split_exec(r'"/opt/my app/run" --x "a \"b\" \$c" d') == ["/opt/my app/run", "--x", 'a "b" $c', "d"]
    assert split_exec('sh -c "unfinished') == []
    assert program(["env", "A=1", "-u", "B", "/usr/bin/foo"]) in ("foo", "B") and program(["/usr/bin/flatpak", "run", "--branch=stable", "org.x.Y", "@@u"]) == "org.x.Y" and program(["python3", "/usr/bin/tweaks"]) == "tweaks"
    app = App("x", "X", exec=["run", "--url=%u", "%i", "%c", "50%%"], icon="pic")
    assert A._expand(app, ["https://a.b/?q=$(id);%u"]) == ["run", "--url=https://a.b/?q=$(id);%u", "--icon", "pic", "X", "50%"]
    assert A._expand(App("x", "X", exec=["run"]), ["https://a.b"]) == ["run", "https://a.b"]
    assert A._expand(App("x", "X", exec=["run", "%f"]), ["file:///a%20b"]) == ["run", "/a b"]


@pytest.mark.parametrize("url, good", [
    ("example.com", "https://example.com"), ("https://a.b/c?d=e#f", "https://a.b/c?d=e#f"), ("HTTP://A.b", "http://A.b"), ("localhost:8080/x", "https://localhost:8080/x"), ("http://[::1]:80/", None), ("https://münchen.de/ü", "https://münchen.de/ü"),
    ("mailto:a@b.c?subject=Hi%20you&attach=/etc/passwd", "mailto:a@b.c?subject=Hi%20you"), ("mailto:a@b.c", "mailto:a@b.c"), ("mailto:a@b.c?to=x%0Abcc:y@z.w", "mailto:a@b.c"),
    ("file:///etc/passwd", None), ("javascript:alert(1)", None), ("/etc/passwd", None), ("--version", None), ("data:text/html,x", None), ("steam://run/1", None), ("https://u:p@a.b", None), ("https://a.b@c.d", None), ("ftp://a.b", None),
    ("https://a.b/x y", None), ("https://", None), ("", None), ("https://a.b/\n", "https://a.b/"), ("https://a.b/\nx", None), ("smb://x", None), ("chrome://settings", None), ("https://-x.y", None), ("vscode:extension/x", None), ("about:config", None)])
def test_addresses(url, good):
    if url == "http://[::1]:80/":
        assert address(url) == url or address(url) is None
    else:
        assert address(url) == good


def test_folders(full, pc):
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Heruntergeladenes"\nXDG_DESKTOP_DIR="$HOME/"\nXDG_MUSIC_DIR="$HOME/Musik"\n')
    for d in ("Heruntergeladenes", "Documents", "Projects", ".secret", "Musik"):
        (pc.home / d).mkdir()
    f = full.folder
    assert f("downloads") == f("my Downloads folder") == f("heruntergeladenes") == pc.home / "Heruntergeladenes"
    assert f("documents") == pc.home / "Documents" and f("projects folder") == pc.home / "Projects" and f("home") == pc.home and f("music folder") == pc.home / "Musik"
    assert f("projects") is None and f("music") is None and f("desktop") is None and f("secret folder") is None and f("../etc folder") is None and f("pictures") is None


def test_starting(pc, monkeypatch):
    out = pc.home / "out"
    run = pc.bin / "probe"
    run.write_text(f'#!/bin/sh\n{{ for a in "$@"; do echo "arg $a"; done; ps -o sid= -p $$; echo "home $PWD"; env; }} > {out}.tmp; mv {out}.tmp {out}; echo noise; echo noise >&2\n')
    run.chmod(0o755)
    monkeypatch.setenv("VIRTUAL_ENV", "/opt/venv")
    monkeypatch.setenv("LD_PRELOAD", "/usr/lib/libnot-layer-shell.so")
    monkeypatch.setenv("TERPPILOT_SECRET", "x")
    pc("probe", "Name=Probe", "Exec=probe --flag %u", "Categories=WebBrowser;", "MimeType=text/html;x-scheme-handler/https;")
    a = Apps()
    s = a.browse("https://a.b/?x=$(touch%20bad);'&y", a.get("probe"), token="tok")
    end = time.time() + 5
    while not out.exists() and time.time() < end:
        time.sleep(.01)
    lines = out.read_text().splitlines()
    assert lines[:2] == ["arg --flag", "arg https://a.b/?x=$(touch%20bad);'&y"]
    assert int(lines[2]) == s.pid != os.getsid(0) and f"home {pc.home}" in lines and "XDG_ACTIVATION_TOKEN=tok" in lines
    assert not any(x.startswith(("VIRTUAL_ENV", "LD_PRELOAD", "TERPPILOT")) for x in lines)
    time.sleep(.2)
    assert not Path(f"/proc/{s.pid}").exists() and not s.failed          # no zombie


def test_start_that_fails(pc):
    pc("probe", "Name=Probe", "Exec=probe")
    a = Apps()
    app = a.get("probe")
    (pc.bin / "probe").unlink()
    with pytest.raises(Trouble, match="Probe could not be started"):
        a.start(app)


def test_chromium_is_told_to_speak(full, pc, monkeypatch):
    got = []
    monkeypatch.setattr(A, "_spawn", lambda argv, app, token="": got.append(argv))
    full.browse("https://a.b", full.get("google-chrome"))
    full.browse("https://a.b", full.get("firefox"))
    assert got == [["google-chrome", "--force-renderer-accessibility", "https://a.b"], ["firefox", "https://a.b"]]


def test_in_a_terminal(full, pc, monkeypatch):
    got = []
    monkeypatch.setattr(A, "_spawn", lambda argv, app, token="": got.append(argv))
    pc("htop", "Name=Htop", "Terminal=true", "Exec=htop")
    monkeypatch.setattr(A.shutil, "which", lambda p, real=A.shutil.which: None if p == "xdg-terminal-exec" else real(p))
    full.start(full.find("htop"))
    assert got == [["gnome-terminal", "--", "htop"]]


def test_whose_window(full):
    own = lambda *n: getattr(full.owner(0, *n), "id", None)
    assert own("Google-chrome") == "google-chrome" and own("code") == "code" and own("org.kde.kate") == "org.kde.kate" and own("kate") == "org.kde.kate" and own("gnome-calculator") == "org.gnome.Calculator"
    assert own("libreoffice-writer") == "libreoffice-writer" and own("libreoffice") is None and own("nobody") is None and own("", "firefox") == "firefox"


def test_a_window_that_calls_itself_something_else(full):
    assert full.owner(0, "chrome-for-testing") is None
    full.learn("Chrome-For-Testing", full.get("google-chrome"))
    full.learn("code", full.get("google-chrome"))
    full.refresh(force=True)
    assert full.owner(0, "chrome-for-testing").id == "google-chrome" and full.owner(0, "code").id == "code"


def test_whose_process(pc):
    pc("sleeper", "Name=Sleeper", "Exec=/usr/bin/sleep 5")
    a, p = Apps(), subprocess.Popen(["sleep", "5"])
    try:
        time.sleep(.1)
        assert a.owner(p.pid, "something-else").id == "sleeper"
    finally:
        p.kill()
        p.wait()


def test_plain():
    assert plain("The Firefox app") == "firefox" and plain("app") == "app" and plain("Notepad++") == "notepad plus plus"
