# For coding agents

TerpPilot is a voice assistant for Windows that works in the user's own apps. Python runs it (`src/app.py`), and an Electron window shows a small bar. People: see [README.md](README.md).

## Set it up for someone

1. **Check the PC, then get the files.** On a Mac, stop here and follow [mac/README.md](mac/README.md): it is another program. For this one it has to be Windows, in the user's normal session: not WSL, not a container, not over SSH. `git clone https://github.com/OnlyTerp/TerpPilot` into a folder that can stay, or download and extract the TerpPilot ZIP of the [newest release](https://github.com/OnlyTerp/TerpPilot/releases/latest). Do not start the one-line installer as `powershell -Command "irm ... | iex"`: malware uses that form, and virus scanners stop it whatever the script does.
2. **Ask two things**, unless they already said:
   - *What should do the thinking?* `claude` (their Claude plan, best tested), `chatgpt` (their ChatGPT plan), `local` (a model on their PC) or `api` (a key).
   - *How do they want to talk to it?* `chatgpt` (live voice, sounds best, needs a ChatGPT plan), `local` (Whisper and Windows' own voice: their speech stays on the PC, and it was the quickest one measured) or `none` (typing). A better voice or other ears on a speech server of their own come later, on the settings page: [docs/LOCAL.md](docs/LOCAL.md#4-give-it-a-better-voice-or-other-ears).
3. **For `local`, look first:** `nvidia-smi` for the card, and which server runs (Ollama 11434, LM Studio 1234, llama.cpp 8080, vLLM 8000). Read [docs/LOCAL.md](docs/LOCAL.md) for models by card size. Ask before you download a model: they are many gigabytes.
4. **Say what will be installed and get a yes**, because `-Yes` accepts it all: Python packages in `.venv`, Electron, [Cua Driver](https://cua.ai/docs/cua-driver), speech models, with an NVIDIA card of 6 GB or more (14 GB if a local model shares it) also NVIDIA's libraries for hearing on the card (about 1.3 GB to download, `-Gpu off` leaves them out), and, if they are missing, Python, Microsoft's Visual C++ runtime, Claude Code or Codex. Node.js is not needed. It takes about 3 GB.
5. **Run it** from the repository's folder. It asks nothing with `-Yes` and takes a few minutes. If it stops halfway, run it again: it goes on where it was.

   ```powershell
   .\install.cmd -Brain claude -Voice chatgpt -Yes
   .\install.cmd -Brain claude -Voice local -Yes
   .\install.cmd -Brain local -Voice local -Model MODEL -Yes
   .\install.cmd -Brain local -Voice local -Address http://127.0.0.1:8080/v1 -Model MODEL -Yes
   .\install.cmd -Brain api -Address https://openrouter.ai/api/v1 -Key OPENROUTER_API_KEY -Model MODEL -Voice local -Yes
   ```

   `-Gpu on|off` decides where speech is recognised, `-Shortcut` puts it on the desktop, `-Keep` leaves the settings alone.
6. **Check it:** `.venv\Scripts\python src\doctor.py --json` gives `{"ok": true, "checks": [...]}`. Each failed check has a `fix`. Do it and check again, until `ok` is true. A check with `"needed": false` is only advice.
7. **Leave these to the user:** signing in, and setting a key. If only `Signed in to ...` fails, start the app: it shows a **Sign in** button that opens Claude Code's or Codex's own sign-in, and goes on by itself afterwards. For a key, they set the environment variable themselves and open a new window.
8. **Start it:** `.\start.cmd`. Tell them: press **Ctrl+Alt+L** and talk, press it again to hang up, say "stop" to stop. The first time, the bar itself gives them three things to try, and [docs/FIRST.md](docs/FIRST.md) has ten.

**To update it later:** the user says "update yourself" to it. You cannot start that for them; what you can do is close TerpPilot, then run `.\update.cmd`. Settings and history stay.

**Something is missing or broken:** `.\install.cmd -Keep` puts it back and leaves the settings alone.

**To remove it:** the user runs `remove.cmd`. It asks about each thing, and some of it cannot be brought back, so leave the answers to them.

**If security software stops a step:** tell the user what it said and which step it was, and stop there. Never add an exclusion, never switch protection off, and do not try the same thing in a disguise. [docs/PROBLEMS.md](docs/PROBLEMS.md) has the answer for people.

### Never

- Never ask for, print or store an API key or password. `-Key` and `key =` take the **name** of an environment variable.
- Never turn on "Let other agents use this PC" for them, or edit `data/settings.json` to do it. That switch is theirs.
- Never answer an approval for them, and never weaken the approval rules to make something pass.
- Never commit `data/`. It holds their calls and memory.

## Use the PC through TerpPilot

If the user wants you to look at windows and work in them, see [docs/AGENTS.md](docs/AGENTS.md): MCP or a command line, off until they switch it on.

## Teach it something new

Do not edit `src/` for a new ability. Make an add-on: `.venv\Scripts\python kit/kit.py new NAME`, then follow [kit/GUIDE.md](kit/GUIDE.md) until `.venv\Scripts\python kit/kit.py check NAME` passes.

## Where things are

| | |
|---|---|
| `src/app.py` | the program: calls, window, timers |
| `src/start.py`, `src/stage.py` | starting the program, and starting its Electron windows |
| `src/pilot.py` | runs a request: plan, act, check. The approval rules are here |
| `src/accounts.py`, `src/chatgpt.py` | whether Claude Code and Codex are signed in, and starting their own sign-in |
| `src/brain.py`, `src/parts.py` | the models, and which part is used |
| `src/steps.py` | reads what a model writes, step by step and while it is still writing: short lines from Claude and ChatGPT, JSON from the rest |
| `src/small.py`, `src/line.py` | help for small local models, and noticing that the internet or a model server went away |
| `src/effects.py`, `src/envelope.py`, `src/disguise.py`, `src/toolrisk.py` | what the approval rules ask: what a press does, what the user never named, hidden tricks, tools of MCP servers |
| `src/proof.py`, `src/saves.py`, `src/truth.py`, `src/heed.py` | whether a press worked, whether something is really saved, whether all that was asked is done and no more, and whether what was filled in is what the user said |
| `src/plain.py`, `src/undo.py` | what the user is told when something did not work, and taking things back |
| `src/handover.py`, `src/overlay.py` | waiting for what only the user can do, such as a password, and recognising cookie notices and popups |
| `src/privacy.py`, `src/sent.py`, `src/meter.py`, `src/memory.py` | what is kept and forgotten, what the models were sent, what it cost, what it knows about the user |
| `src/silent.py`, `src/veil.py` | no microphone and no sound, and keeping private things off a screen that others can see |
| `src/choices.py` | the settings page: tries a new part before it replaces the old one |
| `src/voice.py`, `src/speech.py`, `src/ears.py` | live voice, local voice, speech recognition |
| `src/scribe.py` | ElevenLabs as the ears: what is sent, and when this PC hears by itself |
| `src/deck.py` | pause, play, next, ads, and moving a video: which player is meant |
| `src/nearby.py` | speech servers: hearing and talking with models that run in another program or on another PC |
| `src/reflex.py`, `src/words.py` | short commands that need no model |
| `src/tongue.py`, `src/languages.toml` | languages other than English. The words themselves are all in the second file |
| `src/likely.py`, `src/speakers.py`, `src/whose.py`, `src/wake.py`, `src/aloud.py` | names on the screen as a help for hearing, telling the PC's own sound from the user, whether a yes came from another voice, the start phrase, how text is read out |
| `src/desktop.py`, `src/page.py`, `src/hands.py` | windows, web pages, clicks and typing |
| `src/appbook.py`, `src/book/` | pages, searches and shortcuts of certain apps, one small file each. `python lab/appbook_test.py NAME` checks one, on any system |
| `src/host.py`, `src/extras.py` | built-in abilities, and add-ons from others |
| `src/fence.py`, `src/sites.py`, `src/options.py` | what an add-on's Python can reach, the sites it named, and what the user can set in it |
| `src/native.py`, `src/fresh.py`, `src/byname.py` | small Windows calls, whether a window changed since it was read, and controls that are not there yet |
| `src/pointat.py`, `src/went.py` | what the mouse was on when the user said "this", and whether they went to a window themselves or it just came up |
| `src/borrow.py` | using the clipboard for a moment and giving it back as it was |
| `src/sight.py`, `src/eyes.py` | windows that paint themselves: text recognition, and boxes and icons in the picture |
| `src/knobs.py`, `src/chords.py`, `src/strokes.py`, `src/carry.py`, `src/held.py` | menus, dates and sliders, shortcuts, dragging and drawing, real drag and drop, keys held down |
| `src/terminal.py`, `src/java.py`, `src/jab.py`, `src/tk.py`, `src/gecko.py`, `src/deaf.py` | what needs a way of its own: terminals, Java programs, Tk programs, Firefox and its relatives, and programs that ignore keys or clicks in the background |
| `src/host.py`, `src/extras.py` | built-in abilities, and add-ons from others. `ADDONS` in the first lists the built-in ones: `draw` is `src/draw.py`. The rows below are mostly these |
| `src/door.py` | calls to the abilities go through here, so that one that breaks or hangs costs only its own answer |
| `src/reader.py`, `src/papers.py`, `src/quiz.py`, `src/redpen.py`, `src/slips.py` | questions about a window or the user's documents, a test on the text in front, and mistakes in a text before it goes out |
| `src/office.py`, `src/gdocs.py`, `src/pdfform.py`, `src/pdfpage.py`, `src/mailweb.py`, `src/agenda.py`, `src/ics.py` | Excel, Word and LibreOffice, Google Sheets and Docs, PDF forms, web mail, the calendar |
| `src/across.py`, `src/bulk.py`, `src/rest.py`, `src/count.py`, `src/surf.py`, `src/pickers.py` | work across windows, whole lists, repeating a row the user did, counting aloud, finding things on pages, file windows |
| `src/system.py`, `src/tidy.py`, `src/space.py`, `src/chores.py`, `src/fixit.py`, `src/pulse.py`, `src/programs.py`, `src/tweaks.py` | files, clipboard and power, disk space, small jobs, repairs, what the PC is doing, installing programs, Windows settings |
| `src/pc.py`, `src/when.py`, `src/bell.py`, `src/lists.py`, `src/weather.py`, `src/inbox.py` | sound and timers, clock times, ringing while closed, lists and notes, weather, notifications |
| `src/habits.py`, `src/teach.py`, `src/lesson.py`, `src/pins.py`, `src/react.py`, `src/skills.py` | routines, watchers and schedules, learning by watching, lessons to share, notes that wait, pressing at the right moment, SKILL.md folders |
| `src/late.py` | requests whose time went by, and what waits behind the one that is running |
| `src/backup.py`, `src/copies.py`, `src/scheduler.py` | backups that go on while TerpPilot is closed: arranging them, the small program that copies, and Windows' own scheduler |
| `src/draw.py`, `src/diagram.py`, `src/script.py`, `src/scene.py`, `src/guide.py`, `src/follow.py` | marks and diagrams on the screen, pointing the way step by step, following a video |
| `src/agents.py`, `src/agent_connect/`, `src/workers.py`, `src/waits.py`, `src/deeds.py`, `src/agentlog.py` | messages to the user's Claude, Codex and Antigravity apps, background agents, agents that wait for an answer, what an agent really did, and what each was told and answered |
| `src/outside.py`, `src/callers.py`, `src/terppilot.py`, `src/servers.py` | other programs using this PC through TerpPilot, and TerpPilot using MCP servers |
| `src/dictate.py`, `src/rewrite.py`, `src/styles.py`, `src/digits.py`, `src/access.py`, `src/narrate.py` | dictation, changing marked text, saved texts, numbers on controls, screen readers, saying again what happened |
| `src/media.py`, `src/tunes.py`, `src/listen.py`, `src/captions.py`, `src/hearsay.py`, `src/meetings.py`, `src/obs.py`, `src/onair.py`, `src/gaming.py`, `src/gamefeed.py` | editing recordings, music, what the PC plays, live captions, listening for a name, calls, OBS and streams, games |
| `src/configure.py`, `src/doctor.py`, `src/install.ps1`, `get.ps1` | setup, update and health check |
| `src/renew.py`, `src/swap.py` | "update yourself": it fetches and checks a release, and puts it in place or back |
| `src/ui/`, `src/shell/` | what is on the screen |
| `VERSION`, `CHANGELOG.md` | which version this is, and what is new in it. Only the owner publishes one, with `lab/release.py` |
| `lab/`, `kit/`, `docs/`, `results/` | tests, add-on kit, guides, scores |

## Change the code

- `.venv\Scripts\python -m pip install -r lab\requirements.txt` once. Then `.venv\Scripts\python lab\check.py` before every commit: it reads all files and runs every test that needs no model and touches nothing on the screen. `lab\check.py quick` only reads, in seconds.
- Anything that opens windows runs through `lab/aside.py`, on an invisible desktop: `python lab/aside.py lab/quick.py`.
- Never open the microphone in a test, and never test on the user's real windows or accounts.
- A change to what needs a yes needs a test in `lab/voice/rules.py`.
- `mac/` is a program of its own, in Swift, and shares no code with the rest. Everything here is about the Windows version.
- Windows only, Python 3.11 or newer, no new package without a good reason and a line in `NOTICE`.
