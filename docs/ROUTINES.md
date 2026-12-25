# Routines and reminders

Everything here is set up by saying it once. To see, run or remove what you have, click TerpPilot's icon next to the clock and open **Routines**.

## Routines: a name for several things

- "When I say stream mode, open OBS, open Discord and turn the volume to 30."
- "Add mute Discord to stream mode." "Take OBS out of it."
- "Remember what I just did as morning check."

From then on, "stream mode" does all of it, one step after the other. Each step asks as it would if you had said it yourself.

### When one stops midway

If a step does not work, a routine does the others and tells you at the end. "Try again" then does only what failed. It stops at that step if it was one that [waits, asks or decides](#steps-that-wait-ask-or-decide), if it took too long, or if you showed it by hand. It also stops when you say "stop" or close TerpPilot.

It remembers how far it got. For the first ten minutes short words are enough. After that, or once you asked for something else, say its name, for up to twelve hours. Only the last run is kept.

- "Where did you stop?" "Try again." "Skip it." "Start over."
- "Go on from step three." "Go on with stream mode."
- "Pause the routine." The step it is at ends first, and one more may still run. "Stop" ends it at once.

The panel shows the last run under **Routines**, step by step, with buttons to go on, skip, start over or pause. If a step may have been done halfway, have a look before you say "try again".

### Change it by voice

- "What are the steps of stream mode?"
- "In stream mode, move step 4 to the start." "Rename stream mode to show time."
- "Add mute Slack to stream mode after the OBS step." "Swap step two and three in stream mode." "Copy stream mode as game night."

If two steps fit your words, it asks which one. It changes the routine without asking for a yes, reads it back, and "undo that" takes the change back.

### Teach it step by step

"Let me teach you a routine called podcast setup." Then say one request after the other. Each is really done, and noted if it worked. "Ignore that" takes the last one off the list, but what it did stays, "just note it, don't do it: open Twitch" adds one without doing it, and "done" saves the routine. "Forget the routine" ends it without saving, and so do 15 minutes without a step.

It does not note a step with a password, a code or a card number, nor "click 14", because next time that number can be on something else. A routine has room for 25 steps.

### Steps that wait, ask or decide

A step can also be one of these: "wait 10 seconds", "wait until it says Ready", "if it says Offline, press Connect, otherwise open Twitch", "ask me before you go on", "repeat 3 times: press Refresh", "say: we are live", or the name of another routine. Put them in when you save the routine, or later: "add wait until it says Ready to stream mode".

- **Wait until** gives up after ten minutes and stops the routine there. "Wait until it says Ready, at most 2 minutes" changes that.
- **If** can also ask for a program: "if OBS is open, mute Discord". Without "otherwise", nothing is done when it is not so.
- **Ask me** pauses the routine if you say no.

It looks at the window in front, on your PC and without a model, and never at a private one. The text there only decides which of your own steps is next. What is done is always in your words, and still asks for a yes where it would otherwise.

A routine can have several blanks: with the steps "open the chat with {who}" and "write {topic} is ready", say "send update to Sam about the launch".

### A long request, without saving anything

"First open OBS, then start the recording, after that open Twitch and finally mute Discord." With at least three parts it is done step by step, and it stops where one fails, so you can say "try again". Afterwards "remember what I just did as stream mode" keeps it.

Everything from "When one stops midway" to here is understood in English only so far. It was tested in code with a made-up PC, not yet by voice on a real one.

## Show it once

"Watch me do this: send the weekly report to Sam." Do it yourself, then say "done". Later, "send the weekly report to Priya" does the same with the other name, and still asks before it sends.

It notes clicks, typing and choices. It does not note right-clicks, drags, double-clicks, terminals, password managers, or what you write in a document, as in Word or the Notepad of Windows 11.

## Tell me when

- "Tell me when the render is done." "Tell me when the download finishes."
- "Let me know when Bitcoin is above 150 thousand." With the page open.
- "As soon as it says Uploaded, open Twitch."
- "When Sam writes, read it to me." "What are you watching?"

Your words are turned into one exact condition: a text appears or goes away, a number passes a mark, a program ends, a file stops growing. From then on code watches for it, not a model, so waiting costs you nothing. The window has to stay open, and a page has to stay the one its browser window shows. If you ask for something that is so already, it tells you.

## Timers and times

- "Set a timer for ten minutes for the pasta." "How long is left?"
- "Remind me at six to take the pizza out." "Remind me every day at nine to take my pills."
- "Wake me at half past six." "What alarms do I have?" "Cancel my 7 am alarm."
- "Every weekday at nine, open my calendar."

They ring for up to ten minutes and stay on the bar until you say "okay", "snooze" or "stop", type it, or press one of the two buttons. Without a call the microphone is closed, so then type or press. A time without am or pm is a guess, so listen to what it says back.

Timers and reminders ring even when TerpPilot is closed: Windows shows them. One that comes back is on Windows' list for the next 14 times. If the PC is asleep, it wakes for an alarm only where Windows' power settings allow wake timers. Things to **do** at a time, such as opening your calendar, happen only while TerpPilot is open. If its time went by while the PC slept, TerpPilot was closed or a question stood open, it asks you once about everything that is late ("Should I still do it?"). Only what just shows or reads something is done by itself, up to half an hour late. "What's waiting?", "skip that one" and "do the last one first" work for what stands in line.

## Memory

"Remember that my dog is called Biscuit." It keeps what you tell it to remember, as plain text on your PC. Ask "what do you remember about me?", and take things back with "forget that my dog is called Biscuit".
