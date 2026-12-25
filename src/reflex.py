"""Short commands about what is on the screen, done at once and without a model.

"Go home" on X means the Home button in front of the user, not a new tab. The words are matched against the controls
that are visible right now. Anything longer, unclear or risky gives nothing here, and the brain takes it as before.
"""
import difflib
import re
from collections import namedtuple
from urllib.parse import quote_plus, urlsplit

import effects
import monitors
import tongue
import words

# kind: click (a row), tab (a row), page (back...), scroll, pc, app (a name), go (an address), far tab (window, tab), app on (a name, a screen),
#       move (a name or nothing, a screen), site (a tab or nothing, an address, or window and tab elsewhere), search (the search box, the words, an address), full, unfull,
#       list (a name further up or down in a list of this app), close (a window), close tab (a tab), erase, item (a link among results), roll (which way, how fast: scrolls by itself until he says stop), pace (faster or slower)
Reflex = namedtuple("Reflex", "kind value name")

START = re.compile(r"^(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|just|also|here|man|bro|dude|actually|uh|um|uhm|er|hmm|oh|well|"
                   r"thanks|thank you|gotcha|got it|sorry|my bad|like(?= (?:can|could|just|uh|um|go|open|close|click|play|search|scroll|refresh|reload|pause|start|keep|turn|show)\b)|"
                   r"no(?! cookies?\b)|yeah|yep|yes|can you|could you|would you|will you|i want you to|i need you to|i want to|let's|lets|go ahead and|try to|try and) )+")
END = re.compile(r"(?: (?:it's a (?:web ?)?site|the (?:web ?)?site|please|(?<=please )(?:my )?dear|(?<=thank you )dear|too|as well|for me|now|right now|real quick|quickly|thanks|thank you|bro|man|dude|terp ?pilot|terp|on (?:the|this|that) (?:page|screen|site|website)|"
                 r"if you (?:can|could|don't mind|would)|if possible|(?:thank you|thanks) (?:so much|a lot)|(?:can|could|will|would) you|real fast|mate|buddy|"
                 r"(?:in|on) (?:the|my|that) (?:\w+ )?tab|(?:it's|its|that's|thats) (?:already )?open|there(?:'s| is) already (?:a|one) (?:tab )?open|there(?:'s| is) already a tab(?: open)?|(?:in|on|from|using|with) (?:google )?chrome|(?:in|on|from|using) (?:the|my) browser|on here|right there|over there|there|up there))+$")
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                      "seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SONG = r"(?: (?:it|this|that|the (?:music|song|video|track|stream|podcast|movie|show)|my music|music|(?:this|that) (?:song|video|stream)))?"
VERB = r"(?:open|go|close|click|play|search|scroll|switch|turn|pause|show|move|drag|put|bring|refresh|reload)"
AGAIN = re.compile(rf"({VERB})\b(?: (?!and\b|then\b|but\b)[\w']+){{0,3}}? (?=\1\b(?!(?<=search) (?:bar|box|field)\b))")        # "go to the, um, go to the YouTube tab": he started over. "Search Marlo in the search bar" is no new start
ASKED = re.compile(r"^(?:(?!\b(?:and|then|but)\b).)*?\b(?:can|could|would|will) you\b(?P<first>.*?)(?<!\band )(?<!\bthen )\b(?=(?:can|could|would|will) you\b(?P<next>.*))")
FIXED = [(re.compile(p), kind, value) for p, kind, value in (
    (r"(?:go |take me |navigate )?back(?: (?:a|one) page| to the (?:last|previous) page)?", "page", "back"),
    (r"(?:go |take me |navigate )?forward(?: (?:a|one) page)?", "page", "forward"),
    (r"(?:refresh|reload)(?: (?:it|this|that|the page|this page|the tab|this tab))?", "page", "reload"),
    (r"(?:scroll|keep scrolling|page|go)(?: down| further down)(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?|scroll", "scroll", "down"),
    (r"(?:scroll|page|go)(?: back)? up(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?", "scroll", "up"),
    (r"(?:scroll |go )?(?:all the way |back )?(?:up )?to the (?:very )?top(?: of (?:the|this) page)?", "scroll", "top"),
    (r"(?:scroll |go )?(?:all the way )?(?:down )?to the (?:very )?bottom(?: of (?:the|this) page)?", "scroll", "bottom"),
    (r"(?:next|skip)(?: (?:to the )?(?:next )?(?:song|track))|skip(?: this| this one| that)?", "pc", "next"),
    (r"(?:previous|last) (?:song|track)|go back a (?:song|track)", "pc", "previous"),
    (r"pause" + SONG, "pc", "pause"), (r"(?:resume|unpause)" + SONG, "pc", "play"),
    (r"mute(?: (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music)))?", "pc", "mute"), (r"unmute(?: (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music)))?", "pc", "unmute"),
    (r"(?:turn (?:it|that|this|(?:the |my )?(?:(?:pc|computer|system) )?(?:volume|music|sound|video)) up|turn up(?: the (?:volume|music|sound))|volume up|louder)(?: (?:a (?:little|bit)|a little bit|some more|more))?", "pc", "louder"),
    (r"(?:turn (?:it|that|this|(?:the |my )?(?:(?:pc|computer|system) )?(?:volume|music|sound|video)) down|turn down(?: the (?:volume|music|sound))|volume down|quieter)(?: (?:a (?:little|bit)|a little bit|some more|more))?", "pc", "quieter"),
    (r"(?:minimize|minimise)(?: (?:it|this|that|the window|this window))?", "pc", "minimize"),
    (r"(?:maximize|maximise|full ?size)(?: (?:it|this|that|the window|this window))?", "pc", "maximize"),
    (r"(?:erase|clear|delete|remove|scratch|undo)(?: all)?(?: of)? (?:it|that|this|the text|that text|what (?:you|i)(?: just)? (?:wrote|typed|said)|everything)", "erase", None),
    (r"(?:(?:make|put|get) (?:it|this|that|the video) (?:in |on |into |to )?|go )?full ?screen(?: (?:it|this|that|mode|the (?:video|window|stream)))?", "full", None),
    (r"(?:exit|leave|get out of|end|close)(?: the)? full ?screen(?: mode)?|un ?full ?screen(?: (?:it|this|that))?", "unfull", None),
    (r"close (?:this|that|the) tab", "pc", "close tab"),
    (r"(?:go to (?:the )?|switch to (?:the )?|the )?next tab", "next tab", 1), (r"(?:go to (?:the )?|switch to (?:the )?|the )?(?:previous|last) tab", "next tab", -1))]
WHOSE = r"(?:(?:whole |entire )?(?:pc|computer|system|windows|laptop|master)(?:'s|s)? )"
LEVEL = re.compile(rf"(?:(?:set|turn|put) )?(?:the |my )?{WHOSE}?(?:volume|sound) (?:up |down |back )?(?:to |at |but |too )?([a-z0-9 ]+?)(?: percent)?|"
                   r"turn (?:it|that|this|the (?:volume|sound|music|video|song|stream)) (?:up |down |back )?(?:to |at )([a-z0-9 ]+?)(?: percent)?")
MUCH = r"((?:[a-z]+|\d+)(?:[ -](?!more\b|seconds?\b|secs?\b|minutes?\b|mins?\b)[a-z]+)?|a|half a)(?: more)? (seconds?|secs?|minutes?|mins?)"
FILM = r"(?: (?:the|this|that) (?:video|song|clip|movie|one)| it| this| that)?"
SEEK = re.compile(rf"(skip|go|jump|move|seek|fast forward|forward|rewind)(?: me)?{FILM}(?: (ahead|forwards?|back|backwards?))?{FILM}(?: (?:by|about|like|another|for))* {MUCH}(?: (ahead|forwards?|back|backwards?|in))?{FILM}")
BIT = re.compile(rf"(skip|jump|fast forward|rewind)(?: (ahead|forwards?))?{FILM}(?: (?:a (?:little|bit)|a little bit))?")
SEEK_TO = re.compile(r"(?:skip|go|jump|take me|move|seek|fast forward|rewind)(?: (?:the video|it|this|that))?(?: (?:ahead|forward|back))? to (?:the )?(\d{1,2}(?:[: ]\d\d){1,2}|\d{1,3} (?:minutes?|mins?)(?: mark)?)")
OVER_AGAIN = re.compile(rf"(?:start|play|run)(?: (?:the|this|that) (?:video|song|clip)| it| this| that)? (?:over|again from the (?:start|beginning|top)|from the (?:very )?(?:start|beginning|top))|restart (?:(?:the|this|that) (?:video|song|clip)|it|this|that)|"
                        r"(?:go |take me |skip |rewind )?(?:it )?(?:back )?to the (?:start|beginning)(?: of (?:the|this) (?:video|song|clip))?")
PLAY_IT = re.compile(r"(?:play|start|continue)(?: (?:it|this|that|the (?:video|song|clip)))?(?: again)?|(?:press|hit) play")
NEXT_ONE = re.compile(r"(?:(?:play|go to|skip to|put on) )?(?:the )?next (?:video|one|song)|skip(?: (?:this|that|the))?(?: (?:video|one|song))?|skip it")
SKIP_IT = re.compile(r"skip(?: (?:it|this|that|this one|that one))?|skip(?: (?:the|this|that|these|those))? (?P<ad>(?:ad|advert|advertisement|commercial)s?)")        # while an advert runs, "skip" means that and not the video
ALL_SOUND = re.compile(r"\b(?:pc|computer|system|windows|laptop|master)\b")       # the PC's own volume, not that of the video in front
# "Can you continue scrolling, like continuously, until I say stop?"
ROLL = re.compile(r"^(?=(?:scroll|keep|continue|start|begin|auto ?scroll|slowly|automatically|continuously|go)\b)(?=.*\b(?:auto ?)?scroll(?:ing)?\b)"
                  r"(?=.*(?:\b(?:keep|continue|start|begin|auto|autoscroll|automatically|continuous|continuously|constantly|slowly|smoothly|non ?stop|forever)\b|\buntil (?:i|you hear)\b|\b(?:by itself|on (?:its|your) own)\b)).+$")
