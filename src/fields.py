"""Routines with more than one blank: "send update to Sam about the launch" fills {who} and {topic}.

    names(steps)                    the blanks in these steps, in the order they come
    fill(steps, values)             the steps with his words in them. rest="..." shows what is still open; without it an open blank is an error
    heard(said, name, steps, raw)   the values in what he said, or None. Some may be missing, then missing() has the question
    missing(steps, values)          that question, or ""
    blank(steps, words)             the steps with words that change every time made into blanks

{it} alone works as it always did: "research mode for salt" and nothing else. With several, the small word in front says which one is meant:
the one in front of the blank in a step ("send it to {who}", "by {artist}"), or the one that goes with its name ({topic}: about). What it is
helps too: a {time} holds a time, an {amount} a number, and {who} neither. Only a first blank that has no such word may come right behind the
name: "play request Yellow by Coldplay". If what he said can be divided in two ways ("about the trip to Rome"), nothing is filled in here and the model decides.
"""
import re

import reflex
import words

BLANK = re.compile(r"\{(?!I[tT]\}|iT\})([A-Za-z]\w*(?: \w+){0,2})\}")          # {It} was never a blank
AGAIN = re.compile(r"(?:\b([Tt]he|[Aa]n?|[Mm]y) )?" + BLANK.pattern)
BEFORE = re.compile(r"(?:\b(\w+) )?(?:\b(\w+) )?$")
PREPS = ("to", "for", "about", "with", "on", "called")
MARKS = {*PREPS, "by", "from", "over", "at", "in", "into", "of", "as", "under", "until", "before", "after", "via", "saying", "named", "titled"}      # in front of a blank in a step they say which one is meant
STRAY = MARKS - {"of", "as"} | {"till", "through", "using", "without", "per", "because"}      # inside a name or a place such a word began something else
TITLES = {"called", "named", "titled", "by", "saying", ""}                     # behind these "Friday" is a title, not a day
ARTICLES = {"the", "a", "an", "my"}
IT = {"for", "on", "about", "with"}                                            # what habits.py takes in front of {it}
WHO = "who whom person people name contact friend client customer recipient someone somebody team guest colleague".split()
CLOCKS, DAYS = "time hour".split(), "day date month".split()
WHEN = ["when", "deadline", *CLOCKS, *DAYS]
WHERE = "where place city town country address".split()
EDGES = {"start": "from", "origin": "from", "from": "from", "end": "to", "destination": "to"}
TOPIC = "topic subject matter theme about reason".split()
MONEY = "amount price sum cost total fee".split()
COUNTS = "nights days weeks hours minutes seconds guests seats tickets copies count quantity".split()
TEXT = "text message words body reply comment caption".split()
MAKERS = "artist singer band author writer composer".split()
GOES = {**dict.fromkeys(WHO, {"to"}), **dict.fromkeys(WHEN, {"on", "at"}), "deadline": {"by", "until", "on", "at"}, **dict.fromkeys(WHERE, {"to", "at", "in"}), **dict.fromkeys(TOPIC, {"about"}),
        **{k: {v} for k, v in EDGES.items()}, **dict.fromkeys(MONEY, {"over", "of", "for"}), **dict.fromkeys(TEXT, {"saying"}), **dict.fromkeys(MAKERS, {"by"}), "language": {"in", "into", "to"},
        "title": {"called"}, "to": {"to"}, "for": {"for"}, "with": {"with"}, "on": {"on"}, "called": {"called"}}
