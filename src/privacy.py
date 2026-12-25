"""What TerpPilot keeps about him, and how it goes away again. In words for people: docs/PRIVACY.md, and lab/privacy_test.py holds the two together.

- Passwords, keys, card numbers and codes are taken out before a line is written to disk: clean().
- Apps and sites he named, and password managers, are never read, pictured, clicked or typed into: Names.
- Logs are deleted by themselves after a month. "Forget the last ten minutes" and "delete everything you have on me" do it at once.
"""
import ctypes as c
import json
import os
import re
import threading
import time
from ctypes import wintypes as w
from pathlib import Path
from urllib.parse import urlsplit

import meter
import parts
import pc
import reflex
import words
from native import k, u
from pc import Trouble

GONE = "(not kept)"
KEEP = 30                       # days a log stays, unless settings.json says "keep": another number. 0 keeps them

# Everything that is written into data/, what it is, and whether "delete everything you have on me" takes it.
FILES = [("calls", "call logs", True), ("agents.jsonl", "what other programs did", True), ("agents.old.jsonl", "what other programs did before", True),
         ("feedback.md", "complaints written down", True), ("memory.md", "things to remember", True), ("dictation.toml", "saved texts and how dictation writes", True), ("memory", "what I learned from how you ask, and your sticky notes", True), ("lists", "your lists and notes", True), ("tests.json", "what you missed when I tested you", True), ("agents_open.json", "agents that are not finished", True), ("timers.json", "timers", True), ("timers.unreadable.json", "a damaged copy of the timers", True),
         ("papers.db", "a copy of the text of your documents, to find answers in", True), ("habits.json", "routines, watches and schedules", True), ("habits.unreadable.json", "a damaged copy of the routines", True),
         ("calendar.json", "calendars I can read", True), ("media.json", "names of the clips made", True), ("usage.json", "how much was used, in numbers", True), ("system.json", "window layouts and the last file changes", True), ("winget.txt", "what winget wrote about the last program", True), ("menus", "menus of apps", True), ("addons-data", "what added add-ons and connected servers keep, and which skills you agreed to", True),
         ("agents", "an empty folder where new Codex chats start", False), ("settings.json", "the switches in the settings", False), ("settings.unreadable.json", "a damaged copy of them", False), ("setup.toml", "which parts it runs on", False), ("setup.before.toml", "the same, before the settings page changed it", False), ("choices.json", "what each choice on the settings page was set to", False),
         ("private.txt", "apps and sites to leave alone", False), ("agents.key", "the key for other programs, while that switch is on", False), ("callers.json", "which programs you let in", True), ("addons-read.json", "how each added add-on was when you switched it on", False), ("claude.key", "the key with which Claude Code asks him something, while that switch is on", False), ("obs.key", "the password of OBS", True), ("stream.json", "where you stream", True), ("words.txt", "your own list of words", False), ("games.txt", "programs you called a game, or not one", False), ("gaming.json", "how loud a game was, and whether pop-ups were on, before I changed it", False), ("choices.json", "which model each source last used", False),
         ("learned", "how many of the first tips are done", False), ("hints.json", "which tips he has had", False), ("shell.json", "where the bar sits", False), ("captions.json", "how large and how high captions stand", False), ("port", "where other programs reach me on this PC, when the usual port was taken", False), ("shell-*", "the bar's own browser profile", False),
         ("window", "the same, without Electron", False), ("news.json", "which version of me is the newest, and when I looked", False), ("changed", "my own files that you had changed, from before an update", False), ("windows.json", "how your Windows settings were before I changed them", False), ("addons", "add-ons he put there", False)]
FILES.append(("deaf.json", "which programs hear keys only in a way of their own", True))
FILES.append(("games.key", "the key with which your games tell me your numbers", True))
FILES.append(("backups", "the plans for your backups, which stop with them", True))
FILES.append(("phones.json", "which phones you paired", True))
FILES.append(("phone.pem", "the certificate of the page for your phone, while that switch is on", False))
FILES.append(("trouble.txt", "what went wrong in the window of the bar", True))

# ---- secrets --------------------------------------------------------------
BOX = re.compile(r"(?i)pass ?(?:word|code|phrase)|\bpin\b|\bcv[vc]2?\b|security code|card (?:number|no)|\botp\b|one[- ]time|verification code|(?:2fa|two[- ]factor|authenticat\w+|auth) code|"
                 r"social security|\bssn\b|(?:secret|private|api|access|recovery) (?:key|token|code)|(?:seed|recovery|secret) (?:phrase|words)|\biban\b|account number|routing number")
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY-----.*?(?:-----END [\w ]*-----|$)|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|"
                  r"\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?|\b(?:hf|npm)_\w{20,}|(?<=bearer )[\w.~+/=-]{12,}|\b[0-9a-f]{64}\b|\b[1-9A-HJ-NP-Za-km-z]{85,90}\b|"
                  r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)", re.I | re.S)