# "Doom scroll for me", "scroll through my feed": the same. "Doom scroll Twitter" names a site as well.
FEED = re.compile(r"(?:(?:start|begin|go|keep|continue|do|some|a bit of|let's|lets|on) )*(?:doom ?scroll(?:ing)?|scroll(?:ing)? (?:all the way )?(?:through|along)(?= (?:my|the|this|that|it|here)\b))"
                  r"(?: (?:slowly|fast|quickly|down|up))?(?: (?:(?:through|down|on|in|along) )?(?:(?:my|the|this|that) )?(?P<where>[a-z0-9 .]+?))??"
                  r"(?: (?:for me|for (?:a|me a) (?:bit|while|little|little bit|minute)|a bit|a while|until (?:i|you hear)\b.*|by itself|on your own|slowly|please))*")
HERE = {"feed", "page", "timeline", "home feed", "homepage", "home page", "here", "it", "this", "that", "site", "website", "tab", "list", "whole page", "whole thing", "comments", "replies", "results"}
PACE = re.compile(r"(?:(?:go|scroll|make it(?: go)?|keep going) )?(?:a (?:little|bit|little bit) |much |way |even )?(faster|slower|quicker)(?: (?:a (?:little|bit)|a little bit))?|(speed|slow)(?: (?:it|this|that))? (?:up|down)(?: (?:a (?:little|bit)|a little bit))?|slow it down")
AIM = re.compile(r"(?:(click|press|tap|hit|push)(?: on)?|(?:go|take me|bring me|get me|get)(?: back)?(?: over)? (?:to|on)|(?:go)|open(?: up)?|launch|show(?: me)?|switch(?: back| over)? to|check|pull up|bring up|select) "
                 r"(?:(?:the|my|that|this|a) )?(.+)")
SCREEN = rf"(?!(?:the |my |your )?(?!left|right|main|primary|first|other|second |next)\w+ one$)({monitors.NAME})"        # "drag this to the top one", "the third one": that can be a row or a column, so it takes the word screen
OPEN_ON = re.compile(rf"(?:open(?: up)?|launch|start|show(?: me)?|pull up|bring up) (?:the |my )?(.+?) (?:up )?(?:on|to|onto|over on) {SCREEN}")
MOVE = re.compile(rf"(?:move|drag|put|bring|throw|slide|send|pull|get) (?:the |my )?(.+?)(?: window)?(?: back)?(?: over)? (?:to|on|onto) {SCREEN}")
OVER = re.compile(r"(?:move|drag|bring|slide|pull) (?:the |my )?(.+?)(?: window)? over(?: here)?")
IT = {"it", "this", "that", "this window", "that window", "window", "this one", "that one"}
CLOSE = re.compile(r"(?:close|quit|exit)(?: out of)? (?:the |my |this |that )?(.+?)(?: (?:app|window|program))?")
FIRSTS = {"first": 0, "1st": 0, "top": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "fifth": 4}
THING = r"one|video|result|post|tweet|link|stream|song|track|thread|clip|short"
PICK = re.compile(rf"(?:play|open(?: up)?|click(?: on)?|watch|select|pick|choose|put on|start|show me|go to) (?:the |that )?({'|'.join(FIRSTS)})(?: (?:{THING}))?|(?:the )?({'|'.join(FIRSTS)}) (?:{THING})")
# On these sites a result is a link of this form. Anywhere else, which one is "the first" is for the model to say.
ITEMS = [(re.compile(r"//(?:www\.|m\.)?youtube\.com"), re.compile(r"youtube\.com/(?:watch\?v=|shorts/)([\w-]{6,})")), (re.compile(r"//(?:x|twitter)\.com"), re.compile(r"/status/(\d+)$")),
         (re.compile(r"//(?:www\.)?reddit\.com"), re.compile(r"/comments/(\w+)"))]
# "Search for cats, I mean dogs", "Bitcoin, no, Ethereum", "close the tab and open Discord, wait no, don't close it". With a mark in front of it one such word is enough; without one it can be a title: "No Doubt", "Actually Romantic"
TAKEN = re.compile(r"(?:[,;.!?\u2026\u2013\u2014]|\s-)[\s.\"\u201d]*(?:(?:uh|um|uhm|er|oh|ah|and|but|or|well|okay|ok|hmm)\b[\s,.]*)*(?:(?:no|nope|nah)\b(?! (?:rush|hurry|worries|problem))|wait\b|actually\b|i mean\b(?! it\b)|i meant\b|sorry\b|scratch that\b|never ?mind\b|not\b|"
                   r"forget (?:it|that|about)\b|don['\u2019]?t\b(?! worry)|do not\b|make (?:that|it) (?:an? )?\w+\W*$|or rather\b|rather\b|instead\b)|"
                   r"\b(?:no,? wait|wait,? no|scratch that|i mean(?! it\b)|i meant|actually,? (?:no|don['\u2019]?t|not)|no (?:in|on|for) \w+\W*$|(?<!for )(?<!search )never ?mind\W*$)", re.I)
# "Open Netflix and turn the volume to 40 when I say movie night", "... every night at eleven": what stands at the end is about all of it, so none of it is for now
ALL_LATER = re.compile(r"\b(?:(?:whenever|each time|every ?time) i\b|(?:when|if|once|as soon as) i(?:'m)? (?:say|get|come|leave|start|finish|wake|press|hit|type|call|go|sit|am|done|back|home|ready)\b|(?:every|each) (?:single )?(?:other )?(?:day|night|morning|evening|afternoon|week|weekday|weekend|hour|(?:mon|tues|wednes|thurs|fri|satur|sun)day)s?\b|(?:and )?call (?:that|this|it|all that) (?!off\b|in\b|back\b|up\b)\w+)", re.I)
ENGINES = {"youtube": "https://www.youtube.com/results?search_query=", "twitter": "https://x.com/search?q=", "x": "https://x.com/search?q=", "google": "https://www.google.com/search?q=",
           "reddit": "https://www.reddit.com/search/?q=", "github": "https://github.com/search?q=", "twitch": "https://www.twitch.tv/search?term=", "amazon": "https://www.amazon.com/s?k="}
WHERE = "|".join(ENGINES)
HUNT = re.compile(rf"(?:search|look)(?: up)?(?: (?:on )?({WHERE}))? for (.+?)(?: on ({WHERE}))?|search(?: up)? (?!for\b)(.+?)(?: on ({WHERE}))?|look up (.+?) on ({WHERE})|(google) (.+)")
ODD = re.compile(r"[+#@$%&/\\*=<>]")                # "C++" and "$SOL" do not survive being cut to plain words
HOMEPAGE = re.compile(r"(?:(?:go|take me|bring me|get me)(?: back)?(?: over)? to |open |show me )?(?:the |my )?(?:(?:home ?page|home|main page|front page) (?:of|on|for) (?:the )?([a-z ]+)|([a-z ]+?)(?:'s)? (?:home ?page|main page|front page))")
VERBS = re.compile(rf"^{VERB}\b")
DANGLING = {"should", "could", "would", "can", "will", "if", "and", "but", "or", "because", "when", "while", "we", "i", "you", "they", "he", "she", "was", "is", "are", "be", "not", "don't", "never", "think", "want", "maybe", "about", "than", "then", "so"}
CORRECTS = re.compile(r"^(?:(?:oh|uh|um|no|wait|okay|ok) )*(?:no|wait|actually|i mean|i meant|sorry|never ?mind|not that|instead|rather|don't)\b")
UNFINISHED = {"the", "a", "an", "my", "to", "on", "of", "in", "for", "at", "with", "this", "that", "new", "um", "uh", "like"}     # more is coming
JOINED = re.compile(r"\b(?:and|then|but)\b")
LISTED = re.compile(r"(?:(?:chat|dms?|conversation|messages) with )(.+)|(?!(?:new|group|voice|video|live|private|direct|next|last|first|other|same|this|that) \w+$)(.+) (?:channel|chat|dms?|conversation|playlist)")
THINGS = {"file", "folder", "document", "picture", "photo", "image", "video", "screenshot", "recording", "pdf"}      # "open that file" means one of his, not the File menu; "click file" does mean the menu
NAMED = {"me"}              # words of the names here, see half()
NO_SEARCH = re.compile(r"(?:(?:on|in|up|the|for) )*(?:it|this|that|these|those|him|her|them|one|something|anything|stuff|things?|up|on|here|bar|box|field|web|internet|(?:this|that|these|those) \w+)?(?: (?:up|on|here|else))*")
# "Google the error on my screen": what those words are has to be read first
POINTED = re.compile(r"(?:(?:for|up) )?(?:the|this|that|these|those|my|whatever|what) (?:.*\b(?:(?:on|in|from) (?:my|the|this) (?:screen|clipboard)|(?:i(?:'ve)?|i am|i'm) (?:just )?(?:got|get|getting|see|seeing|copied|selected|highlighted|marked))|(?:\w+ )?(?:error|warning)(?: (?:message|code|text|here))?|clipboard|(?:selected|highlighted|marked|copied) \w+|same (?:thing|one)|.*\b(?:of|on|in) (?:this|that) (?:page|video|tab|window|site|article)|.*\bplaying(?: (?:now|right now))?)")
POINTED_TOO = {"the error", "the warning"}         # with nothing behind it that says which
# "Search for the form and print it": the second half is no part of what is looked for
MORE = re.compile(r" (?:and(?: then)?|then) (?:(?:print|forward|send|save|make|turn|put|set|take|close|mute|pause|copy|download|share|post|email|mail|add|delete|bookmark|skip|show|find|start|stop|minimize|maximize) (?:it|them|that|this|these|those|one|the|a|an|my|me|down|up|to)|(?:mute|unmute|pause|print|minimize|maximize|full ?screen)$)\b")
ELSEWHERE = re.compile(r"(?:in|on) (?:a|an|another|a separate) (?:new |other |separate |different |fresh |second |private |incognito )*(?:tab|window) (?:for )?.+|.+ (?:in|on) (?:a|an|another) (?:new |other |separate |different |fresh |second |private |incognito )*(?:tab|window)")
KINDWORD = re.compile(r" (button|link|icon|page|section|option|menu|feed|timeline|screen)$")
SAME = [{"home", "homepage", "home page"}, {"messages", "dms", "direct messages", "my dms", "chat", "inbox"}, {"notifications", "notifs", "alerts"},
        {"settings", "preferences"}, {"profile", "account", "my profile"}, {"explore", "search and explore"}, {"subs", "subscriptions"}, {"lists", "list"}]
