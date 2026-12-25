"""Other languages than English. What it knows of each one is in languages.toml or in a file of its own in languages/, and nothing of any language is in here.

A short command becomes the English one: "abre YouTube" is "open YouTube", and from there on everything works as it always did. What is
not in the file stays as it was said, and the brain understands it anyway. Stop, yes and no are never translated and never guessed:
only the words in the file count. While the language is English every function here is over at once.
"""
import functools
import re
import tomllib
import unicodedata
from pathlib import Path

LISTS = "please yes no stop go risky first link and the orders asks tells points more nothing line paragraph".split()
WRONG = []              # what is the matter with the file, for the settings page and the test


def read():
    """The languages of languages.toml and of the files in languages/. One that is not whole is left out, and without languages.toml there is English."""
    try:
        found = tomllib.loads(Path(__file__).with_name("languages.toml").read_text("utf-8"))
    except (OSError, ValueError) as e:
        WRONG.append(f"languages.toml cannot be read: {str(e)[:120]}")
        return {}
    for file in sorted(Path(__file__).with_name("languages").glob("*.toml")):         # one language each, called by its letters
        try:
            found.setdefault(file.stem, tomllib.loads(file.read_text("utf-8"))[file.stem])
        except (OSError, ValueError, KeyError) as e:
            WRONG.append(f"languages/{file.name} cannot be read: {str(e)[:120]}")
    for c, d in list(found.items()):
        d = d if isinstance(d, dict) else {}
        lacks = [k for k in LISTS if not (isinstance(d.get(k), list) and d[k] and all(isinstance(x, str) and x.strip() for x in d[k]))]
        lacks += [k for k, kind in dict(name=str, english=str, windows=int, numbers=dict, do=dict, says=dict).items() if not isinstance(d.get(k), kind)]
        if lacks:
            WRONG.append(f"languages.toml: [{c}] is left out, because of {', '.join(lacks)}")
            del found[c]
    return found


ALL = read()
FILES = {c for c in ALL if c not in ("es", "de", "fr", "pt", "it")}           # those with a file of their own
code = "en"             # the language in force
pick = "en"             # what he chose: one of them, or "any" for the one he speaks
asked = False           # a question of ours is open. The language stays what it is until it is answered
SURE = .8               # how certain the ears have to be before the language changes
PACKED = "\u0e01-\u0e30\u0e32\u0e33\u0e40-\u0e46\u3005-\u3007\u3041-\u3096\u309d-\u309f\u30a1-\u30fa\u30fc-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"         # Thai, Japanese, Chinese: no space stands between the words there
ENDS = re.compile(rf"(?<=[.!?\u2026])(?:\s+|(?=[{PACKED}]))")
NAME = r"terp?[ -]?pilot|terp"          # its own name, however the ears write it


def use(choice):
    """His choice on the settings page. Anything unknown is English."""
    global code, pick
    for c in [c for c in ALL if choice in (c, "any" if c not in FILES else None)]:             # made ready now, not with the first command. The others when he speaks one of them: all at once would take many seconds
        ready(c)
    pick = choice if choice in (*ALL, "any") else "en"
    code = "en" if pick == "any" else pick


def ready(c):
    """Can this one be used? One that cannot is left out for good."""
    try:
        return bool(c == "en" or known(c))
    except Exception as e:
        WRONG.append(f"languages.toml: [{c}] is left out, because of {e!r}"[:200])
        ALL.pop(c, None)


def heard(chances):
    """The language of what was just said, by what the ears think of it. Another one than before only if they are sure."""
    global code
    best = max((p, c) for c, p in chances if c in ALL or c == "en")
    if best[0] >= SURE and pick == "any" and not asked and ready(best[1]):
        code = best[1]
    return code


# Signs that belong to the letter in front of them. Python takes them for the end of a word, so each of them stands for itself as a rare letter here.
SIGNS = {m: chr(0x20000 + i) for i, m in enumerate(c for a, b in ((0x900, 0xDFF), (0xE31, 0xE4E)) for c in map(chr, range(a, b + 1)) if unicodedata.category(c)[0] == "M")}
MARKS = "".join(SIGNS) + "".join(SIGNS.values())
LETTER = rf"[^\W_{PACKED}][{MARKS}]*"
WORD = re.compile(rf"[{PACKED}][{MARKS}]*|(?:{LETTER})+(?:'(?:{LETTER})*)*")
OUTER, INNER = rf"(?<![^\W{PACKED}])", rf"(?![^\W{PACKED}])"           # where a word begins and ends, also right beside a letter of those scripts
SAME = {"\u0131": "i", "\u0130": "i", "\u0219": "\u015f", "\u021b": "\u0163", "\u0451": "\u0435", "\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627", "\u0649": "\u064a"}         # one letter, written in two ways
TONES = re.compile("[\u0111\u01a1\u01b0\u1ea0-\u1ef9]")         # Vietnamese: there another accent is another word, and nothing else tells "stop" from "don't"
MARKED = str.maketrans({"\u2019": "'", "\u02bc": "'", "\u05f3": "'", "\u200c": " ", "\u037e": "?", "\u061f": "?", "\uff1f": "?", "\uff01": "!", "\u060c": ",", "\u3001": ",", "\uff0c": ",", "\u061b": ";", "\uff1b": ";", "\uff1a": ":", "\u3002": ".", "\u0964": ".", "\u06d4": ".",
                         "\u3000": " ", **dict.fromkeys("\u0640\u0670\u200d\u200e\u200f" + "".join(map(chr, [*range(0x64B, 0x653), *range(0x591, 0x5BE), 0x5BF, 0x5C1, 0x5C2, 0x5C4, 0x5C5, 0x5C7])))})         # the last ones: vowels that are hardly ever written