CALENDAR = re.compile(r"(?i)/ical/[^\s/]+/private-[^\s/\"]+|/published/2/[^\s?\"]+|/owa/calendar/[^\s\"]+|/calendar/v1/url/[^\s\"]+")        # the private address of a calendar at Google, Apple, Outlook and Proton: whoever has it can read all of it
SETS = re.compile(r"(?i)\b(\w*(?:secret|token|passw(?:or)?d|api_?key|access_?key|private_?key)\w*[\"']?\s?[=:]\s?[\"']?)(?=[^\s\"']*\d)[^\s\"']{8,}")          # DB_PASSWORD=..., "apiKey": "...", as in settings files and terminals
LINK = re.compile(r"(?i)([?&#](?:access_token|token|id_token|key|api_?key|secret|password|pwd|code|sig|signature|auth|session)=)[^&#\s\"]+")
CARD = re.compile(r"(?<![\d.])[2-6]\d(?:[ -]?\d){11,14}(?![\d.])")
SOCIAL = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_N = r"(?:\d|zero|oh|one|two|three|four|five|six|seven|eight|nine)"
CODE = re.compile(r"(?i)(?<!error )(?<!exit )(?<!status )(?<!zip )(?<!area )(?<!country )\b((?:code|otp|pin|passcode|verification|2fa)\b[^\d\n]{0,24}?\b)(?:\d{4,8}|\d{3}[ -]\d{3})\b|\b\d{4,8}\b(?= is (?:your|the|my) [\w ]*code)")
SAID = re.compile(r"(?i)\b((?:password|passcode|passphrase|(?:seed|recovery|secret) (?:phrase|words)|(?:secret|private|api) key|security code|cv[vc]|card number|social security number)s?(?: (?:for|to|of|on) [\w' ]{1,30}?)?"
                  r"(?: is| was| are|'s|:| =| should be)|\b(?:pin|code)(?: is|:| =)(?= ?" + _N + r"))(?!\s*(?:wrong|not|in|on|incorrect|required|too|saved|empty|missing|invalid|expired|correct|the same|there|being|hidden)\b)\s*[^\n]+?(?=[.!?](?:\s|$)|[\"\n]|$)")
INTO = re.compile(r"(?i)\b((?:type|enter|put|write|fill in|paste|set)\b )[^\n]{1,80}?( (?:in|into|as|for|to)\b[^\n.]{0,24}?\b(?:password|passcode|pin|cv[vc]|security code|card number|one[- ]time code|verification code)\b)")
WITH = re.compile(r"(?i)\b((?:password|passcode|passphrase)(?: to| as| with)? )(?=[^\s\"]*\d)[^\s\"]{4,}")          # "log in with password hunter2"
HINT = re.compile(r"(?i)\d{4}|\d{3}-\d\d|[\w-]{18}|pass|\bpin\b|code|\bcv|\botp|key|phrase|words|secret|social|bearer|token|://")       # without any of these there is nothing to look for
typed = set()                   # what went into a password box since the start; in memory only, so that no later line repeats it


def luhn(text):
    d = [int(x) for x in re.sub(r"\D", "", text)][::-1]
    return sum(d[::2]) % 10 == -sum(sum(divmod(2 * x, 10)) for x in d[1::2]) % 10


def scrub(text):
    """The same text without what nobody should find in a file."""
    for t in typed:
        text = text.replace(t, GONE)
    if not HINT.search(text):
        return text
    text = SETS.sub(r"\1" + GONE, LINK.sub(r"\1" + GONE, KEYS.sub(GONE, CALENDAR.sub("/" + GONE, text))))
    text = CARD.sub(lambda m: GONE if luhn(m[0]) else m[0], SOCIAL.sub(GONE, text))
    text = WITH.sub(r"\1" + GONE, INTO.sub(r"\1" + GONE + r"\2", SAID.sub(r"\1 " + GONE, text)))
    return CODE.sub(lambda m: (m[1] or "") + GONE, text)


def clean(x):
    """scrub() for everything in a line of a log."""
    return scrub(x) if isinstance(x, str) else {key: clean(v) for key, v in x.items()} if isinstance(x, dict) else [clean(v) for v in x] if isinstance(x, (list, tuple)) else x