SMALL = {"the", "a", "an", "my", "of", "for", "and", "on", "in", "to", "with", "from", "about", "that"}
MAIL = {"mail", "mails", "email", "emails", "e", "inbox"}       # "e-mail" arrives as two words
FOXES = {"firefox.exe", "zen.exe", "librewolf.exe", "waterfox.exe", "floorp.exe"}           # see gecko.py
BROWSERS = {"chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "opera.exe", "chromium.exe", "arc.exe"} | FOXES
NOISE = {"unread", "new", "items", "item"}
COUNT = re.compile(r"\d+[kmb]?")
PRESSABLE = {"Button", "Hyperlink", "TabItem", "MenuItem", "RadioButton", "SplitButton", "ListItem"}
SITES = {"twitter": r"(?:/|on) X$", "x": r"(?:/|on) X$", "youtube": r"YouTube(?: Music)?$", "gmail": r"Gmail$", "reddit": r"(?:: r/|\breddit\b)", "github": r"\bGitHub\b",
         "discord": r"\bDiscord\b", "hacker news": r"Hacker News$", "chatgpt": r"\bChatGPT\b", "claude": r"\bClaude$", "twitch": r"\bTwitch$", "netflix": r"\bNetflix$", "spotify": r"\bSpotify\b"}

HOMES = {"twitter": "https://x.com/home", "x": "https://x.com/home", "youtube": "https://www.youtube.com/", "gmail": "https://mail.google.com/", "reddit": "https://www.reddit.com/",
         "github": "https://github.com/", "hacker news": "https://news.ycombinator.com/", "chatgpt": "https://chatgpt.com/", "claude": "https://claude.ai/", "twitch": "https://www.twitch.tv/",
         "netflix": "https://www.netflix.com/", "google": "https://www.google.com/", "tiktok": "https://www.tiktok.com/", "instagram": "https://www.instagram.com/"}
# More places people name out loud. An installed app of that name goes first, and so does a tab that is already open.
PLACES = {"excalidraw": "excalidraw.com", "tldraw": "www.tldraw.com", "figma": "www.figma.com", "canva": "www.canva.com", "notion": "www.notion.so", "linear": "linear.app", "vercel": "vercel.com/dashboard",
          "stack overflow": "stackoverflow.com", "wikipedia": "en.wikipedia.org", "amazon": "www.amazon.com", "ebay": "www.ebay.com", "facebook": "www.facebook.com", "linkedin": "www.linkedin.com",
          "pinterest": "www.pinterest.com", "whatsapp": "web.whatsapp.com", "telegram": "web.telegram.org", "discord": "discord.com/channels/@me", "spotify": "open.spotify.com", "soundcloud": "soundcloud.com",
          "kick": "kick.com", "google docs": "docs.google.com/document/", "google sheets": "docs.google.com/spreadsheets/", "google slides": "docs.google.com/presentation/", "google drive": "drive.google.com",
          "google maps": "www.google.com/maps", "google calendar": "calendar.google.com", "google translate": "translate.google.com", "youtube studio": "studio.youtube.com", "youtube music": "music.youtube.com",
          "gemini": "gemini.google.com", "grok": "grok.com", "perplexity": "www.perplexity.ai", "hugging face": "huggingface.co", "openai": "openai.com", "anthropic": "www.anthropic.com", "roblox": "www.roblox.com",
          "tradingview": "www.tradingview.com", "trading view": "www.tradingview.com", "dexscreener": "dexscreener.com", "dex screener": "dexscreener.com", "pump fun": "pump.fun", "photopea": "www.photopea.com",
          "product hunt": "www.producthunt.com", "tweetdeck": "pro.x.com", "x pro": "pro.x.com", "google photos": "photos.google.com", "google keep": "keep.google.com", "kalshi": "kalshi.com", "polymarket": "polymarket.com"}
HOMES |= {name: "https://" + place for name, place in PLACES.items() if name not in HOMES}
SITES |= {name: rf"(?i)\b{re.escape(name)}\b" for name in PLACES if name not in SITES}
NAMED |= {x for name in [*HOMES, *SITES, *(x for group in SAME for x in group)] for x in name.split()}
SPELLED = re.compile(r"(?i)^\W*(?:(?:hey|terp ?pilot|terp|can you|could you|please|just|now|ok|okay)[ ,]+)*(?:open|go to|take me to|bring up|pull up)(?: up)? ((?:[a-z0-9-]+(?:\.| dot ))+(?:com|org|net|io|ai|gg|dev|app|fun|tv|xyz|co|so|us|uk|edu|gov))(?: (?:for me|please))*\W*$")


def spelled(text):
    """"Go to tradingview dot com": the address itself, or nothing."""
    m = SPELLED.match(text.strip())
    return m and "https://" + re.sub(r" dot ", ".", m[1], flags=re.I).lower() + "/"


def number(text):
    parts = text.split()
    if len(parts) == 1 and parts[0].isdigit():
        n = int(parts[0])
    elif text in ("max", "full", "a hundred", "one hundred", "hundred"):
        n = 100
    elif text in ("half", "halfway"):
        n = 50
    elif parts and parts[0] in TENS and (len(parts) == 1 or len(parts) == 2 and 0 < NUMBERS.get(parts[1], 0) < 10):
        n = TENS[parts[0]] + (NUMBERS[parts[1]] if len(parts) == 2 else 0)
    elif len(parts) == 1 and parts[0] in NUMBERS:
        n = NUMBERS[parts[0]]
    else:
        return None
    return n if 0 <= n <= 100 else None


SPAN = r"(?:[\w.]+(?: [\w.]+)? and a half (?:hours?|minutes?|mins?|seconds?|secs?)|(?:half an|an?|[\d.]+|\w+(?: \w+)?) (?:hours?|minutes?|mins?|seconds?|secs?)(?: and a half)?)"
SPANS = rf"({SPAN}(?:(?: and)? {SPAN}){{0,2}})"
CLOCK = [re.compile(x) for x in (
    rf"(?:(?:set|start|make|put on|give me|add|create) )?(?:me )?(?:(?:an?|another|the|my) )?(?:(?P<b>[a-z]+(?: [a-z]+)?) )?timer (?:for|of|to) {SPANS}(?: (?:for|called|named|labeled) (?:the |my |an? )?(?P<a>.+))?",
    rf"(?:(?:set|start|make|put on|give me|add|create) )?(?:me )?(?:(?:an?|another) )?{SPANS} timer(?: (?:for|called|named|labeled) (?:the |my |an? )?(?P<a>.+))?",
    rf"remind me in {SPANS} (?:to |about |that )(?P<a>.+)", rf"remind me (?:to |about )(?P<a>.+) in {SPANS}")]


def seconds(span):
    """"Two and a half hours" as a number, or nothing."""
    total = 0.0
    for x in re.finditer(SPAN, span):
        words_, more = x[0].replace(" and a half", ""), .5 if " and a half" in x[0] else 0
        amount, unit = words_.rsplit(" ", 1)
        amount = re.sub(r"^and ", "", amount)
        n = .5 if amount == "half an" else 1 if amount in ("a", "an") else float(amount.replace("point", ".")) if re.fullmatch(r"\d+(?:(?:\.|point)\d+)?", amount) else number(amount)
        if n is None:
            return None
        total += (n + more) * dict(h=3600, m=60, s=1)[unit[0]]
    return total


LENGTHS = [(re.compile(x), y) for x, y in ((r"\b(?:an? )?quarter of an hour\b", "15 minutes"), (r"\bthree quarters of an hour\b", "45 minutes"), (r"\bhalf a minute\b", "30 seconds"), (r"\bhalf a hour\b", "30 minutes"),
                                           (r"\b(?:an? )?couple (?:of )?(?=(?:hour|min|sec))", "2 "), (r"\ba few (?=min)", "5 "), (r"\ba few (?=(?:hour|sec))", "3 "), (r"\ban? (hour|min|minute|sec|second) or (two|three)\b(?! (?:and a half )?(?:hour|min|sec))", r"\2 \1s"))]


def quiet_for(text):
    """"Be quiet for ten minutes": how many seconds, or nothing."""
    said = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", tongue.en(text))         # 1,000 is a thousand, and 1.5 is one and a half
    said = " ".join(words.clean(re.sub(r"(\d)[.,](\d)", r"\1point\2", said)))
    for rule, short in LENGTHS:
        said = rule.sub(short, said)
    m = re.search(rf" for (?:(?:[\w']+ ){{1,5}}?(?:to|or) )?(?:(?:the next|the|about|around|like|just|another) )*{SPANS}(?: (?:please|or so|now|thanks))*$", said)        # "thirty minutes to one hour": the longer one
    n = m and seconds(m[1])
    return n if n and n <= 86400 else None


def clock(said):
    """"Set a ten minute timer for the pasta": how many seconds, and what for. Nothing unless every word of it is understood."""
    said = re.sub(r"(?<=\w)-(?=(?:hour|minute|min|second|sec))", " ", said)
    m = next((m for m in (rule.fullmatch(said) for rule in CLOCK) if m), None)
    if not m:
        return None
    total = seconds(next(g for g in m.groups() if g and re.fullmatch(SPANS, g)))
    if total is None:
        return None
    label = (m.groupdict().get("a") or m.groupdict().get("b") or "").strip()
    if not 1 <= total <= 86400 or JOINED.search(label) or re.search(rf"\b(?:timer|{SPAN})\b", label):
        return None                             # two of them, or something else as well: that is for the brain
    if label and said.startswith("remind me") and " to " + label in said:
        label = "to " + label                   # it rings with "Time to call mom"
    return round(total), label


def lasting(seconds):
    """90 is "1 minute 30 seconds"."""
    out = [f"{n} {one}{'s' * (n != 1)}" for n, one in ((seconds // 3600, "hour"), (seconds % 3600 // 60, "minute"), (seconds % 60, "second")) if n]
    return " ".join(out)


def smooth(text):
    """"open, uh, YouTube" without the "uh". In German and Portuguese "um" is a word, and "uh oh" and "I say um too often" stay."""
    return re.sub(r"(?i)(?<=\w)(?<!\bsay)(?<!\bsays)(?<!\bsaying),? (?:uh|um|uhm|erm),?(?= (?!huh|oh\b|60)\w)", "", text) if tongue.code == "en" else text


def thanked(text):
    """Without the "please" or "thanks" at its end, for what keeps his words as they are. "She always says please" and "the magic word is please" keep it."""
    return re.sub(r"(?i)(?<!\bsay)(?<!\bsays)(?<!\bsaid)(?<!\bsaying)(?<!\bis)(?<!\bwrite)(?<!\bto)(?<!\bwith)(?<!\band)(?<!\bor)(?<!\ba)(?:,? (?:please|thanks|thank you))+[\s.!]*$", "", text)


FALSE_ENDS = (UNFINISHED - {"this", "that", "new"} | DANGLING - {"i", "you", "we", "he", "she", "they", "was", "is", "are", "be", "about"} | {"sorry", "wait", "no", "nope", "actually", "mean", "meant", "rather", "oops", "er", "erm", "uhm", "hmm", "oh", "mind", "please", "just"}
              ) - {"on", "in", "at", "not", "don't", "never", "or", "if", "when", "while", "because", "than", "will", "can"}
OTHERWISE = {"not", "don't", "dont", "never", "before", "after", "when", "while", "or", "if", "instead", "until", "till", "unless", "without", "except", "because"}


def began(first, again):
    """Did he break off and begin anew? "Go to the, um, go to YouTube" and "open Disc, open Discord" yes. "Open Word, open Excel" is two things, and "close Notepad, don't close the calculator" is the opposite of the second."""
    a, b = [w for w in first.split() if w not in ("uh", "um", "uhm", "er")], again.strip()
    return not a or not set(a) & OTHERWISE and (first.split()[-1] in FALSE_ENDS or b.startswith(" ".join(a)))


def anew(said):
    """The same without what he broke off."""
    while m := ASKED.match(said):
        if not began(m["first"].strip(), m["next"]):
            break
        said = said[m.end():]
    said = START.sub("", said + " ").strip()
    while (m := AGAIN.match(said)) and began(m[0][len(m[1]):].strip(), said[m.end() + len(m[1]):]):
        said = said[m.end():]
    return said


# What the speech model adds by itself when it goes quiet behind a request. Only as a sentence of its own: "search for thank you for watching" is a search
ADDED = re.compile(r"(?i)(?<=[.!?\u2026])\s+(?:(?:thank you|thanks)(?: (?:so|very) much)? for watching|bye(?:[ -]bye)?|please subscribe)[\s.!]*$")
# "No full screen" is not "no, full screen". The comma is all there is to tell them apart, so it is looked at before it is gone
NONE_OF_IT = re.compile(r"(?i)^((?:\W*(?:please|okay|ok|hey|oh|and|so|terp ?pilot|terp)\b)*\W*)no (?=(?:(?:full ?screen(?: mode)?|scrolling|mute|muting|sound|music)(?: (?:please|thanks|thank you|now))*\W*$|(?:alarms?|timers?|reminders?)\b))")


def plain(text):
    """The command without the politeness around it, and without a false start."""
    text = NONE_OF_IT.sub(r"\1i do not want any ", ADDED.sub("", text))
    text = re.sub(r"\bvolume (?:but|too|two) (?=\w)", "volume to ", " ".join(words.clean(words.pluses(smooth(text)))))        # how "volume to 30" is often misheard
    text = anew(re.sub(r"\byou tube\b", "youtube", text))
    said = casual(END.sub("", text).strip())
    easy = casual(eased(said))
    return easy if easy != said and any(rule.fullmatch(easy) for rule, *_ in FIXED) else said


# "You can scroll down now", "maybe pause it or something". Only for what is as harmless as that: "you should follow" is talk as often as an order, and "you can look at my bank again" means every word.
EASY = re.compile(r"^(?:(?:you can|you could|you should|we can|can we|could we|feel free to|(?:i'd|i would) (?:like|love) (?:for )?you to|why don't you|do me a (?:favou?r|solid)(?: and)?|if you (?:can|could)|do you(?= mind \w+ing\b)|mind(?= \w+ing\b)|maybe|quickly|real quick) )+")


def eased(said):
    """The same without a loose opening, and without "or something" behind it."""
    return END.sub("", START.sub("", EASY.sub("", re.sub(r" or (?:something|whatever)$", "", said)) + " ").strip()).strip()


# Loose ways to say what needs no thought. Only when every word of it is understood: "scroll through the reasons why" is something else.
AMOUNT = r"(?: (?:(?:just )?(?:a |one )?(?:little|tiny|tad|bit|wee bit|page|notch|(?:little|tiny) bit)(?: (?:more|further|farther))?|some(?: more)?|more|further|farther|again|once more|one more time))*"
LOOSE_SCROLL = set("scroll the this that for page screen website site thing it me a one just little tiny tad bit wee some more further farther again once time slightly kinda kind sort of like please back here to very all way down up lower higher top bottom end start beginning".split())
TUNE = r"music|song|track|tune|podcast"
PLAYING = rf"(?:it|this|that|(?:(?:the|this|that|my) )?(?:{TUNE}|video|vid|movie|show|episode|clip|stream|audio|playback|playing|thing)|(?:the )?(?:whatever|what)(?:'s| is) (?:playing|on))"
LOOSE = [(re.compile(p), says) for p, says in (
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: right| straight)?(?: back)? all the way(?: back)? down", "scroll to the bottom"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: right| straight)?(?: back)? all the way(?: back)? up", "scroll to the top"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: (?:right|straight|all the way))?(?: back)?(?: down)? to the (?:very )?bottom(?: of (?:the|this) page)?", "scroll to the bottom"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: (?:right|straight|all the way))?(?: back)?(?: up)? to the (?:very )?top(?: of (?:the|this) page)?", "scroll to the top"),
    (rf"(?:go|slide|head|take me|bring me|get me|move (?:the |this )?(?:page|screen))(?: (?:the |this )?(?:page|screen))?(?: back)?(?: (?:a (?:little|bit|little bit) )?(?:further|farther))? (?:down|lower){AMOUNT}|(?:a (?:little|bit|little bit) )?(?:further|farther|lower) down", "scroll down"),
    (rf"(?:go|slide|head|take me|bring me|get me|move (?:the |this )?(?:page|screen))(?: (?:the |this )?(?:page|screen))?(?: back)? (?:up|higher){AMOUNT}|(?:a (?:little|bit|little bit) )?(?:further|farther|higher) up", "scroll up"),
    (r"(?:give|do|hit|press)(?: (?:it|this|that|(?:the|this|my) (?:page|tab|site|website)))?(?: (?:a|the))?(?: quick)?(?: page)? (?:refresh|reload|f5)(?: button)?(?: on (?:it|this|that|(?:the|this|my) (?:page|tab|site|website)))?|page refresh", "refresh"),
    (r"(?:refresh|reload)(?: (?:it|this|that|(?:(?:the|this|that|my) )?(?:whole )?(?:page|tab|site|website|browser|screen|thing|one)))?(?: (?:again|once more|one more time))?", "refresh"),
    (rf"(?:hit|press) pause(?: on {PLAYING})?|put {PLAYING} on pause|pause(?: {PLAYING})?(?: (?:for|just) (?:a|one) (?:sec|second|minute|min|moment|bit))?|stop playing(?: {PLAYING})?|"
     rf"(?:stop|hold|halt|freeze) (?:the|this|that|my) (?:{TUNE}|video|movie|episode)|(?:kill|cut|cut off|turn off|shut off) (?:the|this|that|my) (?:{TUNE})", "pause"),
    (rf"(?:keep|continue|resume|carry on|go on) playing(?: {PLAYING})?|(?:continue|carry on with) (?:the|this|that|my) (?:{TUNE}|video|movie|episode)", "resume"))]
DOING = dict(scrolling="scroll", pausing="pause", refreshing="refresh", reloading="reload", going="go", moving="move", stopping="stop", clearing="clear", closing="close", opening="open", taking="take", getting="get")


def casual(said):
    """"Scroll it down for me just a tiny bit" is "scroll down". Anything that is not all understood stays as it was said, and so does half a sentence."""
    first, _, rest = said.partition(" ")
    said = f"{DOING[first]} {rest}".strip() if first in DOING else said             # "would you mind pausing that"
    if not said or said.split()[-1] in UNFINISHED - {"this", "that"} | {"just", "kind", "kinda", "sort", "slightly", "very"}:
        return said
    has = set(said.split())
    if said.startswith("scroll ") and has <= LOOSE_SCROLL:
        down, up, top, end = has & {"down", "lower"}, has & {"up", "higher"}, has & {"top", "start", "beginning"}, has & {"bottom", "end"}
        if top or end:
            return said if top and end or "to" not in has else "scroll to the top" if top else "scroll to the bottom"
        if "way" in has:
            return said if "all" not in has or bool(down) == bool(up) else "scroll to the bottom" if down else "scroll to the top"
        return said if down and up or "back" in has and not (down or up) or has & {"to", "all"} else "scroll up" if up else "scroll down"
    return said if any(rule.fullmatch(said) for rule, *_ in FIXED) else next((says for rule, says in LOOSE if rule.fullmatch(said)), said)


def site_alone(said):
    """"Search YouTube", and not for what: the site he named, or nothing. "Google Maps" is a place as well, and not a search for maps."""
    if said.startswith("google ") and said in HOMES:
        return said
    m = re.fullmatch(rf"search(?: up)?(?: ({WHERE})| (?:on|in|through) (?:the )?([\w ]+?))(?: search)?", said)
    name = m and (m[1] or m[2])
    return name if name in HOMES else None


def half(text):
    """May its last word still be on its way, or the next one? "Go to You" is how "go to YouTube" begins, and "get rid of that" how "get rid of that row" does."""
    end = (words.clean(text) or [""])[-1]
    return end in ("this", "that") or end not in NAMED and any(x.startswith(end) for x in NAMED)


THEN = re.compile(r"[\s,.;]*\b(?:and then|and|then)\b,?\s+(?=(?:(?:can|could) you |please |also |just |go ahead and |maybe )*"
                  r"(tell|open|go|click|play|search|scroll|refresh|reload|pause|read|write|close|show|find|type|press|turn|what|give|like|check|look|summarize|explain|mute|skip|(?:pick|choose|select)(?= (?:a|an|the|one|any|some|something|whatever|me|out)\b)|"
                  r"(?:hit|press) (?:play|pause|enter)\b|unmute|unpause|resume|rewind|fast forward|drag|move|switch|let me know|see|describe|full ?screen|maximize|minimize|put|make|set|start|post|send|reply|delete|buy|follow)\b)", re.I)
# A note runs to the end of what he says, and "call mom and tell Sam about Friday" can be one thing for a list. Neither is taken apart into requests.
WHOLE = re.compile(r"^\W*(?:(?:hey|ok|okay|terp ?pilot|terp|can you|could you|please|also|and|now|so|um|uh|just)\W+)*(?:(?:(?:take|make|leave)(?: me)? (?:a|another)(?: quick| new)? note\b(?!(?: down)?(?: that)? (?:my|our|i|we)\b)|jot (?:this |that )?down\b|write (?:this|that) down\b|note to (?:self|myself)\b)\W*\w|"
                   r"(?:add|put(?! on\b))\b(?:(?!\b(?:check)?lists?\b).)*(?<!\bgo )(?<!\bswitch )(?<!\bgo back )(?<!\bswitch back )(?<!\bgo over )(?<!\bswitch over )(?<!\bjump )(?<!\breturn )(?<!\bscroll )\b(?:to|on) (?:my|our|the)(?: [\w'-]+){0,3} (?:check)?list\W*$)", re.I | re.S)
AFTER_SEARCH = {"tell", "open", "click", "play", "read", "scroll", "what", "summarize", "explain", "give", "pick", "choose", "select"}


TITLES = re.compile(r"\b(?:show and tell|kiss and tell|plug and play|come and play|stop and play|point and click|click and (?:collect|drag)|pick and choose)\b", re.I)          # one thing each, whatever comes behind


HELD = "thewordsinquotes"
QUOTED = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')


def parts(text):
    """"Open Hacker News and tell me the top story" is two requests, "search for salt and pepper" is one."""
    if WHOLE.match(text):
        return [text]
    said = [p for p in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if words.clean(p)]
    if len(said) > 1 and all(words.has_order(p) or shaped(p) for p in said) and not any(CORRECTS.match(" ".join(words.clean(p))) for p in said[1:]):
        return [p for s in said for p in parts(s)]          # "Open Discord. Click general." is two as well
    out, at, hunting, quoted = [], 0, bool(HUNT.match(plain(text))), [m.span() for rule in (QUOTED, TITLES) for m in rule.finditer(text)]
    for m in THEN.finditer(text):
        if m.start() > at and not any(a < m.start() < b for a, b in quoted) and not (hunting and not out and m[1].casefold() not in AFTER_SEARCH):
            out.append(text[at:m.start()])
            at, hunting = m.end(), bool(HUNT.match(plain(text[m.end():])))
    if out:                                     # he takes something back behind it, or it is all for later: none of it is done before somebody has understood the whole
        rest = QUOTED.sub(" ", text if HUNT.match(plain(out[0])) else text[len(out[0]):])
        if TAKEN.search(rest) or ALL_LATER.search(QUOTED.sub(" ", text[at:])):
            return [text]
    return [p for p in out + [text[at:]] if plain(p)]


# In front of a request these are no chatter: "Don't do it yet. Close the calculator.", "If my mom calls. Close it.", "In ten minutes. Pause it.", "And then my boss goes. Close it."
NOT_NOW = re.compile(r"(?:(?:please|just|okay|ok|no|but|and|so|hey) )*(?:(?:don't|dont|do not)\b(?! (?:worry|mind|know|think|care|like|get me wrong|panic|need|have|want|feel|understand|remember)\b)|wait (?:until|till|for|a|with)\b|hold off\b|not (?:yet|now)\b|never\b(?! ?mind)|under no\b|"
                     r"(?:if|when|whenever|once|until|till|unless|as soon as|after|every time|while)\b(?! (?:you|all$|that$|again$|more$|possible|(?:we're|i'm|you're) at it|it's (?:ok|okay|not|no|possible)))|(?:in|for) (?:(?!i\b|the\b|my\b)[\w.]+ ){1,4}?(?:seconds?|minutes?|mins?|hours?|days?)$|(?:at|by|around) (?!the way$|last$|least$|all$)(?:[\w:'.]+ ?){1,4}$|(?:tomorrow|tonight|later)(?: (?:at|on|in|morning|night|evening|today|tonight)\b.*)?$).*|"
                     r".*\b(?:not|don't|dont) .*\byet|.*\b(?:say|says|said|saying|goes|asks?(?: me)?|asked(?: me)?|(?:was|were|is|am|are|i'm|he's|she's|they're|be) like|(?:said|says|say) to (?:me|him|her|them|us)|(?:told|tells?|telling) (?:me|him|her|them|us)|for example|for instance)")


def gist(text):
    """The request itself, for the commands here: "Gotcha. We're going to fix that. Can you open Hacker News?" asks for one thing.
    What is left out is chatter in front, a request he broke off and began again, and one he then said again with more in it.
    The brain still gets every word, because for it "My mom turns 60 tomorrow" may matter."""
    if WHOLE.match(text):
        return text
    text = re.sub(r"\s+([.,!?])\s*(?=\w)", r"\1 ", text)          # the voice service writes "right, cool .Um, go back"
    text = re.sub(r"^.*\b[\w']+(?:-|\u2014|\u2013)(?=[\s,.]+(?:(?:uh|um|no|just|can you|like)[\s,]+)*(?:open|go|click|play|search|scroll|pause|close|show)\b)[\s,.]*", "", text, flags=re.I)      # "go to the general chan- uh, just click Robin"
    said = [p for p in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if words.clean(p)]
    said = [p for i, p in enumerate(said) if not i or words.clean(p) != words.clean(said[i - 1]) or not re.match(r"close\b", plain(p))]          # heard twice, or said twice because nothing seemed to happen: that closes one tab, not two
    while len(said) > 1:
        first, rest = said[0], " ".join(said[1:])
        core = plain(first).split()
        if not any(words.has_order(p) or shaped(p) for p in said[1:]) or CORRECTS.match(" ".join(words.clean(said[1]))) and words.has_order(first):
            break
        if NOT_NOW.fullmatch(" ".join(words.clean(first))) and not words.has_order(first):
            break
        broken = bool(core) and core[-1] in UNFINISHED and bool(VERBS.match(" ".join(core))) and not HUNT.match(" ".join(core))
        chatter = (not words.has_order(first) and not shaped(first) and "?" not in first and not (core and core[-1] in DANGLING | UNFINISHED - {"this", "that", "new", "like"})
                   or bool(re.match(r"oh my\b", " ".join(words.clean(first)))) and len(core) < 3)
        if not (broken or chatter or len(core) > 2 and len(words.clean(rest)) > len(core) and not words.heard_better(rest, first)):
            break
        said = said[1:]
    return " ".join(said)


def names(want):
    found = {want, want.replace(" ", "")}
    for group in SAME:
        if want in group:
            found |= group
    return found


UNREAD = re.compile(r"\(\s*\d[\d,.]*[kmb+]*(?:\s+(?:unread|new|notifications?|messages?|items?|mentions?|updates?|requests?|alerts?))*\s*\)", re.I)


def lead(row):
    """The name itself, where a control says more than that: "Robin (direct message), Offline"."""
    return next((" ".join(words.clean(p)) for p in re.split(r"\s*[(,]\s*", row.get("label") or "") if set(words.clean(p)) - NOISE and not COUNT.fullmatch(p.strip())), "")


def sounds(word):
    """The consonants of a word, and whether it ends in a vowel. Another spelling keeps them: "stationary" and "stationery", "Sophia" and "Sofia"."""
    word = re.sub(r"(?<=[a-z])h", "", word.replace("ph", "f")).replace("ck", "k").replace("c", "k").replace("z", "s")
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouy]", "", word)), word[-1:] in "aeiouy"


