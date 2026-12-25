# Privacy

TerpPilot has no server of its own, no account and no statistics. Nothing is sent to its makers. What it sends goes to the services **you** chose in `data/setup.toml`, and to nobody else. Once a day it also asks GitHub whether there is a newer version, which you can switch off. A few things more go out only when you ask for something that needs them, such as the name of a town for the weather. They are [listed below](#only-when-you-ask-for-it).

Ask it any time: **"What leaves this PC?"** and **"What do you have on me?"**

## What goes where

| | Everything local | Local brain, ChatGPT voice | Claude, local voice | Claude, ChatGPT voice (the default) | API key, local voice |
|---|---|---|---|---|---|
| Your microphone, during a call, except while you dictate and after "hold on a second" | stays | OpenAI | stays | OpenAI | stays |
| Your requests and the talk around them | stays | OpenAI, during a call | Anthropic | Anthropic, OpenAI | the service of your key |
| Text, names and values in the window a request is about, and which windows and tabs are open | stays | stays | Anthropic | Anthropic | the service of your key |
| Passages of your own documents, when you ask what is in them, a PDF form that you want filled in, and what else you have it look up on this PC, such as a text you copied | stays | stays | Anthropic | Anthropic | the service of your key |
| What is going on besides: what is playing, your timers, routines and watches, the titles of the latest chats in your AI apps, the names of files it just found, whether you are in a video call, live, recording, presenting or sharing your screen, and that something is copied, but not what | stays | stays | with a request, Anthropic | with a request, Anthropic | with a request, the service of your key |
| The title of the window in front, during a call | stays | OpenAI | with a request, Anthropic | OpenAI, and Anthropic with a request | with a request, the service of your key |
| What it says to you, and what it asks before a yes | stays | OpenAI | stays | OpenAI | stays |
| A picture of the window, when a request needs one | stays | stays | Anthropic | Anthropic | the service of your key |
| What you told it to remember, and the names your sticky notes wait for when you talk about notes | stays | OpenAI, when a call opens | Anthropic, with each request | both | the service of your key, with each request |
| The last ten lines of the call before, if it was under 12 hours ago | stays | OpenAI, when a call opens | stays | OpenAI, when a call opens | stays |

With ChatGPT as the brain, read OpenAI where it says Anthropic. If you give hard questions to another model in `[thinker]`, those go there. A model in Ollama whose name ends in `cloud` does not run on your PC but at Ollama, and Ollama gets everything a brain gets. A local model on **another** PC in your home gets everything a brain gets, over your own network. A speech server on another PC gets the sound of what you say, in calls and when you dictate, if you chose it for the ears, and the text of what TerpPilot says if you chose it for the voice. Without https neither is encrypted on the way. ElevenLabs as the ears gets your voice too: see below.

### ElevenLabs as the ears

Off unless you choose it in the settings, under **Ears**, and it needs your own key in the Windows variable `ELEVENLABS_API_KEY`. To set one: open the Start menu, type "environment variables", choose **Edit environment variables for your account**, press **New**, and start TerpPilot again.

- **What goes to ElevenLabs:** the moments in a call in which somebody speaks, as sound, and up to 100 short names from the window in front, so that it writes them right. Of a browser that is only the page itself: no other tabs and no bookmarks. This PC decides when somebody speaks; the rest of the microphone is not sent.
- **What does not:** what stands in text boxes, addresses, long numbers, anything that looks like a key or a password, and any name while an app or a site on your private list is in front. What you dictate, what is said while the start phrase is waited for, and what you say after "hold on a second" until "I'm back" are heard on this PC alone. (While a test waits for your answer, "hold on a second" only gives you more time. Say "be right back" there.) The ChatGPT voice gets silence meanwhile, as long as the ears of this PC are on. Words in the same breath as "type what I say" do go there, because only then is it known that you dictate: pause after it, or dictate with [the key](COMMANDS.md).
- **When it does not answer** within a second, or the key does not work, this PC's own model takes over with that same sentence, and TerpPilot tells you.
- **A yes that ElevenLabs heard counts as your spoken yes,** as one from your own speech server does.

What ElevenLabs keeps, and for how long, is up to [its terms](https://elevenlabs.io/privacy-policy) and your plan there. "What leaves this PC?" names it as long as it is chosen.

### Everything local

**Everything local** means `use = "local"` for the brain with an address on this PC (`127.0.0.1`) and a model that is not one of Ollama's `cloud` models, no other `[thinker]`, `use = "local"` or `"none"` for the voice, and ears that are not ElevenLabs. If you use a speech server, it has to be on this PC as well. Then nothing is sent by itself. Something goes out only when you ask for what is outside this PC: the weather, where it tells you so before the first time, a new version of TerpPilot, a calendar you connected, a web page, a program to install, a message to an AI app, or a server or an add-on that others wrote. `lab/privacy_test.py offline` starts the whole app that way and fails on any connection to anywhere but this PC. In TerpPilot's own process it sees every connection before it opens. The programs it starts are looked at about ten times a second, so there it could miss one that is very short, and it does not see UDP. It types its requests and does not open a call, because the tests never use a microphone. Installing is another matter: that downloads programs and models. What your model server does by itself is up to that server.

Claude Code and Codex are programs of Anthropic and OpenAI. What they report about their own use is in their settings, not in TerpPilot's. Claude Code tells Claude the mail address of your Claude account in front of every conversation, and it has no switch for that. TerpPilot asks you before that address is typed, put into a web address or passed on, keeps background agents from searching with it, and leaves it out of answers to other programs. Cua Driver, which does the clicking, has statistics as well; TerpPilot starts it with them switched off.

**Setup and updates** download from GitHub, the Python package index, Hugging Face and the makers of the programs you say yes to, some of them through winget or npm. They get none of your calls, requests or settings. Setup leaves Cua Driver on its maker's defaults, and those send anonymous usage counts when something other than TerpPilot starts it. `cua-driver telemetry disable` stops that.

**When the microphone is open:** during a call, and while you dictate: as long as you hold the key, or after a tap until you tap it again. Three quiet minutes end both. **Start with a phrase**, in the settings and off until you switch it on, keeps it open all the time, except while the PC is locked; the bar shows the phrase as long as it does. Until you say the phrase, this PC's own speech model looks at the first few seconds of whatever is said near it, in memory, and nothing of that is written down or sent. If the connection drops, the call comes back by itself for up to two minutes, and then the microphone is open again. It does not come back after sleep, while the screen is locked, on hold, or once you said stop. Outside a call, the sound of your dictation stays on this PC, whichever voice you chose, unless your ears are a speech server on another one. While you dictate, it also looks whether you press a key or a mouse button, to know that you changed windows yourself. Which one is not kept.

### While others see your screen

To [hide your notes and lists](SAFETY.md#when-others-see-your-screen-or-hear-you) while you share your screen or stream, TerpPilot looks about once a second, on this PC, at three things:

- **Windows' own list** of the programs that take a picture of the screen or of a window now. Only call programs and browsers on it count, and only while they run.
- **The titles, kinds and sizes of open windows,** to find the small one with which a browser, Zoom or Teams says that you are sharing.
- **OBS's own log,** for the two lines that say a stream began or ended.

It does not look at the shared picture or at anything in the call. None of this is sent, except that your brain learns with a request that others see your screen. When hiding begins, the bar says so and why. "Private while others watch" in the settings switches it off; it is on at first. The part for games and streams reads OBS's log too, also with this switched off. What all this does not notice or hide [stands here](SAFETY.md#when-others-see-your-screen-or-hear-you).

### Once a day

- **Is there a new version?** One plain request to this project's releases on GitHub. It says "TerpPilot" and nothing else: not your version, no number of yours, nothing about your PC. Like every website GitHub sees your internet address. What it finds is one line in the window with your history. Switch it off under **Settings, Look for new versions**. With everything local it only looks when you ask. If you say "update yourself", the new version comes from the same place, after your yes. With it comes the one you have, once more, to see which of its files you changed.

### Only when you ask for it

- **A web page you want opened** is opened by your own browser, as if you had clicked it.
- **"What is this video about?"** and "follow this video with me" get the captions from YouTube, without your sign-in. With everything local it only reads the transcript on the page.
- **Your calendar**, once you paste its private address in the settings. TerpPilot fetches it from your calendar's own service and only reads it. The address stays on this PC, locked to your Windows account, and what is in the calendar is only in memory. When you ask in a call, the answer goes to the voice that says it, and to the brain if it had to plan that question or plans what you ask for right after it.
- **The weather** comes from [Open-Meteo](https://open-meteo.com/), without an account or a key. It gets the name of the town and the language you talk in, to find it, and then its position rounded to about a kilometer. Not your question, and nothing else about you. Like every website it sees your internet address; [its terms](https://open-meteo.com/en/terms) say that its logs may hold that and the position, and go after 90 days. Nothing is asked before you ask. Your own town is asked for once and kept in `data/weather.json`; "forget my town" deletes it, and "change my town to Lisbon" changes it. A town that you did not name yourself, but a page or the brain did, is only looked up after your yes. When a question needs the web, your town and today's date go along to the service that searches. The switch is in the settings, under Weather. Open-Meteo is free for uses that are not commercial. Weather data by [Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), put into words by TerpPilot; its town names come from [GeoNames](https://www.geonames.org/).
- **A message to Codex, Claude or another AI app** goes to that app and its service. So does what you ask it about. To know who is working, TerpPilot looks at the chats of those apps now and then; with everything local only when you ask or open that page.
- **"Install VLC", "what needs updating"** go through winget, Windows' own package manager. It looks the name up in Microsoft's list and gets the program from its maker. What it found is told to your brain and voice, like everything else it does.
- **"My internet is down", "the Wi-Fi keeps dropping"** ask two addresses whether they answer: the test page Windows itself uses for that (msftconnecttest.com) and 1.1.1.1. Nothing of yours is sent along. With everything local it asks Windows instead. What it found goes to your voice, like all it says, and to your brain when that asked for it.
- **Background agents** run on your Claude plan and see the files of their job. They can also search the web and read web pages for it. One that checks another agent's work also sees what that agent was asked and what it answered, and keeps the changed lines in its folder. Without Claude in your setup there are none.
- **"Hear what the PC plays"** is a switch, and off until you turn it on. It keeps three minutes in memory during a call, never on disk. Only the words you ask about go to the brain and the voice. If your ears are a speech server, that writes them down, so it gets those minutes of sound when you ask; your name and the start phrase are always listened for here. "Tell me when they say my name" and "play that again, slower" need that sound too, also without a call: with the switch off it asks you first, the bar shows it the whole time, and the sound is gone when you end it. During a call the voice gets the sentence with your name. Live captions need the switch itself: they are made on this PC, go nowhere, and stay in memory until ten minutes after they end. Only "save these captions" writes them to a file in Downloads, after your yes. Apart from that switch, while a call or a dictation is open, or it waits for your start phrase, the microphone is compared with what other programs play, so that a video cannot give orders. Only how loud that was in 24 pitches, for about eight seconds, is kept in memory for it: no sound and no words, nothing stored and nothing sent. With Elgato's Wave Link, which plays your own microphone too, it also asks Windows whether any other program can be heard just then.
- **"Read my notifications"** is a switch, and off until you turn it on. Windows' notifications are looked at when you ask, or while you wait for somebody to write, and are in no log. Programs on your list there are left out. What is read out goes to your voice, and what you ask about them goes to your brain, with the notifications of the last day.
- **Other programs that may use your PC** through TerpPilot: a switch as well, also off. They get what the windows show, but no password manager and nothing private.
- **"Tidy up after dictating"** is a switch, and off. With it, or when you say "tidy that up", the text you dictated goes to your brain once, to mend slips.
- **"Look again"** on the settings page asks each program on this PC that takes connections whether it has models, except those of Windows. That question holds nothing of yours, and TerpPilot sends it to no other PC.
- **Text you marked**, when you hold the dictation key and say what to change about it ("shorter", "in Spanish"): what you marked and that order go to your brain. When you dictate other words over it, it stays here.
- **A skill you name** (the SKILL.md folders of Claude Code and Codex on this PC, those of your Claude Code plugins, and those of the project whose folder, editor or terminal is open): after your yes its text goes to the brain, and to a background agent that works by it. Again only after a yes when a file in it has changed. The other skills' names go along when it is not clear which one you mean, without those you switched off.
- **"Make a skill out of what we just did"** sends your last requests that belong together, with what was done, to the brain once more, and what you just showed it by hand. It starts with one from the last half hour and goes back, over ten requests at most, to the last pause of ten minutes. What was done in a private window is left out. You see the text before it is saved. It is saved in the skill folders of Claude Code and Codex, not under `data/`, so it stays there until you delete it.
- **Add-ons that others wrote** may only do what they asked for. The settings page shows it. Those with "web" can reach the internet.
- **Servers you connected** (`[servers.NAME]` in `data/setup.toml`, none unless you write one there) get what you have them look up or do. They are programs of others with your rights, and what they send on is up to their makers, also with everything local.

## Never read, never written down

- **Password boxes.** Not read, in normal windows and on pages. What you tell it to type into one is not shown on the bar and not logged.
- **Password managers.** 1Password, Bitwarden, KeePass, LastPass, Dashlane, Proton Pass, NordPass, Enpass, RoboForm, Keeper, and the password pages of Chrome, Edge and Firefox. Not read, not pictured, nothing is clicked or typed there. What they copy to the clipboard is skipped.
- **Secrets in logs.** Passwords, API keys, card numbers, one-time codes, seed phrases and the like are replaced by `(not kept)` before a line is written. What you dictate is not logged either. "Remember my password" is refused.

This goes by patterns. A password in the middle of a sentence that does not say it is one cannot be recognized. And what you *say* to a cloud voice or brain has been sent by then: type passwords yourself.

## Apps and sites it leaves alone

> "Never look at Chase." "Don't look at this site." "This window is private." "What's private?"

From then on it does not read that window, take its picture, click or type in it. The brain only learns that a private window is open, not its title. It can still open, move and close it. "You can look at Chase again" takes it back, after your yes.

The list is `data/private.txt`, one name per line, and you can edit it. A name covers the app, its site and every window with that word in its title; `chase.com` works too. A line `not Bitwarden` lets it look at that password manager.

Three limits. A page is known by its title or its address, and the address is only seen once the page has been in front during a request or a call. Until then a page that does not have the name in its title is listed among the open windows like any other. If you have the live voice on, it hears what you say about a private window. And a screenshot *you* ask for is taken, whatever is on the screen; it goes to `TerpPilot` in your Pictures folder and to your clipboard, not to a model.

## What is on your disk

Plain files in the `data` folder, for you to open, change or delete.

| File | What it is | "Delete everything" |
|---|---|---|
| `calls/` | One log per call, and one per day for what you typed: what you said, what it said, did and how long it took. **Deleted after 30 days** | deletes it |
| `agents.jsonl`, `agents.old.jsonl` | Which other program asked for what, and what it calls itself. No window contents. **Lines go after 30 days**, or sooner if there are very many: each of the two files holds about 2 MB | deletes it |
| `memory.md` | What you told it to remember | deletes it |
| `dictation.toml` | Your saved texts, and how dictation writes in each program. Plain text: passwords, keys and card numbers are refused | deletes it |
| `memory/` | What it learned from how you ask: which buttons, boxes, choices, menus and apps worked for which words, with what you said to put into them the last time, and your last corrections. Text you did not say yourself is not kept there. The settings page shows all of it under Memory. `pins.json` holds your sticky notes and what they wait for: a name, an error, or the address of a page | deletes it |
| `lists/` | Your lists and quick notes: a text file for each, one thing per line | deletes it |
| `agents_open.json` | Messages to your AI apps that are not answered yet | deletes it |
| `timers.json`, `timers.unreadable.json` | Timers, reminders and alarms that are set or that nobody has answered yet, and a damaged copy of that file if there was one | deletes it |
| `habits.json`, `habits.unreadable.json` | Routines, watches, schedules | deletes it |
| `backups/` | What is backed up, where to and when, and how the last run went, with the names of up to 50 files that could not be copied. How the last backup for once only went stays there too, so that you can ask later. Also which folders were backed up before, so that two of the same name never get into one. The same plans stand in Windows' own scheduler, in a folder called TerpPilot | deletes it, and the backups stop. The copies stay |
| `calendar.json` | The private address of your calendar, encrypted for your Windows account. Nothing of what is in it | deletes it |
| `feedback.md` | "That was wrong": your words, and what had just happened. Stays until you delete it | deletes it |
| `usage.json` | How long your calls were, how many questions went to a model and how many tokens they took, for each of the last 7 days. Numbers only | deletes it |
| `media.json` | Names of the clips it made, and old names of files it renamed | deletes it, not the clips |
| `papers.db` | A copy of the text of your documents, so that a question about them finds its page. Made the first time you ask one, from the usual folders. Card numbers and keys are left out, and files and folders called after passwords, or on your private list, are not read | deletes it, not the documents |
| `system.json` | Your saved window layouts with the titles of the windows in them, and what was last moved, renamed or binned, so that it can be put back | deletes it |
| `trouble.txt` | When the bar itself misbehaves, such as a click that does not reach it: the time, what it was, and where the mouse was from the bar. At most 200 lines, nothing about other windows | deletes it |
| `winget.txt` | What Windows' package manager wrote while it installed, updated or removed the last program. The next one overwrites it | deletes it |
| `weather.json` | Your town and its position, if you told it for the weather, and that you know where the weather comes from | deletes it |
| `tests.json` | What you missed when it tested you on a page: the word, its sentence, a short tip and the day it comes back. A word goes once you knew it three times, on three different days. Nothing from a private window | deletes it |
| `menus/` | What is in the menus of your apps, with the window's title as file name. **Deleted after 30 days** | deletes it |
| `addons-data/` | What add-ons by others keep, the call programs in which TerpPilot may talk anyway (`meetings.json`), which of your skills you agreed to or switched off, and what a server you connected writes into the folder it is started in | deletes it |
| `installers/` | The setup scripts of Cua Driver and other programs that `install.cmd` started, and what they said | stays |
| `voices/` | Files of another voice, if you put them there or had TerpPilot's setup download one | stays |
| `settings.json`, `settings.unreadable.json`, `setup.toml`, `setup.before.toml`, `choices.json` | Your switches, a damaged copy of them if there was one, your setup, the setup file before the settings page changed it, and what each choice there was set to | stays |
| `news.json` | Which version of TerpPilot is the newest, and when it looked | stays |
| `changed/` | Files of TerpPilot that you had changed yourself, from before an update replaced them | stays |
| `private.txt` | The apps and sites it leaves alone | stays |
| `games.txt` | Programs you called a game, or not one | stays |
| `deaf.json` | Names of programs that take keys and clicks only in a way of their own, which way worked there, and whether you were told why their window comes up. No keys and no texts. At most 200 programs | deletes it |
| `gaming.json` | How loud a game was and whether pop-ups were on, only until TerpPilot has put both back | stays |
| `words.txt` | Names and words you want it to hear right, if you made that file | stays |
| `obs.key` | The password of OBS's remote control, if you gave it one in the settings, in plain text. OBS gets proof that it is known, never the password itself | deletes it |
| `stream.json` | Where you stream (Twitch, YouTube or Kick), the name of your channel there, and whether it looks at your title when you go live | deletes it |
| `games.key` | The key Counter-Strike or Dota has to show when it sends your numbers, once you connected it. The numbers themselves are never written down | deletes it, and you have to connect the game again |
| `agents.key` | The key for other programs, only while that switch is on | stays |
| `claude.key` | The key with which Claude Code can ask you something here, only while that switch is on | stays |
| `windows.json` | How the Windows settings it changed for you were before, so they can be put back | stays |
| `callers.json` | Which programs you let in, only while that switch is on: name, maker or file, and the day | deletes it, and each program has to be let in again |
| `addons-read.json` | A fingerprint of every file of an added add-on, from when you switched it on | stays: without it, one that was changed would look like the one you switched on |
| `port` | Where other programs reach it on this PC. Only there when Windows or another program has taken the usual port, 47615 | stays |
| `learned`, `hints.json`, `shell.json`, `captions.json`, `shell-*/`, `window/` | How many of the first tips you did, which hints you have had, where the bar sits, how large and how high captions stand, and the empty browser profile the bar runs in | stays |
| `agents/`, `addons/` | An empty folder for new Codex chats, and add-ons you put there | stays |

Another number of days: close TerpPilot and put `"keep": 7` into `data/settings.json`. `0` keeps logs for good. If you had TerpPilot before logs were deleted by themselves, it says `0` there: nothing you already have goes without your word. The settings page shows which it is.

Outside that folder it writes what you asked for, such as screenshots, clips, lessons, filled-in forms, and the work of background agents in `TerpPilot` in your user folder. "Delete everything" leaves these alone, because they are your files. What you asked an agent, its answer and how far it got also stand in `TerpPilot/.jobs`, until the first start after two days, so that a job can go on after a crash. "Forget the last ten minutes" and "delete everything" take that away; an agent that is still at work goes on, but not after a crash. If you said yes to Java's bridge, one line stands in `.accessibility.properties` in your user folder until you say "switch Java's bridge off". Screenshots go to `TerpPilot` in your Pictures folder; where OneDrive keeps that folder, it copies them to Microsoft like your other pictures. While it cuts a clip there are temporary files, which go when it is done. Timers, reminders and requests you scheduled also stand on Windows' own list of notifications, with their text, so that Windows tells you when TerpPilot is closed. For a request that you want done "even when you are closed", Windows' scheduler starts TerpPilot. That entry is in the folder TerpPilot there, without the text of your request.

A few things of its own are outside that folder too. "Delete everything" leaves them:

- **For background agents,** if your setup has them: a copy of Python, and of Node.js if you have it, in `TerpPilot/.tools` in your user folder. `remove.cmd` leaves it, so delete it yourself.
- **For notifications,** once you set a timer or schedule something: the name and icon of TerpPilot in the registry, under `HKEY_CURRENT_USER\Software\Classes\AppUserModelId\OnlyTerp.TerpPilot`. `remove.cmd` leaves that as well.
- **For Claude Code,** if you switched on "Answer Claude Code here": one entry in Claude Code's own `settings.json`. Switching it off takes it out.
- **For Counter-Strike or Dota,** if you connected it: a small file in the game's folder, with the same key as `games.key`. "Disconnect Counter-Strike" or "Disconnect Dota" takes it out.
- **Speech recognition models and Cua Driver,** which the setup downloaded. `remove.cmd` asks about both, but leaves the speech models for languages other than English. Those are in `.cache\huggingface\hub` in your user folder.

What Claude is told at the start of a conversation is too long for a command line once you add something. Then it waits in a file in your temp folder, `terppilot-told-*.txt`, for the second or two until Claude has read it.

Only in memory, and gone when you close it: the last 20 texts you copied, what message boxes of other programs said in the last half hour (for "what was that error?"), the last requests, what the models were sent and answered for the last ten of them, what your last eight background agents were sent and wrote (the page **Last request** shows it, without passwords and private windows), what each agent was told and answered (under **History** on the page **Agents**, with the same left out), the text of the last places you looked at during a call (for "what changed?"), what stood in the long lists and chats it last searched (used for five minutes, for a second question), how loud, how high and with what sound you spoke in the last phrases of a call (to tell your yes from somebody else's; no sound is kept), and the sound of a call. No sound is ever written to disk.

## Make it forget

- **"Forget the last ten minutes."** Also "the last hour", "today", "this conversation". Said just like that it happens at once; more than a day back, or in other words, it asks first. Those lines go out of every log, along with what you told it to remember in that time and all copied texts. A message that still waits for a closed AI chat does not go out any more, and it says which one. Files it moved in that time cannot be put back by voice any more. Things to remember from before its last start have no date, so those stay, and it says so. The models start a new conversation, and an open call with the live voice reconnects. What it learned from your requests in that time goes too, and so do sticky notes, words you missed in a test, your town for the weather, and what you put on a list, if they are from then. List entries from before its last start stay. So do timers, routines, backups, saved texts, the menus it noted and the private list.
- **"Delete everything you have on me."** It says what there is and waits for your yes. Then the files marked above are gone, for good.

What has already reached Anthropic, OpenAI or another service is there under their terms, and TerpPilot cannot take it back. It says so when you ask.
