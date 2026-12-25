"""What it knows about certain apps and sites: src/book/NAME.toml, one file each. Data only, so a new app needs no code.

    [[place]]   a page of a site that has a fixed address: "open my GitHub pull requests", from anywhere, without a model
    [[find]]    a site's own search by its address: "search GitHub issues for memory leak". main = true: also "search SITE for it".
                asks: whole ways to say it without the site, "directions to {}"
    [[do]]      a shortcut the app itself documents: "jump to a channel" while Slack is in front, without a model. only = "app" or "site" where the two differ
    note        what the planner should know about the app, told only while that app is in front

A file can only open an address on its own site, or press a shortcut that loses and sends nothing: wrong() refuses the rest, also when the program starts.
A shortcut goes through pilot.act like every key the planner presses, so what needs a yes there needs one here.
"""
import re
import time
import tomllib
from functools import cached_property
from pathlib import Path
from urllib.parse import quote, quote_plus, urlsplit

import reflex
import words

BOOK = Path(__file__).parent / "book"
BROWSERS = reflex.BROWSERS
OPEN = r"(?:open(?: up)?|go(?: back)? to|show(?: me)?|take me to|bring me to|bring up|pull up|get me to|jump to|switch to|check|see)"
SEEK = r"(?:search|look|find|check)"
NAMES = r"[a-z0-9][a-z0-9 .&+'-]*"
FIELDS = dict(top={"name", "says", "exe", "site", "note", "sources", "tried", "place", "find", "do"}, place={"say", "url"}, find={"say", "url", "asks", "main"}, do={"say", "keys", "told", "toggle", "only"})
# What a shortcut here may not be about, whatever the app calls it. Such things stay with the planner, which asks first.
STAKES = re.compile(r"(?i)\b(?:delet\w*|remov\w*|eras\w*|discard\w*|trash|junk|spam|archiv\w*|send\w*|sent|submit\w*|post(?:ing)?|publish\w*|shar(?:e|es|ing)|pay\w*|buy\w*|order now|purchas\w*|check ?out|call(?:s|ing)?|dial\w*|"
                    r"answer\w*|accept\w*|declin\w*|leave|leaves|hang up|quit\w*|clos(?:e|es|ing)|exit\w*|log ?out|sign ?out|merge\w*|approv\w*|reset\w*|clear\w*|empty|format|overwrit\w*|replace all|cut|paste\w*|run|execut\w*|"
                    r"record\w*|unsubscrib\w*|block\w*|report|mark \w+ as|mark all|broadcast\w*|go live|stream now)\b")
DIRECTION = re.compile(r"(?i)\b(?:on|off|mute|unmute|enable|disable|start|stop|hide|show|expand|collapse|activate|deactivate|open|close|enter|leave|exit)\b")
# As they arrive at a window in the background: see page.KEYS and Page.chord, and chords.CODES
PAGE_KEYS = set("up down left right pageup pagedown home end plus minus space tab escape f5 f11".split())
APP_KEYS = PAGE_KEYS | {"insert"} | {f"f{i}" for i in range(1, 13)}
SHUT = {"alt+tab", "alt+escape", "alt+space", "ctrl+escape", "ctrl+shift+escape", "alt+f4", "ctrl+w", "ctrl+shift+w", "ctrl+f4", "ctrl+q", "ctrl+shift+q", "ctrl+shift+delete", "ctrl+x", "ctrl+v", "ctrl+shift+v", "f5"}
BROWSER_OWN = {"ctrl+shift+n", "ctrl+r", "ctrl+shift+r", "ctrl+t", "ctrl+n", "ctrl+shift+t"}         # in a browser these belong to the browser; a program of its own may have a use for them


def spoken(text):
    """A phrase as reflex.plain leaves it, so that both sides are cut the same way."""
    return " ".join(words.clean(text))