def alike(want, name):
    """The same name in another spelling, "Robin" and "Robin". Not "follow" and "unfollow", "subscribe" and "subscribed", "on" and "off", and not another name: "Christina" and "Christian", "contacts" and "contracts"."""
    a, b = want.split(), name.split()
    return len(a) == len(b) and all(x == y or min(len(x), len(y)) > 4 and x[0] == y[0] and not x.startswith(y) and not y.startswith(x)
                                    and sounds(x) == sounds(y) and difflib.SequenceMatcher(None, x, y).ratio() >= .84 for x, y in zip(a, b))


def label(row):
    """"Notifications (3 unread)" is the Notifications button, "Pull requests 1k+" the pull requests one. "new" on its own is a name."""
    said = words.clean(UNREAD.sub(" ", row.get("label") or ""))
    left = [w for w in said if not COUNT.fullmatch(w)]
    return " ".join([w for w in left if w not in NOISE] or left if len(left) < len(said) else left)


def on_page(want, rows, going=False):
    """The one visible control with that name. Two different ones are the brain's business, unless he wants to go there and only one
    of them is a link (YouTube has a Shorts page and a Shorts filter)."""
    wanted = names(want)
    able = [r for r in rows if (r["role"] in PRESSABLE or r.get("seen") and r["role"] == "Text") and r.get("web", True) and r.get("enabled") is not False]
    hits = [r for r in able if label(r) in wanted] or [r for r in able if lead(r) == want] or [r for r in able if alike(want, label(r)) or alike(want, lead(r))]
    exact = [r for r in hits if " ".join(words.clean(r["label"])) == want] or [r for r in hits if label(r) == want] or hits
    links = [r for r in exact if r["role"] == "Hyperlink"]
    exact = links if going and links else exact
    places = {(r.get("value") or r["id"]) if r["role"] == "Hyperlink" else r["id"] for r in exact}
    return exact[0] if exact and len(places) == 1 else None