@functools.lru_cache(20000)
def fold(word):
    """Without capitals and accents, letter by letter, so that it stays as long as it was. Short words keep their accents: "s\u00ed" is a yes, "si" is an if."""
    word = "".join(SAME.get(x) or SIGNS.get(x) or (x if len(x) == 1 else SAME.get(c, c)) for c in word for x in [c.casefold()])
    return word if len(word) < 4 or word.isascii() or TONES.search(word) else "".join(unicodedata.normalize("NFD", c)[0] if c < "\u0530" or "\u1e00" <= c < "\u2000" else c for c in word)         # in Korean and Japanese that would be another letter


def flat(text):
    """The words as they are compared, one space between them, and where in the text each letter of that stands."""
    out, where = [], []
    for m in WORD.finditer(text):
        if out:
            out.append(" ")
            where.append(m.start())
        out.append(fold(m[0]))
        where += range(m.start(), m.end())
    return "".join(out), where


def tidy(text):
    """One way to write what can be written in several."""
    text = unicodedata.normalize("NFC", text).translate(MARKED)
    return text if text.isascii() else re.sub(r"(?<=[\u0370-\u03ff\u1f00-\u1fff]);", "?", text)         # a Greek question ends with that


def plain(text):
    return flat(tidy(text))[0]


def either(phrases):
    """One of these, the longest first. None at all matches nothing."""
    return "|".join(re.escape(p) for p in sorted({plain(x) for x in phrases} - {""}, key=len, reverse=True)) or "(?!)"


def literal(bit, first=True, last=True, apart=True):
    """What stands between two holes of a pattern, as a rule. first, last: nothing comes in front of it, or behind it. apart: a letter of a script without spaces has one on both sides here, as in flat()."""
    said, glued = plain(bit), re.match(r"'(?=\w)", bit)            # "{x}'i a\u00e7": the ending belongs to the word
    a = "" if first else "'" if glued else " " if bit[:1].isspace() or apart and re.match(rf"[{PACKED}]", bit) else ""
    b = "" if last else " " if bit[-1:].isspace() or apart and re.search(rf"[{PACKED}][{MARKS}]*$", bit) else ""
    return a + re.escape(said) + b if said else a or b


def row(phrases):
    """The same for what can stand several times in a row. Without those that are only others of them in a row, "halt stopp" beside "halt" and "stopp": with each of these the time to find out that it is something else doubles."""
    every = {plain(x) for x in phrases} - {""}

    def made(words, whole):             # out of others of them, one behind the other
        return not words or any(words[:n] in lists and not (whole and n == len(words)) and made(words[n:], False) for n in range(1, len(words) + 1))
    lists = {tuple(x.split()) for x in every}
    return either(p for p in every if not made(tuple(p.split()), True))


