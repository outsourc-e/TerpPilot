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
- **Your mouse stays yours.** It works through the window itself, in the background. Go on reading, scrolling or typing in another one. Some programs hear a key or a click only while they are in front. Those come up for a moment, and then your window and your mouse are back where they were. It drags with your real mouse only after you say so.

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
| Chrome, Edge | On practice pages, many times, and with everything in the next row |
| Brave, Vivaldi, Opera, Firefox 162 | On practice pages in the real browsers, each with a new profile on a fresh Windows: tabs, reading, pressing, typing, drop-downs, scrolling, going back, choosing a file, two windows, a private one, and with the developer tools open. Firefox also with its tabs on the side |
| Arc | Not tried |
| Firefox before 143 | Works as an ordinary Windows program: it knows neither the tabs nor the address |
| Zen, LibreWolf, Waterfox, Floorp | Made from Firefox and treated the same. Not tried |

Firefox gives every key to the page that had the cursor last, in whichever of its windows and tabs that is. So before TerpPilot types into a Firefox window that lies behind another program, it tells Firefox that this window is the one in use, and a moment later that it no longer is. What you have in front stays in front and keeps your own keys. Firefox also puts a window to sleep that others cover completely. TerpPilot keeps it awake for as long as it works there. While you work in another window of the same Firefox it leaves that alone: it still reads, presses, scrolls and gives a box its whole text, but it does not type. A box with links, pictures or bold words in it, a spreadsheet or a single key then has to wait, and you are told why. An address opens in a new tab. For the title of your stream or a whole Google sheet it has to type an address there, so then that window comes to the front for a moment, but not while others see your screen. A site you want left alone is known by its address in Firefox too, but in an older one only by its title.
In Firefox, TerpPilot puts a text into a box all at once instead of typing it, because Firefox does not say where its cursor is while another window is in front. A box with links, pictures or bold words in it would lose them that way, so there it types behind them, and only while Firefox is in front. For the same reason an address goes into the tab you see only while Firefox is in front, and into a new tab otherwise. To read a whole Google sheet or document, or to set the title of your stream it needs an address in a tab of its own, so a Firefox behind other windows comes to the front for a moment. Over a game, or while others see your screen, it does not, and you are asked to go to Firefox first. Firefox also does not say which box takes more than one line. TerpPilot goes by what stands in the box and how high it is, so in a low, empty one "new line" becomes a space. A site you want left alone is known by its address there too, but in an older Firefox only by its title. It cannot keep a page scrolling by itself in Firefox, find words that a page only loads further down, or tell which tab makes sound.

It opens right-click menus and drop-downs, picks dates, moves sliders, marks text and moves around on a canvas or a map. It also drags cards, sortable lists, links and files onto a page.

**What it cannot do**

- In Firefox, a PDF on a website is read only as far as Firefox has drawn it, which is the pages around the one that shows, and you are told how many that were. A PDF that lies on your PC is read whole. YouTube's live chat cannot be read there, because Firefox does not say who wrote a line.
- Programs made with Java Swing are read and worked in the background through Java's own bridge for screen readers. Where it is off, you are asked once, and after a yes it writes one line into `.accessibility.properties` in your user folder; then the program has to be opened again. That line counts for every Java program, and one with a cut-down Java may refuse to start with it. Say "switch Java's bridge off" to take it out. Newer Java programs made with JavaFX do not use this bridge. Right-click menus, dragging and what is only painted do not work there.
- Programs made with Java Swing are read and worked in the background through Java's own bridge for screen readers. Where it is off, TerpPilot asks you first, and after a yes it writes one line into `.accessibility.properties` in your user folder; then the program has to be opened again. That line counts for every Java program, and one with a cut-down Java may refuse to start with it. Say "switch Java's bridge off" to take it out. Newer Java programs made with JavaFX do not use this bridge. In Swing programs, right-click menus, double clicks, dragging and what is only painted do not work.
- In programs made with Tk, as many small Python tools are, it presses and types in the background, but it cannot choose from their menus and drop-down lists.
- Programs that run as administrator, unless TerpPilot does too.
- Remote desktops and Figma have not been tried, and [in game programs](GAMES.md) it presses nothing, unless you switch that protection off; on a web page it can play 2048. Google Sheets and Docs were tried on practice pages that are built like them, and only read on real ones. Dragging in the real Trello has not been tried, only on practice boards.
- An icon without words is known only by what the model calls it.

