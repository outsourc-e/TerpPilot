"""Routines with more than one blank: "send update to Sam about the launch" fills {who} and {topic}.

    names(steps)                    the blanks in these steps, in the order they come
    fill(steps, values)             the steps with his words in them. rest="..." shows what is still open; without it an open blank is an error
    heard(said, name, steps, raw)   the values in what he said, or None. Some may be missing, then missing() has the question
    missing(steps, values)          that question, or ""
    blank(steps, words)             the steps with words that change every time made into blanks

{it} alone works as it always did: "research mode for salt" and nothing else. With several, the small word in front says which one is meant:
the one in front of the blank in a step ("send it to {who}"), or the one that goes with its name ({topic}: about). If what he said
can be divided in two ways ("about the trip to Rome"), nothing is filled in here and the model decides.
"""
import re

import reflex
import words

BLANK = re.compile(r"\{(?!I[tT]\}|iT\})([A-Za-z]\w*(?: \w+){0,2})\}")          # {It} was never a blank
AGAIN = re.compile(r"(?:\b([Tt]he|[Aa]n?|[Mm]y) )?" + BLANK.pattern)
BEFORE = re.compile(r"(?:\b(\w+) )?(?:\b(\w+) )?$")
PREPS = ("to", "for", "about", "with", "on", "called")
ARTICLES = {"the", "a", "an", "my"}
IT = {"for", "on", "about", "with"}                                            # what habits.py takes in front of {it}
WHO = "who whom person people name contact friend client customer recipient someone somebody team".split()
WHEN = "when day date time hour month".split()
WHERE = "where place city town country address".split()
TOPIC = "topic subject matter theme about reason".split()
GOES = {**dict.fromkeys(WHO, {"to"}), **dict.fromkeys(WHEN, {"on"}), **dict.fromkeys(WHERE, {"to"}), **dict.fromkeys(TOPIC, {"about"}),
        "title": {"called"}, "to": {"to"}, "for": {"for"}, "with": {"with"}, "on": {"on"}, "called": {"called"}}
MAYBE = {**dict.fromkeys(WHO, {"for", "with"}), **dict.fromkeys(WHEN, {"for"})}      # "for Sam about lunch" is clear, "for the launch" alone may be either
TELLS = set("message text call phone ring email mail dm ping tell ask invite write notify".split())       # behind these stands a person
BRIEF = set(WHO + WHEN + WHERE) | set("to number amount count price app".split())       # these have no "about" or "to" inside them, a topic can
LEAD = re.compile(r"(?:(?:hey|ok|okay|please|terp ?pilot|terp|can you|now|let's|lets|go ahead and) )*(?:(?:start|run|do|launch|activate|begin|turn on|go into|switch to|enter|hit)(?: up)? (?:the |my )?)?")
TAIL, TAIL_IT = re.compile(r"(?: (?:please|now|for me|thanks|thank you))+$"), re.compile(r"(?: (?:please|now|for me))+$")       # the second is the one in habits.py
OPEN = set("someone somebody whoever anyone anybody something whatever anything blank it that this him her them these those me us you one".split())       # not the thing itself: the model sees what he means
DANGLES = set("to the a an my for with of about on in at and or but called um uh".split())
MORE = re.compile(r"\b(?:that|saying|because|instead|too|then)\b")
LATER = re.compile(r"\b(?:today|tonight|tomorrow|later|every(?! ?(?:one|body|thing))|daily|hourly|weekly|at (?:\d+|noon|midnight|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half|quarter)|(?:in|after) (?:\w+ ){1,3}(?:seconds?|minutes?|hours?|days?|weeks?)|"
                   r"on (?:mon|tues|wednes|thurs|fri|satur|sun)days?|(?<=\w )(?:when(?:ever)?|if|once|unless|until|till|before|after|as soon as|and then|then))\b")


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
    """The small words that say which blank is meant, those that only may, and which blanks are short."""
    out, person = {x: set(GOES.get(x, ())) for x in names(steps)}, set()
    for step in steps:
        for m in BLANK.finditer(step):
            two, last = BEFORE.search(step[max(0, m.start() - 60):m.start()]).groups()
            near, name = ((two if last and last.casefold() in ARTICLES else last) or two or "").casefold(), m[1].casefold()
            if near in PREPS:
                out[name].add(near)
            elif near in TELLS and name not in GOES and name != "it":
                out[name].add("to")
                person.add(name)
    if len(out) == 1:                                   # one blank: as loose as {it}
        return {x: has | IT for x, has in out.items()}, {}, person
    known = set().union(*out.values())
    return out, {x: {"for", "with"} if x in person else MAYBE.get(x, set()) if has else set(PREPS) - known for x, has in out.items()}, person


def divide(said, can, brief):
    """Every way to divide these words over the blanks, up to two: more than one is already too many."""
    marks, out = [n for n, x in enumerate(said) if x in PREPS], []

    def go(at, had):
        for name in can:
            if name in had or said[at] not in can[name]:
                continue
            for end in [n for n in marks if n > at + 1] + [len(said)]:
                if end > at + 1 and len(out) < 2:
                    now = {**had, name: (at + 1, end)}
                    if end == len(said):
                        out.append(now)
                    else:
                        go(end, now)
                if name in brief and end < len(said):
                    break
    if marks[:1] == [0]:
        go(0, {})
    return out


def whole(value, name):
    """Is this a thing he can have meant, and all of it? "Sam at nine" is a schedule, "Sam that I'm late" a message."""
    said = value.split()
    core = [x for x in said if x not in ARTICLES]
    return bool(core) and not (len(core) == 1 and core[0] in OPEN) and said[-1] not in DANGLES and (name in WHEN or not LATER.search(value)) and (
        name not in BRIEF or len(said) <= 6 and not MORE.search(value) and said[0] not in DANGLES - {"the", "a", "an", "my"})


def capitals(said, raw, spans):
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
        out[k] = " ".join(said[a:b]) if cut else " ".join(trim(raw[owner[a].start():owner[b - 1].end()]).split())
    return out


def trim(text):
    text = text.strip(" .,;:!?\t\r\n")
    for a, b in ('""', "\u201c\u201d", "''", "\u2018\u2019"):
        if len(text) > 2 and text[0] == a and text[-1] == b and a not in text[1:-1]:
            text = text[1:-1].strip(" .,;:!?")
    return text


def heard(said, name, steps, raw=""):
    all_, called = names(steps), " ".join(words.clean(name))
    if not all_ or not called:
        return None
    lead = LEAD.match(said).end()
    lead = next((n for n in (0, lead) if said.startswith(called + " ", n)), None)        # a routine can be called "start work"
    if lead is None:                                    # "please start work for Sam": only the first words go
        lead = re.match(r"(?:(?:hey|ok|okay|please|terp ?pilot|terp|can you|now|let's|lets|go ahead and) )*", said).end()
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
    ways = divide(rest, {k: v | maybe.get(k, set()) for k, v in sure.items()}, BRIEF | person)
    if len(ways) != 1 or not all(whole(" ".join(rest[a:b]), "who" if k in person else k) for k, (a, b) in ways[0].items()):
        return None
    open_ = set(sure) - set(ways[0])
    if any(rest[a - 1] not in sure[k] and (open_ - BRIEF - person or open_ and not sure[k]) for k, (a, _) in ways[0].items()):       # "with Sam" and no day yet is clear, "for the launch" and nobody yet is not
        return None
    return capitals(said.split(), raw, {k: (a + skip, b + skip) for k, (a, b) in ways[0].items()})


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