class Words:
    """One language, made ready for comparing."""

    def __init__(self, of):
        import reflex                           # not above: it needs words.py, and that needs this file
        d = ALL[of]
        self.says, self.cards, self.about, self.gaps = ([(re.compile(re.escape(k).replace(r"\{\}", "(.+?)"), re.S), v) for k, v in sorted(d.get(kind, {}).items(), key=lambda x: -len(x[0].replace("{}", "")))] for kind in ("says", "cards", "about", "gaps"))
        polite, yes = row(d["please"]), either(d["yes"])
        self.front, self.back = re.compile(rf"(?:(?:{polite}) )+(?=\S)"), re.compile(rf"(?: (?:{polite}))+$")
        self.yes, self.no = re.compile(rf"(?=(?:.* )?(?:{yes})(?: |$))(?:(?:{row(d['yes'] + d['please'])})(?: |$))+"), re.compile(rf"\b(?:{either(d['no'])})\b")
        self.nay = re.compile(rf"(?:(?:{row(d['no'] + d['stop'] + d['please'] + d.get('sounds', []) + [*CALLS])})(?: |$))+")
        self.sounds = re.compile(rf"^(?:(?:{row(d.get('sounds', []))}) )+")
        self.lead = re.compile(rf"^(?:(?:{row(d.get('sounds', []) + d.get('heads', []))}) )+")
        self.behind = re.compile(rf"(?: (?:{row(d.get('tails', []))}))+$")
        self.before = re.compile(rf"(?:(?:{row(d['yes'] + d['no'] + d['stop'] + d['please'] + d.get('sounds', []) + d.get('heads', []) + d.get('amiss', []) + [*CALLS])})(?: |$))+")
        self.amiss = re.compile(rf"(?:{either(d.get('amiss', []))})$")
        self.because = re.compile(rf"(?:{either(d.get('because', []))}) \S")
        self.agrees = re.compile(rf"(?:^| )(?:{either(d.get('agrees', []))})$")
        self.nope = re.compile(rf"(?:{re.escape(plain(d['no'][0]))} )+")
        self.instead = re.compile(rf"(?:{either(d.get('instead', []))})(?: |$)")
        self.hail = re.compile(rf"^(?:(?:{polite}) )*?(?P<hey>(?:{either(CALLS)}) )?(?P<name>{NAME})(?: |$)")
        self.between = re.compile(rf"(?: (?:{row(d['please'] + d.get('amid', []))}))+(?= )")
        self.go = {plain(x) for x in d["go"]}
        self.answer = re.compile(rf"(?:(?:{row(d['yes'] + d['please'] + d['no'] + d['stop'])})(?: |$))+")
        self.orders, self.tells = (re.compile(rf"(?:{either(d[k])})(?: |$)") for k in ("orders", "tells"))
        self.asks, self.points = (re.compile(rf"(?:^| )(?:{either(d[k])})(?: |$)") for k in ("asks", "points"))
        self.asking = re.compile(rf"(?:{either(d['asks'])})(?: |$)")
        self.more = re.compile(rf"(?:^| )(?:{either(d['more'])})$")
        self.nothing = re.compile("|".join(re.escape(plain(x)) + (".*" if x.endswith("*") else "") for x in d["nothing"]))
        self.the = re.compile("(?:" + "|".join(re.escape(plain(x)) + ("" if x.endswith(("'", "-")) else " ") for x in d["the"]) + ")")
        self.own = of in FILES
        self.packed = bool(re.search(rf"[{PACKED}]", "".join(d["orders"])))
        self.names = {plain(k): v for k, v in d.get("names", {}).items()}         # "\u042e\u0442\u0443\u0431" is YouTube
        self.then = re.compile(rf" (?:{either(d['and'])}) (?=(?:(?:{polite}) )*(?:{either(d['orders'] + d['asks'])})(?: |$))")
        self.join = re.compile(rf"\b(?:{either(d['and'])})\b")
        self.numbers = {plain(w): n for n, w in enumerate(d["numbers"]["words"])} | {plain(w): n for w, n in d["numbers"]["more"].items()}
        self.breaks = [(re.compile(rf"[ ,.\u3001\u3002\uff0c\u060c]*{OUTER}(?:{'|'.join(re.escape(x) for x in d[k])}){INNER}[,.\u3001\u3002\uff0c\u060c]? *", re.I), mark) for k, mark in (("paragraph", "\n\n"), ("line", "\n"))]
        self.clock = Clock(d["when"], self.numbers) if "when" in d else None
        slots = dict(n=rf"(?P<n>\d+|{either(self.numbers)})", x=rf"(?P<x>\S+(?: \S+){{0,{14 if self.packed else 4}}})", words=r"(?P<words>\S.*)",
                     site=rf"(?P<site>{reflex.WHERE}|{either(k for k, v in self.names.items() if v.casefold() in reflex.ENGINES)})",
                     items=r"(?P<items>\S+(?: \S+){0,19}?)", when=rf"(?P<when>{self.clock.words})" if self.clock else "(?!)")
        self.amid = re.compile(rf" (?:{either(d.get('amid', []))})(?: (?:{either(d.get('amid', []))}))*(?= )")
        self.some = re.compile("(?:" + "|".join(re.escape(plain(x)) + ("" if x.endswith(("'", "-")) else " ") for x in sorted(d["the"] + d.get("some", []), key=len, reverse=True)) + ")")
        self.through = {plain(x) for x in d.get("through", [])}
        self.unsung = re.compile(rf"\b(?:{either(d.get('unsung', []))})\b")
        alone, within = ([x for x in d.get("refers", []) if x.startswith("=") is whole] for whole in (True, False))
        self.refers = re.compile(rf"(?:{either(alone)})$|(?:.* )?(?:{either(within)})(?: |(?<=')|$)")
        self.brings = {name: re.compile(r"\b(?:" + "|".join(".*".join(re.escape(plain(b)) + r"\w*" * b.endswith("*") for b in x.split("...")) for x in d["brings"][name]) + r")\b") for name in d.get("brings", ())}
        self.fixed, self.open = {}, []          # whole sentences, and those with something in them to fill in
        for english, patterns in d["do"].items():
            ways = {}                           # what stands from the first gap on: all the ways to begin before it. One rule for them together, or five languages take eight seconds to get ready
            for p in sorted((p for pattern in patterns for p in spread(tidy(pattern))), key=len, reverse=True):         # "press the button {x}" before "press {x}"
                bits = re.split(r"(\{\w+\})", " ".join(p.split()))
                bits = [slots[b[1:-1]] if b[:1] == "{" else literal(b, i == 0, i == len(bits) - 1) for i, b in enumerate(bits)]
                if len(bits) == 1:
                    self.fixed.setdefault(plain(p), english)
                else:
                    ways.setdefault("".join(bits[1:]), []).append(bits[0])
            self.open += [(re.compile(f"(?:{'|'.join(fronts)}){rest}"), english) for rest, fronts in (sorted(ways.items(), key=lambda x: -len(x[0])) if self.own else ways.items())]         # what stands behind a gap first, or the gap takes it

    def peel(self, said):
        """Without the politeness around it, and how much of that was in front."""
        m = self.front.match(said)
        first = m.end() if m else 0
        m = self.back.search(said, first)
        return said[first:m.start() if m and m.start() > first else None], first

    def bare(self, said):
        """Without the politeness, and without its name in front."""
        return self.peel(self.hail.sub("", said))[0]

    def uncalled(self, text):
        """What he wants, without the name in front that he calls it by: "Hey TerpPilot, YouTube öffnen". Nothing if there is no such name, or if it may be the thing he talks about: "TerpPilot aktualisieren"."""
        said, where = flat(text)
        m = self.hail.match(said)
        if not m or m.end() >= len(said):
            return ""
        a, b, left = *m.span("name"), where[m.end()]
        marked, greeted = text[where[b - 1] + 1:left].strip(), m["hey"] and not text[where[a - 2] + 1:where[a]].strip()
        return text[left:] if marked or greeted or self.orders.match(said, m.end()) else ""

    def command(self, text):
        """The English command for one of this language, or nothing. "Drück bitte auf Teilen" is one too: if the words are none as they stand, then perhaps without the politeness in the middle."""
        if len(text) > 1000:                    # a whole letter pasted in is no command, and looking at every part of it took seconds
            return None
        if (left := self.uncalled(text)) and (done := self.command(left)):
            return done
        done = self.exactly(text)
        if not done:
            said, where = flat(text)
            m = self.amid.search(said)
            done = m and self.exactly(text[:where[m.start()]] + text[where[m.end()]:])
            done = None if done in ("volume up", "volume down") else done        # "mach bitte die Musik lauter" is the brain's, lab/tongue_test.py holds that
        return done or None

    def exactly(self, text):
        whole, where = flat(text)
        said, first = self.peel(whole)
        if whole in self.fixed or said in self.fixed:           # "ya está" as well, though "ya" is only polite elsewhere
            return self.fixed.get(whole) or self.fixed[said]
        for rule, english in self.open:
            m = rule.fullmatch(said)
            if not m:
                continue
            fill = {}
            for slot, got in m.groupdict().items():
                a, b = (first + i for i in m.span(slot))
                if slot == "when":
                    all_of_it = self.clock.whole.match(said, m.start(slot)).end() <= m.end(slot)      # "a las 9" with "de la noche" behind it is not
                    fill[slot] = self.clock.read(got) if all_of_it else None
                    continue
                if slot == "items":             # "du lait et des œufs": what goes on a list, each without its article
                    if self.amid.search(f" {got} ") or self.refers.match(got):
                        return None             # "schreib bitte Milch auf" is asked again without the "bitte", and "das" or "die Zutaten" is for the brain
                    bare = a == first and (self.tells.match(got) or "?" in text and not first)       # no order in front: "kommt Milch auf die Einkaufsliste?" only asks
                    fill[slot] = None if bare or self.no.search(got) or self.points.search(got) or self.orders.match(got) or self.asking.match(got) else self.things(got, text, where[a:b])
                    continue
                if slot == "n":
                    fill[slot] = self.numbers[got] if got in self.numbers else int(got)
                    continue
                if slot == "site":
                    fill[slot] = self.names.get(got, got).casefold()
                    continue
                if slot == "x":                 # "the browser" is the browser
                    if self.amid.match(f" {got} ") or english.startswith("play {x}") and self.unsung.search(got):
                        return None             # "drück bitte auf Teilen" is asked again without the "bitte". "Spiel meine Playlist" and "metti pausa su YouTube" name no song
                    skip = re.match(rf"(?:{self.front.pattern}|{self.the.pattern})*", got).end()
                    a, got = a + skip, got[skip:]
                    if self.no.search(got) or self.join.search(got) or self.points.search(got):
                        return None             # more than a name, or a name that is none
                elif "when" in fill and (self.join.match(got) or self.clock.left.match(got)):
                    return None                 # some of the time is still in there: "y a las 9 ...", "marzo a las 9 ...", "... mañana"
                elif self.asking.match(got) or english.startswith("search ") and self.points.fullmatch(got) or english == "search for {words}" and (self.the.match(got) or self.no.match(got)):
                    return None                 # he wants an answer or a thing of his, not a page of results, or no search at all
                if not got or self.more.search(got):
                    return None                 # he is not done
                fill[slot] = text[where[a]:where[b] if b < len(where) else None].rstrip(" .,!?;:\u2026\"")      # as he wrote it: "C++" stays that
                if slot == "x":
                    fill[slot] = re.sub(r"^[\u00ab\u201c\u201e\u300c\u300e]+|[\u00bb\u201c\u201d\u300d\u300f-]+$", "", fill[slot])         # "Opslaan-knop" and what stands in the quotes of his script
                    if self.own and re.search(r"[,;:](?!\d)", fill[slot]):
                        return None             # "open YouTube, scroll down" in one breath is two things
                    fill[slot] = self.names.get(plain(fill[slot]), fill[slot])
            if None in fill.values():
                continue                        # no time of day, or nothing for a list: another way of saying it may fit
            return english.format(**fill)
        return None

    def things(self, said, text, where):
        """"Milch und die Eier" as "Milch, Eier", written the way he wrote it."""
        out, at = [], 0
        for a, b in [*((m.start(), m.end()) for m in self.join.finditer(said)), (len(said), len(said))]:
            for piece in re.split(r"[,;]", text[where[at]:where[a] if a < len(said) else where[-1] + 1]) if at < a else ():
                bare, own = flat(piece)
                skip = self.some.match(bare)
                piece = piece[own[skip.end()]:] if skip and skip.end() < len(own) else piece
                out += [piece.strip(" .!?")] if bare else []
            at = b + 1
        return ", ".join(out) or None

    def pieces(self, text):
        """One request after the other, each in English if it is a command here, and whether it is."""
        out = []
        for part in ENDS.split(tidy(text).strip()):
            said, where = flat(part)
            if not said or self.hail.fullmatch(said) or not self.front.sub("", said + " ").strip():
                continue
            at = 0
            for m in self.then.finditer(said):
                out.append(part[where[at]:where[m.start()]])
                at = m.end()
            left = part[where[at]:]
            # "YouTube öffnen und nach unten scrollen": where the verb comes last, both halves have to be commands
            halves = next(((x, y) for m in self.join.finditer(said, at) if at < m.start() and m.end() < len(said)
                           for x, y in [(part[where[at]:where[m.start()]], part[where[m.end()]:])] if self.command(x) and self.command(y)), None) if len(left) <= 1000 and not self.command(left) else None
            out += halves or [left]
        done = [self.command(p) for p in out]
        return [(d or p.strip(" ,;"), bool(d)) for d, p in zip(done, out)]