def keyed(keys, page):
    """Is this a shortcut that arrives, that types nothing and that is never asked about?"""
    *held, last = str(keys).split("+")
    known = PAGE_KEYS if page else APP_KEYS
    return (str(keys) == str(keys).casefold() and len(set(held)) == len(held) and set(held) <= {"ctrl", "shift", "alt"} and (last in known or re.fullmatch(r"[a-z0-9]", last))
            and ("ctrl" in held or len(last) > 1 and last not in ("space", "tab")) and "+".join([*sorted(held), last]) not in (SHUT | BROWSER_OWN if page else SHUT) and (last != "d" or held != ["ctrl"]))


def on(host, site):
    """Is this address on that site? "google.com/maps" stands for a part of a site."""
    name, _, path = site.partition("/")
    at = urlsplit(host if "//" in host else "https://" + host)
    where = (at.hostname or "").casefold()
    return (where == name or where.endswith("." + name)) and (not path or (at.path.strip("/") + "/").startswith(path.strip("/") + "/"))


def wrong(app, stem=""):
    """Everything that is not right about a file, in plain words. An empty list is a good file."""
    out = []
    say = lambda x: x.get("say") if isinstance(x.get("say"), list) and x["say"] and all(isinstance(s, str) for s in x["say"]) else []
    if odd := set(app) - FIELDS["top"]:
        out.append(f"unknown: {', '.join(sorted(odd))}")
    if not isinstance(app.get("name"), str) or not app["name"].strip():
        return out + ["it needs a name"]
    for field in ("says", "exe", "site", "sources"):
        if not isinstance(app.get(field, []), list) or not all(isinstance(x, str) and x for x in app.get(field, [])):
            return out + [f"{field} is a list of texts"]
    if not app.get("exe") and not app.get("site"):
        out.append("it needs exe or site")
    if app.get("tried") not in (True, False):
        out.append("tried says whether somebody tried it in the real app: true or false")
    if not app.get("sources") or not all(x.startswith("https://") for x in app.get("sources", [])):
        out.append("sources needs the https address of the page that says so")
    out += [f"{x!r} is not the name of a program such as slack.exe" for x in app.get("exe", []) if not re.fullmatch(r"[^\\/:*?\"<>|]+\.exe", x) or x != x.casefold()]
    out += [f"{x!r}: a browser is not an app for here, use site" for x in app.get("exe", []) if x in BROWSERS]
    out += [f"{x!r} is not a site such as app.slack.com" for x in app.get("site", []) if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]+(?:/[\w./-]*\w)?", x)]
    out += [f"{x!r}: say names in small letters, as they are spoken" for x in app.get("says", []) if spoken(x) != x]
    if len(str(app.get("note", ""))) > 600:
        out.append("the note is longer than 600 letters, and every request waits for it")
    seen = {}
    for sort in ("place", "find", "do"):
        for x in app.get(sort, []):
            name = f"{sort} {(say(x) or ['?'])[0]!r}"
            if odd := set(x) - FIELDS[sort]:
                out.append(f"{name}: unknown: {', '.join(sorted(odd))}")
            if not say(x):
                out.append(f"{name}: say is a list of phrases")
            for s in say(x):
                if spoken(s) != s or not re.fullmatch(NAMES, s):
                    out.append(f"{name}: {s!r} is not written as it is heard; {spoken(s)!r} would be")
                elif sort == "do" and reflex.plain(s) != s:
                    out.append(f"{name}: {s!r} never arrives like that; {reflex.plain(s)!r} does")
                elif sort != "do" and re.match(rf"(?:{OPEN}|the|my|a|an) ", s):
                    out.append(f"{name}: only what it is, without {s.split()[0]!r}: that is added here")
                if sort == "do" and len(s.split()) < 2:
                    out.append(f"{name}: {s!r} is one word, which can mean anything")
                key = (sort, s)
                if key in seen:
                    out.append(f"{name}: {s!r} stands there twice")
                seen[key] = True
            if sort == "do":
                keys = x.get("keys")
                if not isinstance(keys, str) or not keyed(keys, bool(app.get("site")) and x.get("only") != "app"):
                    out.append(f"{name}: {keys!r} is no shortcut for here. With ctrl, or a key such as f6, and nothing that closes, cuts, pastes or types")
                if not isinstance(x.get("told"), str) or not x["told"].strip() or x["told"].strip()[-1:] in ".!":
                    out.append(f"{name}: told says what was done, without a full stop: Opened the search")
                if hit := next((m for s in [*say(x), str(x.get("told"))] if (m := STAKES.search(s))), None):
                    out.append(f"{name}: {hit[0]!r} is for the planner, which asks first. It cannot be a shortcut here")
                if x.get("only") not in (None, "app", "site") or x.get("only") and not (app.get("exe") and app.get("site")):
                    out.append(f"{name}: only is app or site, in a file that has both")
                if x.get("toggle") not in (None, True):
                    out.append(f"{name}: toggle is true or left out")
                elif x.get("toggle") and (hit := next((m for s in [*say(x), str(x.get("told"))] if (m := DIRECTION.search(s))), None)):
                    out.append(f"{name}: it goes both ways, so nobody may be told {hit[0]!r}. Say toggle or switch")
            else:
                url = x.get("url")
                if not isinstance(url, str) or not re.fullmatch(r"https://[^\s\"<>|^`\\]+", url) or "@" in urlsplit(url).netloc:
                    out.append(f"{name}: url is a whole https address")
                    continue
                if not any(on(url, site) for site in app.get("site", [])):
                    out.append(f"{name}: {url} is not on {' or '.join(app.get('site', [])) or 'a site of this file'}")
                if url.count("{}") != (sort == "find") or re.search(r"[{}]", url.replace("{}", "")) or "{}" in urlsplit(url).netloc:
                    out.append(f"{name}: " + ("the address holds {} once, where the words go" if sort == "find" else "a place has a fixed address, without {}"))
                for s in x.get("asks", []):
                    if not isinstance(s, str) or not re.fullmatch(r"[a-z]+(?: [a-z]+)+ \{\}", s):
                        out.append(f"{name}: {s!r}: two words or more and then {{}}, such as 'directions to {{}}'")
                if re.search(r"(?i)delet|log-?out|sign-?out|unsubscribe|checkout|deactivate", urlsplit(url).path + urlsplit(url).query):
                    out.append(f"{name}: an address that does something is not for here")
    if [x.get("main") for x in app.get("find", []) if "main" in x] not in ([], [True]):
        out.append("one find at most is the main one: main = true")
    if not any(app.get(x) for x in ("place", "find", "do", "note")):
        out.append("it knows nothing")
    if app.get("site") and not app.get("says") and (app.get("place") or app.get("find")):
        out.append("says is missing: the names of the site as he says them")
    return out


