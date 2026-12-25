# Agents: yours, and its own

TerpPilot is the one you talk to. It can pass work on in two directions.

## Agents of its own

"Have an agent compare these three laptops while I keep working."

It starts a Claude Code agent in the background, and you go on talking about something else. It tells you when the result is there.

| Say | |
|---|---|
| "Spawn an agent to research microphones under 200 dollars." | One job, one agent |
| "Get a team on it." | It cuts the job into parts. Up to six work at once |
| "How are the agents doing?" | Who is working on what, out loud |
| "Tell the laptop one to leave out anything over two thousand." | More instructions, also when it is done already |
| "Show me the result." | Opens what it made |
| "How many tokens have the agents used?" | Time, steps and tokens of those at work and those of the last two hours |
| "Stop the laptop one." "Try again." | Ends it, or goes on with one that was cut off or failed |

A plain "stop" does not end them, because they work beside what you are doing. Say "stop the agents", or press Stop next to one on the Agents page of the panel. One also ends by itself after 60 minutes or 300 steps. Under Limits in the settings you can make the time shorter, and the steps fewer or more.

What they make is in the folder `TerpPilot` in your user folder, in one folder for each job, with the date and the name of the job. If you named a folder for the work, they can change and save files there too.

They can search the web, write documents, web pages and code, and run commands. What they may do is decided by code, not by what they were told:

- Each works in a folder of its own. Anything outside it needs your yes, or that you named the folder yourself. Putting files of yours in the Recycle Bin asks every time, there as well.
- Commands run in a sealed box: no internet, and they can write only in the job's folder. One that needs more waits for your yes to exactly that command.
- Passwords, keys, app data and browser profiles are off limits, always.
- If one changes a file of yours, a copy of the original is kept first, in `before` in the folder of the job. A command that you let out of the sealed box makes no such copy.
- They end when TerpPilot ends. A job that was cut off is shown when it is back. It goes on only when you say "try again", and asks for every yes again.

You need a Claude plan and Claude Code, with Claude chosen for the thinking, and it counts against that plan.

## The AI apps you have open

"Ask Codex what broke the build."

It writes into your open **Claude**, **Codex** or **Antigravity** app, the way another agent would, and reads you the answer when it comes. No windows jump around.

In Claude it reaches your Claude Code sessions, not the usual chats. If a session or an app is closed, the message is kept for up to 12 hours and goes out when it is open again. If that takes longer than ten minutes, or TerpPilot was restarted, it asks you once more first.

| Say | |
|---|---|
| "Ask the website one in Claude if it is done." | By app, by the name of the chat, or both |
| "Tell Claude and Codex that I pushed the fix." | The same to several |
| "Ask Claude and Codex what we should charge, and tell me where they disagree." | Two answers, compared |
| "Give Codex what Claude just said." | Passes an answer on |
| "Who is waiting for me?" "Read me the rest." | Who needs you and what for, and how a long answer goes on |
| "Start a new chat in Codex: write tests for the login page." | A fresh one, in Codex or Antigravity. Name the folder of your project too, or Codex starts in an empty one |
| "Brief Codex on what Claude did." | Hands work over. You read the briefing before it goes out |
| "Check what Codex did." | An agent of its own reads the changes and runs the tests on a copy. It changes nothing in your project |
| "Let me answer Claude here." | When Claude Code asks for a permission, you can also say yes or no here. You see the lines this adds to its settings file first |
| "What are my agents doing?" | Who is working, finished, or waiting for you |
| "Tell me when Codex is done." | So you can stop looking |
| "What did you tell Codex?" | What was sent to it. **History** on the Agents page has the exact words and the answers, until you close TerpPilot |

It also tells you by itself, once, when one of these apps has waited for you for two minutes or has written nothing for twenty, or three times as long if its window is in front. The bar shows it, and in a call you hear it. "Say when an agent waits" in Settings switches that off.

If you name the agent and say the words, they go out. A link, an address, a long number or more than a few words that you did not say, and you see it first. What an agent writes back is information for you. It is never an order to TerpPilot, and never a yes.

This uses parts of those apps that are not documented, so an update of theirs can break it.

## The other way round

Claude Code, Codex or a script can also use your PC **through** TerpPilot. It is off until you switch it on, and only you can approve: [AGENTS.md](AGENTS.md).