def spread(pattern):
    """All the sentences a pattern stands for."""
    m = re.search(r"\[([^][()]*)\]|\(([^][()]*)\)", pattern)
    if not m:
        return [pattern]
    return [p for x in (m[1] if m[1] is not None else m[2]).split("|") + [""] * (m[1] is not None) for p in spread(pattern[:m.start()] + x + pattern[m.end():])]


class Clock:
    """The day and the time of day in one language: "morgen um halb acht" is "tomorrow at 7:30"."""

    def __init__(self, d, numbers):
        some = lambda phrases: [plain(p) for p in phrases]
        self.days = {p: english for english, phrases in d["days"].items() for p in some(phrases)}
        for day, names in zip("monday tuesday wednesday thursday friday saturday sunday".split(), d["week"]):
            for k, how in (("every", d["every"]), ("on", d["on"])):
                self.days.update({plain(p.replace("{d}", n)): f"{k} {day}" for p in how for n in names.split("|")})
        self.part = {p: k for k in ("am", "pm", "evening") for p in some(d[k])}
        self.numbers, word = numbers, either(numbers)
        self.first = re.compile(rf"({either([*self.days, *self.part])})(?: |$)")
        self.at = re.compile(rf"(?:{'|'.join(re.escape(x) for x in sorted(some(d['at']), key=len, reverse=True))})(?: |(?<=')|$)")
        self.clocks = [(re.compile(re.sub(r"\\\{([hm])\\\}", rf"(?P<\1>\\d\\d?|{word})", re.escape(" ".join(p.casefold().split()))) + r"(?: |$)"), plus)
                       for plus, p in sorted(((k, p) for k, ps in d["clock"].items() for p in ps), key=lambda x: -len(x[1]))]

        one = "|".join([either([*self.days, *self.part]), *(re.sub(r"\(\?P<\w>", "(?:", rule.pattern.removesuffix("(?: |$)")) for rule, _ in self.clocks), *(re.escape(x) for x in sorted(some(d["at"]), key=len, reverse=True))])
        self.words = rf"(?:{one})(?:(?: |(?<='))(?:{one}))*"          # as many of these as stand there: "mañana a las siete y media llamar a Ana"
        self.whole = re.compile(rf"(?:{self.words})(?= |$)")
        # what still belongs to the time, though it stands among the words behind it: "de amanhã ...", "... 15 de marzo ...", "... demain", "... le 15"
        self.left = re.compile(rf"(?:{either([*self.days, *d.get('left', [])])})(?: |$)|(?:.*\d (?:\w+ )?)?(?:{either(d.get('months', []))})\b|.* (?:{either([*self.days, *self.part])}|\d\d?)$")

    def read(self, said):
        """In English, or nothing if there is anything else in it, or no time of day."""
        day = part = clock = None
        while said:
            if m := self.first.match(said):
                if m[1] in self.days and not day:
                    day = self.days[m[1]]
                elif m[1] in self.part and not part:
                    part = self.part[m[1]]
                else:
                    return None
            elif not clock and (m := next((x for rule, _ in self.clocks if (x := rule.match(said))), None)):
                clock = m, next(plus for rule, plus in self.clocks if rule is m.re)
            elif not (m := self.at.match(said)) or not m.end():
                return None
            said = said[m.end():]
        if not clock:
            return None
        m, plus = clock
        num = lambda k: int(self.numbers.get(m[k], m[k])) if m.groupdict().get(k) else 0
        h, more = num("h"), num("m")
        at = 60 * h + (more if plus in ("0", "m") else -more if plus == "-m" else int(plus))
        if h > 23 or more > 59 or part and (not 0 < h < 13 or h == 12 or part == "evening" and h < 5):
            return None                         # "las doce de la noche" is midnight and "la una de la noche" is early: whoever thinks takes those
        at += 720 * (at < 60 and h == 1)        # "halb eins" is half past twelve
        clock = f"{at // 60}:{at % 60:02}" if at % 60 or at >= 780 or at < 60 else str(at // 60)
        return f"{day + ' ' if day else ''}at {clock}{' am' if part == 'am' else ' pm' if part else ''}"


known = functools.lru_cache(None)(Words)


# ---- short commands --------------------------------------------------------
@functools.lru_cache(200)
def turned(of, text):
    return known(of).pieces(text)


def en(text):
    """The English command for these words, or the words as they are."""
    if code == "en":
        return text
    got = turned(code, text)
    return " and ".join(p for p, _ in got) if got and all(ok for _, ok in got) else text


def parts(text):
    """What was asked for, one thing after the other. In another language only if the first one is a command; what comes behind a search has to be one too."""
    import reflex
    if code != "en":
        got = turned(code, text)
        if got and got[0][1] and (all(ok for _, ok in got) or not reflex.HUNT.match(got[0][0])):
            return [p for p, _ in got]
    return reflex.parts(reflex.gist(text)) or [text]


WENT_WRONG = re.compile(rf"\b(?:{either(p for d in ALL.values() for x in d.get('wrong', ()) for p in spread(x))})\b")


# ---- stop, yes and no ------------------------------------------------------
STOPS = {plain(x) for d in ALL.values() for x in d["stop"]}
CALLS = {plain(x) for d in ALL.values() for x in d.get("calls", [])}


def stops(text):
    """The stop of every language works in every language, with its name in front or behind as well."""
    cut = re.sub(rf"(?i){OUTER}(?:{NAME}){INNER}", " , ", text)           # as good as a mark: "Hey TerpPilot stopp", "Não TerpPilot, para"
    said = plain(cut)
    if said in STOPS or code == "en" and cut == text:
        return said in STOPS
    *front, last = [plain(p) for p in re.split(r"[,.;:!\u2026\u2014]+", tidy(cut)) if plain(p)] or [""]        # "Nein, stopp!". Without a mark "não para" is "don't stop"
    if code == "en":
        return last in STOPS and CALLS.issuperset(front)
    w = known(code)
    once = lambda x: re.sub(r"^(\S.*?)(?: \1)+$", r"\1", x)             # "para para para"
    ends = lambda x: not STOPS.isdisjoint(map(once, (w.peel(x)[0], w.peel(w.between.sub("", x))[0])))         # "hör bitte auf"
    if len(said) > 90:
        return False
    said, last = w.lead.sub("", said), w.lead.sub("", last)         # "äh stopp", and "nein stopp", "mais arrête" where that cannot be "don't stop"
    kept = lambda x: ends(x) or bool(w.behind.search(x)) and ends(w.behind.sub("", x))        # "para tío"
    return kept(said) or kept(last) and all(map(w.before.fullmatch, front))


def reason(rest):
    """Do these words behind a stop say why, "stopp du löschst alles"?"""
    return code != "en" and bool(known(code).because.match(plain(rest)))


def amiss(text, mark):
    """Is this what he says in front of a stop, "das ist falsch", "¿qué haces?"?"""
    if code == "en":
        return False
    w = known(code)
    return bool(w.amiss.match(w.lead.sub("", plain(text)))) or "?" in mark and bool(w.asking.match(re.sub(r"^¿", "", plain(text)))) and len(plain(text).split()) < 7


def spare(name):
    """A label without the words of [xx.presses] spares: "Unblock", "Sent items", "Payment methods" have a word in them that is held, and do nothing of the kind."""
    return SPARES.sub(lambda m: " " * len(m[0]), name) if SPARES else name


def spares():
    some = {" ".join(p.split()) for c in ALL for x in ALL[c].get("presses", {}).get("spares", ()) for p in spread(x)} - {""}
    edge = lambda x: re.escape(x) if re.search(rf"[{PACKED}\u0600-\u06ff\u0590-\u05ff\uac00-\ud7a3]", x) else rf"(?<![\w{MARKS}]){re.escape(x)}(?![\w{MARKS}])"
    return re.compile("|".join(edge(x) for x in sorted(some, key=len, reverse=True)), re.I) if some else None


SPARES = spares()


def verdict(text):
    """True and False for a yes and a no of the language in force, None for everything else."""
    said = plain(text) if code != "en" else ""
    if not said or len(said.split()) > (16 if known(code).packed else 8):
        return None
    w, text = known(code), spared(text)
    said = plain(text)
    if w.no.search(said):
        return False
    return True if w.yes.fullmatch(said) and not w.join.fullmatch(said.split()[-1]) and "?" not in tidy(text) else None      # "¿Sí?" is a question, and "sí, y" is not over


def asks(text):
    """Does it end with our own question before something risky?"""
    return code != "en" and any(p.rstrip().endswith("?") and plain(p) in known(code).go for p in ENDS.split(tidy(text)))


def puts(said, label, need, own="", question=""):
    """Was this our own question, word for word, about the button with this label, or with most of the words that it has to be about?
    question: all of it as it is asked in his language. own: the words of this program in it, if they are translated: nearly all of those have to be there, with every
    name (of five or more all but one), because another routine is another question, and at least half of the rest."""
    if not asks(said):
        return False
    label, need, named = set(plain(" ".join(label)).split()), set(plain(" ".join(need)).split()), set(plain(said).split())
    if not own and (label and label <= named or 2 * len(need & named) >= len(need) > 0):
        return True
    every = {w for p in ENDS.split(question) if plain(p) not in known(code).go for w in plain(p).split()}
    own = set(plain(own).split()) or every
    names = need & own
    return bool(own) and 4 * len(own & named) >= 3 * len(own) and 2 * len(every & named) >= len(every) and len(names - named) <= max(0, len(names) - 1) // 4


def through(text):
    """Has he done his part, while a request waits for him? "Weiter" and "c'est bon" are that only then."""
    said = plain(text) if code != "en" else ""
    return bool(said) and not {said, known(code).bare(said)}.isdisjoint(known(code).through)


def put(said, question, about):
    """The same for a question about a whole list: was it said as it was meant to be, and with the buttons and items in it that it is about?"""
    want, named = set(plain(question).split()), set(plain(said).split())
    return asks(said) and all(5 * len(x & named) >= 4 * len(x) for x in (want, want & set(plain(about).split())))


def only_answer(text):
    return code != "en" and (bool(known(code).answer.fullmatch(plain(text))) or verdict(text) is True)


def spared(text):
    """Without what has a no in it and is none, at the end: "ja, warum nicht", "sí, ¿por qué no?". What is left says whether that is a yes."""
    if code == "en":
        return text
    whole = tidy(text)
    said, where = flat(whole)
    m = known(code).agrees.search(said)
    at = where[m.start() + said[m.start()].isspace()] if m else 0
    return text if not m or re.search(r"[.?!]", whole[at:].rstrip(" .?!")) else whole[:at]


def instead(part, begins=False):
    """What he says behind a no, up to the next mark: does it name something else, or ask for it? "das andere", "ich meinte die andere", "an Anna", "öffne nur den Ordner". begins: its first word has a capital anyway."""
    if code == "en":
        return False
    w, said = known(code), plain(part)
    for front in (w.front, w.nope, w.sounds) * 2:
        said = said[m.end():].strip() if (m := front.match(said)) else said
    if not said or w.sounds.fullmatch(said + " ") or only_answer(part):
        return False
    m = w.instead.match(said)                   # "lieber die blaue", but not "lieber nicht"
    if w.no.search(said[m.end():] if m else said):
        return False
    here = tidy(part).split()[-len(said.split()):]
    name = len(here) < 4 and any(x[:1].isupper() for x in (here[1:] if begins else here[:2]))         # "ad Anna", "Freitag"
    return bool(m or not w.tells.match(said) and (w.orders.match(said) or w.the.match(said) or name))


# ---- how a sentence is meant -----------------------------------------------
def has(kind, text):
    """asks, points, more, orders, tells, no, nothing: what these words of the file say about a sentence."""
    if code == "en":
        return False
    w, said = known(code), plain(text)
    rule = getattr(w, kind)
    return bool(rule.fullmatch(said) if kind == "nothing" else rule.match(w.bare(said)) if kind in ("orders", "tells") else rule.search(said))


def has_order(text):
    return code != "en" and (en(text) != text or any(has("orders", p) for p in ENDS.split(tidy(text))))


def edits(text):
    """Do these words begin like an order about marked text? A language without such a list has none."""
    if code == "en" or not ALL[code].get("edits"):
        return False
    w = known(code)
    return bool(re.match(rf"(?:{either(x for p in ALL[code]['edits'] for x in spread(tidy(p)))})(?: |$)", w.bare(plain(text))))


def wrong(text):
    """Does a page say in one of the languages that something went wrong?"""
    return bool(WENT_WRONG.search(plain(text)))


def breaks(text):
    """"Neue Zeile" while he dictates."""
    for rule, mark in known(code).breaks if code != "en" else ():
        text = rule.sub(mark, text)
    return text


def brings(name, text):
    """How many letters of these words call for the full instructions of this ability, by the list of the language."""
    rule = known(code).brings.get(name) if code != "en" else None
    m = rule and rule.search(plain(text))
    return len(m[0]) if m else 0

THAT = re.compile(r"(?is)(?:^|\s)(?:(?:dass|daß|que|che)\s+|qu['’])(.+)$")
BESIDE = re.compile(r"(?i)(?:dir|mir|mal|bitte|doch|das|es|te|esto|eso|lo|bien|por favor|moi|ça|cela|le|s'il te plaît|ti|questo|isto|isso|aí|per favore|en (?:tête|mémoire|mente|cuenta|conta)|a mente|im (?:kopf|hinterkopf))\b(?=[\s,:.!]|$)[\s,:.!]*")
LEAD = re.compile(r"(?i)(?:^|[,.;:!?–-]|\b(?:und|dann|also|auch|bitte|doch|mal|jetzt|dir|du|das|kannst|könntest|et|puis|alors|aussi|s'il (?:te|vous) plaît|(?:peux|pourrais|veux)(?:[- ]tu)?|(?:pouvez|pourriez|voulez)(?:[- ]vous)?|y|luego|también|por favor|puedes?|podrías?|quieres|e|ed|poi|anche|per favore|puoi|può|potresti|potrebbe|vuoi|depois|também|podes?|podias|poderias?|queres|terp ?pilot))\s*$")
MINE = re.compile(r"(?i)\b(?:(?:muss|soll|sollte|will|möchte|kann|darf) (?:ich|man)|(?:ich|man) (?:muss|soll|sollte|will|möchte|kann|darf)|(?:wir|sie) (?:müssen|sollen|wollen|können)|(?:je|on|il|elle|nous|ils|elles) (?:ne )?(?:doi[st]|doivent|devons|veux|veut|peux|peut|vais|va|faut)|(?:tengo|tiene|tenemos|tienen|hay|tenho|tem|temos|têm) (?:que|de)|deb[oe]|debemos|quiero|quiere|puedo|voy a|dev[oe]|devemos|dobbiamo|bisogna|voglio|vuole|posso|preciso|precisa|quero|vou)\b")
NEVER = re.compile(r"(?i)\bverg[ei]ss\w*(?: [\w'’]+){0,4} nicht\b(?! mehr)|\boubli\w+(?: [\w'’]+){0,2} (?:pas|jamais)\b|\b(?:pas|jamais) oubli\w+|\bno (?:te |se |me )?olvid\w+|\b(?:não|nunca) (?:te |se )?esque\w+|\bnon (?:ti )?(?:scord|dimentic)\w+")
JOINS = re.compile(r"(?i)[\s,]+(?:und|also|y|et|e|ed)$")


@functools.lru_cache(None)
def linked(of, kind):
    """THAT, BESIDE, LEAD and MINE with the words of this language, from [xx.wants]."""
    base, more = dict(that=THAT, beside=BESIDE, lead=LEAD, mine=MINE)[kind], ALL.get(of, {}).get("wants", {}).get(kind)
    if not more:
        return base
    own = "|".join(re.escape(x) for x in sorted(more, key=len, reverse=True))
    if kind in ("lead", "mine"):
        return re.compile(rf"(?i)(?:^|[,.;:!?\u2013-]|{OUTER}(?:{own}))\s*$" if kind == "lead" else rf"(?i){OUTER}(?:{own}){INNER}")
    return re.compile(rf"(?is)(?:^|\s)(?:{own})\s+(.+)$" if kind == "that" else rf"(?i)(?:{own}){INNER}[\s,:.!]*")


@functools.lru_cache(None)
def wanting(of, kind):
    """One list of [xx.wants] as a rule."""
    bits = {"...": ".*", "*": r"\w*", "{n}": rf"(?:\d+|{either(w for w, n in known(of).numbers.items() if n != 1)})"}         # without "un" and "eine": those are articles as well
    ways = (p for x in ALL[of].get("wants", {}).get(kind, ()) for p in spread(tidy(x)))
    ways = [[b for b in re.split(r"(\.\.\.|\*|\{n\})", p) if b] for p in ways]
    ways = ["".join(bits.get(b) or literal(b, i == 0, i == len(p) - 1, "{n}" in p) for i, b in enumerate(p)) for p in ways]
    return re.compile(rf"\b(?:{'|'.join(ways) or '(?!)'})\b")


def wants(kind, text):
    """Did he ask for a routine, a watcher or a schedule in the language in force? ASKED in habits.py is the English of it."""
    return code != "en" and bool(wanting(code, kind).search(wanting(code, "not").sub(" ", plain(text))))


def rid(text):
    """Does he want a note gone, in the language in force? "Vergiss nicht" is the opposite."""
    return code != "en" and wants("drop", wanting(code, "never").sub(" ", plain(NEVER.sub(" ", text))))


def told(text):
    """What he wants kept, out of one sentence of his in the language in force, without the words that ask for it: "Bevor ich es vergesse, merk dir, dass ..." and "Mein Code ist 4711, merk dir das".
    "Je dois garder les reçus" and "Sam garde les reçus" tell something with the same verb. Where that is not certain nothing comes back, and he is asked."""
    said, at, THAT, BESIDE, LEAD, MINE = text.split(), 0, *(linked(code, x) for x in ("that", "beside", "lead", "mine"))
    while end := next((n for n in range(at + 1, len(said) + 1) if wants("keep", " ".join(said[at:n]))), 0):
        start = next(n for n in reversed(range(at, end)) if wants("keep", " ".join(said[n:end])))
        before, rest = " ".join(said[:start]), " ".join(said[end:])
        that, ended = THAT.match(rest.lstrip(" ,:")), said[end - 1][-1] in ",.:;!"
        beside = not ended and BESIDE.match(rest)
        if that or (ended or not rest or beside or LEAD.search(before)) and (LEAD.search(before) or beside) and not MINE.search(re.split(r"[,.;:!?]", before)[-1]):
            break
        at = end
    else:
        return ""
    if m := THAT.search(rest := rest.strip(" ,.:!")):
        return m[1].strip(" ,.:!")
    while m := BESIDE.match(rest):
        rest = rest[m.end():]
    return rest or JOINS.sub("", before.strip(" ,.:!"))


def that(text):
    """Is there a "that" in it, in the language in force?"""
    return bool(linked(code, "that").search(text))


def only_told(text):
    """"Sag mir die Uhrzeit": the only word for a watcher in it is one that every question can have. "Sag mir, wenn ..." says what is to happen."""
    if code == "en":
        return False
    left = wanting(code, "told").sub(" ", plain(text))
    return left != plain(text) and not wants("watch", left) and not wanting(code, "event").search(left)


@functools.lru_cache(None)
def listed(of, table):
    return {plain(p): name for name, ways in ALL[of].get(table, {}).items() for x in ways for p in spread(tidy(x))}


def named(table, text):
    """Which list of this table has these words, all of them: "noch ein Tipp" is "hint" in [de.quiz]."""
    if code == "en":
        return None
    said = plain(text)
    return listed(code, table).get(said) or listed(code, table).get(known(code).bare(said))


# ---- what it says ----------------------------------------------------------
def say(text):
    """One of the program's own lines, in his language. Anything else is the brain's, and that answers in his language by itself."""
    for rule, line in known(code).says if code != "en" else ():
        m = rule.fullmatch(text)
        if m:
            return line.format(*m.groups())
    return text


def card(text, kind="cards"):
    """What it asks a yes for, in his language, if these are words of this program. A name in it stays as it is, and so does what stands on a page."""
    for rule, line in getattr(known(code), kind) if code != "en" else ():
        if m := rule.fullmatch(text):
            return line.format(*(next((x.format(*n.groups()) for gap, x in known(code).gaps if (n := gap.fullmatch(got))), got) for got in m.groups()))
    return text


def about(text):
    """What stands below that question, sentence by sentence. Only what this program wrote itself: a note, a file or a request of his is saved as he said it, so it is shown that way too."""
    said = card(text, "about")
    return said if said != text or code == "en" else ". ".join(card(x, "about") for x in text.split(". "))


def note():
    """What the brain is told with a request. Nothing for English, so nothing gets longer there."""
    return "" if code == "en" else f"\n(The user speaks {ALL[code]['english']}. Write everything meant for them in {ALL[code]['english']}. Names on the screen stay as they are.)"


def voice():
    """What the live voice is told."""
    return f"The user speaks {'English' if code == 'en' else ALL[code]['english']} with you, so speak that too, whatever language you are given something in." + (
        "" if code == "en" else f" A question before something risky you ask word for word, up to its last words \"{next(iter(ALL[code]['go']))}\".")


# ---- what waits for a yes --------------------------------------------------
class Risky:
    """A rule about the words on a button, with those of the other languages. They always hold: it only ever asks more."""

    def __init__(self, english, *kinds):
        self.english = english
        lists = {k: [x for d in ALL.values() for x in d.get(k, [])] for k in kinds}
        rules = [rf"\b(?:{either(lists['risky'])})\b"] if "risky" in kinds else []
        rules += [rf"\b(?:{either(lists['link'])})\b"] if "link" in kinds else []
        rules += [rf"\b(?:{either(p for x in lists['wrong'] for p in spread(x))})\b"] if "wrong" in kinds else []
        rules += [rf"(?:{either(x for x in lists['first'] if x[0] != '=')})\b|(?:{either(x for x in lists['first'] if x[0] == '=')})$"] if "first" in kinds else []
        self.start = re.compile("|".join(rules))
        self.anywhere = re.compile(("^(?:%s)" if kinds == ("first",) else "%s") % "|".join(rules))

    def search(self, name):
        name = spare(name)
        return self.english.search(name) or self.anywhere.search(plain(name))

    def match(self, name):
        name = spare(name)
        return self.english.match(name) or self.start.match(plain(name))


# ---- Windows ---------------------------------------------------------------
def spoken(token):
    """The language of an installed voice, by the number Windows gives it: "C0A;40A" is Spanish."""
    return {int(x, 16) & 0x3FF for x in re.findall(r"[0-9A-Fa-f]+", token or "")}


def voiced():
    """Which of the languages have a voice on this PC."""
    import winreg
    have = set()
    for place in ("Speech_OneCore", "Speech"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\{place}\Voices\Tokens") as all_:
                for i in range(winreg.QueryInfoKey(all_)[0]):
                    with winreg.OpenKey(all_, winreg.EnumKey(all_, i) + r"\Attributes") as one:
                        have |= spoken(winreg.QueryValueEx(one, "Language")[0])
        except OSError:
            pass
    return {c for c, d in ALL.items() if d["windows"] in have} | {"en"}


def choices():
    """For the settings page: the letters of a language, its name, and whether Windows has a voice for it."""
    have = voiced()
    return [["en", "English", True], *([c, d["name"], c in have] for c, d in ALL.items())]
