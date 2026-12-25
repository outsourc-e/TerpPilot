"""Orders that take something back, come in a list, or are not for now, and searches with a second thought in them. The phrases are from played users, not from real ones. No window, no model, no sound.

    python lab/users_route_test.py
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import reflex


def row(i, role, label, value=None): return dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None)
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")


class Page:
    """A video on YouTube, with three tabs open."""
    at, url = dict(window_id=1), "https://www.youtube.com/watch?v=abcdefg"
    tabs = [tab(20, "Home / X"), tab(21, "A song - YouTube", True), tab(22, "Hacker News")]
    body = [row(1, "Hyperlink", "Home"), row(2, "Hyperlink", "Explore"), row(3, "Edit", "Search"), row(4, "Button", "Share"), row(5, "Button", "Christian"), row(6, "Button", "Contracts"), row(7, "Button", "Direct Messages"), row(8, "Button", "Stationery")]
    def tap(self): pass


class Desktop:
    seen = {}
    def has(self, name): return name in ("discord", "calculator", "spotify", "notepad", "word", "excel", "steam")
    def running(self, name): return dict(window_id=77, id=77) if name == "calculator" else None
    def elsewhere(self, pick, here=None): return None


def does(text):
    """What is done at once, one after the other, up to the first thing that is for the model."""
    out = []
    for p in reflex.parts(reflex.gist(text)):
        r = reflex.find(p, Page(), desktop=Desktop())
        if not r:
            return out + ["model"]
        out.append(f"{r.kind} {r.name}")
    return out


MODEL = [
    # the second verb is no new start: it is the opposite, or a condition, or one more thing
    "close Notepad, don't close the calculator", "Close Discord. Don't close the calculator.", "Close Notepad. Do not close the calculator.", "close Steam, please don't close the calculator", "Close Discord, never close the calculator.",
    "open Spotify don't open Discord", "turn it down, don't turn it up", "go back don't go home", "click Explore instead of click Home", "open Discord before you open Spotify", "open Word when I open Excel", "open Discord or open Spotify",
    "Open Word, open Excel, open Spotify", "open Discord open Spotify", "Close Discord, close Spotify, close the calculator.", "Open Word, open Excel and open Spotify", "click Home click Explore",
    "can you open Discord, can you close the calculator", "Can you save this, can you close the calculator", "could you mute it, could you open Spotify",
    # taken back further on
    "close the calculator and open Discord, wait no, don't close the calculator", "Close this tab and go to Hacker News, no wait, don't close the tab", "mute it and open Discord, actually don't mute it",
    "turn the volume to eighty and open Spotify, no make that twenty", "open Discord and open Spotify, scratch that, just Spotify", "close this tab and open Spotify actually no don't do any of that",
    "close the tab and open Discord, never mind, keep the tab", "search for cats, no, dogs, and open the first one",
    # all of it is for later
    "open Netflix and turn the volume to 40 when I say movie night", "mute it and close this tab every night at eleven", "open Discord and turn the volume to 30 whenever I say stream mode", "open Netflix and turn the volume to 40, call that movie night",
    # what stands in front is no chatter
    "Don't do it yet. Close the calculator.", "Don't do anything yet. Close this tab.", "Wait until I say go. Close the calculator.", "Hold off for a second. Close this tab.", "Not yet. Close the calculator.", "Under no circumstances. Close the calculator.",
    "If my mom calls. Close the calculator.", "In ten minutes. Turn the volume to fifty.", "When I'm done eating. Close the calculator.", "At six o'clock. Turn the volume to fifty.", "Until I come back. Mute it.",
    "And then my boss goes. Close the calculator.", "He was like. Open Discord.", "For example. Close the calculator.", "I didn't say. Close the calculator.",
    "no full screen", "no full screen please", "okay no full screen", "no scrolling", "no mute", "no alarm tomorrow at 7", "no timer for ten minutes",
    # searches
    "search for cats, I mean dogs", "Search for Bitcoin, no, Ethereum.", "Search for Bitcoin. No wait, Ethereum.", "search for cats, scratch that, dogs", "search for cats, never mind", "google best pizza in Miami no wait Tampa", "Search YouTube for dinosaurs. No, sharks.",
    "Search for a used thinkpad on eBay.", "search eBay for a used thinkpad", "search Wikipedia for Alan Turing", "Search my downloads for the invoice.", "search the logs for timeout", "search online for tailwind templates",
    "Google the error on my screen.", "google this error message", "google the error I just got", "google the selected text", "google my clipboard", "Search for Bitcoin in a new tab.", "google sol price in another tab", "search in a new tab for figma plugins",
    "Search for the field trip form and print it", "search youtube for lofi and turn down the volume", "search for solana and close this tab", "search for sol, then close the youtube tab",
    # another name, not another spelling
    "Click Christina", "Open Contacts"]
AT_ONCE = {
    "go to the, um, go to the Hacker News tab": ["tab Hacker News"], "open Spotify, no, open Discord": ["app discord"], "open Spotify, I mean open Discord": ["app discord"], "click Home, sorry, click Explore": ["click Explore"], "open Disc, open Discord": ["app discord"],
    "like, uh, um, scroll, scroll down a bit": ["scroll scrolled down"], "scroll down scroll down": ["scroll scrolled down"], "search for the, um, search for rainy piano": ["search results for rainy piano"], "can you open the, can you open Discord": ["app discord"], "can you, uh, can you scroll down": ["scroll scrolled down"],
    "Could you open Discord? Could you open Spotify?": ["app discord", "app spotify"], "Open Word. Open Excel. Open Spotify.": ["app word", "app excel", "app spotify"], "Close the calculator and open Discord": ["close calculator", "app discord"],
    "open notepad and type \"no wait\"": ["app notepad", "model"], "Open Hacker News and tell me the top story": ["tab Hacker News", "model"], "open Discord and tell me when Sam writes": ["app discord", "model"], "open Discord and tell me if I have messages": ["app discord", "model"],
    "mute the video and unmute it in five minutes": ["pc mute", "model"], "open Discord and turn it down a bit": ["app discord", "pc quieter"],
    "Don't worry. Close the calculator.": ["close calculator"], "My ears hurt. Turn it down.": ["pc quieter"], "Before I forget. Set a timer for ten minutes.": ["timer 10 minutes"], "When you get a chance. Open Discord.": ["app discord"], "If you don't mind. Turn it down.": ["pc quieter"],
    "By the way. Open Discord.": ["app discord"], "While we're at it. Open Discord.": ["app discord"], "Okay he's asleep. Turn the volume to ten.": ["pc volume 10"], "My kid keeps yelling at it. Open Discord.": ["app discord"],
    "launch Discord": ["app discord"], "Open You Tube": ["tab A song - YouTube"], "Open Discord please dear": ["app discord"], "Set a timer for ten minutes for the tea please dear": ["timer 10 minutes, for tea"], "No, full screen.": ["full full screen"], "no, pause it": ["pc pause"], "no louder": ["pc louder"], "no, the home button": ["click Home"], "exit full screen": ["unfull normal size"],
    "Close this tab. Close this tab.": ["pc close tab"], "Next song. Next song.": ["pc next"] * 2, "Louder. Louder.": ["pc louder"] * 2,
    "Search for lofi hip hop. Thank you for watching.": ["search results for lofi hip hop"], "Search for lofi hip hop. Bye.": ["search results for lofi hip hop"], "Pause. Thank you for watching.": ["pc pause"], "Search for thank you for watching.": ["search results for thank you for watching"],
    "Search for the um the dinosaur song": ["search results for the dinosaur song"], "Direct massages.": ["click Direct Messages"], "Stationary": ["click Stationery"], "Christian": ["click Christian"]}
for x in ("show and tell", "plug and play drivers", "point and click games", "no country for old men", "No Doubt", "love actually trailer", "sorry by justin bieber", "never mind by nirvana", "wait wait don't tell me podcast", "Actually Romantic", "i mean it lyrics", "salt and pepper",
          "copy and paste in vim", "the web summit", "cats or dogs", "new tab page extension", "this is america", "the error function"):
    AT_ONCE["Search for " + x] = ["search results for " + x.lower()]
AT_ONCE |= {"Search the web for free icon packs.": ["site google results for free icon packs"], "search Amazon for a used thinkpad": ["site amazon results for a used thinkpad"], "search for lofi and play the first one": ["search results for lofi", "model"]}

bad = [(t, got, "should be for the model") for t in MODEL if (got := does(t)) != ["model"]] + [(t, got, "should be", want) for t, want in AT_ONCE.items() if (got := does(t)) != want]
for b in bad:
    print("WRONG", *b)
print(f"{len(MODEL) + len(AT_ONCE) - len(bad)} of {len(MODEL) + len(AT_ONCE)}")
sys.exit(bool(bad))
