"""What is done at once, without a model: never on half a sentence, and in loose words as well. No window, no model.

    python lab/instant_test.py
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import draw, effects, pilot, reflex, words
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok: print("FAIL", name, f"| {seen!r}"[:400], flush=True)


def row(i, role, label, value=None): return dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None, at=[0, 0, 9, 9])
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")


class Page:
    """A video page with a search box, some tabs, and one whose title ends in a very common word."""
    at, url = dict(window_id=1), "https://www.youtube.com/watch?v=abcdefg"
    tabs = [tab(20, "A song - YouTube", True), tab(21, "Tool: talk to your PC, it works with you."), tab(22, "Home / X"), tab(23, "Things to look up")]
    body = [row(1, "Edit", "Search"), row(2, "Button", "Share"), row(3, "Hyperlink", "Row 2", "https://a.example/")]
    def tap(self): pass


class Elsewhere(Page):
    tabs = [tab(20, "A song - YouTube"), tab(22, "Home / X", True)]; url = "https://x.com/home"


class Desktop:
    seen = {}
    def has(self, name): return name in ("discord", "calculator")
    def running(self, name): return None
    def elsewhere(self, pick, here=None): return None


def drawing(*kinds, ago=5, batches=1):
    """The drawing add-on, with something of ours on the screen, drawn a few seconds ago."""
    d = object.__new__(draw.Draw); d.host = Fake(terppilot=None); d.drawn_at = time.time() - ago
    d.made = [dict(id=str(n), k=k, name=k, words="", raw=None, batch=n % batches) for n, k in enumerate(kinds)]; return d


def at_once(text, page=Page, d=None):
    """What the instant path does with these words, asked the same way as in the app: each part on its own, the add-ons first."""
    out = []
    for piece in reflex.parts(text):
        step = d.quick(reflex.plain(piece), None) if d else None
        out.append(("draw", "undo" if step.get("undo") else "clear" if step.get("clear") else step) if step else (r := reflex.find(piece, page(), desktop=Desktop())) and (r.kind, r.value if isinstance(r.value, str) else r.name))
    return out


# ---- never on half a sentence ------------------------------------------------------------
for text in ("Can you search on the search bar for some...", "Search on YouTube.", "Can you search on YouTube?", "Search for some", "Search for something", "Search for something like", "Look up a", "Look up like a", "Search a", "Search up",
             "Search the", "Search YouTube", "Search on here", "Search it", "search that up", "Can you search this song?", "search bar", "search on", "search him up"):
    check("no search for a leftover: " + text, at_once(text) == [None], at_once(text))
check("the other half of the sentence is done", at_once("Get rid of that and then search on YouTube.", d=drawing("ring")) == [("draw", "undo"), None], at_once("Get rid of that and then search on YouTube.", d=drawing("ring")))
for text in ("Search YouTube", "Search on YouTube.", "Can you search on YouTube?"):
    check("the site he named comes up: " + text, at_once(text, Elsewhere) == [("tab", "A song - YouTube")], at_once(text, Elsewhere))
    check("  and there is a little time for the rest", words.trails(text) and not reflex.shaped(text), text)
check("Search by itself is no half sentence", not words.trails("Search.") and not words.trails("Click on search"))
check("a place that begins with Google is no search", at_once("Google Maps") == [("go", reflex.HOMES["google maps"])], at_once("Google Maps"))
for text, what in {"search for lofi hip hop": "lofi hip hop", "search YouTube for lofi": "lofi", "search up lofi": "lofi", "search lofi on YouTube": "lofi", "google best pizza in miami": "best pizza in miami", "look for youtube": "youtube", "search for up the hill": "up the hill", "search for this is america": "this is america"}.items():
    got = at_once(text); check("a real search is still one: " + text, got[0] and got[0][0] in ("search", "site") and got[0][1].endswith("results for " + what), got)
for text in ("search my files for the lease", "Search my computer for the lease.", "search all my files for lease", "search through my downloads for the invoice", "search the code for todo", "search our chat for the address", "search downloads for the invoice",
             "look for my tax return", "look for my lease in my documents", "search for the photo from Rome in my pictures", "search for a file called lease", "search for emails from Ana", "search for my favorite band", "search my name"):
    check("his own things are not put into the search box of a website: " + text, at_once(text) == [None], at_once(text))
import tongue
for code, text, want in (("de", "Such nach meinem Mietvertrag", None), ("de", "Suche nach einer Datei namens Mietvertrag", None), ("de", "Suche nach Flügen nach Oslo", "results for flügen nach oslo"), ("es", "Busca en mis archivos el contrato", None),
                         ("es", "Busca en internet un fontanero", "google results for un fontanero"), ("fr", "Cherche des vols pour Oslo", "results for des vols pour oslo"), ("it", "Cerca voli per Oslo", "results for voli per oslo")):
    tongue.use(code); got = reflex.find(tongue.en(text), Page(), desktop=Desktop()); check("and in the other languages: " + text, (got and got.name) == want, got)
tongue.use("en")
class Has(Desktop):
    def has(s, name): return name == "discord"
check("nor is what he wants looked up in a program he has", reflex.find("search discord for the address", Page(), desktop=Has()) is None and reflex.find("search gifts for dad", Page(), desktop=Has()).name == "results for gifts for dad")
for text, what in {"search the web for lease": "lease", "search the internet for lease law": "lease law"}.items():
    got = at_once(text); check("the web is the web, and not this site: " + text, got == [("site", "google results for " + what)], got)
for text in ("search the best recipe for lasagna", "search for jobs in computer science", "search for videos of cats", "search for documents about the moon landing", "search for a way to clean the drive", "search windows for sale", "search table for two", "search my heart will go on"):
    got = at_once(text); check("and all else is searched where he is: " + text, got[0] and got[0][0] == "search", got)
class Wiki(Page):
    tabs = [tab(20, "Cat - Wikipedia", True), tab(22, "Home / X")]; url = "https://en.wikipedia.org/wiki/Cat"
for page_, name in ((Page, "YouTube"), (Wiki, "Wikipedia")):
    got = at_once("Look up Alan Turing.", page_); check("look up searches on " + name, got[0] and got[0] == ("search", "results for alan turing"), got)
for text in ("Look up Alan Turing.", "look up what a tide is"): check("elsewhere it can be a question: " + text, at_once(text, Elsewhere) == [None], at_once(text, Elsewhere))
class Results(Page):
    tabs = [tab(20, "Wikipedia - Google Search", True), tab(22, "YouTube tips")]; url = "https://www.google.com/search?q=wikipedia"
class Fan(Results):
    tabs = [tab(20, "How I left YouTube", True), tab(22, "Home / X")]; url = "https://youtube.com.example.org/a"
for page_ in (Results, Fan): check("a tab that only has the word in its name is not that site: " + page_.tabs[0]["label"], at_once("Look up Alan Turing.", page_) == [None], at_once("Look up Alan Turing.", page_))
class Low(Wiki): body = [row(2, "Hyperlink", "Purring", "https://en.wikipedia.org/wiki/Purr")]
got = reflex.find("Look up Alan Turing.", Low(), desktop=Desktop()); check("far down an article, where its search box is out of sight", got and got.kind == "search" and got.value == (None, "alan turing", "https://en.wikipedia.org/w/index.php?search=alan+turing"), got)
class Boxed(Wiki): body = [row(1, "Edit", "Search Wikipedia"), row(2, "Hyperlink", "Purring", "https://en.wikipedia.org/wiki/Purr")]
for text in ("Look up Alan Turing on Wikipedia.", "search for Alan Turing on Wikipedia", "Search Alan Turing in Wikipedia"):
    for page_ in (Low, Boxed): got = reflex.find(text, page_(), desktop=Desktop()); check("on Wikipedia already, so it is searched there and only for the name: " + text, got and got.kind == "search" and got.value == (None, "alan turing", "https://en.wikipedia.org/w/index.php?search=alan+turing"), got)
    check("anywhere else the model goes there first: " + text, at_once(text, Elsewhere) == [None], at_once(text, Elsewhere))
class Unread(Wiki):                             # which page it is, is only known once it has been read
    def __init__(s): s.url = "https://x.com/home"
    def look(s): s.url = Wiki.url; return s.body
p = Unread(); got = reflex.find("search for Alan Turing on Wikipedia", p, p.look, Desktop()); check("the page is read before its address is believed", got and got.value and got.value[2] == "https://en.wikipedia.org/w/index.php?search=alan+turing", got)
for text in ("Scroll to the comments.", "scroll down so I can see the comments", "Show me the comments", "go down to the comment section"): check("the comments of a video: " + text, at_once(text) == [("down to", "Comments")], at_once(text))
check("elsewhere the model looks for them", at_once("Scroll to the comments.", Elsewhere) == [None], at_once("Scroll to the comments.", Elsewhere))
class Hub(Wiki): url, tabs, body = "https://fr.wikipedia.org/wiki/GitHub", [tab(1, "GitHub \u2014 Wikip\u00e9dia", True)], [row(2, "Hyperlink", "Git", "https://fr.wikipedia.org/wiki/Git")]
for text in ("Look up Alan Turing.", "search for Alan Turing"): got = reflex.find(text, Hub(), desktop=Desktop()); check("an article about GitHub is not GitHub: " + text, got and got.kind == "search" and got.value == (None, "alan turing", "https://fr.wikipedia.org/w/index.php?search=alan+turing"), got)
for name, part in (("1,204 Comments", True), ("Comments", True), ("22,284 comments ", True), ("1.2K Comments", True), ("Comments are turned off. Learn more", True), ("Reading Your Comments", False), ("Comments that made us laugh", False), ("7 comments that changed chess", False)): check(f"is that the heading of the comments? {name}", bool(reflex.SECTION.fullmatch(name)) == part)
class Tags(Page):
    body = [row(1, "Hyperlink", "C++", "https://a.example/cpp"), row(2, "Hyperlink", "C", "https://a.example/c"), row(3, "Hyperlink", "C#", "https://a.example/cs"), row(4, "Button", "Notepad++ (free)")]
for text, name in (("Click C++.", "C++"), ("click on C plus plus", "C++"), ("click Notepad++", "Notepad++ (free)")): check("names with a plus on a page: " + text, at_once(text, Tags) == [("click", name)], at_once(text, Tags))
for text in ("look up what a tide is", "look it up"): check("no search on YouTube: " + text, at_once(text) == [None], at_once(text))
for text in ("Skip.", "skip it", "Skip this", "skip that one"): check("on a video an advert goes first: " + text, at_once(text) == [("pc", "skipped")], at_once(text))
check("skip the ad", at_once("Skip the ad.") == [("pc", "skipped the ad")], at_once("Skip the ad."))
for text in ("skip this video", "next video"): check("the next video, advert or not: " + text, at_once(text) == [("pc", "next")], at_once(text))
for text in ("Skip.", "skip this"): check("anywhere else the next song: " + text, at_once(text, Elsewhere) == [("pc", "next")], at_once(text, Elsewhere))
for text in ("go to you", "Thanks. Can you go to You", "go to up", "open it", "switch to that", "go to look"):
    check("no tab for a common word: " + text, at_once(text, d=None)[0] is None, at_once(text))
check("a tab by its real name", at_once("go to the Things to look up tab") == [("tab", "Things to look up")], at_once("go to the Things to look up tab"))
for text in ("go to You", "go to Red", "open Git", "open Disc", "click on Notif", "get rid of that", "close this"): check("may go on: " + text, reflex.half(text))
for text in ("go to YouTube", "go home", "scroll down", "pause the video", "open Discord", "mute", "go back", "refresh the page", "click on settings", "do that for me"): check("is all of it: " + text, not reflex.half(text))
for text in ("scroll", "scroll down to the", "scroll the", "scroll down just", "pause the", "put it on", "refresh the", "give it a", "go down a", "stop the", "scroll a"):
    check("half of it is not taken for more: " + text, text == "scroll" or not reflex.shaped(text), reflex.plain(text))


# ---- loose words ---------------------------------------------------------------------------
UP = drawing("ring")
LOOSE = {
    ("scroll", "down"): ["You can scroll down a bit more now", "scroll it down for me a tiny bit", "just scroll a little bit further down please", "Could you maybe scroll the page down some more?", "scroll down one more time", "go down a tad", "move the page down a little",
                         "would you mind scrolling down a bit", "scroll me down a page", "a little further down please", "yo scroll down some more real quick"],
    ("scroll", "up"): ["scroll it back up a bit", "you can go back up a little", "bring me back up a bit", "Can you scroll this page up just a little?", "scroll up again for me would you"],
    ("scroll", "top"): ["scroll all the way back up", "just scroll all the way up to the top please"], ("scroll", "bottom"): ["scroll all the way down", "Okay, scroll down to the very end of the page"],
    ("draw", "undo"): ["you can take that off my screen now", "just get rid of that please", "alright take it down", "you can hide that now thanks", "make that go away", "get that off my screen", "could you wipe that off the screen", "take this off for me"],
    ("draw", "clear"): ["you can get rid of the drawing now", "take all of that off my screen", "please make those drawings disappear", "get rid of the circle you drew", "I'm done with the drawing", "clear all of that away", "you can remove everything you drew"],
    ("pc", "pause"): ["pause that for a second", "can you put the video on pause", "stop the music for me", "hit pause real quick", "just pause whatever's playing", "stop playing that please", "kill the music", "would you mind pausing it for a sec"],
    ("page", "reload"): ["give the page a quick refresh", "can you refresh this thing one more time", "just refresh my page real fast", "hit refresh for me", "reload the whole page again please", "you can reload it now"]}
# ---- and what only sounds like it --------------------------------------------------------------
ALIKE = ["get rid of the second row", "scroll through the reasons why", "scroll down to the reviews", "scroll until you see a cat", "scroll the list on the left", "scroll down and up", "scroll down two pages", "don't scroll down", "why did you scroll down",
         "what happens when I scroll down", "scroll back", "scroll way down", "get rid of the second drawing", "get rid of the ads", "take that down in my notes", "take the trash out", "clear my schedule", "clear the table", "close the account",
         "remove the picture", "remove my drawing", "hide the taskbar", "make that bigger", "take it easy", "take it home", "get that done", "wipe the slate clean", "make it up", "make it out", "clean this up", "take it up", "I'm done with the report", "erase the second paragraph",
         "pause the download", "pause my subscription", "put it on my calendar", "stop the recording", "stop the timer", "cut the video in half", "kill the process", "turn off the video", "stop sharing my screen", "pause and think about it", "keep playing with the numbers",
         "refresh my memory", "give it a try", "give the page a title", "reload the ammo", "press the button", "refresh the data in the table", "move that down", "go up to the third one", "take me up on that", "bring me a coffee", "hit the gym"]
done = [(text, want, at_once(text, d=UP)) for want, texts in LOOSE.items() for text in texts]
for text, want, got in done: check("at once: " + text, got == [want], got)
for text in ALIKE:
    got = at_once(text, d=UP); check("left to the brain: " + text, not any(got), got)
for want, texts in LOOSE.items():
    if want[0] != "draw":
        for text in texts: check("known as finished: " + text, reflex.shaped(text), reflex.plain(text))
print(f"     {sum(got == [want] for _, want, got in done)} of {len(done)} loose ones at once, {sum(any(at_once(x, d=UP)) for x in ALIKE)} of {len(ALIKE)} lookalikes")

# ---- talk that ends in the name of a button ----------------------------------------------------
class Buttons(Page): body = [row(n, "Button", x) for n, x in enumerate("Like Follow Share Subscribe Save Post Reply Delete Home".split(), 1)]
for text in ("Do you like it?", "do you like", "do you follow", "maybe like", "you should follow", "you can share", "can we post", "you could subscribe", "maybe delete", "like or whatever", "why don't you reply", "feel free to share", "do you close Discord", "do you pause"):
    check("no button for talk: " + text, not any(at_once(text, Buttons)), at_once(text, Buttons))
for text, name in {"follow": "Follow", "can you subscribe": "Subscribe", "please click on follow": "Follow", "go home": "Home"}.items():
    check("an order presses it: " + text, at_once(text, Buttons) == [("click", name)], at_once(text, Buttons))

for text in ("You can look at Chase again", "you should run my morning routine", "maybe remind me", "we can write that down"):
    check("the add-ons get every word: " + text, reflex.plain(text) == " ".join(words.clean(text)), reflex.plain(text))

# ---- a drawing of ours, and something of his -----------------------------------------------------
q = lambda text, d: (d.quick(reflex.plain(text), None) or {})
check("nothing of ours is up: these words are about something else", not any(q(x, drawing()) for x in ("get rid of that", "take it off my screen", "hide that", "close it", "get rid of the arrow", "make it go away", "delete everything")))
check("much later, \"that\" is about something else", not q("hide that", drawing("ring", ago=200)) and q("get rid of the drawing", drawing("ring", ago=200)).get("clear"))
late = drawing("ring", ago=20); late.host.terppilot = Fake(past=Fake(done=[Fake(at=time.time() - 5)]))
check("and so it is when something else was done since", not q("close it", late) and not q("hide that", late) and q("get rid of the drawing", late).get("clear"))
check("the kind of shape has to be one that is up", q("get rid of the arrow", drawing("point")).get("clear") and not q("get rid of the arrow", drawing("ring")) and not q("get rid of the chart", drawing("ring")))
check("a part of a bigger drawing is not all of it", not q("get rid of the arrow", drawing("box", "arrow", "text")) and q("get rid of the writing", drawing("board", "text", "arrow")).get("clear"))
check("a circle goes and the diagram stays: not decided here", not q("hide the arrow", drawing("ring", "arrow", batches=2)))
d = UP; d.host.terppilot = None; t = time.perf_counter(); [at_once(x, d=d) for x in ALIKE]; ms = 1000 * (time.perf_counter() - t) / len(ALIKE)
check("deciding takes next to nothing", ms < 5, ms); print(f"     {ms:.2f} ms for one sentence")

# ---- what a yes was for ----------------------------------------------------------------------
me = pilot.TerpPilot(None, None, lambda *a: False)
for called, says in {"the blue one at the bottom right": "Send", "the big round one": "Delete account", "the first of the three": "Buy now", "the green box": "Place order", "the one under the text": "Post", "the left one": "Publish", "the last one": "Remove all",
                     "the small one with the arrow": "Send to all", "the middle one": "Pay $40", "the grey one": "Uninstall"}.items():
    row = dict(id=3, role="Text", label=says, value=None, seen=True, box=(0, 0, 9, 9)); view = Fake(at=dict(window_id=0), app="x.exe", rows={3: row}, painted={3: row}, labels=[], title="")
    check(f"asked about {says}, whatever the brain calls it", me.risk(dict(do="point", target=called, id=3), view), called)
for before, now, alone, same in [("Theo", "Theo", False, True), ("Theo", "Priya", False, False), ("Theo", "Theo\nMaya", False, False), ("Theo\n5 min ago\n12 likes", "Theo\n6 min ago\n13 likes", False, True), ("Bill\n$12", "Bill\n$1,200", True, False), ("To Ada", "To Ada\nDraft saved", True, True),
                                 ("To Ada", "To everyone", True, False), ("", "Theo", False, False), ("Lamp x3", "Lamp x30", False, False), ("Room at 9:00", "Room at 10:00", False, False), ("Mail\n9:59", "Mail\n10:00", False, True), ("Clip\n1:02 / 3:45", "Clip\n1:03 / 3:45", False, True), ("Delete it?\nCloses in 9 seconds", "Delete it?\nCloses in 8 seconds", True, True),
                                 ("Home\nLive viewers\n19823", "Home\nLive viewers\n19870", True, True), ("Watching now: 9", "Watching now: 10", False, True), ("Views: 1,000", "Views: 10,000", True, False), ("Unread\n5", "Unread\n12", True, False), ("Theo online\n3", "Theo online\n4", True, False), ("Live viewers\n12\nTheo", "Live viewers\n13\nPriya", True, False), ("Quantity\n3", "Quantity\n4", True, False), ("Viewers\n$12", "Viewers\n$1,200", True, False)]:
    check(f"beside it was {before!r}, now {now!r}: {'the same' if same else 'something else'}", effects.same_place(before, now, alone) == same)


check("other words in the place of some are a swap, and what only came or was saved is not", effects.swapped("To: Priya\nNew mail", "To: Theo\nNew mail") and not effects.swapped("New mail", "Draft saved") and not effects.swapped("To: Priya", "To: Priya\n3 files"))


def native(rows, title="Orders", labels=("Total 3",)): return Fake(rows={i: dict(enabled=True, selected=False, value=None, **r) for i, r in enumerate(rows)}, title=title, labels=list(labels))
base = [dict(role="Edit", label="To"), dict(role="List", label="Orders"), dict(role="ListItem", label="Ada", parent_index=1), dict(role="Button", label="Delete")]
more = lambda rows, **k: pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(native(rows, **k)))
check("a normal window: a new line in the list is no reason to forget his yes", more(base[:3] + [dict(role="ListItem", label="Theo", parent_index=1)] + base[3:]))
check("a list that fills up is another list", not more(base[:3] + [dict(role="ListItem", label=x, parent_index=1) for x in ("Theo", "Maya", "Ana", "Zoe")] + base[3:]) and not pilot.only_more(pilot.as_it_was(native(base[:2])), pilot.as_it_was(native(base[:3]))))
check("but a line that is gone, other words, another title, one that is selected or a filled box are", not any((more(base[:2] + base[3:]), more(base, labels=["Total 4"]), more(base, title="Mail"), more(base[:3] + [dict(role="Button", label="OK")] + base[3:]),
      pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(Fake(rows={**native(base).rows, 9: dict(role="ListItem", label="Theo", parent_index=1, selected=True, enabled=True, value=None)}, title="Orders", labels=["Total 3"]))),
      pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(Fake(rows={**native(base).rows, 0: dict(role="Edit", label="To", value="Bob", selected=False, enabled=True)}, title="Orders", labels=["Total 3"]))))))
print(f"{good}/{good + bad}", flush=True); sys.exit(bool(bad))