MAYBE = {**dict.fromkeys(WHO, {"for", "with"}), **dict.fromkeys(WHEN, {"for"})}      # "for Sam about lunch" is clear, "for the launch" alone may be either
TELLS = set("message text call phone ring email mail dm ping tell ask invite write notify".split())       # behind these stands a person
BRIEF = {*WHO, *WHEN, *WHERE, *EDGES, *MONEY, *COUNTS, *MAKERS, "to", "number", "app", "language"}       # these have no "about" or "to" inside them, a topic can
POLITE = r"(?:(?:hey|ok|okay|um|uh|er|please|terp ?pilot|terp|(?:can|could|would|will) you|now|let's|lets|go ahead and) )*"
LEAD = re.compile(POLITE + r"(?:(?:start|run|do|launch|activate|begin|turn on|go into|switch to|enter|hit)(?: up)? (?:the |my )?)?")
TAIL, TAIL_IT = re.compile(r"(?: (?:please|now|for me|thanks|thank you))+$"), re.compile(r"(?: (?:please|now|for me))+$")       # the second is the one in habits.py
OPEN = set("someone somebody whoever anyone anybody something whatever anything blank it that this him her them these those me us you one".split())       # not the thing itself: the model sees what he means
DANGLES = set("to the a an my for with of about on in at and or but not called um uh".split())
MORE = re.compile(r"\b(?:that|saying|because|instead|too|then|or|no|not|sorry|wait|actually|mean|rather)\b")
AGAINST = re.compile(r"\b(?:no wait|no sorry|sorry (?:to|about|for|with|i)|i mean|i meant|scratch that|make that)\b")      # he corrects himself
AFTER = set("is was isn't are were does doesn't did has had can can't will should needs fails failed stopped off on again and or but then now later instead too that when if after before".split())       # behind the name of a routine they talk about it
LATER = re.compile(r"\b(?:today|tonight|tomorrow|later|every(?! ?(?:one|body|thing))|daily|hourly|weekly|at (?:\d+|noon|midnight|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half|quarter)|(?:in|after) (?:\w+ ){1,3}(?:seconds?|minutes?|hours?|days?|weeks?)|"
                   r"on (?:mon|tues|wednes|thurs|fri|satur|sun)days?|(?<=\w )(?:when(?:ever)?|if|once|unless|until|till|before|after|as soon as|and then|then))\b")

ONES = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
TEENS = "thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty"
NUMBER = rf"(?:\d+k?|{ONES}|{TEENS}|sixty|seventy|eighty|ninety|hundred|thousand|million|half|dozen)"
NUMBERS = rf"(?:(?:about|around|exactly|a|an) )?{NUMBER}(?: (?:and )?{NUMBER}){{0,7}}"
COUNT = re.compile(rf"({NUMBERS})(?: (\w+)(?: (\w+))?)?")
HOUR = rf"(?:\d{{1,2}}(?:am|pm)?|{ONES})"
PART = "(?:morning|afternoon|evening|night)"
WEEKDAY = "(?:mon|tues|wednes|thurs|fri|satur|sun)day"
MONTH = "(?:january|february|march|april|may|june|july|august|september|october|november|december)"
NTH = rf"(?:\d{{1,2}}(?:st|nd|rd|th)?|(?:twenty |thirty )?(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)|(?:ten|eleven|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)th|twelfth|twentieth|thirtieth)"
CLOCK = rf"(?:(?:(?:(?:a )?(?:half|quarter)|(?:\d{{1,2}}|five|ten|twenty|twenty five)(?: minutes)?) (?:past|to|after|before) {HOUR}|half {HOUR}|{HOUR}(?: (?:[0-5]\d(?:am|pm)?|oh five|(?:twenty|thirty|forty|fifty) five|ten|{TEENS}|o'clock|o clock))?|[01]\d[0-5]\d|2[0-3][0-5]\d)" \
        rf"(?: (?:am|pm|a m|p m|sharp|in the {PART}|at night))?|noon|midnight|midday)"
