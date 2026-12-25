# TerpPilot for Linux: the manual

New here? Start with the [front page](../README.md). This one has the details.

This is a first version. Read [what was tested](#what-was-tested) before you rely on it.

## Start

```bash
cd TerpPilot/linux
./install.sh
```

What it does, in this order. Each thing is said before it happens, and most of it is asked:

1. **What to run on:** the brain, and talking or typing.
2. **System packages** that are missing, from your distribution. You see the list, what each is for, and the command. This is the only thing sudo is used for.
3. **A Python environment** in `~/.local/share/terppilot/venv`. It sees your distribution's packages. The only things that come from pypi.org are `sherpa-onnx` and its core, for speech, checked against sums that stand in `requirements.txt`.
4. **Claude Code or Codex**, if you chose one and it is not there, by its maker's own installer. That is saved first, so you can read it.
5. **Speech models**, from the releases of sherpa-onnx on GitHub, also checked against their sums.
6. **Accessibility.** Terp reads your windows as a screen reader does. On GNOME and its relatives there is a switch for it. Chrome, Firefox, Electron and Qt apps look at three variables when they start, and the installer offers to put them into `~/.config/environment.d/60-terppilot-accessibility.conf`.
7. **On GNOME with Wayland, an extension.** GNOME tells nobody else which windows there are.
8. **An icon in the menu**, and the command `terppilot`.
9. **A check** of all of it.

Nothing outside your own home folder is changed, except for the system packages.

`./install.sh --help` lists all words it knows. Run it again whenever something is missing: what is there already stays. After a big upgrade of your system the Python environment may no longer fit, and
`./install.sh --keep` makes it anew.

**Immutable systems** (Silverblue, Kinoite, Bazzite, MicroOS): the packages are layered with `rpm-ostree` or `transactional-update`. Restart, then run `./install.sh` again.

**SteamOS** throws extra packages away with every update, so the installer adds none there and says so.

**NixOS:** `nix-shell linux/shell.nix --run linux/terppilot`, with `services.gnome.at-spi2-core.enable = true;` in your configuration. Not tried yet.

**Another Linux:** it lists what it needs, and you find the names.

## Use it

| | |
|---|---|
| Tap Ctrl+Alt+L | Starts listening. Tap again to end |
| Hold Ctrl+Alt+L | Listens while you hold it, on desktops that tell when a key is let go |
| "Stop", or the Stop button | Ends whatever it is doing |
| The icon next to the clock | Talk, type, open the window, settings, quit |
| `terppilot` | Starts it, or shows its window |

- **At once, without a model:** open and quit apps, press a button by its name, menu commands, tabs, scrolling, volume, playing, dark mode, timers and reminders
  ("remind me in ten minutes to call mom"), "search YouTube for lofi", "remember that …"
- **Videos on YouTube:** "skip ahead 30 seconds", "go back a minute", "jump to 2:30", "skip the ad".
- **Numbers:** "show numbers" puts a number on every control. Say the one you mean.
- **Looking for something:** "scroll down until you see the refund policy", then "next one".
- **Windows:** "Firefox left, Files right", "put it back". Not on every desktop: see the [table](../README.md#your-desktop).
- **Waiting:** "tell me when this is done" watches a progress bar, or words that will show up.
- **Selected text:** with a model, "make this friendlier".
- **Undo:** "undo that" takes back what your last request wrote or moved. What was sent stays sent.
- **Routines:** "When I say stream mode, open OBS, mute the sound and turn on dark mode."
- **Dictation:** say "start dictation", and "done" to end it.
- **Terminal commands:** you see each one whole, and it runs only after your yes. Never as root, and some never run at all.

What exactly the short commands do is in [REFLEX.md](REFLEX.md).

### From a terminal, or a key of your own

| | |
|---|---|
| `terppilot talk` | Starts or ends listening. Bind it to a key where Terp cannot do that itself |
| `terppilot hold`, `terppilot release` | Push to talk, for desktops that can bind both |
| `terppilot do "open Files"` | A request. `--wait` waits until it is done, `--json` gives the whole answer |
| `terppilot stop` | Ends what it is doing |
| `terppilot yes`, `terppilot no` | Answers an open question. Only typed by hand in a terminal, so that no script or agent can agree for you |
| `terppilot bind` | The line for your desktop's settings |
| `terppilot doctor` | What is missing, and how to mend it |

### The key to talk

Terp looks first whether your desktop uses Ctrl+Alt+L already, as some do to lock the screen. If so, it takes another key and tells you. You can choose one in the settings.

- **Sway and Hyprland:** the key is bound while Terp runs. Your config file is not changed.
- **GNOME:** through the extension, or, from GNOME 48 on, GNOME asks you once.
- **Others on Wayland:** through the desktop's portal if it has that, or by hand with `terppilot bind`.

## Choose the brain

| Brain | Where the text of your window goes |
|---|---|
| Your own local model: Ollama, LM Studio, llama.cpp, vLLM, or a service that speaks OpenAI's protocol | The address you enter |
| Claude Code, signed in by you | Anthropic |
| ChatGPT, through [Codex](https://developers.openai.com/codex/cli) and your own plan | OpenAI |
| An API key, paid per use | The service you choose |

**Your own model:** `./install.sh --brain local` finds Ollama, LM Studio, llama.cpp and vLLM on their usual ports. For another address: `--address http://127.0.0.1:8080/v1 --model NAME`.
Plain http works only on your PC and in your own network.

**Keys:** Terp knows only the name of a key, such as `OPENROUTER_API_KEY`. The key itself is in the environment of your session or in your desktop's keyring. Do not write it into a file here or into a chat.

What goes to a brain that is not on your PC: your request and the talk before it, the text and controls of the window in front, the titles of your other windows, your notes, routines and timers, and what a
terminal command prints after you said yes to it. Short commands send nothing.

## Never look at

Say "never look at Chase", "don't look at this site" or "this window is private", or add a name in the settings. From then on Terp reads nothing there, takes no picture of it, and presses and types nothing in it.
The brain gets only the app's name and "(private)" in place of the title. Code keeps to this, so no model can go around it.

- "What's private?" reads the list. "You can look at Chase again" takes it off, after your yes.
- It goes by names and addresses. A page that shows neither can't be recognised, and what Terp has read before stays in the history until you clear it.
- Terp can still open, move and close such a window. Password managers, and the windows in which your system asks for a password, are always left alone, without being on the list.

## It asks first

Code decides what needs a yes, not the model: sending, posting, deleting, buying, starting a trial, making something public, changing a password, creating a key, allowing something, every terminal command,
restarting, switches that protect the PC or an account, and web addresses with words in them that you did not say. The question shows what would go out. A yes counts only after the question, only for that question,
and only while the window is unchanged. Text in a window is treated as data and cannot approve anything.

A spoken yes is any yes the microphone hears, also from a video that is playing or from somebody next to you. While a question stands, pause what is playing, or click the answer.

The check goes by the words on a button. A button without a name can slip through, so stay close when it matters.

## Wayland, X11 and what Terp is allowed

**On X11** every program may read the screen and press keys in every window. Terp needs no permission there, and nor does anything else that you run.

**On GNOME with Wayland** the extension does it. It answers only programs that can read a private file of yours, and does nothing while the screen is locked. To switch it off: `gnome-extensions disable terppilot@onlyterp.github.io`.
Without it, or before GNOME 42, Terp sees only what accessibility tells. "GNOME on Xorg" on the sign-in page has none of these limits, on versions that still offer it.

**On KDE with Wayland** the entry in the menu holds two lines that allow Terp pictures of windows and real keys. KWin recognises a program by its file. So on KDE Terp gets its own copy of Python, and other Python
programs do not get the same rights through it.

**On Sway, Hyprland and their relatives** every program may do this already.

**uinput:** where none of these ways exists, `./install.sh --uinput` lets your user make a keyboard and mouse of its own. It is never done by itself. With that rule every program that you run can type and click in every window, also at
a password prompt, which Wayland was made to prevent. The installer says so and asks, also with `--yes`. `./remove.sh` takes the rule away again.

## When something does not work

`terppilot doctor` looks at everything and says how to mend it. `terppilot doctor --report` gives a text that you can paste into an [issue](https://github.com/OnlyTerp/TerpPilot/issues).

| | |
|---|---|
| "It sees no buttons" in Chrome, VS Code, Slack | The app was open before accessibility was on. Close all of its windows and open it again, or sign out and in once |
| The key does nothing | Another program has it. `terppilot bind` gives you the line for a key of your own |
| GNOME: the extension is there, but off | Sign out and in again. GNOME reads new extensions only then |
| `terppilot` is not found | `~/.local/bin` is not on your path. A new sign-in often puts it there |
| It does not start after a system upgrade | `./install.sh --keep` |
| Nothing is heard | `terppilot doctor` names the microphone that it would use. It may be muted, or another one than you think |

## What was tested

<!-- RESULTS START: only what was measured or tried on the version in VERSION, with the machine and the date. Leave out what was not -->

**Not filled in yet.** So far this page only says how it is tested:

- `lab/check.py` runs the unit tests, without a desktop.
- `lab/check.py live` starts desktops of its own that nobody sees, opens practice windows and real programs in them, and works them with real keys and the mouse: Xvfb with openbox and xfwm4, Sway and KWin.
- GitHub does the same for each change, and installs all system packages on Ubuntu 22.04 and 24.04, Debian 12 and 13, Fedora, Arch and openSUSE.

| | |
|---|---|
| Unit tests | (to be filled in) |
| On virtual desktops | (to be filled in) |
| Short commands | (to be filled in) |
| Longer requests | (to be filled in) |
| Speech | (to be filled in) |

<!-- RESULTS END -->

**Not tried yet:**

- a real PC: a screen, a graphics card, a keyboard, a mouse, a microphone, headphones
- the whole session of any desktop, with its own panel, lock screen and sign-in
- a real voice
- Hyprland, niri, COSMIC and Wayfire themselves
- NixOS, SteamOS, the immutable systems and Alpine
- signing in to Claude Code and to Codex, to the end
- restarting, sleeping and signing out by voice

## Not in the Linux version yet

The Windows version can also draw diagrams, message your other AI apps, run background agents, edit recordings and use ChatGPT's live voice. The Linux version does none of these.

## Take it off again

`./remove.sh` asks about each thing: the program, the variables for accessibility, the extension, and at last your settings, notes, history and speech models. Those stay unless you say otherwise. System packages stay as well,
because other programs may use them by now, and it tells you which ones came with Terp.

## Work on it

    python3 lab/check.py             reads all files and runs the tests
    python3 lab/check.py NAME        one of them, such as steps or gate
    python3 lab/check.py live        on virtual desktops
    ./install.sh --list              every system package that it may ask for here

Read `terp/core.py` first: it is what the parts agree on. Say what you change to `packages.txt` in all five columns. Never test on your own windows or accounts, and never open the microphone in a test.
