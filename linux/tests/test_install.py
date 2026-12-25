"""install.sh, remove.sh, update.sh and the launcher, with a home of their own. No package manager and no download is ever really started: stand-ins write down what they were told."""
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

TOP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOP))
OS = {"apt": 'ID=ubuntu\nID_LIKE=debian\nPRETTY_NAME="Ubuntu 24.04"\n', "dnf": 'ID=fedora\nPRETTY_NAME="Fedora Linux 43"\n', "pacman": 'ID=endeavouros\nID_LIKE=arch\nPRETTY_NAME="EndeavourOS"\n',
      "zypper": 'ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"\nPRETTY_NAME="openSUSE Tumbleweed"\n', "apk": 'ID=alpine\nPRETTY_NAME="Alpine Linux"\n', "nix": 'ID=nixos\nPRETTY_NAME="NixOS 25.11"\n', "": 'ID=mystery\nPRETTY_NAME="Mystery OS"\n'}
KNOWN = {"apt": 'case "$1 $2" in "apt-cache policy") echo "$3:"; echo "  Candidate: 1.0";; esac'}


@pytest.fixture
def pc(tmp_path):
    """A PC with nothing on it but a shell and Python without the desktop's libraries. pc(manager, *words) runs install.sh there."""
    root, bin_, home = tmp_path / "root", tmp_path / "bin", tmp_path / "home with a space"
    for d in (root / "etc", root / "run", root / "usr/bin", bin_, home):
        d.mkdir(parents=True)
    log = tmp_path / "log"
    for x in "bash sh sed grep head tail cat tr sort uname readlink dirname basename timeout mkdir chmod cp rm ln mv env id printf diff touch find sleep".split():
        if at := shutil.which(x):
            (bin_ / x).symlink_to(at)

    def stand_in(name, body=":"):
        f = bin_ / name
        f.write_text(f'#!/bin/bash\necho "{name} $*" >>{str(log)!r}\n{body}\n')
        f.chmod(0o755)

    def run(manager, *words, desktop="GNOME", wayland=True, script="install.sh", say="", extra=None, before=None):
        (root / "etc/os-release").write_text(OS[manager])
        for name, body in dict(apt={"apt-get": ":", "apt-cache": 'echo "$2:"; echo "  Candidate: 1.0"'}, dnf={"dnf": '[[ "$*" == *repoquery* ]] && echo x; true'}, pacman={"pacman": ":"}, zypper={"zypper": ":"},
                               apk={"apk": '[[ $1 == search ]] && echo x; true'}).get(manager, {}).items():
            stand_in(name, body)
        stand_in("sudo", '"$@"')
        if before:
            before(root, stand_in)
        env = {"PATH": str(bin_), "HOME": str(home), "TERPPILOT_SYSROOT": str(root), "LANG": "C.UTF-8", "XDG_CURRENT_DESKTOP": desktop, "XDG_SESSION_TYPE": "wayland" if wayland else "x11", **({"WAYLAND_DISPLAY": "wayland-9"} if wayland else {"DISPLAY": ":99"}), **(extra or {})}
        r = subprocess.run([str(bin_ / "bash"), str(TOP / script), *words], env=env, input=say, capture_output=True, text=True, timeout=60)
        r.log = log.read_text() if log.exists() else ""
        r.home, r.all = home, r.stdout + r.stderr
        return r
    return run


@pytest.mark.parametrize("manager,line", [("apt", "apt-get install -y --no-install-recommends"), ("dnf", "dnf install -y"), ("pacman", "pacman -S --needed --noconfirm"), ("zypper", "zypper --non-interactive install --no-recommends"), ("apk", "apk add")])
def test_dry_run_shows_the_packages_and_changes_nothing(pc, manager, line):
    r = pc(manager, "--dry-run", "--brain", "none", "--voice", "local")
    assert r.returncode == 0, r.all
    assert line in r.stdout and "at-spi2-core" in r.stdout and "reading and pressing the controls" in r.stdout
    assert not re.search(r"^\S+ (?:.* )?(?:install|add|-S) ", r.log, re.M), r.log             # only looked things up
    assert not list(r.home.iterdir())


def test_the_list_fits_the_desktop(pc):
    gnome = pc("dnf", "--dry-run", "--brain", "none", "--voice", "none").stdout
    sway = pc("dnf", "--dry-run", "--brain", "none", "--voice", "none", desktop="sway").stdout
    x11 = pc("dnf", "--dry-run", "--brain", "none", "--voice", "none", desktop="XFCE", wayland=False).stdout
    assert "grim" in sway and "grim" not in gnome and "grim" not in x11
    assert "python3-xlib" in x11 and "python3-xlib" not in gnome
    assert "espeak-ng" not in gnome                                                            # who types needs no voice


def test_nobody_there_is_a_no(pc):
    r = pc("dnf", "--brain", "none", "--voice", "none")
    assert "nobody is here to answer, so no" in r.stdout and " install -y " not in r.log.replace("repoquery", "")
    assert r.returncode == 1 and "Install the packages above" in r.stderr


