# Problems and answers

Always first, in TerpPilot's folder:

```powershell
.venv\Scripts\python src\doctor.py
```

It opens nothing and changes nothing. Every line says PASS, or FIX with what to do. Running `.\install.cmd -Keep` puts back what is missing and leaves your settings alone.

## Setting it up

**My antivirus stopped the install line. Is it a virus?**
No, but good that you ask. A line that fetches a script and runs it at once is also what malware uses, so scanners judge the line without looking at the script. On 22 December 2026 Microsoft Defender stopped it on one PC, when another program had started it as `powershell -Command "irm ... | iex"`, and called it `Trojan:Win32/Commando.C!ml`. A day later the same line, pasted, started that way and saved as a file, ran on a clean Windows at GitHub with every protection on, and nothing was reported. So we cannot promise that it stays quiet on yours.

Leave your protection as it is and go the other way: [download the ZIP](https://github.com/OnlyTerp/TerpPilot/archive/refs/heads/main.zip) or clone the repository, extract it, and run `install.cmd`. You can read [get.ps1](../get.ps1), which is what the line runs, and [src/install.ps1](../src/install.ps1), which does the work, before you start anything. If a step is still stopped, [tell us which](https://github.com/OnlyTerp/TerpPilot/issues/new/choose).

**Windows asks whether I trust `install.cmd`.**
It does that with files from the internet. The file is a few lines of text: open it with Notepad and look.

**It closes at once, or says that files are missing.**
You started it inside the ZIP. Right-click the ZIP, choose Extract All, and run `install.cmd` in the new folder.

**Do I need to be an administrator?**
Not for TerpPilot itself: it lives in one folder of yours. Windows may ask when a missing program such as Python or Microsoft's Visual C++ runtime is installed, and before some repairs, such as starting the print service again.

**Does it run on Windows 10? On a Mac or Linux?**
It was built and measured on Windows 11. The health check accepts Windows 10 from version 2004 on, but nobody has measured it there. Mac and Linux: no.

**Which plan do I need?**
Any one of these: a Claude plan, a ChatGPT plan, an API key, or a graphics card that holds a good model. A Claude plan with the local voice was the quickest one measured. Background agents need Claude.

**It says "Sign in".**
Click it. That opens Claude Code's or Codex's own sign-in in your browser. TerpPilot never sees your password, and goes on by itself afterwards.

### Setting it up by hand

`install.cmd` does this for you:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
# Cua Driver, for the clicks and typing: https://cua.ai/docs/cua-driver
irm https://cua.ai/driver/install.ps1 -OutFile cua-driver.ps1
$env:CUA_DRIVER_RS_VERSION = '0.85.0'
powershell -NoProfile -ExecutionPolicy Bypass -File cua-driver.ps1 -NoAutoStart -NoConnect -NoTest
cd src\shell; npm install; npx install-electron; cd ..\..           # the window, with Node.js. Without it, TerpPilot opens in Edge
.venv\Scripts\python src\configure.py                               # what it runs on
.venv\Scripts\python src\configure.py --ears cpu                    # the speech models; gpu with an NVIDIA card
.venv\Scripts\python src\doctor.py                                  # is everything there?
```

For your plans you also need [Claude Code](https://code.claude.com/docs) and [Codex CLI](https://learn.chatgpt.com/docs/codex/cli), signed in by you. For speech on an NVIDIA card: `.venv\Scripts\python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"`.

## Talking to it

**Nothing happens when I press Ctrl+Alt+L.**
Give it a moment after the start: the first time, models have to load. If another program owns that key, TerpPilot takes **Ctrl+Alt+J**; Settings shows which one it is. "Talk" on the bar does the same.

**It does not hear me.**
In Windows Settings, Privacy and security, Microphone, allow desktop apps to use it. Then choose the right microphone under System, Sound.

**It mishears me.**
With an NVIDIA card, run `.\install.cmd -Keep -Gpu on`: the larger speech model is the more accurate one. Or write `use = "large"` under `[ears]` in `data/setup.toml`. If it is mostly names, two things help: write them in `data/words.txt`, one to a line, or let [ElevenLabs](PRIVACY.md#elevenlabs-as-the-ears) be the ears, which is told the names in the window in front.

**It starts before I am finished.**
With the local voice, a whole sentence ends after a third to half a second of quiet. When something is missing or more is likely to come it waits longer, and it gets used to somebody who pauses for long. Just go on talking: what you add counts as a change.

**The call ended by itself.**
If the connection drops, it calls back within two minutes when it can. After sleep, press the keys again.

**It gets a name wrong.**
Put it into Settings, "Your words", one to a line.

**It talks too much.**
"Quiet mode." It goes on working and shows its answers on the bar.

## Doing things

**It pressed the wrong thing.**
Say "undo that", which puts back your whole last request. Then say "that was wrong, you should have ...". For a second look, open **History** from the icon next to the clock: it lists each step. **Last request**, below it, shows what the model was sent, what it answered and how long each part took. If it happens again, please [report it](https://github.com/OnlyTerp/TerpPilot/issues/new/choose) with the app's name, and paste what **Copy for a report** gives you: times, sizes and kinds of steps, without names, addresses or typed text.

**It does not see what is in my app.**
Apps that paint themselves are read from their picture, so small or unusual text can be missed. In programs made with Tk it cannot choose from menus and drop-down lists. Programs that run as administrator cannot be worked by one that does not. Firefox is read like Chrome from version 143 on; in an older one it does not know the tabs or the address.

**It is slow.**
With a local model, look at [LOCAL.md](LOCAL.md#when-it-does-not-work): usually part of the model is on the processor. With a plan, the connection and the hour of the day matter. Short commands should always be quick; if they are not, run the health check.

**It was quick, and after days it is slow.**
Choose Quit from the icon next to the clock and open it again. Settings, notes and timers stay. An agent that is still at work stops, and goes on when you say so. If it is as slow after that, how long it was open is not the reason: see "It is slow" above. While nobody speaks it should take 1 to 2 % of one processor core, with a voice and a brain in the cloud or local ones that rest. If the fan stays loud long after your last word, please report that.

**What does it leave on the disk?**
About 0.6 MB of logs for a thousand requests, and they go after 30 days. If you keep them for good (`"keep": 0`), a year of a thousand requests a day is about 200 MB. The bar's own browser profile, and once 250 MB of tools for agents in `TerpPilot/.tools`, stay the same size. What agents made for you is yours: it stays in the `TerpPilot` folder until you delete it.

**It asks too often.**
What sends, buys, deletes or installs always asks, and that cannot be turned off. If it asked about something harmless, tell us the words on the button.

**A message to Claude, Codex or Antigravity did not arrive.**
The app has to be open. These apps have no official door for this, so an update of theirs can break it. Please report it with the app's version.

**Cutting a clip does not work.**
That needs [ffmpeg](https://ffmpeg.org) on this PC.

## Everything else

**How do I update it?** Say "update yourself" (from 0.5.0 on). It shows one card, gets the release, checks it, tries it beside the old one and starts again. If the new one does not come up within a few minutes, the old one comes back by itself. If you changed files of TerpPilot, yours are kept in `data/changed`. Or close it, using Quit from the icon next to the clock, and run `update.cmd`: that is also the way when a version needs new parts from other makers, or when your copy is a git clone with changes of your own. Settings and history stay either way.

**How do I change what it runs on?** On the settings page: it looks for what you have, tries your choice, and switches while it runs. Or run `install.cmd` again, or edit `data/setup.toml`.

**How do I get rid of it?** Run `remove.cmd`. It asks about each thing: the program, your settings and calls, the speech models, the second names in Ollama, and Cua Driver. Python, Claude Code and Codex stay, and Windows Settings, Apps can remove them.

**Where is what I said?** In the `data` folder, as plain text. Call logs go after 30 days, and "forget the last ten minutes" works at once. [Everything about it](PRIVACY.md).

**Can I use it at work, or build on it?** The code is Apache 2.0. For the accounts you run it on, their own terms count: [SAFETY.md](SAFETY.md#your-accounts).