def secret(text):
    return scrub(text) != text


# ---- apps and sites that are left alone ------------------------------------
MANAGERS = re.compile(r"1password|bitwarden|keepass|lastpass|dashlane|proton ?pass|nordpass|enpass|roboform|keeper ?password", re.I)
VAULTS = re.compile(r"(?i)^(?:chrome|edge|brave|vivaldi|opera)://(?:password-manager|settings/(?:passwords|payments))|^about:logins\b|//(?:[\w-]+\.)*(?:1password\.(?:com|ca|eu)|vault\.bitwarden\.(?:com|eu)|app\.dashlane\.com|pass\.proton\.me|passwords\.google\.com|lastpass\.com/vault)\b")
# Behind these stand many sites, or the word is in every second title: outlook.live.com is Outlook, and not all that is live
SHARED = {"google", "live", "office", "cloud", "web", "pages", "github", "substack", "blogspot", "wordpress", "tumblr", "notion", "slack", "atlassian", "sharepoint"}
u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
flat = lambda text: " ".join(re.sub(r"[^\w]+", " ", words.pluses(re.sub(r"(?i)\.exe$", "", str(text or "")))).casefold().split())


class Names:
    """The list he makes, one name per line in data/private.txt. "not Bitwarden" opens a password manager again."""

    def __init__(self, path=None):
        self.path, self.stamp, self.list, self.free, self.tests = path and Path(path), None, [], set(), []
        self.sites, self.programs = {}, {}      # window -> its title and address when it was last read; (window, process) -> program

    def all(self):
        try:
            stamp = self.path.stat().st_mtime_ns if self.path else None
        except OSError:
            stamp = None
        if stamp != self.stamp:
            try:
                lines = [x.strip() for x in self.written().splitlines()] if stamp else []
            except OSError:                     # another program has it open: what was private stays private
                return self.list
            self.list = [x for x in lines if x and not x.startswith("#") and not x.casefold().startswith("not ")]
            self.free = {flat(x[4:]) for x in lines if x.casefold().startswith("not ")}
            self.tests, self.stamp = [(n, *self.test(n)) for n in self.list], stamp
        return self.list

    def written(self):
        """He may have saved it with any editor, and an odd byte must not stop every window from being read."""
        raw = self.path.read_bytes()
        try:
            return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        except UnicodeDecodeError:
            return raw.decode("cp1252", "replace")

    @staticmethod
    def test(name):
        """How this name is found in a title and in an address. "Chase", "chase.com" and "https://chase.com" are the same thing."""
        site = re.fullmatch(r"(?i)(?:https?://)?(?:www\.)?((?:[\w-]+\.)+[a-z]{2,})/?", name.strip())
        home = site[1].casefold() if site else (urlsplit(reflex.HOMES.get(name.strip().casefold(), "")).hostname or "").removeprefix("www.")
        own = re.sub(r"\.(?:com?|org?|net?|gov|gouv|gob|gv|edu|ac)(?=\.\w\w$)", "", site[1].casefold()).split(".")[:-1] if site else [name]        # "secure", "chase"
        plain = flat(max(own, key=len) if own[-1] in SHARED else own[-1])
        return plain, re.compile(rf"\b{re.escape(plain)}\b"), home, plain.replace(" ", "")

    def hides(self, app="", title="", url=""):
        """The name on his list that this is, or nothing."""
        names, program = self.all(), flat(app)
        if (m := MANAGERS.search(str(app or ""))) and flat(m[0]) not in self.free:
            return m[0]
        if VAULTS.search(url or "") and not any(f.replace(" ", "") in url.casefold() for f in self.free):
            return "a password manager"
        if not names:
            return None
        shown = words.site(title)        # "Google" is a site here, and not every window of Google Chrome
        said, host = flat(shown), (urlsplit(url or "").hostname or "").casefold()
        ends = {flat(p) for p in re.split(r" [-|\u2013\u2014/] | \u2022 ", str(title or ""))} | ({flat(title).split()[-1]} if shown != str(title or "") else set())
        for name, plain, words_, home, joined in self.tests:
            if plain and (words_.search(program) or joined == program.replace(" ", "") or plain in ends or len(joined) > 2 and words_.search(said) or
                          home and (host == home or host.endswith("." + home)) or joined in (host.replace("-", "").split(".")[:-1] or [host])):
                return name
        return None

    def shut(self, hwnd, url=None):
        """Is this window private right now? url: its address, for whoever has just read it; it holds until the title changes."""
        if not hwnd:
            return None
        pid, title = w.DWORD(), c.create_unicode_buffer(300)
        u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
        u.GetWindowTextW(w.HWND(hwnd), title, 300)
        if url is not None:
            self.sites[hwnd] = title.value, url
        old = self.sites.get(hwnd, ("", ""))
        if old[1] and old[0] != title.value:    # another title: the same site or another one? Only the address says it
            if self.list or self.hides("", old[0], old[1]):
                import page                     # here, because it needs this file
                self.sites[hwnd] = old = title.value, page.address(hwnd) or old[1]
        if (hwnd, pid.value) not in self.programs:
            self.programs[hwnd, pid.value] = program(pid.value)
        return self.hides(self.programs[hwnd, pid.value], title.value, old[1] if old[0] == title.value else "")

    def add(self, name):
        name = " ".join(str(name or "").split())[:60]
        if len(flat(name)) < 1 or flat(name) in ("it", "this", "that", "me", "him", "her", "them", "us", "you", "everything", "anything"):
            raise Trouble("say which app or site")
        if not self.hides(name, name):
            self.write(self.lines() + [name])
        return name

    def drop(self, name):
        want, left = flat(name), self.lines()
        rest = [x for x in left if flat(x) != want and self.test(x)[0] != want]
        if MANAGERS.search(str(name)) and want not in self.free:
            rest.append("not " + MANAGERS.search(str(name))[0])
        if rest == left:
            raise Trouble(f"{str(name)[:60]} is not on the private list")
        self.write(rest)

    def lines(self):
        self.all()
        return [x for x in self.written().splitlines() if x.strip()] if self.path.exists() else []

    def write(self, lines):
        pc.keep(self.path, "".join(x + "\n" for x in lines))
        self.stamp = None