DAY = rf"(?:today|tonight|tomorrow(?: {PART})?|(?:(?:next|this|the) )?{WEEKDAY}(?: {PART})?|(?:next|this) (?:week|weekend|month|{PART})|the weekend|(?:(?:next|this) )?{WEEKDAY} (?:the )?{NTH}(?: of)?(?: {MONTH})?|(?:the )?{NTH}(?: of)? {MONTH}|{MONTH} (?:the )?{NTH}|the (?!second$){NTH})"
IS_CLOCK, IS_DAY, IS_BOTH, IS_MONTH = (re.compile(x) for x in (CLOCK, DAY, rf"{DAY}(?: at)? {CLOCK}|{CLOCK}(?: on)? {DAY}", rf"(?:next )?{MONTH}"))
BARE = re.compile(rf"today|tonight|tomorrow|next|this|{WEEKDAY}")               # a day needs no small word: "with Sam tomorrow at nine"

def names(steps):
    return list(dict.fromkeys(m[1].casefold() for x in steps for m in BLANK.finditer(x)))


def given(steps, values):
    """The values by name, as text. One text alone is for {it}, or for the only blank there is."""
    if not isinstance(values, dict):
        all_ = names(steps)
        values = {all_[0] if len(all_) == 1 else "it": values}
    return {str(k).casefold(): str(v) for k, v in values.items() if v is not None and str(v).strip()}


def fill(steps, values, rest=None):
    """In one go: a value with "{topic}" in it stays what he said."""
    has = given(steps, values)
    if rest is None and (ask := missing(steps, has)):
        raise ValueError(ask)

    def put(m):
        name, article = m[2].casefold(), m[1]
        new = has.get(name, rest)
        double = article and name != "it" and new.casefold().startswith(article.casefold() + " ")        # "the {topic}" and "the launch"
        return (article + " " if article and not double else "") + new
    return [AGAIN.sub(put, x) for x in steps]


def missing(steps, values):
    has = given(steps, values)
    left = [x for x in names(steps) if x not in has]
    asks = [f"what should I put for {x.replace('_', ' ')}" if x not in GOES and x != "it" else "what is it for" if x in ("it", "for") else "who is it for" if x in WHO or x in ("to", "with") else
            "when" if x == "when" else "where" if x == "where" else "what is it about" if x in ("about", "on") else "what is it called" if x == "called" else f"what is the {x}" for x in left]
    asks = list(dict.fromkeys(asks))
    text = ", ".join(asks[:-1]) + (", and " if len(asks) > 1 else "") + asks[-1] if asks else ""
    return text[:1].upper() + text[1:] + "?" if text else ""


def signs(steps):
    """The small words that say which blank is meant, those that only may, and which blanks are people."""
    out, person = {x: set(GOES.get(x, ())) for x in names(steps)}, set()
    found = {x: set() for x in out}
    for step in steps:
        for m in BLANK.finditer(step):
            near, name = before(step, m), m[1].casefold()
            if near in MARKS:
                found[name].add(near)
            elif near in TELLS and name not in GOES and name != "it":
                out[name].add("to")
                person.add(name)
            elif name in GOES:
                found[name].add("")
    away = {x for x, has in found.items() if has and has <= {"from", "by"} and x in WHO + WHERE}      # "mail from {who}": then "to Sam" is somebody else
    for name, has in found.items():
        out[name] = has if name in away else out[name] | has - {""}
    if len(out) == 1:                                   # one blank: as loose as {it}
        return {x: has if x in away else has | IT for x, has in out.items()}, {}, person
    known = set().union(*out.values())
    return out, {x: {"for", "with"} if x in person else set() if x in away else MAYBE.get(x, set()) if has else set(PREPS) - known for x, has in out.items()}, person


def before(step, m):
    two, last = BEFORE.search(step[max(0, m.start() - 60):m.start()]).groups()
    return ((two if last and last.casefold() in ARTICLES else last) or two or "").casefold()


def leads(steps, sure, person):
    """The blank that may come right behind the name of the routine: the first one, if no small word goes with it."""
    first = names(steps)[0]
    if first in person or first in GOES and first not in TEXT or first == "it" or any(before(x, m) in MARKS for x in steps for m in BLANK.finditer(x) if m[1].casefold() == first):
        return ""
    joined = any(m[1].casefold() == first and (after := re.match(r" (\w+) (?:the |an? |my )?\{", x[m.end():])) and after[1].casefold() in MARKS for x in steps for m in BLANK.finditer(x))
    return first if joined or not sure[first] else ""   # "translate {text} into {language}"


