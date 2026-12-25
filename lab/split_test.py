"""One long request cut into steps: what is cut where, and above all what is left alone. No windows, no model.

    python lab/split_test.py
"""
from here import ROOT
import sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import split, tongue

count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name[:90]:90}", "" if good else note)


# What he says | the steps
CUT = """
First open OBS, then start the recording, after that open Twitch and finally mute Discord | open OBS / start the recording / open Twitch / mute Discord
first open obs then start recording then open twitch and finally mute discord | open obs / start recording / open twitch / mute discord
Can you open OBS, start the recording, open Twitch and mute Discord? | open OBS / start the recording / open Twitch / mute Discord
1. Open Slack 2. Turn on dark mode 3. Close Steam | Open Slack / Turn on dark mode / Close Steam
One, open Slack, two, turn on dark mode, three, close Steam | open Slack / turn on dark mode / close Steam
Open the report and send it to Sam, then mute Discord and open Spotify | Open the report and send it to Sam / mute Discord / open Spotify
open the report and send it to sam then mute discord then open spotify | open the report and send it to sam / mute discord / open spotify
open youtube then search for lofi then mute discord then turn the volume down | open youtube then search for lofi / mute discord / turn the volume down
Open Steam, then search for cozy, open world games, then close Discord, then mute Slack | Open Steam, then search for cozy, open world games / close Discord / mute Slack
open discord next open steam next open obs | open discord / open steam / open obs
Open Slack. Close Steam. Turn the volume to 30. Thanks! | Open Slack / Close Steam / Turn the volume to 30
Open notepad, then open Paint, then text mom I'm late | Open notepad / open Paint / text mom I'm late
Do three things: open Slack, close Steam and turn the lights off | open Slack / close Steam / turn the lights off
open disney plus then mute discord then close steam | open disney plus / mute discord / close steam
First open Discord, Slack and Teams, then close Steam, and then turn on dark mode | open Discord, Slack and Teams / close Steam / turn on dark mode
Hey Terp, please open Chrome, then close Slack, then set the volume to 40 please | open Chrome / close Slack / set the volume to 40
Take a screenshot, then open Paint and paste it there, then mute Discord, then open Spotify | Take a screenshot, then open Paint and paste it there / mute Discord / open Spotify
Open Gmail and tell me what it says, then open Slack, then mute Discord | Open Gmail and tell me what it says / open Slack / mute Discord
Open Notepad and type "first we go, then we stop", then open Discord, then mute Slack | Open Notepad and type "first we go, then we stop" / open Discord / mute Slack
Open Spotify, play some jazz, then open Word, and then turn on do not disturb | Open Spotify, play some jazz / open Word / turn on do not disturb
Open Spotify, play some jazz, then open Word, and then turn off the lights | Open Spotify, play some jazz / open Word / turn off the lights
search for salt and pepper on amazon then open discord then close steam | search for salt and pepper on amazon / open discord / close steam
search youtube for drag and drop tutorials, then open Figma, then mute Teams | search youtube for drag and drop tutorials / open Figma / mute Teams
Open Google Docs, Google Drive and Notion, then close Discord, then turn the volume down | Open Google Docs, Google Drive and Notion / close Discord / turn the volume down
um first open obs, uh, then start recording, then, um, open twitch | open obs / start recording / open twitch
I want you to do three things. Open Chrome, close Steam, and mute Discord. | Open Chrome / close Steam / mute Discord
okay so open the budget spreadsheet then open the invoice folder then close outlook | open the budget spreadsheet / open the invoice folder / close outlook
Open Slack, then go to the general channel, then mute Discord, then close Steam | Open Slack, then go to the general channel / mute Discord / close Steam
Open Chrome, go to github.com, mute Discord and turn off the lights | Open Chrome / go to github.com / mute Discord / turn off the lights
open chrome and go to youtube then close discord and finally launch obs | open chrome / go to youtube / close discord / launch obs
Close everything, then open Visual Studio, and after that open Spotify | Close everything / open Visual Studio / open Spotify
Turn down the brightness, turn on night light, mute the speakers, and open Netflix | Turn down the brightness / turn on night light / mute the speakers / open Netflix
Open Discord first, then open Steam, then launch Rocket League | Open Discord / open Steam / launch Rocket League
Open OBS; start streaming; mute Slack; close Outlook | Open OBS / start streaming / mute Slack / close Outlook
Create a folder called Taxes, then move the invoice to the folder, then open Slack, then mute Discord | Create a folder called Taxes, then move the invoice to the folder / open Slack / mute Discord
Set the volume to 30. Close Steam. Open Outlook. | Set the volume to 30 / Close Steam / Open Outlook
Pause the music, open Zoom, mute Discord, and turn off the lights | Pause the music / open Zoom / mute Discord / turn off the lights
Open Zoom, then wait ten seconds, then open OBS, then start the recording | Open Zoom / wait ten seconds / open OBS / start the recording
Open Outlook, then check my calendar, then tell me the weather | Open Outlook / check my calendar / tell me the weather
Tell me the weather, then read my emails, then open Slack | Tell me the weather / read my emails / open Slack
Empty the recycle bin, then lock the taskbar, then restart Explorer | Empty the recycle bin / lock the taskbar / restart Explorer
Launch Steam, then launch Discord, then launch OBS, then mute Slack, then close Chrome, then turn the volume up | Launch Steam / launch Discord / launch OBS / mute Slack / close Chrome / turn the volume up
could you please open word and then open excel and then open powerpoint | open word / open excel / open powerpoint
Send the invoice to Anna, then open Slack, then close Outlook | Send the invoice to Anna / open Slack / close Outlook
Mute Discord, open Steam, then open Notepad and type hello and press enter | Mute Discord / open Steam / open Notepad and type hello and press enter
Open Word, make a new document, then open Spotify, then mute Slack | Open Word, make a new document / open Spotify / mute Slack
Open Twitch, then turn on the lights, then start the stream, and lastly close Discord | Open Twitch / turn on the lights / start the stream / close Discord
Launch Blender, launch Photoshop, launch Figma | Launch Blender / launch Photoshop / launch Figma
Open Reddit, and also open Hacker News, and also open GitHub | Open Reddit / open Hacker News / open GitHub
First of all open Teams. Second, mute Slack. Third, open the budget spreadsheet. | open Teams / mute Slack / open the budget spreadsheet
Open Teams. Then mute Slack. After that, close Steam. Finally, turn the volume to 50. | Open Teams / mute Slack / close Steam / turn the volume to 50
minimize chrome then maximize word then open the budget folder | minimize chrome / maximize word / open the budget folder
Open Steam, then find the invoice in my downloads, then mute Discord | Open Steam / find the invoice in my downloads / mute Discord
Find the invoice in my downloads and email it to Anna, then open Slack, then close Steam | Find the invoice in my downloads and email it to Anna / open Slack / close Steam
Play lofi on YouTube, then open Word, then mute Discord | Play lofi on YouTube / open Word / mute Discord
Open Slack, please, then close Steam, please, then open OBS, please. | Open Slack / close Steam / open OBS
Hey, open Discord, then mute it, then open Steam, then open OBS | open Discord, then mute it / open Steam / open OBS
Turn the volume up, turn the brightness down, open Netflix, thank you | Turn the volume up / turn the brightness down / open Netflix
google best pizza in berlin then open spotify then close steam | google best pizza in berlin / open spotify / close steam
Open Excel, open the budget, then make the title bold, then open Slack, then mute Teams | Open Excel / open the budget, then make the title bold / open Slack / mute Teams
Let's open OBS, then open Twitch, then mute Discord | open OBS / open Twitch / mute Discord
Turn on the lights and open Spotify and mute Discord and close Steam | Turn on the lights / open Spotify / mute Discord / close Steam
Close Chrome, Steam and Discord, then open Word, then turn on focus mode | Close Chrome, Steam and Discord / open Word / turn on focus mode
Open “Rise and Shine”, then open Steam, then mute Discord | Open “Rise and Shine” / open Steam / mute Discord
open whatsapp then open telegram then open signal then mute teams | open whatsapp / open telegram / open signal / mute teams
Open Figma, close Notion, quit Photoshop, then restart Chrome | Open Figma / close Notion / quit Photoshop / restart Chrome
Record the screen, open Paint, close Outlook, then mute Teams | Record the screen / open Paint / close Outlook / mute Teams
Open Chrome, then open a new tab, then go to reddit.com, then mute Discord, then open Steam | Open Chrome, then open a new tab / go to reddit.com / mute Discord / open Steam
Mute my microphone, turn my camera off, then open Zoom | Mute my microphone / turn my camera off / open Zoom
Turn the volume up, open Discord, turn it down, mute Slack, open Steam | Turn the volume up, open Discord, turn it down / mute Slack / open Steam
Zip the photos folder, send it to Anna, open Slack, mute Discord | Zip the photos folder, send it to Anna / open Slack / mute Discord
Take a screenshot, open Discord, send it to Sam, mute Slack, open Steam | Take a screenshot, open Discord, send it to Sam / mute Slack / open Steam
Open Photos, Play Store, and Maps, then mute Discord, then close Steam | Open Photos, Play Store, and Maps / mute Discord / close Steam
Open Discord. Join the gaming channel. Mute my mic. Open Steam. Launch Rust. | Open Discord. Join the gaming channel / Mute my mic / Open Steam / Launch Rust
Open Word, open the letter, print it, close Word, open Slack | Open Word / open the letter, print it / close Word / open Slack
Open Slack, then close Steam, then open Word on the left and Excel on the right | Open Slack / close Steam / open Word on the left and Excel on the right
Close Chrome, open Slack, close Steam, thanks for the help | Close Chrome / open Slack / close Steam
"""
# Each of these has to give []: a wrong cut does half a sentence.
WHOLE = """
# too short, or only one thing
Open Discord and Steam, mute the first and close the second, then open Word
Open Discord
Open OBS and start recording
Open the report and send it to Sam
Copy that, then paste it there
Copy the address, then open Notepad, then paste it, then close Chrome, then open Steam
Open the report, make the title bold, then send it to Sam
Search for salt and pepper and vinegar and oil and bread
Open Discord, Slack, Teams, Zoom and Steam
Open Discord then Slack then Teams then Zoom
Open Notepad and type hello and press enter
Create a document, then open Discord, then rename the document
Close it, then open Steam, then open Discord
Close this tab, then open Steam, then mute Discord
Open the report, mute Discord, open Slack, and send it to Sam
Open the report, then open the invoice, then open Slack, then send them to Sam
Open Discord, then open Discord, then open Discord
Go to the settings, click privacy, then turn off the camera switch, then save
# dictation
Write: first we go, then open the door, then close the window
Type first open the door then close the window then turn off the lights
Write an email to Sam, tell him to open the report, then close the ticket, and then call me
Tell Sam to open the report, then close the ticket, then mute the channel
Open Notepad, type first open the lid, then close the lid, then turn the key
Open Discord, tell Sam I'm late, open OBS, start recording
Message Anna buy milk, get eggs, call dad, and then open the garage
Take a note open the bank account then close the old one then call Sam
Make a list: open the shop, close the door, turn off the lights
Add open the shop, close the door and turn off the lights to my list
Post first we open the box, then we close the box, then we start the show
Ask Claude to open the file, then run the tests, then close the issue
Open Word, then write a story about Sam, then close the book, then open the door
Say open sesame, then close sesame, then start the show
Open "Notepad and type hello, then open Discord, then mute Slack
Translate open the door, then close the door, then turn off the light
Write a script that opens OBS, then start the recording, then close Discord
Make a video about cats, then say open the door, then close the door, then turn off the light
# watchers, conditions
When Sam writes, open Discord, then mute Slack, then start recording
If the build fails, open Slack, then open the log, then turn the volume up
Open OBS, then start recording, and when the stream ends close OBS and open Discord
As soon as the download is done open the folder, then close Chrome, then mute Discord
Wait until the render is finished, then open the video, then close Premiere, then mute Slack
Open Discord, open Steam, and let me know when Sam comes online, then open OBS
Keep an eye on the price, then open Slack, then open Gmail, then mute Discord
Once OBS is open start recording, then open Twitch, then mute Discord
Open OBS, then start recording, then open Twitch unless it is already open
# times
At nine open Slack, then open Outlook, then mute Discord
Open Slack, then open Outlook, then mute Discord at nine
Every morning open Slack, then open Outlook, then turn the volume down
Open Slack, open Outlook and mute Discord every weekday
In ten minutes open Slack, then close Steam, then turn off the lights
Open Slack, then close Steam, and in half an hour turn off the lights
Tomorrow open Slack, then close Steam, then turn off the lights
Open Slack, then close Steam, then turn off the lights at 10:30
Wake me at seven, then open Spotify, then turn on the lights
Set a ten minute timer, then open Spotify, then turn on the lights
Remind me to open the shop, then close the door, then call Sam
Open OBS, then start the stream, then open Twitch on Friday
# routines
When I say stream mode, open OBS, then start recording, then mute Discord
Make a routine called stream mode: open OBS, then start recording, then mute Discord
Stream mode means open OBS, then start recording, then mute Discord
From now on stream mode should open OBS, then open Twitch, then mute Discord
Open OBS, then open Twitch, then mute Discord, and call that stream mode
Open OBS, then open Twitch, then mute Discord, and save that as stream mode
Teach you a routine, open OBS, then open Twitch, then mute Discord
Add open OBS, then open Twitch, then mute Discord to stream mode
Watch me do this, open OBS, then open Twitch, then mute Discord
Create a shortcut, open OBS, then open Twitch, then mute Discord
# questions
How do I open OBS, then start recording, then open Twitch?
Should I open OBS, then start recording, then open Twitch?
What happens when I open OBS, start recording and open Twitch?
Did you open OBS, then start recording, then open Twitch?
Open OBS, start recording, open Twitch?
Can I open OBS, then start recording, then open Twitch?
Tell me how to open OBS, then start recording, then open Twitch
Show me how to open a jar, then close the lid, then turn the jar over
Google how to open a jar, then close the lid, then turn off the stove
Can you explain how to open OBS, start recording, and close Discord?
# stories and talk
I opened OBS, then started recording, then opened Twitch and finally muted Discord
First I open OBS, then I start recording, then I open Twitch
He opened the door, then closed the window, then turned off the lights
Yesterday Sam told me to open the report, then close the ticket, then call Anna
You open the lid, then turn the key, then close the lid
Tell me a story where they open a door, then close a window, then turn off the lights
Open the lid, then boil the water, then stir the soup
Open your eyes, then close your eyes, then turn off your mind
I want to open OBS, then start recording, then open Twitch some day
I was going to open OBS, then start recording, then open Twitch
# corrections and choices
No, first the other one
No, open OBS, then start recording, then open Twitch
Open OBS, then open Steam, no, open Discord, then mute Slack
Open OBS, then start recording, actually open Twitch, then mute Discord
Open OBS, wait, open Steam, then open Discord, then mute Slack
Open OBS, then open Steam, then open Discord, never mind
Open OBS, I mean Steam, then open Discord, then mute Slack
Open the downl- open Discord, then open Steam, then mute Slack
Open OBS, then open Twitch, but first mute Discord
Before you open OBS, close Steam, then mute Discord, then open Twitch
Open OBS, open Twitch, and don't mute Discord, then open Slack
Open Chrome or Edge, then open Slack, then mute Discord
Open OBS, then open Twitch, then mute Discord, then
Open OBS, then open Twitch, then mute Discord, then open the
Open OBS, open Twitch and mute Discord at the same time
Open OBS, open Twitch, mute Discord, and repeat that three times
Yes, open OBS, then start recording, then open Twitch
# names
Play Open the Door, Close the Window, and Turn Off the Lights
Search for cozy, open world games, start menu themes, and close combat
Open Need for Speed and Close Combat and Start Menu
Look up rock and roll, drag and drop, copy and paste, and search and rescue
Play Let It Go and Start Me Up, then open Word, then mute Discord
Create a playlist called open the door, close the window, then open Steam, then mute Discord
Play music, open Discord, start recording but mute Slack
Open Steam then Discord then open OBS then mute Slack then close Word
Send an email to Anna that the invoice is late, then open Slack, then mute Discord
Open Chrome, search for how to cook rice, then open Spotify, then mute Discord
"""