FILL = re.compile(r"(?:set|change) (?:the |my )?(.+?) to (.+)")
SIGNED = re.compile(r"(?:^|\s)[^\w\s]*[-+.,\u2010-\u2015\u2212][^\w\s]*\d")          # "-5" and ".5": what is left of them without their signs is another number
TICK = re.compile(r"(?:(?:check|tick)|(uncheck|untick)) (?:the |my )?(.+?) (?:check ?)?box")


def field(said, rows, options):
    """"Set the quantity to five", "set the priority to high", "check the gift wrap box": gives the control and what it has to say then, if only one has exactly that name and
    only one thing can be meant. Words he wants written are not that: how they are spelled cannot be heard."""
    m, tick = FILL.fullmatch(said), TICK.fullmatch(said)
    want = m and m[1] or tick and tick[2]
    named = [r for r in rows if r["role"] != "Text" and " ".join(words.clean(r.get("label") or "")) == want] if want else []
    if len(named) != 1 or named[0].get("enabled") is False or named[0].get("is_password") or named[0].get("seen"):
        return None
    r = named[0]
    if tick:
        return (r, not tick[1]) if r["role"] == "CheckBox" and r.get("selected") is not None else None
    if r["id"] in options:
        fits = [x for x in options[r["id"]] if " ".join(words.clean(x)) == m[2]]
        return (r, fits[0]) if len(fits) == 1 and not SIGNED.search(fits[0]) and not re.search(r"\w[+#]", fits[0]) else None        # "C" is not C++
    n = m[2] if m[2].isdigit() else number(m[2]) if m[2].split()[0] in {*NUMBERS, *TENS} else None
    had = str(r.get("value") or "").strip()
    if n is None or r["role"] not in ("Edit", "Spinner") or not re.fullmatch(r"\d+", had) or not m[2].isdigit() and re.fullmatch(r"(?:19|20)\d\d", had):
        return None                         # a number has to stand in it now, and "twenty six" where 2024 stands is most likely 2026
    return r, str(n)


