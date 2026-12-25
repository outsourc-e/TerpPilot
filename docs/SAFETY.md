# You stay in charge

What it asks before it does it, what goes where, and what it does with your accounts.

## What needs your yes

Code decides, not the AI model, and there is no switch to turn it off. It asks before it

- sends, posts, replies, buys, deletes, installs or allows something, or signs you out
- types into a terminal, because there every line can run
- opens a web address with a code, a long text or several words from your screen in it that you did not say, because an address can carry things out
- restarts the PC, starts a program file, or ends an app by force
- repairs something on the PC, such as the printer or the Wi-Fi. Where that takes an administrator, Windows asks you as well, and only you can answer that
- replaces a file, puts one in the Recycle Bin, or copies, moves or renames many
- drops a file on a page, or uploads one you did not name
- empties cells, deletes rows, or replaces more than ten filled cells of a spreadsheet

It knows the words on such buttons in the six languages it can listen in.

**A whole list, one yes.** For "unsubscribe from all of these", the question shows every item. Your yes counts for those and no others. What a single press would do without asking, a list does without asking too, up to 200 times.

**One thing goes out without asking:** a message to your own Claude, Codex or Antigravity app, when you named the app or the chat and the words are yours. A link, an address, a long number or more than a few words that you did not say, and you see it first. If that chat is closed, the message waits up to 12 hours. It goes out by itself only if the chat opens within ten minutes. Later it asks again.

Two more things to know. A file you name yourself is attached without another question, and some pages upload it at once. And a routine or something you showed it still asks at each step that needs a yes.

**How it asks.** The bar turns amber and shows exactly what would be sent or done. Say yes or no, or click. While somebody can be heard from the PC, a yes takes a click or a key, and so does a yes to something that cannot be taken back while OBS is live (that one has a switch in Settings). No answer is a no: after about a minute in a call, five minutes without one, and 30 if the screen is locked as well. Beside a screen reader, or with one key or a resting mouse for the answer, it waits at least ten. Your yes counts only for what was on the screen then: if another row got selected or the text changed meanwhile, nothing happens.

**Who can say yes.** Only you. Text on a page, in a window or in a file is data, and so is what another agent writes. None of it can approve anything or give it orders. A yes you speak is what your ears or the live voice wrote down. So if you choose a [speech server](LOCAL.md#4-give-it-a-better-voice-or-other-ears) on another PC as your ears, that PC could write down a yes, or an order, that you never said. The same goes for somebody in your network who can change what it sends, unless its address begins with https. It only gets its turn when somebody seems to talk near your microphone, but then any word will do. Choose one you trust as much as this PC. [ElevenLabs as the ears](PRIVACY.md#elevenlabs-as-the-ears) writes down your yes as well; its address does begin with https.

**From your phone.** [A phone that you paired](PHONE.md) can ask for things and say no. It can never say yes: a question is answered on this PC. Letting a phone in takes a click or the key for yes, never a spoken word. After that, whoever holds the phone can have TerpPilot do and read whatever needs no yes.

**When the call drops.** It calls back by itself if the connection returns within two minutes. A question that was open is asked again, and only then does a spoken yes count.

**"Stop" ends the job.** Escape twice does the same from anywhere.

### What this does not protect from

It goes by the words on a button. For "OK", "Yes" and "Next" it also reads the question that stands above. An icon with no name is judged by what the program calls it and by the model's description, and a "Next" that sends something without a word about it is not recognised. So stay close when it matters. Do not leave it alone with accounts or files you cannot afford to lose.

## Privacy: what goes where

What it reads goes to the services you chose, and to nobody else. With a brain, a voice and ears on your own PC, nothing goes anywhere, except what you send to another AI app or let another program look at. TerpPilot has no server and collects nothing. Password boxes and password managers are not read, and "never look at Chase" adds an app or a site of yours.

**[PRIVACY.md](PRIVACY.md)** has the whole table, every file it keeps, and how to make it forget. Or ask it: "What leaves this PC?"

## Your accounts

TerpPilot has no sign-in of its own. It starts the Codex and Claude Code programs you installed, as they are. What they use counts against your own plan or API key.

It never asks for a password, and never copies or sends a sign-in. Two things it does read on your PC: the account number in Codex's sign-in file, to notice when you switch accounts, and the key that Claude and Antigravity write for local programs, only to deliver a message you asked for. Messaging uses parts of those apps that are not documented, so an update can break it.

- **Claude:** Anthropic asks products built on Claude to use an API key: choose `use = "api"` in the settings file. If you signed in to Claude Code with your own plan, it uses that, under your agreement with Anthropic. A key in the Windows variable `ANTHROPIC_API_KEY` comes first, though: Claude Code then bills every call to it. TerpPilot tells you so when it starts, and in Settings.
- **ChatGPT:** OpenAI allows this kind of sign-in for local and open-source apps, and not for commercial or hosted services. If you build a product on TerpPilot, use an API key or [Sign in with ChatGPT](https://developers.openai.com/siwc).
- **Voice:** the live voice uses a part of Codex that OpenAI marks as experimental. It can change or stop working at any time. The local voice does not depend on it.
- **API keys:** the settings file holds the name of an environment variable, never the key itself.

Found a hole in any of this? [SECURITY.md](../SECURITY.md) says how to report it privately.
