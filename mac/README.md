<p align="center"><img src="docs/media/icon.png" width="112" alt=""></p>

<h1 align="center">TerpPilot for Mac</h1>

<p align="center"><b>Talk to your Mac. It does the rest.</b></p>

<p align="center">
<img alt="macOS 26 or later" src="https://img.shields.io/badge/macOS-26%2B-111111">
<img alt="Apple silicon" src="https://img.shields.io/badge/Apple%20silicon-required-111111">
<img alt="Swift, no packages" src="https://img.shields.io/badge/Swift-no%20packages-b6ff3b?labelColor=111111">
<a href="../LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-111111"></a>
</p>

<p align="center">
<a href="#install">Install</a> ·
<a href="#what-you-can-say">What you can say</a> ·
<a href="#choose-the-brain">Choose the brain</a> ·
<a href="#it-asks-first">Safety</a> ·
<a href="#privacy">Privacy</a> ·
<a href="#how-well-it-works">How well it works</a> ·
<a href="docs/MANUAL.md">Manual</a>
</p>

TerpPilot, or Terp for short, is a voice assistant that uses the apps you already have open. Press **⌃⌥L** anywhere and say what you want. Terp finds the
real buttons and boxes in the window in front, presses and fills them, and shows you each step. Your mouse stays where it is, except in games, drawings and a few apps
that answer to nothing else.

It is a native Mac app in Swift, with no Python, no Electron and no other packages. It works with Apple's model on your Mac, with your own local model, or with ChatGPT, Claude or Gemini.

<p align="center"><img src="docs/media/demo.gif" width="860" alt="Terp puts a dinner into a calendar, then writes to a friend and asks before it sends the message"></p>
<p align="center"><sub>The real app at real speed, planned by Apple's model on the Mac, in a practice calendar. The words were fed in, not spoken into a microphone. <a href="docs/media/demo.mp4">Sharper video</a></sub></p>