for line in CUT.strip().splitlines():
    said, want = line.split(" | ")
    got = split.steps(said)
    ok("cut: " + said, got == want.split(" / "), got)
    at, there = 0, True
    for one in got:                 # nothing is made up, and the order stays
        at = said.find(one, at)
        there &= at >= 0
        at += len(one)
    if not there:
        ok("his own words: " + said, "uh" in said or "um" in said.split(), got)
for line in WHOLE.strip().splitlines():
    if line[0] != "#":
        got = split.steps(line)
        ok("whole: " + line, got == [], got)

for name, said in (("nothing", None), ("empty", ""), ("only signs", " ,,, ... ;;; "), ("another alphabet", "\u043e\u0442\u043a\u0440\u043e\u0439 OBS, \u043f\u043e\u0442\u043e\u043c Slack, \u043f\u043e\u0442\u043e\u043c Steam"), ("too many", ", ".join(f"open page{n}.com" for n in range(25)))):
    ok(name, split.steps(said) == [], split.steps(said))
ok("lines", split.steps("Open Slack\nClose Steam\nMute Discord") == ["Open Slack", "Close Steam", "Mute Discord"], split.steps("Open Slack\nClose Steam\nMute Discord"))
ok("curly apostrophes", split.steps("Open Slack, close Steam, then text mom I\u2019m late") == ["Open Slack", "close Steam", "text mom I\u2019m late"])
was, tongue.code = tongue.code, "de"
ok("another language is left to the model", split.steps("Open Slack, close Steam, mute Discord") == [])
tongue.code = was

long = ("open the report and send it to Sam then " * 40, "and then , " * 90, "play " + "the " * 240, "open a and " * 80, "add " + "a list to " * 80, "a" * 2900 + " b c d e f", "' " * 1400, "open slack, " * 1000)
begun = time.perf_counter()
for text in long:
    split.steps(text)
took = time.perf_counter() - begun
ok("long talk costs next to nothing", took < 2, f"{took:.2f} s")

print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