def load(folder=BOOK, log=lambda text: None):
    """Every good file. One that is broken is left out, and the others work on."""
    out = []
    for f in sorted(Path(folder).glob("*.toml")):
        try:
            app = tomllib.loads(f.read_text("utf-8"))
            if bad := wrong(app, f.stem):
                raise ValueError(bad[0])
            out.append(app)
        except (OSError, ValueError, TypeError, AttributeError) as e:
            log(f"the book about {f.stem} was left out: {e}")
    return out


class Book:
    """All files, turned round: from the words to what they mean. A look costs microseconds, because it is asked while he is still talking."""

    def __init__(self, apps):
        self.apps, self.places, self.finds, self.keys, self.asks, self.main = apps, {}, {}, {}, [], {}
        for app in apps:
            for name in app.get("says", []):
                if name not in reflex.ENGINES:          # those reflex.py searches, and it uses a tab that is open
                    self.main.update({name: (app, x) for x in app.get("find", []) if x.get("main")})
                for sort, to in (("place", self.places), ("find", self.finds)):
                    for x in app.get(sort, []):
                        for s in x["say"]:
                            to.setdefault((name, s), (app, x))
            self.asks += [(re.compile(re.escape(s[:-2]) + r"(?P<q>.+?)" + "".join(f"(?: (?:on|in|with) {re.escape(n)})?" for n in app.get("says", []))), app, x) for x in app.get("find", []) for s in x.get("asks", [])]
            for x in app.get("do", []):
                for s in x["say"]:
                    self.keys.setdefault(s, []).append((app, x))
        site = "|".join(sorted(map(re.escape, {n for n, _ in [*self.places, *self.finds]}), key=lambda x: (-len(x), x))) or r"(?!)"
        mains = "|".join(sorted(map(re.escape, self.main), key=lambda x: (-len(x), x))) or r"(?!)"
        self.whole = re.compile(rf"(?:search|look)(?: (?:on|in|through))? (?P<a>{mains}) for (?P<q>.+)|(?:search|look) for (?P<r>.+) (?:on|in) (?P<b>{mains})")
        self.open = re.compile(rf"{OPEN} (?:(?:the|my) )?(?:(?P<a>{site})(?:'s)? (?P<b>.+)|(?P<c>.+?) (?:on|in|at|from) (?:the |my )?(?P<d>{site}))(?: page)?")
        self.seek = [re.compile(x) for x in (
            rf"{SEEK}(?: (?:in|on|through))? (?:(?:the|my) )?(?P<n>{site})(?:'s)? (?P<s>.+?) for (?P<q>.+)",
            rf"{SEEK}(?: (?:in|on|through))? (?:(?:the|my) )?(?P<s>.+?) (?:on|in) (?:the |my )?(?P<n>{site}) for (?P<q>.+)",
            rf"{SEEK} for (?P<q>.+) (?:in|on) (?:(?:the|my) )?(?P<n>{site})(?:'s)? (?P<s>.+)")]

    def place(self, text):
        m = self.open.fullmatch(text)
        return m and self.places.get((m["a"], m["b"]) if m["a"] else (m["d"], m["c"]))

    def find(self, text):
        """Which search, and for what."""
        for rule in self.seek:
            if (m := rule.fullmatch(text)) and (hit := self.finds.get((m["n"], m["s"]))) and not reflex.NO_SEARCH.fullmatch(m["q"]):
                return *hit, m["q"]
        if (m := self.whole.fullmatch(text)) and not reflex.NO_SEARCH.fullmatch(q := m["q"] or m["r"]):
            return *self.main[m["a"] or m["b"]], q
        said = re.sub(r"^(?:get|give|show|find)(?: me)? (?:the )?", "", text)          # "directions to the airport" says it all without the name of a site
        return next(((app, x, m["q"]) for rule, app, x in self.asks if (m := rule.fullmatch(said)) and not reflex.NO_SEARCH.fullmatch(m["q"])), None)

    def key(self, text, app, address):
        """What this phrase means in the app in front. address: gives where the page is, and is asked only when a site has this phrase."""
        hits = [(a, x) for a, x in self.keys.get(text, ()) if self.here(a, app, address) and x.get("only") in (None, "site" if (app or "").casefold() in BROWSERS else "app")]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def here(book, app, address):
        app = (app or "").casefold()
        if app in book.get("exe", ()):
            return True
        return bool(app in BROWSERS and book.get("site") and (url := address()) and any(on(url, s) for s in book["site"]))

    def front(self, app, address):
        """The file about what is in front, the most exact one."""
        kept = []
        once = lambda: kept[0] if kept else kept.append(address()) or kept[0]
        fits = [a for a in self.apps if self.here(a, app, once)]
        return max(fits, key=lambda a: max(map(len, a.get("site", [""])), default=0), default=None)