def file(pid):
    """The file a running program was started from."""
    k.OpenProcess.restype, name, size = w.HANDLE, c.create_unicode_buffer(500), w.DWORD(500)
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    k.QueryFullProcessImageNameW(w.HANDLE(h), 0, name, c.byref(size))
    k.CloseHandle(w.HANDLE(h))
    return name.value


def program(pid):
    return file(pid).rsplit("\\", 1)[-1]


names = Names()                 # the session puts his file here
CLOSED = "it is private: he asked for {} to be left alone"


# ---- what is on disk ---------------------------------------------------------
def cut(path, stays):
    """Rewrite a file with only the lines that stay. Gives how many went."""
    try:
        lines = path.read_text("utf-8", "replace").splitlines(True)
    except FileNotFoundError:
        return 0
    left = [x for x in lines if stays(x)]
    if left and len(left) < len(lines):
        new = path.with_suffix(".cut")
        try:
            new.write_text("".join(left), "utf-8")
            new.replace(path)
        finally:
            new.unlink(missing_ok=True)
    elif lines and not left:
        path.unlink()
    return len(lines) - len(left)


def when(line):
    """The time a line was written: a call log's, agents.jsonl's or feedback.md's. A line that does not say is old."""
    try:
        if line.startswith("- "):
            return time.mktime(time.strptime(line[2:18], "%Y-%m-%d %H:%M")) + 59        # to the minute, so rather one line too many
        at = json.loads(line)["at"]
        return float(at) if not isinstance(at, str) else time.mktime(time.strptime(at, "%Y-%m-%d %H:%M:%S"))
    except (ValueError, KeyError, TypeError):
        return 0.0


def tidy(data, days):
    """The logs that are older than this many days go."""
    if not days:
        return 0
    old, n = time.time() - days * 86400, 0
    for path in [*data.glob("calls/*.jsonl"), *data.glob("menus/*.json")]:
        try:
            if path.stat().st_mtime < old:
                path.unlink()
                n += 1
        except OSError:                         # another program has it open; there is a next time
            pass
    return n + sum(cut(data / name, lambda x: when(x) >= old) for name in ("agents.jsonl", "agents.old.jsonl"))


def leaves(setup=None):
    """What leaves this PC, for saying out loud. The settings page says the same."""
    s = setup or parts.now()
    if parts.stays(s) and not s["addons"].get("extra") and not parts.addons(["servers"], s):
        return "Nothing. The model, the voice and the ears are all on this PC." + (" Only when you ask for the weather, the town goes to Open-Meteo.com." if parts.addons(["weather"], s) else "")
    return parts.leaves(s) + " Password boxes and private apps are never read."


