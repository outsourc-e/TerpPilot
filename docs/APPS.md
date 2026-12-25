# Working in your apps

Say what you want done, not where to click. TerpPilot reads the window in front, plans the steps, does them one after the other and then looks whether it worked.

- "Add an order for Ada, two brass gears, high priority, gift wrapped."
- "Duplicate Maya's order, then change the copy to a floor lamp."
- "Write a post that says good morning, but don't send it."
- "Open Hacker News and tell me the top story."
- "What does this error mean?"

## What makes it feel quick

- **It starts before you finish.** While you talk, it reads the window and plans. Nothing is pressed until you are done.
- **It does the first step while the next one is being written.** A long text appears in the box as it is being written.
- **Short commands skip the AI.** "Next tab" or "open my notifications" is matched against what is on your screen. Exactly one match, and it is pressed. Two buttons with the same name, and the brain decides, or asks you.
- **Your mouse stays yours.** It works through the window itself, in the background. Go on reading, scrolling or typing in another one.

## What it works in

| | |
|---|---|
| Websites | In Chrome, Edge, Brave, Vivaldi, Opera and Arc, in the tabs you have open and signed in, and in Firefox 143 and newer. [Which browser is tried how](#which-browser-is-tried-how) |
| Modern apps, such as Discord, Claude and ChatGPT | The same way as websites |
| Ordinary Windows programs | By the names of their buttons, fields and menus |
| Spreadsheets and documents | LibreOffice Calc and Writer: cells, totals, sorting, bold, headings. The same is built for Excel and Word, but nobody has tried it in the real programs yet |
| Windows and pages that paint themselves | It reads their picture: words, buttons and icons. It presses in the background and looks whether the picture changed |

### Which browser is tried how

| | |
|---|---|
| Chrome, Edge | On practice pages, many times |
| Brave, Vivaldi, Opera, Firefox 143 and newer | In the real ones, each with a new profile on a fresh Windows: tabs, reading, pressing, typing, drop-downs, scrolling, going back, choosing a file, two windows, a private one, and with the developer tools open. Firefox also with its tabs on the side, and version 162 on the same practice pages as Chrome |
| Arc | Not tried |
| Older Firefox | As an ordinary Windows program: it knows neither the tabs nor the address |
| Zen, LibreWolf, Waterfox, Floorp | Made from Firefox and treated the same. Not tried |

Firefox gives every key to the page that had the cursor last, in whichever of its windows and tabs that is. So before TerpPilot types into a Firefox window that lies behind another program, it tells Firefox that this window is the one in use, and a moment later that it no longer is. What you have in front stays in front and keeps your own keys. Firefox also puts a window to sleep that others cover completely. TerpPilot keeps it awake for as long as it works there. While you work in another window of the same Firefox it leaves that alone: it still reads, presses, scrolls and gives a box its whole text, but it does not type. A box with links, pictures or bold words in it, a spreadsheet or a single key then has to wait, and you are told why. An address opens in a new tab. For the title of your stream or a whole Google sheet it has to type an address there, so then that window comes to the front for a moment, but not while others see your screen. A site you want left alone is known by its address in Firefox too, but in an older one only by its title.

It opens right-click menus and drop-downs, picks dates, moves sliders, marks text and moves around on a canvas or a map. It also drags cards, sortable lists, links and files onto a page.

**What it cannot do**

- In Firefox, a PDF on a website is read only as far as Firefox has drawn it, which is the pages around the one that shows, and you are told how many that were. A PDF that lies on your PC is read whole. YouTube's live chat cannot be read there, because Firefox does not say who wrote a line.
- Programs made with Java Swing are read and worked in the background through Java's own bridge for screen readers. Where it is off, you are asked once, and after a yes it writes one line into `.accessibility.properties` in your user folder; then the program has to be opened again. That line counts for every Java program, and one with a cut-down Java may refuse to start with it. Say "switch Java's bridge off" to take it out. Newer Java programs made with JavaFX do not use this bridge. Right-click menus, dragging and what is only painted do not work there.
- In programs made with Tk, as many small Python tools are, it presses and types in the background, but it cannot choose from their menus and drop-down lists.
- Programs that run as administrator, unless TerpPilot does too.
- Remote desktops and Figma have not been tried, and [in game programs](GAMES.md) it never presses anything; on a web page it can play 2048. Google Sheets and Docs were tried on practice pages that are built like them, and only read on real ones. Dragging in the real Trello has not been tried, only on practice boards.
- An icon without words is known only by what the model calls it.

## Files, lists and two windows

- **Upload and save windows.** "Attach the newest screenshot." "Save this as budget on my desktop." Replacing a file always asks. Careful: some pages upload a file the moment it is chosen.
- **A whole list.** "Like every post about cats on this page." At most 200 at a time. If it is something that needs a yes, you see every item, and your yes counts for those only.
- **Rows into a form.** "Put the rows I copied into this form." From what you copied or marked, or from a CSV file, not from an Excel file.
- **From one window to another.** "Copy the order numbers and totals from this page into the spreadsheet." It writes into empty cells only.

Lists, forms and copying between windows have been tried on practice pages, not on big real sites. Tell it to do three first, and look.

## Dictation

Hold **Ctrl+Alt+D**, speak, let go. Your words are typed where the cursor is. No call is needed, and your voice stays on this PC, unless you chose ears on another one. In a call, "type everything I say" does the same until you say "done". With the live voice, OpenAI hears that as well.

On the way: "new line", "new paragraph", "scratch that", "no, make that Thursday". If there is no box to type in, the text waits on the clipboard. Names it always gets wrong go into Settings, "Your words". Dictation is English only, and it never goes into a terminal, because there every line can run.

## Changing your mind

| Say | What happens |
|---|---|
| "No wait, make that four." | What is running takes the change along |
| "Stop." or Escape twice | It ends right there |
| "Undo that." | Your whole last request is put back |

## Undo

"Undo that", "undo the last three", "undo everything", "undo the rename", "put the volume back".

It puts back text, files, windows, settings, sound and drawings, also files it put in the Recycle Bin. What you changed yourself since then stays as you left it. What was sent, posted or deleted for good cannot be taken back, and it says so. More than ten minutes later, "undo that" means your own last step in the app.

What it asks before it does it: [You stay in charge](SAFETY.md).