def filled(url, said):
    """His words in the address: a space is %20 in its path and + behind the question mark."""
    return url.replace("{}", quote(said, safe="") if "?" not in url.partition("{}")[0] else quote_plus(said))


def account(url, here):
    """Google counts the accounts of a browser, /u/0 and /u/1: stay in the one that is in front."""
    a, b = re.match(r"(https://[^/]+/(?:[\w-]+/)*u/)\d+(?=/|$)", url), re.match(r"(https://[^/]+/(?:[\w-]+/)*u/)(\d+)(?=/|$)", here or "")
    return a[1] + b[2] + url[a.end():] if a and b and a[1] == b[1] else url


def about(app, web=False):
    """What the planner is told while this app is in front."""
    keys = "; ".join(f'{x["keys"]} {x["say"][0]}' for x in app.get("do", []) if x.get("only") in (None, "site" if web else "app"))
    return " ".join(x for x in (f"About {app['name']}:", app.get("note", "").strip(), f"Its own shortcuts, for key steps: {keys}." if keys else "") if x)[:900]


class Appbook:
    DO = {"appbook"}
    PROMPT = ""

    def __init__(self, host):
        self.host = host

    @cached_property
    def book(self):
        return Book(load(log=lambda text: self.host.log("note", text=text)))

    @staticmethod
    def where(window):
        """The address of the page in front, read only when somebody needs it."""
        def address():
            import page
            return page.address(window.at["window_id"])
        return lambda: getattr(window, "url", "") or address()

    def quick(self, text, window):
        t = reflex.plain(text)
        if hit := self.book.place(t):
            return dict(do="appbook", go=hit[1]["url"], told=f"Opened {hit[0]['name']}: {hit[1]['say'][0]}", more=True)
        if hit := self.book.find(t):
            app, x, said = hit
            return dict(do="appbook", go=filled(x["url"], self.as_said(said)), told=f"Searched {app['name']} for {self.as_said(said)}", more=True)
        if window is not None and t in self.book.keys and (hit := self.book.key(t, getattr(window, "app", ""), self.where(window))):
            return dict(do="appbook", keys=hit[1]["keys"], told=hit[1]["told"], more=True)
        return None

    def as_said(self, said):
        """"Memory leak in C++" as he wrote it: the plain words have lost the signs."""
        his = str(getattr(self.host, "asked", "") or "").split()[:60]
        for i in range(len(his)):
            for j in range(i + 1, len(his) + 1):
                if spoken(words.pluses(" ".join(his[i:j]))) == said:
                    return " ".join(his[i:j]).strip(" .,!?;:\"")
        return said

    def around(self):
        window = getattr(self.host.terppilot, "window", None)
        app = window is not None and self.book.front(getattr(window, "app", ""), lambda: getattr(window, "url", ""))
        return about(app, getattr(window, "app", "").casefold() in BROWSERS) if app else ""

    def told(self, step):
        return step.get("told") or "Done"

    def serve(self, step, window):
        from pc import Trouble
        pilot = self.host.terppilot
        known = {x["keys"] for a in self.book.apps for x in a.get("do", [])}
        if step.get("go"):
            if not any(on(str(step["go"]), s) for a in self.book.apps for s in a.get("site", [])):
                raise Trouble("that address is not in the book")
            pilot.check()
            pilot.window = self.host.desktop.go(account(step["go"], getattr(window, "url", "")), False, window)
            return None
        if window is None or step.get("keys") not in known:
            raise Trouble("there is no such shortcut in the book")
        web = hasattr(window, "tap")
        look = (lambda: (window.read().url, window.title, window.text)) if web else lambda: window.read().describe()
        was = look()
        pilot.act(dict(do="key", keys=step["keys"]), window)
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end:
            time.sleep(.05)
            if look() != was:
                return None
        raise Trouble(f"I pressed {step['keys']}, the app's own shortcut for that, but nothing changed that I can see")