def fits(value, name, mark, all_, person):
    """Can this be such a thing at all? A time is a time, an amount has a number, and nobody is called "nine" or "50 euros"."""
    clock, day, both = (x.fullmatch(value) for x in (IS_CLOCK, IS_DAY, IS_BOTH))
    if name in WHEN:
        if name in CLOCKS:
            return bool(clock or both and not any(x in DAYS for x in all_))
        if name in DAYS:
            return bool(day or IS_MONTH.fullmatch(value) or both and not any(x in CLOCKS for x in all_))
        return bool(clock or day or both or IS_MONTH.fullmatch(value))
    number = COUNT.fullmatch(value)
    if name in MONEY or name in COUNTS:
        unit = (number[2] or "").rstrip("s") if number else ""
        return bool(number) and not set(number.groups()[1:]) & (STRAY | DANGLES) and (
            not number[3] and unit in ("", name.rstrip("s")) if name in COUNTS and name not in ("count", "quantity") else name not in MONEY or unit not in ("people", "person", "day", "night", "week", "month", "hour", "minute", "time"))
    if name == "people" and number:
        return True
    plain = number and not number[2] and mark not in ("at", "on") and name not in GOES and name not in person         # "to 14" can be a size
    if (clock and not plain or day or both) and mark not in TITLES and name not in EDGES:
        return False
    return not (number and (name in WHO or name in person) and (not number[2] or re.fullmatch(r"dollars?|euros?|pounds?|cents?|bucks|percent|francs?|yen|usd|eur", number[2])))


def times(said):
    """{place: is that certain} for the words where a time begins, the small word in front of it or the day itself."""
    out = {}
    for n, x in enumerate(said):
        at = n + 1 if x in ("at", "on") else n if BARE.fullmatch(x) and (not n or said[n - 1] not in MARKS | ARTICLES) else None
        if at is not None:
            texts = [" ".join(said[at:end]) for end in range(at + 1, min(len(said), at + 10) + 1)]
            clock = any(IS_CLOCK.fullmatch(t) or IS_BOTH.fullmatch(t) for t in texts)
            if clock or any(IS_DAY.fullmatch(t) for t in texts):
                out[n] = x == "on" or clock and not re.fullmatch(WEEKDAY, x)
    return out


def divide(said, can, brief, person=(), first=""):
    """Every way to divide these words over the blanks, up to two: more than one is already too many. {name: (from, to, its small word)}"""
    whens = [x for x in can if x in WHEN]
    time = times(said) if whens else {}
    known, out = set().union(*can.values()), []
    marks = [n for n, x in enumerate(said) if x in known or x in PREPS or n in time]
    if len(marks) > 12:
        return []

    def go(at, had):
        for name in can:
            start = at + 1 if said[at] in can[name] else at if name in whens and at in time and said[at] not in MARKS else None
            if name in had or start is None:
                continue
            mark = said[at] if start > at else "on"
            for end in [n for n in marks if n > start] + [len(said)]:
                inside = [n for n in time if start < n < end] if name not in whens and mark != "saying" and any(x not in had for x in whens) else []
                if any(time[n] or name in brief for n in inside):
                    break                               # "about colors at nine", and there is a blank for the time
                if end > start and len(out) < 2 and fits(" ".join(said[start:end]), name, mark, can, person):
                    now = {**had, name: (start, end, mark)}
                    if end == len(said):
                        out.append(now)
                    else:
                        go(end, now)
                if name in brief and name not in whens and end < len(said):
                    break
    if first and said[0] not in known:
        for end in marks:
            if end and not any(n < end and (said[n] != "by" or said[end] != "by") for n in marks):       # "Stand by Me by Ben E King"
                go(end, {first: (0, end, "")})
    elif marks[:1] == [0]:
        go(0, {})
    return out