# ---- what he can say ---------------------------------------------------------
YOURS = r"(?:(?:on|about|of|from) (?:me|us))"
ALL = re.compile(rf"(?:delete|erase|wipe|forget|clear|remove) (?:everything|all|all of it|all the (?:data|stuff)|anything|whatever)(?: that)? (?:you(?:'ve| have| ever)? ?(?:know|got|saved|kept|stored|remember|collected|recorded)?(?: {YOURS})|about me)|"
                 r"(?:delete|erase|wipe|clear) (?:all )?(?:your|the) (?:whole |entire )?(?:memory|logs|call logs|data) (?:on|about|of) me")
LAST = re.compile(r"forget (?:about )?(?:(?:everything|all|what|whatever|anything)(?: that)? ?(?:(?:i|we|you) (?:just )?(?:said|did|heard|saw|asked|talked about)(?: and did)? ?)?)?(?:(?:in|from|for|during|of|since) )?"
                  r"(?:(?:the )?(?:last|past) (?P<span>[\w. ]{2,40})|(?P<today>today)|this (?P<call>call|conversation|chat))")
HAVE = re.compile(rf"what (?:do|did|have) you (?:have |got |keep |kept |store |stored |save |saved |written down ?)+{YOURS}")
WHERE = re.compile(r"(?:what (?:leaves|goes out of|do you send (?:out|from|off)) (?:this|my|the) (?:pc|computer)|where does my (?:data|voice) go|what (?:data )?do you send (?:out|to \w+))")
HIDE = re.compile(r"(?:(?:don't|do not|never) (?:ever )?look (?:at|into|in)|stay out of|keep out of) (?:my |the (?=[\w. ]+ (?:app|site|website|window|page)s?$))?(?P<name>(?!the |any )[\w.&+' -]{1,40}?)(?: (?:app|site|website|window|tab|page|account)s?)?(?: again| anymore| ever| please)?")
THIS = re.compile(r"(?:(?:don't|do not|never) (?:ever )?look at this (?P<a>app|site|website|window|page|tab)|this (?P<b>app|site|website|window|page|tab) is private)")
SHOW = re.compile(r"(?:you (?:can|may) look (?:at|into|in) (?:my |the )?(?P<a>[\w.&+' -]{1,40}?)(?: again| now)?|(?P<b>[\w.&+' -]{1,40}?) is(?:n't| not) private (?:anymore|any more|any longer))")
LIST = re.compile(r"(?:what|which) (?:apps|sites|apps and sites|windows)?(?: are| is|'s)? ?(?:private|on (?:my|the) private list)|what(?: is|'s) private|(?:show me |read me )?(?:my|the) private list")


class Sure(dict):
    """A step that his own words were, exactly. One that a model wrote is never this."""