def called(want, rows):
    """Is anything to press here called that? Two buttons of one name are nobody's to choose from, but he may mean one of them."""
    return any(r["role"] in PRESSABLE and label(r) in names(want) for r in rows)


AD = re.compile(r"googleadservices\.com/|doubleclick\.net/|/aclk\?")


def paid(rows):
    """Which heights of the page belong to an advert. Its links look like any other; only where they are gives them away."""
    marks = sorted((r["at"][1], r["at"][3]) for r in rows if "at" in r and (r["role"] == "Hyperlink" and AD.search(r.get("value") or "") or r["label"] in ("Sponsored", "My Ad Center", "Ad", "Promoted")))
    bands = []
    for top, bottom in marks:
        if bands and top - bands[-1][1] < 80:
            bands[-1][1] = max(bands[-1][1], bottom)
        else:
            bands.append([top, bottom])
    return lambda r: "at" in r and any(a <= (r["at"][1] + r["at"][3]) / 2 <= b for a, b in bands)


def nth(n, rows, url):
    """The nth result on the page, by the form its links have on this site. Nothing on a site that is not known."""
    rule = next((item for site, item in ITEMS if site.search(url or "")), None)
    if not rule:
        return None
    here, found, advert = rule.search(url), {}, paid(rows)
    for r in rows:
        m = rule.search(r.get("value") or "") if r["role"] == "Hyperlink" and not advert(r) else None
        if m and not (here and m[1] == here[1]):            # a video's own page links to itself
            old = found.setdefault(m[1], r)
            if len(r["label"]) > len(old["label"]) and rule.pattern.startswith("youtube"):
                found[m[1]] = r                             # its title rather than its picture
    return list(found.values())[n] if n < len(found) else None


def box_of(rows):
    """The page's one search box, if it has exactly one."""
    hits = [r for r in rows if r["role"] in ("Edit", "ComboBox") and r.get("web", True) and r.get("enabled") is not False and re.search(r"\bsearch\b", f"{r['label']} {r.get('hint') or ''}", re.I) and not effects.TALKS.search(re.split(r"(?i)\bsearch\b", r["label"] or "")[0])]       # "Message #search-team" is none
    return hits[0] if len(hits) == 1 else None


def bare(title):
    """A tab's title without the number of unread things in front of it, which changes by itself."""
    return re.sub(r"^\(\d+\+?\) ", "", title)


def tab_for(want, tabs, recent={}):
    """The one open tab of that site, or whose title starts or ends with those words. With several of a known site, the one he looked at last."""
    rule = SITES.get(want)
    fits = (lambda t: re.search(rule, t["label"])) if rule else (lambda t: len(want) > 2 and not set(want.split()) <= words.COMMON and re.search(rf"^{re.escape(want)}\b|\b{re.escape(want)}$", " ".join(words.clean(t["label"]))))
    address = lambda t: " " not in t["label"] and "." in t["label"] and re.search(rf"\b{re.escape(want.replace(' ', ''))}\b", t["label"].casefold())   # still loading
    hits = [t for t in tabs if fits(t) or address(t)]
    showing = [t for t in hits if t["selected"]]
    if rule and len(hits) > 1 and not showing:
        return max(hits, key=lambda t: recent.get(bare(t["label"]), 0))
    return showing[0] if showing else hits[0] if len(hits) == 1 else None


def tab_with(want, tabs, recent={}):
    """The one open tab with all of these words somewhere in its name, or nothing. "Invoices" and "invoice" are the same word here."""
    same = lambda a, b: a == b or min(len(a), len(b)) > 3 and (a.rstrip("s") == b.rstrip("s"))
    need = [x for x in want.split() if x not in SMALL]
    fits = lambda like: [t for t in tabs if need and all(any(like(n, x) for x in re.findall(r"\w+", t["label"].casefold())) for n in need)]
    if hits := fits(same):
        return hits[0] if len(hits) == 1 else None
    # the title of Gmail says neither mail nor email. With several, the one he is at or looked at last
    return max(fits(lambda a, b: same(a, b) or a in MAIL and b in ("mail", "gmail")), key=lambda t: (t["selected"], recent.get(bare(t["label"]), 0)), default=None)


def anywhere(text):
    """Sound, playing, scrolling and full screen itself: none of these needs the tabs, so a full screen video can stay as it is."""
    said = plain(text)
    return any(rule.fullmatch(said) and kind in ("pc", "full", "unfull", "scroll") and value != "close tab" for rule, kind, value in FIXED) or bool(LEVEL.fullmatch(said) or PACE.fullmatch(said) or moves(said))


def aims(text):
    """Is this a request to press or go to one named thing? Then it is worth waiting for a page that is still coming up."""
    said = plain(text)
    return bool(said) and len(said.split()) <= 9 and not JOINED.search(said) and bool(AIM.fullmatch(said))


EXTRA = []              # what the add-ons know for certain, asked the same way


def moves(said):
    """"Skip ahead 30 seconds", "rewind", "jump to 2:30", "start it over": dict(by=) or dict(to=) in seconds, or nothing."""
    if OVER_AGAIN.fullmatch(said):
        return dict(to=0)
    if m := SEEK_TO.fullmatch(said):
        n = re.findall(r"\d+", m[1])
        return dict(to=60 * int(n[0]) if len(n) == 1 else sum(int(x) * 60 ** k for k, x in enumerate(reversed(n))))
    if m := SEEK.fullmatch(said):
        way, n = m[2] or m[5] or "", {"a": 1, "half a": .5}.get(m[3]) or number(m[3])
        if n is None or m[1] in ("go", "move", "jump", "seek") and way in ("", "in"):
            return None
        back = way.startswith("back") or m[1] == "rewind"
        return dict(by=(-1 if back else 1) * n * (60 if m[4].startswith("m") else 1))
    if (m := BIT.fullmatch(said)) and (m[2] or m[1] in ("fast forward", "rewind")):
        return dict(by=-10 if m[1] == "rewind" else 10)
    return None