def whole(value, name, mark="", brief=BRIEF):
    """Is this a thing he can have meant, and all of it? "Sam at nine" is a schedule, "Sam that I'm late" a message."""
    said = value.split()
    core = [x for x in said if x not in ARTICLES]
    if not core or len(core) == 1 and core[0] in OPEN:
        return False
    if name in WHEN or mark == "saying":                # a time was looked at already, and a message can be anything
        return True
    return said[-1] not in DANGLES and not LATER.search(value) and not AGAINST.search(value) and (mark or said[0] not in AFTER | MARKS and not re.search(r"\bby\b.* and\b", value)) and (
        name not in brief or len(said) <= 6 and not MORE.search(value) and said[0] not in DANGLES - {"the", "a", "an", "my"} and not STRAY & set(re.sub(r"\bin laws?\b", "", value).split()))


def once(value, name, steps):
    """"three nights" for "a hotel for {nights} nights": the word that stands in the step already goes."""
    after = [re.match(r" (\w+)", x[m.end():]) for x in steps for m in BLANK.finditer(x) if m[1].casefold() == name]
    said, unit = value.split(), after[0][1].casefold().rstrip("s") if after and all(after) else ""
    same = unit and all(x[1].casefold().rstrip("s") == unit for x in after)
    return len(said) - 1 if same and said[-1].rstrip("s") == unit and set(said[:-1]) - ARTICLES else len(said)


def capitals(said, raw, spans, free=()):
    """Words a to b of what he said, as he or the voice service wrote them."""
    chunks = list(re.finditer(r"[^\s,;:\u2013\u2014]+", raw or ""))
    got = [words.clean(m[0]) for m in chunks]
    if [x for g in got for x in g] != said:             # a name was mended on the way: word by word then
        was = {}
        for m, g in zip(chunks, got):
            if len(g) == 1:
                was.setdefault(g[0], trim(m[0]))
        return {k: " ".join(was.get(x, x) for x in said[a:b]) for k, (a, b) in spans.items()}
    owner = [m for m, g in zip(chunks, got) for _ in g]
    out = {}
    for k, (a, b) in spans.items():
        cut = a and owner[a - 1] is owner[a] or b < len(said) and owner[b - 1] is owner[b]      # "Sam/about"
        out[k] = " ".join(said[a:b]) if cut else " ".join(trim(raw[owner[a].start():owner[b - 1].end()], " .,;:\t\r\n" if k in free else " .,;:!?\t\r\n").split())
    return out


def trim(text, signs=" .,;:!?\t\r\n"):
    text = text.strip(signs)
    for a, b in ('""', "\u201c\u201d", "''", "\u2018\u2019"):
        if len(text) > 2 and text[0] == a and text[-1] == b and a not in text[1:-1]:
            text = text[1:-1].strip(signs)
    return text