class Privacy:
    DO = {"privacy"}
    SHORT = '''privacy: {"do":"privacy","act":"forget","for":"10 minutes"} {"do":"privacy","act":"hide","name":"Chase"} never look at it. "act":"have" for "what do you know about me", "act":"where" for "what leaves this PC".'''
    WHEN = re.compile(r"(?i)\b(?:(?:delete|erase|clear|forget)\b.*\b(?:heard|said|talked|know about me)|wipe|forget everything|look at .* again)\b")          # his words that need all of PROMPT at once
    PROMPT = '''
    {"do":"privacy","act":"forget","for":"10 minutes"}  (or "today", "call") erases what was lately said and done; "wipe" everything kept about him. "hide" with "name":"Chase": never look at that app or site, "show" lifts it, "list". "have": what is kept, "where": what leaves this PC
    '''

    def __init__(self, host):
        self.host, self.off, self.began = host, threading.Event(), time.time()
        threading.Thread(target=self.daily, daemon=True).start()

    def daily(self):
        while True:
            try:
                n = tidy(Path(self.host.data), self.days())
                if n:
                    self.host.log("tidy", gone=n)
            except OSError as e:
                self.host.log("note", text=f"tidy: {e!r}"[:200])
            if self.off.wait(86400):
                return

    def days(self):
        try:
            days = json.loads((Path(self.host.data) / "settings.json").read_text("utf-8")).get("keep", KEEP)
            return days if type(days) in (int, float) and days >= 0 else 0
        except FileNotFoundError:
            return KEEP
        except (OSError, ValueError, AttributeError):       # it may say that he wants to keep them
            return 0

    def quick(self, text, window):
        if ALL.fullmatch(text):
            return dict(do="privacy", act="wipe")
        if (m := LAST.fullmatch(text)) and (m["today"] or m["call"] or self.seconds(m["span"])):
            return Sure(do="privacy", act="forget", **{"for": m["span"] or m["today"] or "call"})
        for act, rule in (("have", HAVE), ("where", WHERE), ("list", LIST)):
            if rule.fullmatch(text):
                return dict(do="privacy", act=act)
        if THIS.fullmatch(text):
            return dict(do="privacy", act="hide", name="", this=True) if window is not None else None
        if (m := SHOW.fullmatch(text)) and (names.hides(m["a"] or m["b"], m["a"] or m["b"])):
            return dict(do="privacy", act="show", name=m["a"] or m["b"])
        if m := HIDE.fullmatch(text):
            name = re.sub(r" (?:dot )?(com|org|net|io|ai|gg|dev|tv|co|app|edu|gov)$", r".\1", re.sub(r"(?<=\w) plus plus$", "++", m["name"]))
            if "." in name or name in reflex.HOMES or self.host.desktop.has(name) or self.facing(name, window):         # "don't look at my handwriting" is no app
                return dict(do="privacy", act="hide", name=name)
        return None

    @staticmethod
    def facing(name, window):
        """Is this the site in front? Then its page does not go to the brain first, with the very words that forbid it."""
        import page                             # here, because it needs this file
        hwnd = (getattr(window, "at", None) or {}).get("window_id")
        host = urlsplit(page.address(hwnd)).hostname if hwnd and page.modern(hwnd) else ""
        return flat(name).replace(" ", "") in (host or "").replace("-", "").split(".")[:-1]

    @staticmethod
    def seconds(span):
        """How long "ten minutes", "half hour" or "2 days" is, or nothing."""
        span = re.sub(r"^(?:couple of|couple|few) ", "3 ", re.sub(r"^half hour$", "half an hour", str(span or "").strip().casefold()))
        if m := re.fullmatch(r"(?:(\w+) )?(day|week|month)s?", span):
            n = reflex.number(m[1]) if m[1] and m[1] not in ("a", "one") else 1
            return n and n * dict(day=1, week=7, month=30)[m[2]] * 86400
        got = reflex.clock("timer for " + ("an " if span == "hour" else "a " if span in ("minute", "second") else "") + span)
        return got and got[0]

    def serve(self, step, window):
        act = str(step.get("act"))
        do = dict(forget=self.forget, wipe=self.wipe, hide=self.hide, show=self.show, list=self.list, have=self.have, where=lambda *_: leaves()).get(act)
        if do is None:
            raise Trouble(f"{act!r} is not something I can do here")
        return do(step, window)

    # ---- private apps and sites
    def hide(self, step, window):
        name = names.add(self.this(window) if step.get("this") else step.get("name"))
        self.host.push(t="note", text=f"Private: {name}")
        return f"Okay, I leave {name} alone from now on. I cannot read it, picture it or click in it until you say otherwise."

    @staticmethod
    def this(window):
        """The site in a browser, the program anywhere else."""
        already = names.shut(window.at["window_id"])
        if already:
            return already
        program = flat(window.app)
        if program + ".exe" in reflex.BROWSERS:
            host = urlsplit(window.read().url).hostname or ""
            if "." not in host:
                raise Trouble("there is no site in this tab")
            return host.removeprefix("www.")
        return window.read().title.split(" - ")[-1] if program == "applicationframehost" else program.title()      # apps from the Store all run in that one

    def show(self, step, _):
        name = names.hides(step.get("name"), step.get("name")) or step.get("name")
        if not self.host.approve(f"Let me look at {name} again", "It is on your private list"):
            raise Trouble("it stays private")
        names.drop(name)
        return f"Okay, I can look at {name} again."

    def list(self, *_):
        return ("Private: " + ", ".join(names.all()) + ", and password managers." if names.all() else "Only password managers are private. Say never look at, and the name of an app or a site.")

    # ---- forgetting
    def have(self, *_):
        found = self.found()
        return ("On this PC: " + ", ".join(found) + ". Say delete everything you have on me, and it goes. " if found else "Nothing is kept about you on this PC. ") + (f"Logs go by themselves after {self.days():g} days." if self.days() else "Logs stay until you delete them.")

    def found(self):
        """What there is, in his words: "12 call logs", "1 timer"."""
        data, s, out = Path(self.host.data), self.host.s, []
        habits = getattr(self.host.addons.get("habits"), "state", {})
        count = dict(zip(("memory.md", "timers.json", "calendar.json", "calls", "habits.json"), (len(s.notes.all()), len(s.timers.list) + len(s.timers.ringing), len(getattr(self.host.addons.get("agenda"), "feeds", "?")), len(list(data.glob("calls/*.jsonl"))),
                                                                                    sum(len(habits.get(x, ())) for x in ("routines", "watchers", "schedules")))))
        for name, what, goes in FILES:
            n = count.get(name)
            if goes and (data / name).exists() and n != 0:
                out.append(f"{n} " + (re.sub(r"s\b", "", what, count=1) if n == 1 else what) if n and name != "habits.json" else what)
        return out

    def wipe(self, step, _):
        found = self.found()
        if not self.host.approve("Delete everything I have on you", (", ".join(found) or "what I still know from today") + ". It cannot be undone"):
            raise Trouble("nothing was deleted")
        s, data, habits, media = self.host.s, Path(self.host.data), self.host.addons.get("habits"), self.host.addons.get("media")
        self.lately(0)
        if s.timers.ringing:                    # what nobody has answered yet stands in the same file
            s.timers.ringing = []
            self.host.push(t="rung", text="")
        lost, _ = self.agents(0)                # the file goes below
        s.timers.put([])                        # Windows' own reminders for them go as well
        if habits:
            habits.late.drop()
            with habits.lock:
                habits.state.update(routines={}, watchers=[], schedules=[], missed=[], late=[])
                habits.names, habits.live = {}, {}
            pc.k.SetEvent(habits.wake)          # and those for what was planned, at once
            habits.show()
        if backup := self.host.addons.get("backup"):
            backup.forget()                     # Windows' scheduler would go on with them
        if media:
            media.kept = dict(made=[], renames=[])
        if papers := self.host.addons.get("papers"):
            papers.forget()
        if system := self.host.addons.get("system"):
            system.kept, system.found, system.every = dict(layouts={}, done=[]), [], []
        if agenda := self.host.addons.get("agenda"):
            agenda.forget()
        if stream := self.host.addons.get("onair"):
            stream.state, stream.on = {}, None
        line = getattr(s, "phones", None)
        own = bool(line) and line.desk.mine()   # he asked for this from a phone: ending its request would end this
        for one in line.list() if line else ():         # they are let in from memory, so the file alone is not enough
            try:
                line.remove(one["id"], halt=not own)
            except Exception:
                pass                            # it is out already, and a file that stays is told below
        left = [name for name, _, goes in FILES if goes and not self.gone(data / name)]
        left += self.notes(0)
        if left:
            raise Trouble(f"most of it is deleted, but another program is holding {', '.join(left)}")
        if memory := self.host.addons.get("memory"):
            memory.show()                       # an open panel is empty now, too
        return "Done, everything I had on you is deleted." + lost + self.elsewhere()

    def notes(self, since):
        """What he asked the background agents. Their notes are there also while they are switched off."""
        if agents := self.host.addons.get("workers"):
            return agents.forget(since)
        import workers                          # here, because it needs more than this file does
        return workers.clear(str(self.host.data), since)

    def agents(self, since):
        """What was said to the other AI apps from then on, and what is on its way there."""
        agents = self.host.addons.get("agents")
        return agents.forget(since) if agents else ("", True)

    def gone(self, path):
        """Deletes a file, or a folder with what is in it. Never follows a link out of the folder."""
        try:
            if path.is_dir() and not os.lstat(path).st_file_attributes & 0x400:
                for p in list(path.iterdir()):
                    self.gone(p)
                path.rmdir()
            elif path.exists():
                path.rmdir() if path.is_dir() else path.unlink()
        except OSError:                         # the log of this call is open, and empty already
            return all(p == self.writing() for p in (path.glob("*") if path.is_dir() else [path]))
        return True

    def writing(self):
        f = self.host.s.file
        return Path(f.name) if f else None

    def forget(self, step, _):
        what, now = str(step.get("for") or ""), time.time()
        if what in ("call", "conversation"):
            log = self.writing()
            if log is None:
                raise Trouble("no call is open")
            since = when(log.read_text("utf-8", "replace").partition("\n")[0]) or now
        elif what == "today":
            since = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        elif (n := self.seconds(re.sub(r"^(?:the )?(?:last|past) ", "", what))):
            since = now - n
        else:
            raise Trouble("say how far back, in minutes or hours")
        told = "today" if what == "today" else "this call" if what in ("call", "conversation") else "the last " + re.sub(r"^(?:the )?(?:last|past) ", "", what)
        if (not isinstance(step, Sure) or since < now - 86400 or self.host.s.from_phone()) and not self.host.approve(f"Forget {told}", "It goes out of every log and cannot be undone"):
            raise Trouble("nothing was forgotten")
        s = self.host.s
        undated = since < self.began and [n for n in s.notes.all() if n not in s.notes.new]
        held, (lost, done) = self.lately(since), self.agents(since)
        held += [] if done else ["agents_open.json"]
        if memory := self.host.addons.get("memory"):
            memory.show()
        if held:
            raise Trouble(f"I forgot {told}, but another program is holding {', '.join(held)}.{lost}".rstrip("."))
        return f"Done, I forgot {told}." + lost + (" What you told me to remember before I last started has no date, so that stays." if undated else "") + self.elsewhere()

    def elsewhere(self):
        who = sorted({dict(Anthropic="Claude", OpenAI="ChatGPT").get(to, "your model service") for to in (*(parts.goes(parts.now()[r]) for r in ("brain", "thinker")), "OpenAI" if parts.now()["voice"]["use"] == "chatgpt" else "") if to})
        return f" What already went to {' and '.join(who)} is there under their rules, I cannot take that back." if who else ""

    def lately(self, since):
        """Everything from then on: on disk, in memory, and in the conversations with the models. Gives the files that another program would not let go of."""
        s, data, held = self.host.s, Path(self.host.data), []
        import agentlog, sent                   # here, because they need this file
        sent.BOOK.forget(since)
        agentlog.BOOK.forget(since)
        if s.file:                              # Windows does not let go of a file that is open
            path = self.writing()
            s.file.close()
            try:
                cut(path, lambda x: when(x) < since)
            except OSError:
                held.append(path.name)
            finally:
                s.file = open(path, "a", encoding="utf-8")
        for path in [*data.glob("calls/*.jsonl"), data / "agents.jsonl", data / "agents.old.jsonl", data / "feedback.md"]:
            try:
                if path != self.writing() and path.exists() and path.stat().st_mtime >= since:
                    cut(path, lambda x: when(x) < since)
            except OSError:
                held.append(path.name)
        try:
            for note, at in list(s.notes.new.items()):
                if at >= since and note in s.notes.all(True):
                    s.notes.drop(note)
        except Trouble:
            held.append(s.notes.path.name)
        since or meter.book.forget()
        past = s.terppilot.past
        with past.lock:
            past.done = [d for d in past.done if d.at < since]
        s.recent, s.handed, s.outcome, s.last, s.raw, s.kept, s.piece, s.lastly, s.rest = [], [], None, None, "", "", ("", 0.0), "", None
        for name, a in self.host.addons.items():
            if name == "habits":
                a.recent = [r for r in a.recent if r[0] < since]
            elif name == "system":
                a.clip.past.clear()             # it does not know when something was copied
                a.pulse.forget(since)
                a.found, a.every, done = [], [], a.kept["done"]
                a.kept["done"] = [x for x in done if x["at"] < since]
                try:
                    len(done) > len(a.kept["done"]) and a.save()
                except Trouble:
                    held.append("system.json")
            elif name == "listen":
                a.forget()
            elif name in ("inbox", "hearsay", "captions"):
                a.forget()
            elif name == "memory":
                held += a.lately(since)
            elif name == "narrate":
                a.forget(since)
            elif name in ("lists", "pins", "quiz"):
                held += a.lately(since)
            elif name == "rest":
                a.plan = a.kept = a.open = None
            elif name == "weather" and not a.lately(since):
                held.append("weather.json")
            elif name == "teach":
                a.draft = a.fresh = None        # what he showed and has not kept
            elif name == "servers":
                a.forget()
        held += self.notes(since)
        out = s.outside                         # what other programs asked for, and what they saw
        if not out.now:
            old, out.brain = out.brain, None
            out.known.clear()
            if old:
                old.close()
        s.goals = 10 ** 6                       # after this request the planner gets a clean memory
        threading.Thread(target=self.fresh, args=(s,), daemon=True).start()
        return held

    def fresh(self, s):
        """New conversations with the models. The old ones know what he wants forgotten."""
        for m in self.host.minds.values():
            with m.lock:
                old, m.real = m.real, None
            if old:
                old.close()
        try:
            s.renew()
        except Exception as e:
            s.thinker = None                    # started again when it is needed
            s.log("note", text=f"no new thinker yet: {e!r}"[:200])
        if parts.now()["voice"]["use"] != "chatgpt":
            return
        time.sleep(1.5)                         # the live voice still has to say that it is done
        end = time.time() + 20
        while time.time() < end and (s.active or s.speaking or s.pending):
            time.sleep(.2)
        if s.state == "live":
            self.host.push(t="again", fresh=True)

    def told(self, step):
        return dict(forget="Forgot it", wipe="Deleted everything", hide=f"Private: {step.get('name') or 'this'}", show=f"Not private any more: {step.get('name')}").get(step.get("act"), "Looked at what is kept")

    def around(self):
        return ""

    def stop(self):
        pass

    def close(self):
        self.off.set()