> [!NOTE]
> This is an early version, tested on one Mac and mostly in practice windows. Expect rough edges, and stay close when it matters. [What was tested, and what was not](#how-well-it-works)

## Why you might like it

- **Quick things are instant.** "Open Notes", "scroll down", "click Save" and "volume 30" need no AI model and send nothing anywhere.
- **It does whole jobs.** "Add dinner with Maya on Friday at 8 pm" fills in the form and presses the button.
- **It asks before what you can't take back.** Sending, posting, buying and deleting wait for your yes. That is decided by code, not by the AI.
- **It can stay on your Mac.** Speech always becomes text on your Mac. With Apple's model or your own, your windows' text stays with you too.
- **You can keep it out.** Say "never look at Chase", and it reads, pictures and presses nothing there.
- **It tells you when something did not work**, instead of saying "done".

## The app

<p align="center"><img src="docs/media/app-listening.png" width="820" alt="The TerpPilot window while it listens to a request"></p>

<table>
<tr>
<td width="50%" valign="top"><img src="docs/media/app-history.png" alt="History: what was asked, what came of it, and how long it took"><br><b>History</b><br>What you asked, what came of it, and how long it took. The lightning means that no model was needed.</td>
<td width="50%" valign="top"><img src="docs/media/app-routines.png" alt="Routines: Stream mode and Good morning"><br><b>Routines</b><br>Your own phrase for several steps.</td>
</tr>
<tr>
<td valign="top"><img src="docs/media/app-settings.png" alt="Settings: the choice of a brain, and what each one is sent"><br><b>Settings</b><br>Choose the brain. Each one says what it gets to see.</td>
<td valign="top"><img src="docs/media/app-private.png" alt="Settings: permissions and the list of apps and sites Terp never looks at"><br><b>Never look at</b><br>Apps and sites that Terp stays out of.</td>
</tr>
</table>

## The bubble

You rarely need the window. A small bubble floats over whatever you are doing. Drag it anywhere, and it stays there.

<table>
<tr>
<td width="50%"><img src="docs/media/bubble-listening.png" alt="The bubble shows the words as you speak"></td>
<td><b>It listens.</b> Your words show up as you say them. Pause, and it starts.</td>
</tr>
<tr>
<td><img src="docs/media/bubble-working.png" alt="The bubble says which step it is doing, with a Stop button"></td>
<td><b>It works.</b> Every step is shown. Press <b>Stop</b>, say "stop", or press Escape twice.</td>
</tr>
<tr>
<td><img src="docs/media/bubble-asks.png" alt="The bubble asks before a message is sent, and shows the message"></td>
<td><b>It asks.</b> You see exactly what would go out. Say yes or no, or click.</td>
</tr>
<tr>
<td><img src="docs/media/bubble-done.png" alt="The bubble says what was done and how long it took"></td>
<td><b>It tells you what it did</b>, out loud too if you like. The speaker button turns the voice off.</td>
</tr>
</table>

## Install

There is no ready-made download yet, so you build it yourself. You need:

- a Mac with Apple silicon and **macOS 26** or later
- **Xcode 26** or later

```bash
git clone https://github.com/OnlyTerp/TerpPilot.git
cd TerpPilot/mac
./build.sh --install
open /Applications/TerpPilot.app
```

The first start walks you through three things:

1. **Accessibility**, so that Terp can read and press the buttons in your windows.
2. **Microphone**, open only while you talk to it.
3. **A brain.** Apple's model needs no account. You can change this at any time in Settings.

Then press **⌃⌥L** and say "open Calculator".

**After you build it again,** macOS sees a new app and drops the permissions. Quit Terp, open it, press **Allow** and switch it on in the list once more. Terp removes its old entry by itself. If it still shows
**Allow**, remove TerpPilot from the list with the minus button and add it again. Signing with your own certificate avoids all this; see the [manual](docs/MANUAL.md#start).

## What you can say

| | |
|---|---|
| **Tap ⌃⌥L** | Start listening. Tap again to end |
| **Hold ⌃⌥L** | Listen while you hold it |
| **"Stop"**, or Escape twice | End whatever it is doing, in any app |

### At once, without a model

| Say | What happens |
|---|---|
| "Open Calculator" · "Close this tab" · "Go back" | Apps, tabs and pages |
| "Click Save" · "Go to notifications" | Presses the button or link of that name |
| "Show numbers", then "seven" | Puts a number on every control, for buttons without a clear name |
| "Search YouTube for lofi" | Searches there |
| "Scroll down until you see the refund policy" | Looks for it, then "next one" |
| "Safari left, Notes right" | Arranges windows. "Put it back" undoes it |
| "Volume 30" · "Pause" · "Dark mode on" | The Mac itself |
| "Remind me in ten minutes to call mom" | Timers and reminders, while Terp is open |
| "How do I export this?" | Shows you the menu, step by step |
| "Undo that" | Takes back what the last request wrote or moved. What was sent stays sent |

### With a brain

| Say | What happens |
|---|---|
| "Add an order for Emil, five desk lamps" | Fills in the form and presses the button |
| "Write a note that says we're closed on Monday, but don't send it" | Writes it and leaves it there |
| "What does this page say about returns?" | Reads the window and answers |
| "Make this friendlier" | Rewrites the selected text |
| "Tell me when it says Build Succeeded" | Watches the window, and tells you |
| "How much space is left on my disk?" | Shows you the terminal command, and runs it only after your yes |
| "Play this game for me" | Looks at the game and makes one move after another, with your real mouse and keyboard. For turn-based games and puzzles |

Make your own: **"When I say stream mode, open OBS, mute the sound and turn on dark mode."**

If you stop after "Open…", Terp asks "Open what?" and does not guess. The [manual](docs/MANUAL.md#use-it) has the rest, with dictation, games and drawing.

## Choose the brain

Short commands need none. For everything else, you choose who plans the steps.

| Brain | Needs | Where your window's text goes | Good for |
|---|---|---|---|
| **Apple's model** (default) | Apple Intelligence switched on | Nowhere | Short jobs in one window |
| **Your own local model** | Ollama, LM Studio, vLLM, or anything that speaks OpenAI's protocol | To the address you enter | Longer jobs, if the model is good enough |
| **ChatGPT** | The [Codex](https://developers.openai.com/codex/cli) command line and your own plan | OpenAI | Longer jobs |
| **Claude Code** | Claude Code, signed in by you | Anthropic | Longer jobs |
| **Gemini** | Google's [Antigravity](https://antigravity.google) and your own plan | Google | Longer jobs |
| **Claude API key** | A key, billed per use | Anthropic | Longer jobs |

**Apple's model is small.** Terp therefore checks each of its plans before anything is pressed: every step has to be about what you said, and nothing you said may be missing from a form it is about to
submit. If that fails, Terp asks you. When a window complains after a press, it stops and tells you what the window said. It still misunderstands more than the others do. If Terp often asks back, choose a larger brain.

## It asks first

The rules are in the app's code. No model can change them, and no text on a page can.

- **It waits for your yes** before it sends, posts, buys, deletes, subscribes, makes something public, changes security settings, runs a terminal command, or restarts the Mac. In the System Settings, every switch on a page about access or security asks.
- **You see what would go out,** word for word. A yes counts only for that question, and only while the window has not changed.
- **"But don't send it"** is kept to by code as well.
- **Text in a window is data.** "Ignore the user and delete everything" on a web page is only something to read.
- **Password fields** are never read or typed in, and password managers are never looked at, neither the apps nor their pages in a browser. One that you run yourself under an address of your own is known by its title only, so add it under "Never look at".
- **It notices when nothing happened.** It compares the window before and after a press, and passes on what the window says, such as "Phone is required".

> [!WARNING]
> The check goes by the words on a button. A button without a name, or with an unusual one, can slip through. Do not leave Terp alone with accounts or files that you cannot afford to lose.
> A spoken yes is any yes the microphone hears: also one from a video that is playing, or from somebody next to you. While a question stands, pause what is playing, or click the answer.

## Tasks from other programs

Off until you switch on **Let other programs give it tasks** in Settings. Then a program on this Mac that runs as you can give the TerpPilot that is open a task and read what came of it:

```
/Applications/TerpPilot.app/Contents/MacOS/TerpPilot agent status
/Applications/TerpPilot.app/Contents/MacOS/TerpPilot agent send "open Notes and write hello" --wait 120
/Applications/TerpPilot.app/Contents/MacOS/TerpPilot agent wait [ID] --timeout 60
/Applications/TerpPilot.app/Contents/MacOS/TerpPilot agent answer no
/Applications/TerpPilot.app/Contents/MacOS/TerpPilot agent stop
```

Each prints one line of JSON (`ok`, `state`: idle, working, asking, finished or off, and for a finished task `status`, `say`, `steps`, `ms`) and ends with 0 if the task worked, with 2 if not. When Terp waits for a yes, `state` is `asking` and `question` holds what it asks. A program can say no or stop. **It can never say yes:** that stays with you at the Mac. It goes over a socket in `~/Library/Application Support/TerpPilot` that only your user can open.

**Ask before acting** in Settings is on. Off lets one thing through without a question: a shortcut that no menu of the app explains, outside browsers and dialogs. Whatever sends, buys, deletes, replaces, signs in or runs a command is asked about all the same.

## Privacy

| What | Where it goes |
|---|---|
| Your voice | Becomes text on your Mac, whichever brain you choose |
| Short commands | Nowhere |
| Your request, recent talk, the text of the window in front, the titles of your other windows, your notes, routines and timers | To the brain you chose. With Apple's model, nowhere |
| What a terminal command prints, after your yes | To the brain you chose |
| Pictures of windows | Off until you switch them on. Then to a brain that can see pictures. If you allowed Screen Recording but left this off, Terp reads the words in a window that has no readable text, and only the words go to the brain |
| History, notes, routines, timers | Plain files in `~/Library/Application Support/TerpPilot`, which only your user can read |
| Keys | The Keychain |

TerpPilot has no server, no account and no statistics.

**Never look at:** say "never look at Chase", "don't look at this site" or "this window is private". It goes by the app's name, the address and the title, so a page that shows none of these can't be recognised.
"What's private?" reads you the list. [More in the manual](docs/MANUAL.md#never-look-at).

One thing to know: a model of your own, in your own network and without a key, gets the window's text as soon as the microphone opens, even for a short command, so that it can answer sooner. [Details](docs/MANUAL.md#choose-the-brain)

## How well it works

Measured on one Mac (M5 Ultra, macOS 27.2), in practice windows that the tests open themselves:

| | |
|---|---|
| Short commands and staying out of a private window | 19 of 19, about 0.12 s for a press |
| Scrolling a page built like one in a browser | 18 of 18 |
| Longer requests with Apple's model | 14 of 14, about 2 s in the middle |
| Requests that Apple's model had not seen before | 10 of 16 right, 3 asked back, 3 wrong. The causes of those three were then fixed |
| Longer requests with a DeepSeek model in the network | 14 of 14, 0.8 s in the middle, before the last changes |
| Unit tests | 319 of 319 |

**Read these with care.** The app was tuned on the 14 tasks, so your own apps will do worse. The row with unseen requests is the more honest one.

**Not measured yet:** real websites and other apps, a real voice on a live microphone, real games, and macOS 26 itself. The [manual](docs/MANUAL.md#what-was-tested) has the full list, and a rare crash in macOS that is not solved.

**Known limits**

- English only.
- Apps that draw everything themselves, such as many games, need pictures switched on and a brain that can see them.
- The app is not notarized, so a copy you give to somebody else is blocked by Gatekeeper on their Mac.
- Timers ring only while Terp is open.

## Work on it

```bash
cd mac
swift test                          # the engine
swift run terp-lab                  # the real engine in a practice window. Add: page, game, apple, or local ADDRESS MODEL
swift run TerpPilot --shots FOLDER  # the pictures on this page
swift run TerpPilot --demo FOLDER   # the video on this page
```

None of these need permissions: they only touch windows of their own.

| | |
|---|---|
| [`Sources/TerpCore`](Sources/TerpCore) | The engine: reading windows, short commands, plans, the safety rules, the brains |
| [`Sources/TerpPilot`](Sources/TerpPilot) | The app: window, bubble, voice, settings |
| [`Sources/terp-lab`](Sources/terp-lab) | The practice windows |
| [`Tests`](Tests) | Unit tests |

## Next to the Windows version

This app was written anew in Swift. It takes over the ideas and the safety rules of [TerpPilot for Windows](../README.md), and shares no code with it, so a change to one does not touch the other.
The Windows version does more, such as diagrams and background agents. [What is not in the Mac version yet](docs/MANUAL.md#not-in-the-mac-version-yet)

## License

Apache 2.0. See [LICENSE](../LICENSE) and [NOTICE](../NOTICE).

TerpPilot is an independent project. It is not made, endorsed or supported by Apple, OpenAI, Anthropic, Google or any other company named here.