def test_a_no_is_a_no(pc):
    r = pc("pacman", "--brain", "none", "--voice", "none", say="n\n")
    assert "Left out" in r.stdout and "pacman -S --needed" not in r.log


def test_yes_uses_sudo_once_and_says_so(pc):
    r = pc("dnf", "--brain", "none", "--voice", "none", "--yes")
    if os.geteuid():
        assert "sudo dnf install -y" in r.stdout and r.log.count("sudo dnf install") == 1
    assert r.log.count("\ndnf install -y") + r.log.startswith("dnf install -y") == 1
    assert "packages dnf" in (r.home / ".local/share/terppilot/installed").read_text()


def test_immutable_systems(pc):
    def ostree(root, stand_in):
        (root / "run/ostree-booted").touch()
        stand_in("rpm-ostree")
    r = pc("dnf", "--brain", "none", "--voice", "none", "--yes", before=ostree)
    assert r.returncode == 0 and "rpm-ostree install" in r.log and "Restart this PC" in r.stdout and "dnf install" not in r.log

    def steam(root, stand_in):
        (root / "run/ostree-booted").unlink()
        stand_in("steamos-readonly")
    r = pc("pacman", "--brain", "none", "--voice", "none", "--yes", before=steam)
    assert "SteamOS" in r.stdout and "pacman -S --needed" not in r.log


def test_nixos_only_tells(pc):
    r = pc("nix", "--yes")
    assert r.returncode == 0 and "nix-shell" in r.stdout and not r.log and not list(r.home.iterdir())


def test_unknown_linux(pc):
    r = pc("", "--brain", "none", "--voice", "none", "--yes")
    assert "does not know the package manager" in r.stdout and "gi:Atspi-2.0" in r.stdout


@pytest.mark.parametrize("words,said", [(["--brain", "gemini"], "--brain is"), (["--voice", "chatgpt"], "only in the Windows version"), (["--key", "sk-abcdefghijklmnopqrstuvwx"], "the name of an environment variable"),
                                        (["--key", "sk_abcdefghijklmnopqrstuvwx"], "the name of an environment variable"), (["--what"], "does not know --what"), (["--brain"], "needs a word"), (["--brain", "api", "--voice", "none", "--dry-run"], "needs --address")])
def test_wrong_words(pc, words, said):
    r = pc("apt", *words)
    assert r.returncode == 1 and said in r.stderr and "abcdefghij" not in r.all


def test_not_with_sudo(pc):
    if os.geteuid():
        pytest.skip("needs root")
    r = pc("apt", "--dry-run", extra={"SUDO_USER": "ada"})
    assert r.returncode == 1 and "without sudo" in r.stderr


def test_help_and_list(pc):
    assert "--dry-run" in pc("apt", "--help").stdout
    for m in ("apt", "dnf", "pacman", "zypper", "apk"):
        names = pc(m, "--list").stdout.split()
        assert len(names) > 15 and len(names) == len(set(names)) and "-" not in names


# ---- a whole setup, with the packages that are here ----

def real(script, home, *words, say=""):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "TERPPILOT_")) and k not in ("DISPLAY", "WAYLAND_DISPLAY", "SUDO_USER")}
    run = home / "run"
    run.mkdir(mode=0o700, exist_ok=True)
    return subprocess.run([str(TOP / script), *words], env={**env, "HOME": str(home), "XDG_RUNTIME_DIR": str(run)}, input=say, capture_output=True, text=True, timeout=200)


def ready():
    r = subprocess.run(["/usr/bin/python3", "-I", "-c", "import gi, cairo, dbus, numpy, ensurepip, venv; gi.require_version('Atspi', '2.0')"], capture_output=True, timeout=30)
    return r.returncode == 0