def heard(said, name, steps, raw=""):
    all_, called = names(steps), " ".join(words.clean(name))
    if not all_ or not called:
        return None
    lead = LEAD.match(said).end()
    lead = next((n for n in (0, lead) if said.startswith(called + " ", n)), None)        # a routine can be called "start work"
    if lead is None:                                    # "please start work for Sam": only the first words go
        lead = re.match(POLITE, said).end()
        if not said.startswith(called + " ", lead):
            return None
    end, at = (TAIL_IT if all_ == ["it"] else TAIL).sub("", said), lead + len(called) + 1
    if all_ != ["it"] and end[at:].startswith("routine "):
        at += len("routine ")
    skip, rest = len(said[:at].split()), end[at:].split()
    if all_ == ["it"]:
        return capitals(said.split(), raw, {"it": (skip + 1, skip + len(rest))}) if len(rest) > 1 and rest[0] in IT else None
    if not 1 < len(rest) <= 60 or len(all_) > 6 or sum(x in PREPS for x in rest) > 8 or len(reflex.parts(raw or said)) > 1:
        return None
    sure, maybe, person = signs(steps)
    if "saying" in rest and any("saying" in x for x in sure.values()):
        rest = said[at:].split()                        # "saying no thanks": the last word is his message
    brief = BRIEF | person | {k for k, v in sure.items() if v and v <= {"by", "from"}}
    first = leads(steps, sure, person) if len(all_) > 1 and " " in called else ""
    ways = divide(rest, {k: v | maybe.get(k, set()) for k, v in sure.items()}, brief, person, first)
    if len(ways) != 1 or not all(whole(" ".join(rest[a:b]), "who" if k in person else k, mark, brief) for k, (a, b, mark) in ways[0].items()):
        return None
    if first in ways[0] and not ways[0][first][2] and rest[ways[0][first][1]] == "for" and not any("for" in x for x in sure.values()):       # "budget for Q3" is one file
        return None
    open_ = set(sure) - set(ways[0])
    if any(set(rest[a + 1:b]) & sure[k] for a, b, mark in ways[0].values() if mark != "saying" for k in open_):       # "called Emma by nobody I know": that word was for the other blank
        return None
    if any(mark and mark not in sure[k] and (open_ - brief or not sure[k]) for k, (a, _, mark) in ways[0].items()):       # "with Sam" and no day yet is clear, "for the launch" and nobody yet is not
        return None
    if "saying" in rest and any(words.has_order(x) for x in re.split(r"(?<=[.!?\u2026])\s+", (raw or "").strip())[1:]):       # "saying hi. Open Discord."
        return None
    spans = {k: (a + skip, a + skip + once(" ".join(rest[a:b]), k, steps)) for k, (a, b, _) in ways[0].items()}
    return capitals(said.split(), raw, spans, {k for k, x in ways[0].items() if x[2] == "saying"})


def blank(steps, words_):
    """words_: {"who": "Sam", "topic": "the launch"}, or only the words; then each blank gets its name from what stands in front of it."""
    named = isinstance(words_, dict)
    todo = list(words_.items()) if named else [("", v) for v in ([words_] if isinstance(words_, str) else words_)]
    used, rules = set(names(steps)), []
    for name, text in todo:
        name, text = str(name).strip(" {}").casefold(), " ".join(str(text).split()).strip(" .,;:!?\"")
        if named and not BLANK.fullmatch("{" + name + "}"):
            raise ValueError(f"{name!r} cannot be the name of a blank")
        if not set(words.clean(text)) - ARTICLES - DANGLES:
            raise ValueError("I need to know which words change each time")
        for want in dict.fromkeys((text, re.sub(r"(?i)^(?:the|an?|my) ", "", text))):
            rule = r"(?<![\w{])" + r"\s+".join("['\u2019]".join(map(re.escape, re.split("['\u2019]", x))) for x in want.split()) + r"(?!\w)"
            hit = next(((x, m) for x in steps for m in re.finditer(rule + r"|" + BLANK.pattern, x, re.I) if not m[0].startswith("{")), None)
            if hit:
                break
        else:
            raise ValueError(f"none of the steps has {text!r} in it")
        if not name:
            before = [x for x in words.clean(hit[0][:hit[1].start()]) if x not in ARTICLES][-1:]
            first = "who" if before and before[0] in TELLS | {"to", "with"} else "topic" if before and before[0] in ("about", "on") else "title" if before == ["called"] else "what"
            name = next(x for x in (first, *(f"{first}{n}" for n in range(2, 99))) if x not in used)
        used.add(name)
        rules.append((len(want), name, rule))
    rules.sort(key=lambda x: -x[0])                     # "Sam Lee" before "Sam"
    all_ = re.compile("|".join([r"\{[^{}]*\}"] + [f"(?P<n{n}>{r})" for n, (_, _, r) in enumerate(rules)]), re.I)
    return [all_.sub(lambda m: m[0] if m.lastgroup is None else "{" + rules[int(m.lastgroup[1:])][1] + "}", x) for x in steps]