## Files, lists and two windows

- **Upload and save windows.** "Attach the newest screenshot." "Save this as budget on my desktop." Replacing a file always asks. Careful: some pages upload a file the moment it is chosen.
- **A whole list.** "Like every post about cats on this page." At most 200 at a time. If it is something that needs a yes, you see every item, and your yes counts for those only.
- **Rows into a form.** "Put the rows I copied into this form." From what you copied or marked, or from a CSV file, not from an Excel file.
- **From one window to another.** "Copy the order numbers and totals from this page into the spreadsheet." It writes into empty cells only.
- **You do one, it does the rest.** "I'll do the first one, you do the rest." Put one row into the form by hand and save it. You see every row that is left before it goes on. A form with several pages is too much for it.
- **Count out loud.** "Let me count into this table." Say a name and its number, and it lands in that row. What is not certain is not written, and you are asked about it at the end. It needs a call you speak in, and does not work in Excel on the web.

Lists, forms and copying between windows have been tried on practice pages, not on big real sites. Tell it to do three first, and look.

## Long pages, mail and papers

- **Ask the whole document.** "How much is the deposit in this PDF?" "Sum this page up." It reads all of a page, a PDF in Chrome or Edge, a log or an error, not only what shows. Of a PDF made of pictures it reads only the page that is showing. The text goes to your brain, and of a very long one only a part.
- **Your calendar.** "Put dentist on my calendar Thursday at 3." It asks with the exact day and time, then saves the entry in Google Calendar or Outlook in your browser. "Undo that" cannot take it out again.
- **Clear out your mail.** Ask it to delete the mails of one sender, with Gmail or Outlook in front, in your browser. You see the list first, and they go to the trash of your mail. It takes the mails that its search shows, so there may be more.
- **Put in your signature.** Ask it to sign a PDF form with a picture of your signature. Only a picture that you name, only in a PDF form with a place to sign, and only after your yes. It is a picture, not a digital signature. The original stays as it is.

## Dictation

Hold **Ctrl+Alt+D**, speak, let go. Your words are typed where the cursor is. No call is needed, and your voice stays on this PC, unless you chose ears on another one. In a call, "type everything I say" does the same until you say "done". The live voice gets silence meanwhile. Only words in the same breath as that sentence go to OpenAI.

On the way: "new line", "new paragraph", "scratch that", "no, make that Thursday". If there is no box to type in, the text waits on the clipboard. Names it always gets wrong go into Settings, "Your words". Dictation is made for English: with another language chosen in Settings it writes in that one, but types corrections such as "no, make that Thursday" as you say them. It never goes into a terminal, because there every line can run.

- **Marks and lists.** "All caps urgent", "quote no way unquote" and "bullet point eggs" are written the way you mean them.
- **It fits the program.** In a chat the last full stop is left out, and in a mail the greeting gets a line of its own. Say "use the casual style here" when you are not dictating, and it writes small letters in that app; "use the plain style here" writes as you say it. The same is in Settings, "Dictation fits the program".
- **A new name.** Say "add Katrin to my words" on its own while you dictate, or spell it: "add Y-A-V-U-Z to my words".
- **Mend it afterwards.** "Tidy that up", said on its own while you dictate, mends grammar and slips. To have it every time, switch on "Tidy up after dictating" in Settings; it is off at first. Either way that text goes to your brain.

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