def shaped(text):
    """Do these words look like a finished short command? Then it can be tried before the voice has passed it on."""
    text = tongue.en(text)
    said = plain(text)
    if said and (spelled(text) or any(ask(text) for ask in EXTRA)):
        return True
    if len(parts(text)) > 1:
        return False
    if moves(said):
        return True
    if rolls(said) or (feed := FEED.fullmatch(said)) and (not feed["where"] or feed["where"] in HERE) or PACE.fullmatch(said) or said and said.split()[-1] in ("that", "this") and any(rule.fullmatch(said) for rule, *_ in FIXED):
        return True                                 # "clear that" is finished, "open that" is not
    if any(rule.fullmatch(said) for rule in (OPEN_ON, MOVE, OVER)) and len(said.split()) < 10 and not JOINED.search(said):
        return True
    if not said or len(said.split()) > 6 or JOINED.search(said) or said.split()[-1] in UNFINISHED or HUNT.fullmatch(said):
        return False                                # what to search for has no clear end, so that waits for a longer pause
    if any(rule.fullmatch(said) for rule, *_ in FIXED) or PICK.fullmatch(said) or CLOSE.fullmatch(said) or HOMEPAGE.fullmatch(said) and home_of(said):
        return True
    level = LEVEL.fullmatch(said)
    return bool(AIM.fullmatch(said)) or bool(level) and number(next(g for g in level.groups() if g)) is not None


def rolls(said):
    """Does he want the page to keep moving by itself? Not when he only talks about it, or wants something else done meanwhile."""
    return bool(ROLL.match(said)) and len(said.split()) <= 18 and said.split()[-1] not in UNFINISHED and not re.search(r"\b(?:and|then|but|find|see|look|tell|don't)\b", said)


def in_front(where, tabs, recent):
    """Is what he wants to scroll what he looks at? A site that lies elsewhere has to be opened first, and then it is no quick thing."""
    if not where or where in HERE:
        return True
    there = tab_for(where, tabs, recent) if where in SITES else None
    return bool(there and there["selected"])


def home_of(said):
    """"The homepage of Twitter": which site is that?"""
    m = HOMEPAGE.fullmatch(said)
    name = m and (m[1] or m[2]).strip()
    return name if name in HOMES else None


def far_from(site, page, desktop):
    """That site's tab in another browser window, or nothing."""
    far = desktop.elsewhere(lambda found: tab_for(site, found, getattr(desktop, "seen", {})), page and page.at["window_id"]) if desktop and site in SITES else None
    return far and (far[0], far[1]["id"])


def held(text):
    """The first words in quotes, taken out and kept as they are: what is to be found is no order, whatever it says. A site named as the place to search is no such thing."""
    for m in QUOTED.finditer(text):
        exact, before, after = " ".join(m[0][1:-1].split()), text[:m.start()], text[m.end():]
        if exact and not (re.fullmatch(WHERE, exact.casefold()) and (re.search(r"\bon\s*$", before, re.I) or re.match(r"\s*for\b", after, re.I))):
            return f"{before} {HELD} {after}", exact
    return text, None


COMMENTS = re.compile(r"(?:(?:scroll|go)(?: (?:all the way|right|on))?(?: down)?(?: (?:to|until i (?:can )?see|(?:so (?:that )?)?i can (?:see|read)|so we can (?:see|read)|and show me))|show me|let me see|let's (?:see|read)) the comments?(?: section)?")

SECTION = re.compile(r"\s*(?:[\d.,][\d.,\s]*[kmb]?\s*)?comments(?:\s*[\d.,]+[kmb]?|\s+are turned off.*)?\s*", re.I)      # how that part of the page is headed. A video called "Reading your comments" is not it


_MINE = r"(?:my|our|the|this|that|these|those|his|her|their|your)"
_KEPT = (r"(?:files?|folders?|documents?|docs?|pdfs?|spreadsheets?|sheets?|downloads|desktop|computer|pc|laptop|(?:hard |usb |external )?(?:drives?|disks?)|e ?mails?|mails?|inbox|messages?|texts|dms?|chats?|conversations?|"
         r"notes?|photos?|pictures?|screenshots?|recordings?|calendar|contacts|history|bookmarks|tabs?|code|repo|repository|project|page|clipboard)")
# What is his, or here on this PC. In the search box of the site he happens to be on, his words would only be shown to strangers
PRIVATE = re.compile(rf"(?:(?:all|through|in|inside|on|of) )*(?:{_MINE} (?:\w+ )?{_KEPT}|files|documents|downloads|messages|e ?mails?|mails) for .+|.+ (?:in|on|inside|from|under) (?:(?:all|of) )*(?:{_MINE} (?:\w+ )?{_KEPT}|documents|downloads)|"
                     rf"(?:(?:an?|any|some|all|{_MINE}) )*(?:files?|folders?|documents?|e ?mails?|mails?|messages?) (?:called|named|from|to|i|we|that|with)\b.*|(?:my|our) (?:\w+ )?{_KEPT}\b.*|"
                     r"my (?:own|name|address|favou?rite|last|latest|old|new|first|next|current|city|town|street|school|company)\b.*")

# The same in the five other languages, where the words after "search for" stay as he said them. One of these is enough, and the brain looks at the rest
THEIRS = re.compile(r"(?i)\b(?:mein(?:e[mnrs]?)?|unser(?:e[mnrs]?)?|datei(?:en)?|ordner|mis?|nuestr[oa]s?|archivos?|carpetas?|mon|ma|mes|nos|notre|fichiers?|dossiers?|meus?|minhas?|noss[oa]s?|arquivos?|ficheiros?|pastas?|"
                    r"mi[oae]|miei|nostr[oaie]|file|cartell[ae])\b")


def hunt(text, page, look, tabs, recent, desktop):
    """Search where he is, in the page's own box, or on the site he named."""
    text, exact = held(text)
    said = re.sub(r"^search (?:(?:in|on|into) (?:the |that |this )?search (?:bar|box|field)(?= \w)|(?:(?:the |that |this )?search )?(?:bar|box|field)(?= for ))", "search", plain(text))      # "search in the search bar for ..."
    said = re.sub(r"(?<=\w) (?:in|on|into) (?:the |that |this )?search (?:bar|box|field)$", "", said)
    if said.startswith("look up ") and re.search(r"YouTube|Wikip", next((t["label"] for t in tabs if t["selected"]), "")) and not re.search(rf" (?:on|in) (?:{WHERE}|the web|the internet)$", said):
        look()                                  # the name of a tab is anybody's words. Which site it is, its address says
        if re.search(r"(?:^|\.)(?:youtube\.com|wikipedia\.org)$", urlsplit(getattr(page, "url", "") or "").hostname or ""):
            said = "search " + said[8:]         # on these two that is what it means. Elsewhere it can be a question to answer
    said = re.sub(r"^(?:search|look)(?: (?:on|in|through))?(?: the)? (?:whole )?(?:web|internet|net) for ", "search google for ", said)
    m = HUNT.fullmatch(said)
    if not m or ODD.search(text) or len(parts(text)) > 1:
        return None
    what, site = next(g for g in (m[2], m[4], m[6], m[9]) if g), next((g for g in (m[1], m[3], m[5], m[7], m[8]) if g), None)
    what = re.sub(r"^(?:(?:um|uh|uhm) )+(?=\w)", "", what)
    what = re.sub(r"\b(the|a|an|that|this|some|my) (?:(?:um|uh|uhm) )*(?:\1 |(?<=m |h ))(?=\w)", r"\1 ", what) if tongue.code == "en" else what         # "the, um, the dinosaur song"
    if TAKEN.search(text) or POINTED.fullmatch(what) or what in POINTED_TOO or MORE.search(what) or ELSEWHERE.fullmatch(what) or re.search(r"\b(?:search for|(?:can|could|would) you)\b", what):
        return None                                 # he changed his mind on the way, or it has to be read first, or it is two things
    if not site and ((at := re.fullmatch(r".+ (?:on|in) (?:the )?([\w ]+)", what)) and at[1] in HOMES and at[1] not in {*ENGINES, "wikipedia"} or m[4] and re.match(r"(?:(?:in|on|through) )?(?:(?:the|my|our|this|these|those) (?:\w+ )?(?:logs?|code|code ?base|docs?|documentation|manual|wiki|registry|settings|terminal|output|library|playlists?|channel|server|store|app|transcript|chat|thread|results?|list|table|sheet)|online) for \w", what)
                     or m[4] and (at := re.match(r"(?:(?:in|on) )?(\w+(?: \w+)?) for \w", what)) and at[1] in HOMES):
        return None                                 # "a ThinkPad on eBay", "search eBay for ...", "search the logs for ...": not a thing to type in here
    wiki = lambda: re.match(r"https://[\w-]+\.(?:m\.)?wikipedia\.org/", getattr(page, "url", "") or "")       # only right once the page has been read
    if not site and (named := re.fullmatch(r"(.+) (?:on|in|from) (?:the )?wikipedia", what)):
        if not tabs or look() is None or not wiki():
            return None                             # it is not in front, and it is none of the sites that are known here
        what = named[1]
    if exact and HELD in what:
        what = what.replace(HELD, exact)
    elif re.fullmatch(r"(?:(?:the|this|that) )?search (?:bar|box|field)", what) or words.QUESTION.match(what) or len(what.split()) > 12 or NO_SEARCH.fullmatch(what) or words.trails(what) or words.trails(text):
        return None                                 # he wants an answer, not a page of results
    if not site and tongue.code != "en" and (web := re.fullmatch(r"(?:en|por|em|na|no|sur|dans|su|in) (?:la |le |l'|el )?(?:internet|web|red|rede|rete) (.+)", what)):
        site, what = "google", web[1]               # "busca en internet un fontanero"
    if not site and (PRIVATE.fullmatch(what) or tongue.code != "en" and THEIRS.search(what) or said.startswith("look for my ") or (at := re.match(r"(\w+(?: \w+)?) for \w", what)) and desktop is not None and desktop.has(at[1])):
        return None                                 # that is for who can look there: "search my files for the lease", "search Discord for the address"
    address = ENGINES[site] + quote_plus(what) if site else None
    tab = tab_for(site, tabs, recent) if site and site in SITES else None
    if site and not (tab and tab["selected"]):
        return Reflex("site", (tab, address, None if tab else far_from(site, page, desktop)), f"{site} results for {what}")
    box = box_of(look()) if tabs else None
    if not site and (showing := next((t for t in tabs if t["selected"]), None)):
        at = (urlsplit(getattr(page, "url", "") or "").hostname or "").split(".")
        here = next((s for s in ENGINES if s in SITES and re.search(SITES[s], showing["label"]) and (at == [""] or urlsplit(ENGINES[s]).hostname.split(".")[-2] in at)), None)
        address = here and ENGINES[here] + quote_plus(what)     # an article about GitHub is not GitHub, so its address has to say so too
    if tabs and not site and (at := wiki()):
        box, address = None, f"{at[0]}w/index.php?search={quote_plus(what)}"      # further down an article its search box is out of sight, and it is drawn anew when it is clicked
    return Reflex("search", (box, what, address), f"results for {what}") if box or address else None


