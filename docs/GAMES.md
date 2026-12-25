# Games and streams

A second player in Minecraft that you talk to is something else: see [MINECRAFT.md](MINECRAFT.md).

## In a game

TerpPilot leaves a game alone. What it never does there:

- It never presses, clicks, scrolls or types in the window of a game, whoever asks: you, a model, a routine or another program.
- It never reads or changes the memory of a game, and it never loads anything into it.
- It does not read the controls of its window.

So it cannot play for you, and that is meant to stay so: an anti-cheat takes a program that presses keys for a cheat, whatever it was for.

A web page is not the window of a game: there it can play 2048, or press something the moment it appears, when you ask for it. If the page says that other people are playing, it does not.

Every other window works as usual, and so do timers, music, notes and questions. "What does this item do?" is answered from a picture of the game, taken only when you ask.

How it knows a game: from the file its window belongs to. That is on the list Windows keeps for Game Mode, or lies in a folder of Steam, Epic, Riot, Xbox, GOG, EA, Ubisoft or Roblox, or comes with an anti-cheat. **"This is a game"** and **"This is not a game"** put it right, and your word counts more. It is kept in `data/games.txt`.

While you play it says one sentence and has the rest if you ask for more; all of it is on the bar. While it talks the game goes down to 40 percent, and then back to where it was. If you move the slider yourself meanwhile, that stays.

## Your numbers, from the game itself

In Counter-Strike 2 and Dota 2 it can answer at once, without a picture and without an AI model, because both games tell it themselves:

- "How much health do I have?" "How much money and ammo do I have?" "What's my KDA?" "What's the score?"
- "When do I respawn?" "Is the bomb planted?" "When is my ult ready?" "Can I buy back?" (the last two in Dota)
- "Tell me when I respawn." "Tell me when the next round starts." "Tell me when I have 4,000 gold." "Tell me when the match starts." This works from another window too, so you can read something while you are dead or waiting. "Stop waiting" ends it.

**Counter-Strike 2 and Dota 2** need to be connected once. Say **"Connect Counter-Strike"** or **"Connect Dota"**. After your yes it puts one small text file, `gamestate_integration_terppilot.cfg`, into the game's `cfg` folder, which is the way Valve made for this, and the game sends your numbers to TerpPilot on this PC. Start the game again afterwards. Dota also wants `-gamestateintegration` in its launch options in Steam; you put that there yourself. "Disconnect Counter-Strike" takes the file out again. Do that before you remove TerpPilot, or delete the file yourself; without TerpPilot it does nothing.

It tells only what your own screen shows you as well: your numbers and the score. Never where somebody is, and nothing about what the others have. While you are dead, Counter-Strike sends the numbers of whoever you watch; TerpPilot knows the difference and says what you had. The numbers stay in memory, and only the last ones. Ask something else in such a game, and they go along with your question to the model that answers it. VALORANT and other games have no such door, so there the picture has to do.

## On a stream

When OBS goes live, Windows' pop-ups go off, and when the stream ends they come back. If your mail, your bank or an app on your private list is open just then, the bar says so once, without its name. If Do Not Disturb was on already, it is left as it was. If you close TerpPilot in the middle of a stream, they stay off until you start it again.

It knows from the log OBS writes for itself (`%APPDATA%\obs-studio\logs`). It looks there for two lines, "Streaming Start" and "Streaming Stop", and keeps nothing of it. Other streaming programs are not known to it.

**Title and category.** "Set my Twitch title to Ranked grind, category Valorant." It opens your own stream form in a new tab of your browser, fills it in, and asks you with exactly what viewers will see. Only your yes saves it. Then it loads the form again to see whether the site kept it, and closes the tab. YouTube (title only) and Kick work the same way. You have to be signed in there yourself; it needs no key and never signs in for you. While you are in another window of the same Firefox, the one it needs comes to the front for a moment, but not while others see your screen. It leaves the notification to your followers and the tags alone.

**The chat.** Keep it open in a browser window of its own, it may lie behind the game. "Read me chat", "what's chat saying", "tell me when chat asks a question", "stop reading chat". "Tell chat I'll be right back" asks with the exact words before anything is sent, every time.

**When you go live** in OBS, the bar shows the title and category viewers see, once it knows where you stream, and says if another game is running. For that it opens your stream form in a tab behind the game for a few seconds, but not while you are in another window of the same Firefox. "Don't check my title when I go live" ends that.

Each of these four has a switch in the settings.