@pytest.mark.skipif(not ready(), reason="the distribution's packages are not here")
def test_in_and_out_again(tmp_path):
    r = real("install.sh", tmp_path, "--brain", "local", "--address", "http://127.0.0.1:9/v1", "--model", "m", "--voice", "none", "--yes", "--no-system")
    assert "Health check" in r.stdout, r.stdout + r.stderr
    share = tmp_path / ".local/share"
    entry = share / "applications/org.onlyterp.TerpPilot.desktop"
    text = entry.read_text()
    assert "X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2\n" in text and f'Exec="{share}/terppilot/venv/bin/python" -I -m terp\n' in text
    if shutil.which("desktop-file-validate"):
        assert not subprocess.run(["desktop-file-validate", str(entry)], capture_output=True, text=True, timeout=20).stdout
    settings = (tmp_path / ".config/terppilot/settings.json").read_text()
    assert '"brain": "server"' in settings and '"server_model": "m"' in settings and '"ears": "off"' in settings
    assert stat.S_IMODE((tmp_path / ".config/terppilot").stat().st_mode) == 0o700
    link = tmp_path / ".local/bin/terppilot"
    v = subprocess.run([str(link), "version"], env={**os.environ, "HOME": str(tmp_path)}, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert v.returncode == 0 and re.match(r"\d+\.\d+", v.stdout), v.stderr
    again = real("install.sh", tmp_path, "--keep", "--yes", "--no-system")
    assert "A Python of its own" not in again.stdout and (tmp_path / ".config/terppilot/settings.json").read_text() == settings

    kept = real("remove.sh", tmp_path)                                  # nobody there
    assert "Nothing was removed" in kept.stdout and entry.exists()
    (share / "applications/other.desktop").write_text("[Desktop Entry]\n")
    gone = real("remove.sh", tmp_path, "--yes")
    assert gone.returncode == 0, gone.stderr
    assert not entry.exists() and not link.is_symlink() and not (share / "terppilot/venv").exists() and (share / "applications/other.desktop").exists()
    assert (tmp_path / ".config/terppilot/settings.json").exists()      # what is theirs stays
    real("remove.sh", tmp_path, "--yes", "--mine")
    assert not (tmp_path / ".config/terppilot").exists() and not (share / "terppilot").exists()


@pytest.mark.parametrize("answers,extension,notes", [("y\ny\nn\nn\n", False, True), ("y\nn\nn\nn\n", True, True), ("y\nn\nn\ny\n", True, False), ("n\n", True, True)])
def test_each_answer_goes_to_its_own_question(tmp_path, answers, extension, notes):
    """What was installed is read from a file, and the answers must not come from there."""
    share = tmp_path / ".local/share"
    ext, mine = share / "gnome-shell/extensions/terppilot@onlyterp.github.io", share / "terppilot"
    ext.mkdir(parents=True)
    mine.mkdir()
    (ext / "metadata.json").write_text("{}")
    (mine / "installed").write_text("extension terppilot@onlyterp.github.io\ngsettings org.gnome.desktop.interface toolkit-accessibility false\npackages apt grim\n")
    (mine / "notes.json").write_text("[]")
    r = real("remove.sh", tmp_path, say=answers)
    assert r.returncode == 0 and ext.exists() == extension and (mine / "notes.json").exists() == notes, r.stdout


def test_somebody_elses_files_stay(tmp_path):
    from terp import login
    os.environ.pop("XDG_CONFIG_HOME", None)
    d = tmp_path / ".config/autostart"
    d.mkdir(parents=True)
    (d / login.NAME).write_text("[Desktop Entry]\nExec=other\n")
    r = real("remove.sh", tmp_path, "--yes")
    assert r.returncode == 0 and (d / login.NAME).exists()


def test_login(tmp_path, monkeypatch):
    from terp import core, login
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "d"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "c"))
    with pytest.raises(core.Trouble):
        login.set_on(True)
    login.menu().parent.mkdir(parents=True)
    login.menu().write_text('[Desktop Entry]\nExec="/a b/python" -I -m terp\nX-TerpPilot=yes\n')
    login.set_on(True)
    login.set_on(True)
    assert login.is_on() and login.file().read_text().count("--quiet") == 1
    login.set_on(False)
    login.set_on(False)
    assert not login.is_on() and not login.file().exists()


def test_update(tmp_path):
    """A copy made with git gets what is new, and one with changes of its own is left alone."""
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]
    env = {**os.environ, "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}

    def g(at, *a):
        return subprocess.run([*git, *a], cwd=at, env=env, capture_output=True, text=True, timeout=30, check=True)
    far, near = tmp_path / "far", tmp_path / "near"
    (far / "linux").mkdir(parents=True)
    shutil.copy(TOP / "update.sh", far / "linux")
    (far / "VERSION").write_text("1.0\n")
    ran = tmp_path / "ran"
    (far / "linux/install.sh").write_text(f"#!/bin/sh\necho \"$@\" >{ran}\n")
    (far / "linux/install.sh").chmod(0o755)
    g(far, "init")
    g(far, "add", ".")
    g(far, "commit", "-m", "one")
    subprocess.run([*git, "clone", "-q", str(far), str(near)], env=env, check=True, timeout=30)

    def update():
        return subprocess.run([str(near / "linux/update.sh")], env=env, capture_output=True, text=True, timeout=30)
    assert "newest version already" in update().stdout and not ran.exists()
    (far / "VERSION").write_text("1.1\n")
    (far / "linux/new").write_text("x")
    g(far, "add", ".")
    g(far, "commit", "-m", "Something new")
    (near / "VERSION").write_text("mine\n")
    r = update()
    assert r.returncode == 1 and "You changed files" in r.stderr and (near / "VERSION").read_text() == "mine\n"
    (near / "VERSION").write_text("1.0\n")
    r = update()
    assert r.returncode == 0 and "Something new" in r.stdout and ran.read_text().strip() == "--keep" and (near / "linux/new").exists()