def find(text, page, look=None, desktop=None):
    """What to do for these words in this window, or nothing. look() reads the window and gives what is visible; it is only called
    when the words are about something in it, because the tabs alone are ten times faster to read. desktop knows the
    installed apps and the tabs of other browser windows."""
    said = plain(text)
    look, tabs, web = look or (lambda: getattr(page, "body", [])), getattr(page, "tabs", ()), hasattr(page, "tap")
    recent = getattr(desktop, "seen", {})
    if QUOTED.search(text) and HUNT.fullmatch(plain(held(text)[0])):
        return hunt(text, page, look, tabs, recent, desktop)
    if desktop and spelled(text):
        return Reflex("go", spelled(text), spelled(text)[8:-1])
    site = site_alone(said)
    if site:                                        # he did not say what for: the site comes up, and the rest may follow
        r = find("go to " + site, page, look, desktop)
        return r if r and not (r.kind == "tab" and r.value["selected"]) else None
    if HUNT.fullmatch(said):
        return hunt(text, page, look, tabs, recent, desktop)
    if said.startswith("look up ") and (r := hunt(text, page, look, tabs, recent, desktop)):
        return r                                    # on YouTube and Wikipedia. Elsewhere it goes on
    moving = web and bool(getattr(desktop, "rolling", lambda: False)())
    if web and (rolls(said) or (feed := FEED.fullmatch(said)) and in_front(feed["where"], tabs, recent)):
        way = "up" if re.search(r"\bup\b", said) else "down"
        return Reflex("roll", (way, "slower" if "slow" in said else "faster" if re.search(r"\b(?:fast|quick)", said) else None), "until you say stop")
    if step := when.asked(said):                # "wake me at half past six", "remind me every day at nine to ..."
        if "for" in step:
            step["for"] = (re.search(r"\W+".join(map(re.escape, step["for"].split())), text, re.I) or [step["for"]])[0]
        return Reflex("timer", step, "set")
    timer = clock(said)
    if timer:
        label = timer[1] and (re.search(r"\W+".join(map(re.escape, timer[1].split())), text, re.I) or [timer[1]])[0]        # "call Sam", as he wrote it
        return Reflex("timer", {"seconds": timer[0], **({"for": label} if label else {})}, lasting(timer[0]) + (f", {'' if label.startswith('to ') else 'for '}{label}" if label else ""))
    if not said or len(said.split()) > 9 or JOINED.search(said):
        return None
    m = PACE.fullmatch(said)
    if m:
        return Reflex("pace", "slower" if "slow" in said else "faster", "slower" if "slow" in said else "faster") if moving else None
    def filming():                              # which page it is, is only known once it has been read
        look()
        return re.search(r"youtube\.com/(?:watch|live/)", getattr(page, "url", "") or "")
    if web and (skips := SKIP_IT.fullmatch(said)) and filming():       # before the key for the next song: "skip" means the advert while one runs
        return Reflex("pc", dict(act="next", skips="ad" if skips["ad"] else "any"), "skipped the ad" if skips["ad"] else "skipped")
    if web and COMMENTS.fullmatch(said) and filming():
        return Reflex("down to", "Comments", "the comments")
    for rule, kind, value in FIXED:
        if rule.fullmatch(said):
            if kind == "next tab":
                at = next((i for i, t in enumerate(tabs) if t["selected"]), None)
                return Reflex("tab", tabs[(at + value) % len(tabs)], tabs[(at + value) % len(tabs)]["label"]) if at is not None and len(tabs) > 1 else None
            if kind in ("full", "unfull", "erase", "scroll") and page is None or value in ("back", "forward", "reload", "close tab") and not tabs:
                return None
            if kind == "scroll" and moving and value in ("up", "down"):
                return Reflex("roll", (value, None), "until you say stop")
            if kind == "pc" and value in ("louder", "quieter", "mute", "unmute") and ALL_SOUND.search(said):
                return Reflex("pc", dict(act=value, of="pc"), value)
            return Reflex(kind, value, f"scrolled {'to the ' * (value in ('top', 'bottom'))}{value}" if kind == "scroll" else value or dict(full="full screen", unfull="normal size").get(kind, kind))
    film = web and bool(PLAY_IT.fullmatch(said) or NEXT_ONE.fullmatch(said) or moves(said)) and filming()
    if film and (PLAY_IT.fullmatch(said) or NEXT_ONE.fullmatch(said)):
        return Reflex("pc", "play" if PLAY_IT.fullmatch(said) else "next", "play" if PLAY_IT.fullmatch(said) else "next video")
    if film and (to := moves(said)):
        return Reflex("pc", dict(to, act="seek"), "back to the start" if to.get("to") == 0 else f"went to {to['to'] // 60}:{to['to'] % 60:02}" if "to" in to else f"{'back' if to['by'] < 0 else 'ahead'} {abs(to['by']):g} seconds")
    level = LEVEL.fullmatch(said)
    n = number(next(g for g in level.groups() if g)) if level else None
    if n is not None:
        return Reflex("pc", dict(dict(act="volume", to=n), **(dict(of="pc") if ALL_SOUND.search(said) else {})), f"volume {n}")
    if page is not None and (FILL.fullmatch(said) and not SIGNED.search(text) or TICK.fullmatch(said)) and (hit := field(said, look(), getattr(page, "options", None) or {})):
        return Reflex("field", hit, f"{hit[0]['label']} is {dict([(True, 'on'), (False, 'off')]).get(hit[1], hit[1])}")
    m = OPEN_ON.fullmatch(said)
    if m:
        return Reflex("app on", (m[1], monitors.word(m[2])), f"{m[1]} on the {monitors.word(m[2])} screen") if desktop and (m[1] not in HOMES or m[1] in PLACES) and desktop.has(m[1]) else None
    m = MOVE.fullmatch(said) or OVER.fullmatch(said)
    if m:
        name, where = m[1] if m[1] not in IT else None, monitors.word(m[2]) if m.re is MOVE else "over"
        if name is None and page is None or name and not (desktop and desktop.running(name)):
            return None
        return Reflex("move", (name, where), f"{name or 'window'} moved")
    m = PICK.fullmatch(said)
    if m:
        r = nth(FIRSTS[m[1] or m[2]], look(), getattr(page, "url", "")) if web else None
        return Reflex("item", r, r["label"]) if r else None
    site = home_of(said)
    if site:
        t = tab_for(site, tabs, recent)
        r = on_page("home", look(), True) if t and t["selected"] else None
        return Reflex("click", r, r["label"]) if r else Reflex("site", (t, HOMES[site], None if t else far_from(site, page, desktop)), f"{site} home")
    m = CLOSE.fullmatch(said)
    if m:
        if m[1].endswith(" tab"):
            t = tab_for(m[1].removesuffix(" tab"), tabs, recent)
            return Reflex("close tab", t, t["label"]) if t and len(tabs) > 1 else None
        x = desktop.running(m[1]) if desktop and m[1] not in IT else None
        return Reflex("close", x, m[1]) if x else None        # browsers, with all their tabs, are not among these
    aim = AIM.fullmatch(said)
    titled = getattr(desktop, "titled", lambda name: None)
    if not aim:                                     # just "notifications", or "no, the home button"
        alone = KINDWORD.sub("", re.sub(r"^(?:the|my) ", "", said))
        r = on_page(alone, look()) if len(alone.split()) <= 2 else None
        if r:
            return Reflex("click", r, r["label"])
        return Reflex("app", alone, alone) if titled(alone) and not called(alone, look()) else None
    want, press, tab = aim[2].removesuffix(" tab"), bool(aim[1]), aim[2].endswith(" tab")
    name = re.sub(r" (?:app|website|site)$", "", want)
    if not press and want in THINGS:
        return None
    if not press:
        named = name in SITES or tab
        t = tab_for(name, tabs, recent) or tab and tab_with(name, tabs, recent) if named else None
        if t:
            return Reflex("tab", t, t["label"])
        far = desktop.elsewhere(lambda found: tab_for(name, found, recent), page and page.at["window_id"]) if named and desktop else None
        if far:                                     # already open in another window: never open it twice
            return Reflex("far tab", (far[0], far[1]["id"]), far[1]["label"])
        if desktop and not tab and not any(name in group for group in SAME) and desktop.has(name):
            return Reflex("app", name, name)
        if desktop and not tab and name in HOMES:
            return Reflex("go", HOMES[name], name)
        if name in SITES:
            return None
    rows = look()                                   # also a tab drawn by the page itself, such as "For you"
    r = on_page(want, rows, not press) or on_page(KINDWORD.sub("", want), rows, not press)
    if not r and web and not tabs and hasattr(page, "find") and (m := LISTED.fullmatch(want)):     # "the support channel" is a row that is called support
        name = m[1] or m[2]                         # not in a browser: there "the music channel" is not the Music link of the site
        r = on_page(name, rows, not press)
        if not r:
            return Reflex("list", name, name)       # an app such as Discord shows only a part of its lists
    if r:
        return Reflex("click", r, r["label"])
    t = None if press else tab_for(KINDWORD.sub("", want), tabs)
    return Reflex("tab", t, t["label"]) if t else Reflex("app", name, name) if not press and not tab and titled(name) else None


import when     # at the end, because it reads numbers with what is above
