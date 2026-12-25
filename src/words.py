"""What counts as a spoken yes, no or stop. Decided here, never by a model."""
import difflib
import re
import unicodedata
import tongue

# What a browser writes behind the name of the page in its title. Chrome's kind takes a hyphen, Firefox a long dash; Edge puts the profile between them, and how many more tabs there are
BROWSER = re.compile(r"(?:(?: and \d+ more pages?)?(?: - (?:Personal|Work|Profile \d+))?(?= - Microsoft\W+Edge\b)| [-\u2013\u2014] (?:(?:Google Chrome|Microsoft\W+Edge|Brave)(?: (?:for Testing|Beta|Dev|Canary|Nightly))?|Vivaldi|Opera|Chromium|"
                     r"(?:(?:Mozilla Firefox|Firefox Developer Edition|Firefox Nightly|Zen Browser|LibreWolf|Waterfox|Floorp)(?: [^-\u2013\u2014]*)?|Nightly(?: Private Browsing)?))$)")           # "Private Browsing" is named in his language


def site(title):
    """The name of the page, without the browser's own behind it."""
    return BROWSER.sub("", str(title or ""))

FILLER = {"uh", "um", "er", "please", "terp", "terppilot", "terp", "terppilot", "hey", "oh", "well", "man", "bro", "thanks", "thank", "you", "just", "so", "and"}
YES = {"yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "confirm", "confirmed", "approved", "do it", "go ahead",
       "go for it", "send it", "delete it", "yes do it", "of course", "affirmative", "ok do it", "okay do it", "ok yes", "okay yes"}
AFTER_YES = {"yes", "yeah", "yep", "do", "it", "go", "ahead", "for", "that", "that's", "thats", "fine", "right", "correct", "i'm",
             "im", "sure", "delete", "send", "remove", "them", "this", "one", "now", "ok", "okay"}
AGAINST = {"no", "nope", "nah", "not", "don't", "dont", "stop", "cancel", "never", "wait", "hold", "actually", "but", "leave", "skip",
           "forget", "abort", "undo", "instead"}
# Names that every listener gets wrong in the same few ways. Mended before anything else looks at the words.
NAMES = [(re.compile(p, re.I), n) for p, n in (
    (r"\b(?:(?:ex|x)[ -]?)?(?:c|k|sc|sk|g)ali?(?:e|i)?[ -]?draw\b|\b(?:a )?scal[ae] ?draw\b|\bexcal(?:i|a|e)?[ -]?(?:draw|dra|drawl)\b|\bex(?:tra)? cali ?draw\b", "Excalidraw"),
    (r"\bgr(?:o|ou|aw)(?:k|ck|g|c)[ -]?(?:bot|bott|but|bought)\b", "Grokbot"), (r"\banti[ -]gravity\b", "Antigravity"),
    (r"\bco(?:dex|decs|decks|dacks|-dex)\b|\bcode ?x\b", "Codex"), (r"\b(?:terp|turp|turb|terb|tirp|tirb|tarp|terra|tera|tara|terror|derp)[ -]?pilot\b", "TerpPilot"), (r"\bhey,? (?:tarp|derp|turf)\b", "Hey Terp"), (r"\b(?:turp|turb|terb|tirp|tirb)\b", "Terp"),
    (r"(?<=play )(?:some )?(?:x+ ?x+ ?|x )(?:extension|tentacion|tentation)\b|\bx+ ?tentac?t?ion\b", "XXXTentacion"), (r"\bskydrive\b(?= (?:can|does|is|did|has))", "Skydive"), (r"\bo ?b ?s\b", "OBS"))]


def names(text):
    for wrong, right in NAMES:
        text = wrong.sub(right, text)
    return re.sub(r"\s+([.,!?])(?=[A-Z\s]|$)\s*", r"\1 ", re.sub(r"^[\s.,;:!?\u2014-]+(?!\d)", "", text)).rstrip(" ")      # the voice service writes ". And then .So": the marks go where they belong


# What people say in front of a stop without thinking, and behind it. "Yeah, stop" is one, "yeah, cancel it" can be the answer to a question
SIGHS = (r"(?:ah|uh+|um+|uhm|er+|erm|ugh|oops|whoops|whoa|yo|well|right|alright|all right|man|bro|dude|(?:my )?(?:god|gosh)|my goodness|my fucking god|omg|jesus(?: christ)?|(?:holy )?shit|crap|damn(?: it)?|dammit|goddamn(?: it)?|goddammit|fuck|fucking|"
         r"what the (?:hell|fuck|heck)|for (?:god's|fuck's|christ's|heaven's) sake|bruh|ayo|argh|ugh+h|ew|hmm+|hm|eh|but|yeah no|hang on|hold up|wait a (?:second|sec|minute|moment)|(?:that's )?enough|(?:hey )?computer) ")
STOP = re.compile(rf"^(?:(?:(?:no|wait|okay|ok|hey|oh|terp ?pilot|terp|please|just|whoa|yo|now|well|actually|alright|man) )*hold on(?: (?:please|terp ?pilot|terp|thanks|thank you|now|it|that|stop))*|"
                  rf"(?:(?:no|nah|nope|wait|okay|ok|hey|oh|terp ?pilot|terp|please|just|now|sorry|actually|hold on|you know what|i mean|so|like) |{SIGHS})*(?:"
                  r"(?:cancel|abort|(?:(?:yeah|yep|yes) )?(?:never ?mind|forget it)|cancel (?:it|that|everything)|forget (?:about )?(?:it|that)|"
                  r"(?:(?:yeah|yep|yes|i said|i told you to|i (?:need|want) you to|you (?:need|have) to|you should|(?:(?:can|could|would|will) you|you can)(?! (?:(?:please|just|now) )*stop (?:it|that|this)\b)) (?:(?:please|just|now|fucking) )*)?"
                  r"stop(?: (?:it|that|everything|everybody|everyone|all of (?:you|them|it)|right there|(?:for )?a (?:second|sec|minute|moment)|doing (?:it|that|this)|what(?:ever)? (?:you're|you are) doing|working(?: on (?:it|that|this))?))?)"
                  r"(?: (?:please|terp ?pilot|terp|thanks|thank you|now|it|that|stop|cancel|right now|right away|immediately|at once|already|for now|here|no|wait|man|bro|dude|bruh|mate|dear|love|darling|honey|sweetie|buddy|okay|ok|damn it|dammit|for (?:god's|fuck's|christ's|heaven's) sake|very much|i said(?: stop)?))*))(?:(?<! stop)(?<!^stop)(?<!cancel)(?<!abort) (?:and|then))?$")


# While a page is scrolling by itself, these end it as well.
ENOUGH = re.compile(r"^(?:(?:ok|okay|hey|um|uh|alright|all right|yeah|yep|terp ?pilot|terp|right|perfect|nice|cool|and|just|you can|please) )*(?:stop (?:the )?scroll(?:ing)?|stop there|(?:right )?there|that's (?:good|enough|fine|it|perfect)|"
                    r"enough|hold it|hold up|pause|pause it|pause (?:the )?scroll(?:ing)?|wait|good|quit scrolling|don't scroll)(?: (?:please|now|there|terp ?pilot|terp|for now|thanks|thank you))*$")


def is_enough(text):
    text = steady(text)
    return bool(ENOUGH.match(" ".join(clean(tongue.en(text))))) or is_stop(text)


# "S-s-stop!", "sto- stop it", "c-cancel that": a first sound said more than once. Only in front of these words, so "T-shirt" and "e-mail" stay what they are
STUTTER = re.compile(r"(?i)\b(?:(s|st|sto|c|canc|n|nev|ab|h|ho)(?:[-\u2013\u2014.\u2026]+\s*|\s+))+(?=(stop|cancel|never ?mind|abort|hold on)\b)")


def steady(text):
    """The words without a stutter in front of a stop."""
    return STUTTER.sub(lambda m: "" if m[2].casefold().startswith(m[1].casefold()) else m[0], text) if len(text) < 500 else text


SMALL = {"a", "an", "the", "to", "is", "are", "am", "my", "me", "i", "i'm", "for", "like", "of", "in", "on", "at", "it", "its", "it's", "that", "this", "can", "could", "would", "will", "what's", "what", "do", "does", "be", "or", "from", "with", "up",
         "yeah", "no", "yes", "okay", "ok", "right", "here", "there", "now", "then", "about", "some", "s", "we", "we're", "going"}
DIGITS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
DIGITS |= {w: str(10 * n) for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def numbers(text):
    """The words, with "forty seven" as 47."""
    out, open_ = [], False
    for x in clean(text):
        n = DIGITS.get(x)
        if n and open_ and len(n) == 1 and n != "0":
            out[-1], open_ = str(int(out[-1]) + int(n)), False
        else:
            out.append(n or x)
            open_ = bool(n) and len(n) == 2 and n[1] == "0" and n != "10"
    return out


SCRAPS = set("open tab already there here now up please too it that this one window page site app somewhere".split())


def is_scrap(text):
    """One word left over from a sentence that was carried out before it had ended."""
    said = clean(text)
    return len(said) == 1 and said[0] in SCRAPS


THEN = re.compile(r"(?:\b(?:and|then)\b|,)(?: (?:and|then|also|please|just|there|in it|can you|could you))* (draw|sketch|paint|write|type|put|add|make|create|set|start|play|pause|search|find|look|go|open|close|click|press|scroll|read|tell|show|send|save|copy|paste|fill|turn|move|change|rename|delete|remove|pick|select|calculate|check|give|summarize|explain)\b", re.I)


def more_to_do(text):
    """What is left to do once the first thing is done: "draw me a mouse" of "open Paint and draw me a mouse". "No, just open the folder" is one thing."""
    text = re.sub(r"(?i)^\W*(?:(?:no|nah|nope|okay|ok|yes|yeah|wait|actually|hey|alright|cool|so|and|then|just|please|instead)\b\W*)+", "", text or "")
    m = THEN.search(text)
    return text[m.start(1):].strip(" .!?") if m and len(clean(text[:m.start()])) > 1 else ""


def wants_words(text):
    """Is part of the request something to be told, or only something to be done?"""
    return "?" in text and not re.match(r"(?i)\W*(?:(?:hey|terp ?pilot|terp|ok|okay|and|so)\W+)*(?:can|could|would|will) you\b", text) or bool(re.search(
        r"(?i)\b(?:tell (?:me|us)|what|what'?s|which|who|who'?s|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count|say(?! (?:hi|hello|hey|yo|thanks|thank|sorry|good|happy)\b))\b", text)) or tongue.has("asks", text)      # "tell him hi" is something to do


def heard_better(first, second):
    """Two listeners wrote down the same request. Does the second one have something that matters and the first one does not?
    "40 sounds 12" and "47 times 12" are two different sums; "lofi" and "lo-fi" are the same music."""
    a, b = numbers(first), numbers(second)
    whole = "".join(a)
    near = lambda x: x in a or not x.isdigit() and (len(x) > 1 and x in whole or any(not y.isdigit() and (difflib.SequenceMatcher(None, x, y).ratio() >= .8 or x[:4] == y[:4] and len(y) > 3) for y in a))
    return any(not near(x) for x in b if x not in SMALL | FILLER | {"percent", "dollars", "times", "plus", "minus", "divided", "by"}) or [x for x in a if x.isdigit()] != [x for x in b if x.isdigit()] and any(x.isdigit() for x in b)


TURNS = {"no", "not", "don't", "dont", "never", "wait", "stop", "cancel", "instead", "except", "without", "unless"}


def same_request(first, second):
    """May the first writing of a request stand for the second one? Never if the second says more, says something else, or takes anything back."""
    a, b = clean(first), clean(second)
    return a == b or .7 * len(a) <= len(b) <= len(a) + 2 and not (set(b) ^ set(a)) & TURNS and not tongue.has("no", " ".join(set(b) ^ set(a))) and not heard_better(first, second)


def truer(best, other):
    """Two listeners wrote down the same short moment, and the first one is the better one and knew what was on the screen: "Click Kubek" and "Click back".
    Should its words stand for the other's? Never when that one heard a no or a stop, and never for a longer request."""
    a, b = clean(best), clean(other)
    return bool(a and b) and len(b) <= 7 and abs(len(a) - len(b)) <= 2 and a != b and not is_stop(other) and not (set(b) ^ set(a)) & TURNS and (
        a[0] == b[0] or difflib.SequenceMatcher(None, "".join(a), "".join(b)).ratio() >= .5)


# Things only the hands can do. If the voice answers one of these itself, nothing has happened, whatever it says.
ORDER = re.compile(r"^(?:(?:hey|hi|ok|okay|alright|terp ?pilot|terp|please|and|then|also|now|so|yo|just|quickly|actually|um|uh|uhm|er|hmm|like|well|oh|yeah|yep|yes|no|nice|cool|perfect|great|gotcha|thanks|thank you|sorry|here|can you|could you|would you|will you|"
                   r"i want you to|i need you to|i'd like you to|go ahead and|let's|for me|do me a favor and|(?:two|three|a (?:couple|few)(?: of)?) things|first(?: of all| off| up)?|second|secondly|third|finally|"
                   r"(?:number )?(?:one|two|three)(?= (?:open|close|go|pause|play|press|turn|find|switch|scroll|tell|read|start|stop|can you)\b)|go(?: and)?(?= (?:open|close|pause|play|press|click|turn|mute|scroll|search|read|type|write|delete|send)\b)) )*"
                   r"(?:press (?!release|conference|coverage|is|was)|tap (?!water|dance)|hit (?:the|that|on) (?!gym|road|sack|hay|wall|jackpot)|exit|open(?: up)? \w+|close|launch|play (?!devil|along|it cool)|pause|resume|skip|next (?:song|track|one)|mute|unmute|volume|minimize|maximize|"
                   r"turn (?:it|that|this|the|my|up|down|on|off)|set (?:a|an|the|my|it|volume)|(?:start|cancel|stop) (?:a|an|the|my) (?:timer|alarm|reminder)|"
                   r"wake me|remind me|remember (?!when|the time|how|what)|don't forget|forget (?:that|about|what) \w+|note (?:that|down)|(?:make|take) a note|"
                   r"write (?:that|this|it) down|search|google|look up|pull up|bring up|go (?:back )?to (?!sleep|bed|hell)|switch (?:to|back|over)|scroll|click|insert|"
                   r"clear (?:it|that|this|the)|continue scrolling|(?:keep|start) (?:\w+ )?scrolling|type|post|tweet|send|message|text|reply|delete|add|dictate|refresh|reload|erase|drag|full ?screen|(?:move|put) (?:it|this|that|the|my)|make (?:it|this) full|"
                   r"like (?:every|all)(?: \w+){0,3}? (?:posts?|videos?|comments?|photos?|pictures?|tweets?|replies|messages)\b(?! (?:he|she|they|i|we|is|are|was|were)\b)|unsubscribe|unfollow|"
                   r"(?:tick|untick|uncheck|archive|star|follow) (?:off|all|every|these|those|them)\b|check (?:off|all|every)\b|"
                   r"draw|sketch|circle|underline|highlight|cross (?:out|off)|point (?:at|to)|mark (?!my)|label|solve|sign (?:this|that|it|here)|crop|resize|rotate|split|cut|"
                   r"trim|export|explain (?:this|that|what|how|it)|show (?:me|where)|teach me|walk me through|take me|jump to|skip (?!lunch|it if)|read (?:me|this|that|it|what)|"
                   r"translate|summari[sz]e|compare|find|look (?:for|at this)|grab|copy|paste|rename|zip|clean up|undo|put (?!simply|differently)|get rid|get (?:that|this|it) (?:\w+ ){0,3}(?:off|out|out of)|"
                   r"bring back|fill (?:this|that|it|out)|tell (?!me (?:about|a|more|something|how|why))\w+|ask (?!me|you|yourself)\w+|have (?!you|to|a|an|fun|been|we|i)\w+ (?:\w+ )?(?:do|fix|make|write|check|run|look|clean|test|build)|"
                   r"(?:(?:un)?install|update|upgrade) (?!(?:is|was|on|of|from|about|size|took|we|i|he|she|they)\b)\w+|spawn|spin up|run (?!that by|it by|out|into)|push|publish|start (?!over)|stop (?!it|that|being|lying)|end (?:the )?(?:stream|recording)|kill|make (?:it|this|that|me|a|all) (?!sense|sick|happy|laugh|think|feel)|"
                   r"clip (?:that|it|this)|record (?:this|that|my|the|it|me)|(?:write|save|upload|answer) (?:me|a|an|back|this|that|it|him|her|the|my|\w+ \w+ \w+ across)|keep (?:it|this|that) (?!real|up bro)|"
                   r"don't (?:let|show)|what's (?:wrong with|eating|taking)|watch (?:this|what|my|the|for)|let me know|every (?:\d+ |morning|day|night|hour|minute|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
                   r"from now on|when(?:ever)? .+ (?:tell|open|let|play|start|remind|stop) |(?:every|each|any|the next|next) ?time .+ (?:remind|tell|warn) me |next time i .+ the (?:fix|answer|solution|cause|reason|trick) (?:is|was) |(?:hide|(?:stick|pin) a|forget the|remove the) (?:my )?(?:sticky )?notes?\b|if .+ (?:tell|open|let|play|start|remind) |(?:do|run) \w+(?: \w+)? (?:but|again)|"
                   r"bookmark|block|unfollow|follow (?!your|the money)\w+|repost|schedule|react|invite|hop in|join|cancel|unsubscribe|change (?:my|the|this|that|it)|fix (?:my (?!life)|this|that|it|the)|"
                   r"lock|clean|move|select|copy|throw|what(?:'d| did) (?:he|she|they|i miss)|what's (?:\w+ ){1,2}(?:working on|doing)|where(?:'d| did) (?:that|the|my)|give me (?!a (?:sec|second|minute|break))|"
                   r"go (?:find|do|through|get|check))\b")


# "Priya actually wants five of those", "the lamps should be four": said like news, meant as a change. Only with a number in it, because without one it may be just talk.
COUNT = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|fifty|a dozen|half a dozen|another|an extra)"
CHANGE = re.compile(r"\b(?!(?:i|you|we|who|they|everyone|everybody|nobody|somebody|someone|people|one)\b)[\w']+ (?:(?:actually|really|now|just|also|only) )*(?:wants?|needs?|asked for|would like) (?:only |just )?" + COUNT + r"\b(?! (?:to|hours?|minutes?|days?|weeks?|months?|years?|sec)\b)"
                    r"|\b(?:should|is supposed to|are supposed to|was supposed to) (?:(?:actually|really|only|just) )*(?:be|say) (?:only |just )?" + COUNT + r"\b(?! (?:to|of (?:us|them|you)|hours?|minutes?|days?|weeks?|months?|years?)\b)")


def has_change(text):
    return any(CHANGE.search(" ".join(clean(part))) for part in re.split(r"[.!?;\u2014]+\s*", text))


def caught_up(said, got):
    """This PC's ears have the whole request, the other listener is still writing. Its words without the end of the request before this one,
    and whether they go as far as the request does. "three no wait make that" is not another way to hear "no wait make that 4"."""
    skip = next((k for k in range(1, 4) if len(said) > 1 and got[k:k + 2] == said[:2] and got[:2] != said[:2]), 0)
    got = got[skip:]
    behind = len(got) < len(said) and said[:len(got)] == got or len(got) > 1 and got[-2:] != said[-2:] and any(said[i:i + 2] == got[-2:] for i in range(len(said) - 2))
    return got, not behind


GOODBYE = re.compile(r"^(?:(?:okay|ok|alright|all right|cool|great|perfect|thanks|thank|you|hey|terp ?pilot|terp|well|now|so|that's (?:it|all)(?: for (?:now|today))?|we're done|i'm done|please|just|and|"
                     r"can|may|go ahead and|bye|goodbye) )*"         # each word fits in one place only. With "thank you" beside "thank" and "you", 25 of them in a row take minutes
                     r"(?:turn (?:yourself|your self) off|turn off yourself|shut (?:yourself|your self) (?:off|down)|hang up|end (?:the|this) call|stop listening|go to sleep|sign off|"
                     r"(?:good ?bye|bye bye|bye|see you later|see you|talk to you later|good night)(?: (?:terp ?pilot|terp))?)(?: (?:now|please|terp ?pilot|terp|thanks|thank you|bro|man))*$")


START = r"^(?:(?:okay|ok|alright|all right|hey|yo|bro|dude|man|actually|now|and|so|please|well|terp ?pilot|terp|hang on|can you|could you|just|i need you to|i want you to|for now|oh|wait) )*"
# He wants it to work on without talking.
HUSH = re.compile(START + r"(?:(?:be|stay|keep) (?:quiet|silent)|(?:stop|quit|no more) talking|shut (?:up|the fuck up)|hush|quiet mode|silent mode|don't (?:talk|say anything)|mute yourself|talk less)\b"
                  r"(?!(?: please| now| for (?:[\w']+ ){0,5}?(?:hours?|minutes?|mins?|seconds?|secs?|while|bit|moment|now)){0,2} (?:about|when(?:ever)?|if(?! (?:you (?:can|could|please|would|like|don't mind|wouldn't mind)|possible)(?: (?:please|bro|man|dude|terp|terp ?pilot|now|for|i|i'm|i've|we|we're|my|the|this|it's|there's|somebody's|someone's)\b|$))|as soon as|once|after|before|at (?!me|us|all)|every|unless)\b)")          # "when I'm in a game" is for later
LOUD = re.compile(START + r"(?:(?:you can|start) (?:talk|speak|talking|speaking)(?: again)?|unmute yourself|talk to me(?: again)?|quiet mode off|(?:turn off|end|stop|leave) (?:quiet|silent) mode|you can unmute)\b")
# He turns to somebody else for a moment.
HOLD = re.compile(START + r"(?:(?:(?:hold on|hang on|give me)(?: (?:a|one|for a|for one|just a))? |(?:just )?(?:a|one) )(?:sec|second|minute|min|moment)|hold on|hang on|(?:stop|pause) listening(?: for)? (?:a|one) (?:sec|second|minute|min|moment|bit)|"
                  r"(?:i'll|i will|i'm gonna|let me)? ?be right back|brb)(?: (?:please|bro|man|dude|terp ?pilot|terp|(?:i|i'm|i've|let|somebody|somebody's|someone|someone's|my|the|there's|got|gotta|just|this|he|she|they|we)\b.*))?$")
BACK = re.compile(START + r"(?:i'm back|(?:i am|we're) back|back|keep going|go on|go ahead|continue|(?:where were we|you there)|i'm here)\b")
# Everything he says goes into the box under his cursor until he says he is done.
DICTATE = re.compile(START + r"(?:type (?:everything|what|whatever) i say|(?:start|take|begin) (?:a )?dictat\w+|dictation(?: mode)?|write down everything i say|let me dictate|i'm (?:gonna|going to) dictate)\b")
DONE = re.compile(r"^(?:(?:okay|ok|alright|and|now|yeah|terp ?pilot|terp) )*(?:(?:i'm |we're |that's it |all )?done(?: (?:dictating|typing|with that))?|(?:stop|end|finish) (?:dictating|dictation|typing)|dictation off|that's (?:it|all))$")


# What people say while somebody else talks, or once they have heard it. It asks for nothing.
NOD = re.compile(r"^(?:(?:m+(?:h+m+)*h*|(?:h+m+)+|uh+ ?huh+|ah|a(?:ha)+|oh|okay|ok|k|yeah|yep|yup|right|cool|nice|great|wow|gotcha|got it|i see|all ?right|alright|interesting|perfect|thanks|thank you|makes sense|fair enough)(?: |$))+$")
UM = re.compile(r"^(?:(?:u+h*m+|u+h+|er+m*|(?:h+m+)+|m+(?:h+m+)*|ah|oh|well|so|like)(?: |$))+$")
OFFERS = re.compile(r"\?|\b(?:want me to|should i|shall i|i (?:can|could)|would you|let me know|if you (?:want|like|say)|tell me)\b", re.I)


def is_nod(text, during=False):
    """during: it is still talking, so "yes" is one as well."""
    return bool(NOD.match(" ".join("yeah" if during and w in ("yes", "sure", "true", "exactly") else w for w in clean(text))))


def is_um(text):
    """He is looking for the word."""
    return bool(UM.match(" ".join(clean(text))))


def offers(text):
    """Does the end of what the voice said want an answer? Then "okay" is one."""
    return bool(OFFERS.search(" ".join(re.split(r"(?<=[.!?])\s+", text.strip())[-2:])))


def says_no(text):
    """"No", "no wait": while it talks that only means be quiet."""
    said = set(clean(text))
    return bool(said & AGAINST) and said <= AGAINST | FILLER or tongue.only_answer(text) and tongue.verdict(text) is False


def last(text):
    """The last sentence."""
    return ([p for p in re.split(r"(?<=[.!?\u2026])\s+", text) if clean(p)] or [""])[-1]


def quiets(text):
    """It is to be quiet, or to leave something: words that count even when little of them was heard."""
    return bool(is_stop(text) or says_no(text) or mode(text) in ("hush", "hold"))


def not_own(heard, saying, close=False, half=False):
    """What is left of the heard words without the voice's own, that came back through the microphone. They come back with mistakes in them
    ("Priya Nair" as "free and there"), so half of them in the right order is enough, and a word or two more is no person.
    close: some of it was as loud as he is, so a "no" at the very end is his, and so is "who is Priya Nair?" while it talks about her.
    half: it was read in the middle of a word."""
    same = lambda text: [DIGITS.get(w, w) for w in clean(text)]
    said, own = same(heard), same(saying)
    runs = [m for m in difflib.SequenceMatcher(None, own, said, autojunk=False).get_matching_blocks() if m.size > 1 or m.size == len(said)]
    if 2 * sum(m.size for m in runs) < len(said) or not runs:
        return heard
    if close and runs[0].b > 1 and (QUESTION.match(" ".join(clean(heard))) or has_order(heard)):
        return heard
    rest = tail(heard, len(said) - runs[-1].b - runs[-1].size)
    next_ = clean(saying)[runs[-1].a + runs[-1].size:][:1]
    if half and next_ and len(clean(rest)) == 1 and clean(rest)[0][0] == next_[0][0]:
        return ""                               # "it is for no" is how "it is for nine" begins
    for end in (last(rest), tail(rest, 1) if close else ""):
        if quiets(end):
            return end                          # "opened a second or... No."
    return rest if quiets(rest) or len(clean(rest)) > 3 else ""


CALLS = re.compile(r"\b(?:talk|talking) (?:in|during) (?:my )?(?:calls|meetings)$")       # a wish about all of his video calls, for meetings.py. "Don't talk during this meeting" means now


def mode(text):
    """The way of listening he asks for with these words: hush, loud, hold, back, dictate, or nothing."""
    said = re.sub(r"(?<=\w) (?:uh|um|uhm|erm)(?= \w)", "", " ".join(clean(tongue.en(text))))         # "hold on, uh, a second"
    if CALLS.search(said):
        return None
    name, m = next(((name, m) for name, rule in (("dictate", DICTATE), ("loud", LOUD), ("hush", HUSH), ("hold", HOLD), ("back", BACK)) if (m := rule.match(said))), (None, None))
    if name == "hush" and (OTHERS.match(said[m.end():].strip()) or SOMEBODY.search(text)) or name == "hold" and (wants := MEANS.match(said)) and (wants["else"] or has_order(said[wants.end():])):
        return None
    return name


# "Shut up Kyle", "be quiet guys I hear footsteps", "stop talking shit": that is for somebody else
OTHERS = re.compile(r"(?:guys|boys|girls|kids|everybody|everyone|you (?:guys|two|all)|shit|crap|trash|nonsense|back|(?:to|with|over) (?:me|him|her|them|us) like|(?:he|she|they)(?:'s|'re| is| are| can| will)?|about)\b")
SOMEBODY = re.compile(r"^\W*(?:[Oo]h |[Hh]ey |[Jj]ust |[Pp]lease )?(?:[Ss]hut up|[Bb]e quiet|[Ss]top talking),? (?!(?:Terp|Please|Now|Man|Bro|Dude|For|And|Then|Thanks|Okay)\b)[A-Z][a-z]+\W*$")
# "Hold on just open Discord", "hold on, I want the other one": he goes on, and turns to nobody else
MEANS = re.compile(START + r"(?:(?:(?:hold on|hang on|give me)(?: (?:a|one|for a|for one|just a))? |(?:just )?(?:a|one) )(?:sec|second|minute|min|moment)|hold on|hang on) (?:just |please )*(?:(?:i (?:just )?(?:need|want) you to|i forgot|let's) |"
                   r"(?P<else>i (?:want|need|meant|mean) (?:the|that|this|to)\b|the (?:other|wrong|second|first|third|last|next)\b|(?:that's|this is|it's) (?:the wrong|not|wrong)\b|i have a question\b|i (?:just )?want(?:ed)? to ask\b))?")


def besides(text):
    """What he wants done in the same breath as "be quiet" or "you can talk again": "be quiet and open YouTube". Nothing if that is no order."""
    said = tongue.en(text)
    if mode(text) not in ("hush", "loud"):
        return ""
    for m in re.finditer(r"[.!?,;:\u2026\u2014]+\s+|\s+(?:and|then)\s+", said, re.I):
        rest = re.sub(r"(?i)^(?:(?:and|then|so|just|please)\b[\s,]*)+", "", said[m.end():])
        if (HUSH.match(front := " ".join(clean(said[:m.start()]))) or LOUD.match(front)) and has_order(rest) and mode(rest) is None:
            return rest
    first = " ".join(clean(said))
    m = HUSH.match(first) or LOUD.match(first)
    rest = tail(said, len(first[m.end():].split())) if m else ""
    return rest if re.match(r"(?i)(?:just |please )*(?:open|close|play|pause|skip|mute|unmute|turn|clip)\b", rest) else ""


SCRATCH = re.compile(r"^(?:(?:um|uh|no|wait|okay|oh|actually) )*(?:scratch|delete|erase|undo|remove|forget) (?:that|the last (?:one|bit|part|sentence|line)|that last (?:one|bit|part|sentence|line))$")

NAMED = re.compile(r"(?:(?:hey|okay|ok|yo) )?(?:terp(?: ?pilot)?|terp ?pilot|terp)\b")
RETURNED = re.compile(START + r"(?:sorry )?(?:i'?m|i am|we're|we are) back(?: (?:now|again|already))*\b")
# When he is back: that is a plan he tells somebody.
PLAN = re.compile(r"(?:(?:probably|maybe|hopefully|i think|like|around|about|and|but|only|not) )*(?:next|this (?:week|weekend|month|year|morning|afternoon|evening|coming|(?:mon|tues|wednes|thurs|fri|satur|sun)day|spring|summer|autumn|fall|winter)|on|in|at|by|until|till|after|before|tomorrow|tonight|today|later|soon|early|every|each|"
                  r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?|january|february|march|april|may|june|july|august|september|october|november|december)\b")

def returns(text, short=lambda more: False):
    """Is he back from talking to somebody else? Until then nobody but this PC hears him, so words that he may say to that person do not count: "go ahead", "back when I was a kid", "I'm back at work on Monday".
    "I'm back" counts alone, at the end of a clause, and in front of an order or a question; "back" and "you can talk again" only alone; the name always."""
    said = " ".join(clean(tongue.en(text)))
    if NAMED.match(said):
        return True
    m = RETURNED.match(said)
    rule = m or re.match(START + r"(?:back|where were we)\b", said) or LOUD.match(said)
    if not rule or CALLS.search(said) or re.search(r"\b(?:you can|start|to me)\b", said[:rule.end()]) and "again" not in said:
        return False
    left = said[rule.end():].strip()
    if re.fullmatch(r"(?:(?:now|again|please|bro|man|dude|then|thanks|thank you|sorry|okay|ok|terp ?pilot|terp)(?: |$))*", left):
        return True
    head = text[:len(text) - len(tail(text, len(left.split())))].rstrip()
    return bool(m) and (head.endswith((".", "!", "?")) and not head.endswith("..") or bool(since(text, short)) or head.endswith((",", ";", ":", "..", "\u2026", "\u2014", "-")) and not PLAN.match(left))


def since(text, short=lambda more: False):
    """What he wants in the same breath as "I'm back" or the name. Nothing, if that is no order and no question. short: tells a short command, like "go back"."""
    said = " ".join(clean(text))
    m = RETURNED.match(said) or BACK.match(said) or re.match(r"(?:(?:hey|okay|ok|yo) )?(?:terp ?pilot|terp)\b", said)
    more = tail(text, len(said[m.end():].split())) if m else ""
    more = re.sub(r"^[\W_]*(?:(?:and|so|now|then|okay|ok)\b[\W_]*)*", "", more, flags=re.I)
    return more if has_order(more) or QUESTION.match(" ".join(clean(more))) or more and short(more) else ""


def behind(text):
    """What he already says in the same breath as "type what I say". "Until I say done" is not part of it."""
    said = " ".join(clean(text))
    m = DICTATE.match(said)
    more = said[m.end():].split() if m else []
    return tail(text, len(more)) if len(more) > 2 and more[0] not in {"till", "until", "now", "please", "for", "in", "into", "on", "here", "and", "so", "from", "to", "with", "as", "when"} else ""



def is_goodbye(text):
    """He is done and wants the microphone closed. "Turn it off" is about something else."""
    return bool(GOODBYE.match(" ".join(clean(tongue.en(text)))))


TRAILS = re.compile(r"(?:\.\.+|\u2026)\W*$|\b(?:for|some|a|an|the|to|and|or|but|because|if|like|uh|um|uhm|with|of|my|your|our|their|saying|says|called|named|titled)\W*$|"
                    r"(?:^|[.,!?;]|\b(?:you|then|and|just|please|now|to|hey|okay|ok)\b)\s*search (?:up|on|in|through|(?:(?:on|in|through) )?(?:youtube|google|twitter|x|reddit|github|twitch|amazon))\W*$|"
                    r"\b(?:tell|remind|say|write|note|ask|text|message)\b.*\bthat\W*$|\b(?:they|we|whose|every|each|very)\W*$|^\W*(?:can|could|would|will) you (?:please )?(?:add|send|write|open|make|set|find|search|tell|put|change|move|create|show|draw)\W*$", re.I)


SOUNDS = dict([("for", "four"), ("to", "two"), ("too", "two"), ("won", "one"), ("ate", "eight")])
AMOUNT = re.compile(r"(?i)^(.*\b(?:make|change|set) (?:it|that|them|this|those)(?: to| at)?) (for|to|too|won|ate)\W*$")


def ended(text, before=""):
    """What he meant when he says no more after it: "make that for" is "make that four", if a number was what it was about."""
    m = AMOUNT.match(text)
    return f"{m[1]} {SOUNDS[m[2].casefold()]}" if m and any(x.isdigit() or x == "dozen" for x in numbers(m[1] + " " + before)) else text


# "The invoice in", "the email from". Not "turn it on" and not "what is this about?".
TOWARDS = re.compile(r"(?i)^(?!\W*(?:what|who|where|which|how|when)\b)(?!.*\b(?:(?:turn|switch|leave|keep|sign|log|zoom|hop|plug)(?: \w+){0,3}|(?:put|hold|move|carry|come|is|are|be|was|go|jump|join|type|paste|stand|stop|that's|it's)(?: \w+){0,2}) (?:in|on|by|at|about)\W*$).*\w \W*"
                     r"(?:in|on|at|from|by|about|into|between|under|next to)\W*$")
# He asks himself, in the middle of a sentence.
ALOUD = re.compile(r"(?i)^(.*\w)\W+(?:what(?:'s| is| was) (?:(?:his|her|its|the|their) (?:name|word)|(?:it|he|she|that) called)(?: again)?|let me (?:think|see)|how do (?:you|i) (?:say|call) (?:it|that|this)|who was it)\W*$")


def trails(text):
    """"Can you search for some...": the rest is still to come."""
    if re.match(r"(?i)\W*(?:what|who|where|which)\b.* (?:for|like|with|of|to|called|named)\?$", re.split(r"(?<=[.!?])\s+", text.strip())[-1]):
        return False                            # "what is this for?" is all of it
    return bool(tongue.code not in tongue.FILES and (TRAILS.search(text.strip()) or TOWARDS.search(text.strip())) or tongue.has("more", text))


def breaks_off(text):
    """It ends with a word that no sentence ends with, so he is certainly not done."""
    return trails(text) and bool(re.search(r"(?i)\b(?:a|an|the|to|and|or|but|because|if|my|your|our|their|says|saying|called|named|titled|uh|um|uhm)\W*$", text)) and not AMOUNT.match(text)


DRAWING = re.compile(r"(?<!do you )(?<!did you )(?<!\bi )(?<!the )(?<!a )\b(?:draw|sketch)\b(?! (?:a )?(?:conclusions?|attention|the line|the curtains?))|\b(?:make|create|give|do|show|build|put)\b(?: \w+){0,6} (?:diagram|flow ?chart|mind ?map|drawing|sketch)\b", re.I)


def wants_drawing(text):
    return bool(DRAWING.search(text))


def has_order(text):
    return any(ORDER.match(" ".join(clean(part))) for part in re.split(r"[.!?;\u2014]+\s*", text)) or tongue.has_order(text)


# A decision or a plan of his. The live voice likes to answer these itself, and not nearly as well as the thinker behind it.
ADVICE = re.compile(r"\b(?:(?:should|shall) (?:i|we)\b(?! (?:say|press|click|see|just say)\b)|(?:is|was|would|will) it (?:be )?(?:worth|better|smarter|smart|a good idea|a bad idea|a mistake)|(?:what|which)(?:'s| is| would be)? the (?:best|smartest|right|better) (?:way|move|option|strategy|approach|plan)|"
                    r"what would you (?:do|pick|choose|go with)|help me (?:decide|choose|plan|figure out|think through)|pros and cons|(?:am i|are we) better off|how (?:should|would you|do) (?:i|we)? ?(?:grow|price|market|launch|monetize|position|prioriti[sz]e|decide)|"
                    r"make (?:me )?a (?:plan|strategy) (?:for|to))\b", re.I)


def wants_advice(text):
    return bool(ADVICE.search(text)) and len(clean(text)) >= 6


# He is telling TerpPilot it did something wrong, or how it should have been done.
COMPLAINT = re.compile(r"\b(?:(?<!is there a )(?<!did i make a )(?<!do you see a )mistake|you (?:should|could) (?:have|ve|of)|you shouldn't|shouldn't have|wouldn't (?:do|have done|have) (?:it|that)|(?:that's|that was|this is|it's) (?:\w+ ){0,2}(?:annoying|wrong|not what i)|"
                       r"not what i (?:asked|said|meant|wanted)|don't (?:ever )?do that again|you (?:messed|screwed|fucked) (?:it |that )?up|"
                       r"skydive (?:would|wouldn't|does|doesn't|can)|didn't work)\b", re.I)


def is_complaint(text):
    return bool(COMPLAINT.search(" ".join(clean(text))))


REMARK = re.compile(r"\balready\b|^(?:there's|there is|there are|it's|it is|because|cause|since)\b")
QUESTION = re.compile(r"^(?:what|who|how|why|where|when|which|is|are|do|does|did|can|could|will|would|should|tell|read)\b")


def is_remark(text):
    """"There's already a tab open", said behind "go to Hacker News": nothing more to do."""
    said = " ".join(clean(text))
    return bool(REMARK.search(said)) and "?" not in text and not QUESTION.match(said) and not has_order(text) and len(said.split()) < 10


def only_complaint(text):
    """Nothing in it asks for anything: "That was wrong, you should have clicked Home" is about before, "that was wrong, go back" is not."""
    parts = [p for p in re.split(r"[.!?,;:\u2014]+", text) if p.strip()]
    return is_complaint(text) and not any(has_order(p) or p.strip().casefold().startswith("go ") for p in parts if not is_complaint(p))


COMMON = SMALL | FILLER | set("he she they his her their him them user user's called named name you your are was were has have had get go open close show play put make take look find want wants need needs know tell said say please again".split())


def about(text):
    """The words that say what it is about, for finding a note again: "my dogs" and "my dog's name" are both about the dog."""
    said = {x.removesuffix("'s") for x in numbers(text) if x not in COMMON} - COMMON
    return {x[:-1] if len(x) > 3 and x[-1] == "s" and x[-2] != "s" else x for x in said}


def stem(text):
    """Lamps and lamp are the same here, for picking one of a few choices. O- and O+ are not, nor are C and C++."""
    return [x[:-1] if re.search(r"\w\w[^\W_s]s$", x) else x for x in str(text).casefold().replace("’", "'").split()]


def pluses(text):
    """Notepad++, C++: without this, "close Notepad++" is "close notepad", and that is another program."""
    return re.sub(r"(?<=\w)\+\+(?!\w)", " plus plus", text)


def clean(text):
    text = pluses(text.casefold().replace("’", "'"))
    if not text.isascii():                  # letters of every script stay, and the marks that belong to them
        return "".join(c if c == "'" or c.isdecimal() or unicodedata.category(c)[0] in "LM" else " " for c in unicodedata.normalize("NFC", text)).split()
    return re.sub(r"[^a-z0-9' ]+", " ", text).split()


# Letters of other alphabets that look exactly like ours, so a button can say "Send" without being called that.
ALIKE = str.maketrans("\u0410\u0412\u0421\u0415\u041d\u0406\u0408\u041a\u041c\u041e\u0420\u0405\u0422\u0425\u0423\u0430\u0441\u0501\u0435\u04bb\u0456\u0458\u04cf\u043e\u0440\u0455\u0445\u0443"
                      "\u0391\u0392\u0395\u0396\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5\u03a7\u03bf\u03bd\u03b1\u0131\u0251\u0261", "ABCEHIJKMOPSTXYacdehijlopsxyABEZHIKMNOPTYXovaiag")


# Marks laid over a letter and characters that show nothing, without being called invisible.
BLANK = re.compile("[\u0300-\u036f\u115f\u1160\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0]")


def shown(text):
    """A text as it can be read: one line, without characters that are invisible or turn the others around."""
    text = str(text or "")
    if not text.isascii():
        text = "".join(x for x in text if x == "\u200d" or unicodedata.category(x) != "Cf")      # that one only holds emoji together
    return " ".join(text.split())


def plain(text):
    """What a name on the screen says to somebody who reads it, however it is written."""
    text = shown(text)
    return text.replace("_", " ") if text.isascii() else " ".join(BLANK.sub("", unicodedata.normalize("NFKC", text)).replace("\u200d", "").translate(ALIKE).replace("_", " ").split())


def readings(name):
    """A name as it is written and as he reads it. What either of them says counts: "Send\u200bit" reads as one word, "S\u200bend" only reads as one."""
    return str(name or ""), plain(name)


ABOUT = {"user", "users", "his", "her", "him", "he", "she", "has", "have", "was", "wants", "want", "likes", "prefers", "called", "name", "named", "and", "not", "but", "they", "their"}


def strange(text, said):
    """Which words in this did he not say? Small words and other forms of his own words do not count. Also gives how many words there are."""
    cut = lambda x: [DIGITS.get(w, w) for w in re.findall(r"[^\W_]+", plain(x).casefold())]
    his = set(cut(said))
    starts, all_ = {w[:4] for w in his if len(w) > 3}, "" if str(said).isascii() else "".join(his)
    count = [w for w in cut(text) if (len(w) > 2 or w.isdigit() or not w.isascii()) and w not in SMALL | FILLER | ABOUT]
    return [w for w in count if w not in his and (len(w) < 4 or w[:4] not in starts) and (w.isascii() or w not in all_)], len(count)


# "Do that again", "start it", "tell him that too": then what was said before belongs to the order.
AGAIN = re.compile(r"\b(?:do|run|start|begin|launch|play|try|continue|repeat|tell|ask|send|give|let|get|have)(?: (?!me\b|us\b)\w+){0,1} (?:it|that|them|him|her|the same|that one|the other one)(?: (?:all|both))?(?=$| (?:again|now|then|too|as well|also|once|one more|please|for|to|with|and|on|in|at|about|that|if|when)\b)|\b(?:have|let|get) (?:it|them|him|her)\b|"
                  r"^(?:(?:and|okay|ok|now|please) )*(?:(?:once|one time) more|one more time|again|the same (?:again|thing|one))\b")

ASKING = set("what what's who who's where when why how which is are does do did can could read show tell look".split())


def order(goal, talk=()):
    """What of his words is an order right now: this request. What was said before counts only when he points back to it, or answers what we asked. After a yes to what we offered it is what he had said of that himself:
    our own words can come from the page, so a yes to them is none to a routine he never spoke of.
    A page read for "read me this" can so not use what he said about something else a minute ago."""
    talk = list(talk)
    now = next((n for n, t in enumerate(reversed(talk)) if not t.startswith("user: ")), len(talk))      # his own lines at the end are this request, as one listener or another wrote it down
    asked = talk[-now - 1].removeprefix("assistant: ") if now < min(2, len(talk)) else ""
    if verdict(goal) is True:
        his = set(clean(" ".join(t for t in talk if t.startswith("user: "))))
        return " ".join([goal] + [w for w in asked.split() if "?" in asked and his & set(clean(w))])
    said, answers = clean(tongue.en(goal)), asked.rstrip().endswith("?") and not has_order(goal)
    if AGAIN.search(" ".join(said)) or answers and len(said) < 7 and said[:1] and said[0] not in ASKING:
        return " ".join([goal] + [t for t in talk if t.startswith("user: ")])
    return goal


def same_start(first, whole):
    """Is this the beginning of the same sentence? Two listeners write "eight seconds" and "8 seconds", or hear a name differently."""
    part = whole[:len(first) + 1]
    return max(difflib.SequenceMatcher(None, " ".join(first), " ".join(part[:n])).ratio() for n in range(max(1, len(part) - 2), len(part) + 1)) > .65


def tail(text, n):
    """The last n words as they were written. "Biscuit ." is one word and "number\u2014nothing" is two, which a plain split gets wrong."""
    parts = text.split()
    at = len(parts)
    while at and n > 0:
        at -= 1
        n -= len(clean(parts[at]))
    return " ".join(parts[at:])


# "Sure, why not", "yeah, no problem": there is a no in it, and it is none
AGREES = re.compile(r"(?i)(?:^|[\s,.!]+)(?:why not|no (?:problem|worries)(?: at all)?)(?:[\s,]+(?:man|bro|dude|terp ?pilot|terp|thanks|thank you))?[\s.!?]*$")
DOUBTS = re.compile(r"^(?:(?:um|uh|er|oh|hey|wait|what|well|okay|ok|so|and) )*(?:are )?you(?:'re)? (?:sure|send|delete|confirm)\b")       # "you sure?", and the word service leaves out the mark


def asks_back(text):
    """Is this a short question of his about ours: "you sure?", "send it?", "which one?"?"""
    return len(clean(text)) < 7 and ("?" in text or bool(DOUBTS.match(" ".join(clean(text)))))


def verdict(text):
    """True for a clear yes, False for a clear no, None for anything else. A question of his is never a yes: "you sure?", "send it?"."""
    theirs = tongue.verdict(text)
    if theirs is not None:
        return theirs
    if DOUBTS.match(" ".join(clean(text))):
        rest = re.split(r"[.,;:!?\u2026\u2014]+\s+", text, maxsplit=1)[1:]
        return False if rest and verdict(rest[0]) is False else None          # "You sure? No!"
    text = AGREES.sub("", tongue.spared(text))
    said = [w for w in clean(text) if w not in FILLER]
    if not said or len(said) > 8:
        return None
    if AGAINST & set(said):
        return False
    if "?" in text:
        return None
    for n in (3, 2, 1):
        if " ".join(said[:n]) in YES and set(said[n:]) <= AFTER_YES:
            return True
    return None


ASKS = re.compile(r"\b(?:should i|shall i|(?:do you |you )?want me to|can i|may i|okay to|ok to|good to|are you sure)\b")
OPEN = re.compile(r"\b(?:where|which|what|how|who|when)\b")


def puts(said, what, own="", question=""):
    """Did the voice really ask whether to do this, or some question of its own? "Should I post it?" yes, "Where should I post it?" no. own, question: how it is asked in his language."""
    many = tongue.code != "en" and re.match(r'(?s)Press "(.*)" (?:on|for) (?:each of these \d+(?: rows)?|this one|this row)$', what)
    what = f'Press "{many[1]}"' if many else what       # what is around the buttons of a list is said in his language, so it goes by their names
    label = set(clean(what.split(": ")[0].split(' "')[0])) - {"the", "in", "on", "to", "it", "a"}
    need = {w for w in clean(what) if len(w) > 2}
    if many and need <= {"press"}:              # a button like "Ja"
        label = set(clean(many[1]))
    last, english = "", tongue.code == "en"
    if tongue.puts(said, label, need, own, question):
        return True
    for part in re.findall(r"(?:[^.!?;\u2014]|\.(?=\w))+[.!?;\u2014]?", said):       # the dot in "report.docx" ends nothing
        words = " ".join(clean(part))
        named = set(words.split()) | (set(last.split()) if len(words.split()) < 4 else set())      # "Delete the mat order. Should I?"
        last = words
        if OPEN.search(ASKS.split(words)[0]) or " or " in words:
            continue
        if ASKS.search(words) and (len(label & named) > len(label) // 5 or re.search(r"\b(?:go ahead|do (?:it|that|this))\b", words)):
            return True
        if english and "?" in part and 2 * len(need & named) >= len(need) > 0:
            return True
    return False


def only_answer(text):
    """Nothing in it but an answer, or a leftover of one. "No, delete the lamp order instead" is an answer and a new request."""
    return set(clean(text)) <= FILLER | AGAINST | AFTER_YES or verdict(text) is True and bool(AGREES.search(text)) or tongue.only_answer(text)


NOES = re.compile(r"(?i)^\W*(?:(?:no|nope|nah|wait|actually|sorry|uh|um|oh|okay|ok|well|please|just|only)\b\W*)+")
STAYS = re.compile(r"(?:i said )?(?:don't|dont|do not|not|never|leave|keep|cancel|forget|stop|skip)\b")
# What names something else: "the other one", "it's the red one", "I meant Friday", "for Priya". Not "that's the wrong one", "on the phone", "in a minute"
ELSE = re.compile(r"(?:(?:i (?:meant?|said|want(?:ed)?|need(?:ed)?|asked for)|it's|that's|make (?:it|that)|rather|use|try|just|only) )*(?:(?:to|for|with|without|from|in|on|at|into|by|under|about) )?"
                  r"(?:(?:the|an?|my|one|both|another|others?)\b(?! (?:wrong|mistake|minute|moment|sec|bit|while|phone|call|meeting|hurry|time|way|end)\b)(?!(?<!the) second$)|(?:next|last|first|second(?! thought)|third|two|three|four|five|six|seven|eight|nine|ten|\d+)\b|"
                  r"(?!(?:it|that|there|he|she|what|who|where|how|let|here|\w+one|\w+body|\w+thing)'s)\w+'s\b(?! not\b))")
AT = re.compile(r"(?:i (?:meant?|said) |make (?:it|that) )?(?:to|for|with|without|from|in|on|at|into|by|under|about) (?!(?:a|an|the|all|now|once|sure|real|today|be|me|it|that|this|you|hold|purpose|second thought|my way)\b)\w+(?: \w+){0,2}$")
A_NAME = re.compile(r"(?!(?:I|God|Jesus|OK|Okay|Thanks?|Terp|TerpPilot|TerpPilot)\b)[A-Z][\w'-]+(?: (?:[A-Z][\w'-]+|(?:and|or|at|on|in|from) \w+))*$")
# What "luego", "un attimo" and "c'est bon" are in tongue.en: no other thing
SOON = {"snooze", "hold on a second", "that's enough", "done", "i'm back"}



def instead(text):
    """Does this no go on with something else? "No, just open the folder", "no, the other one" and "no, Anna" do; "no, don't open it", "no, leave it" and "no, I'm on the phone" do not."""
    if only_answer(text):
        return False
    parts = re.split(r"([.,;:!?\u2026\u2014]+)\s*", text)
    for n in range(0, len(parts), 2):
        part = NOES.sub("", parts[n]).strip()
        said = " ".join(clean(part))
        if not said or STAYS.match(said) or only_answer(part) or tongue.en(part) in SOON:
            continue
        begins = part == parts[n].strip() and not (n and parts[n - 1] == ",")         # there every word has a capital
        if has_order(part) or ELSE.match(said) or tongue.code not in tongue.FILES and AT.fullmatch(said) or A_NAME.fullmatch(part) and not begins or tongue.instead(part, begins):
            return True
    return False


def settles(text):
    """How many seconds of quiet mean that he is done. After half a sentence, or a sentence that only tells something, more is likely to come."""
    aloud = ALOUD.match(text)
    if trails(text) or aloud and trails(aloud[1]) or re.search(r"(?i)\b(?:so|then)\W*$", text):
        return 1.8
    if "?" in text or re.match(r"(?i)\W*i(?:'d like| want| need| would like)\b", text):
        return .5
    if re.match(r"(?i)\W*(?:(?:so|well|okay|ok|and|hey|um|also|but)\W+)*(?:i|i'm|i've|i'll|we|we're|we've|my|our|there's|there|it|it's|he|she|they|this|that|the|actually|basically)\b", text) or tongue.has("tells", text):
        return 1.4
    return .45 if len(clean(text)) > 2 else .7


LEAD = r"^(?:(?:please|and|then|also|now|so|just|okay|ok|hey|actually|no|sorry|can you|could you|would you|will you|i want you to|i need you to|i'd like you to|go ahead and|let's) )*"
# What an order cannot do without, whatever its words sound like: "send the invoice" to whom, "rename the file" to what, "tell Omar" what.
LACKS = re.compile(LEAD + r"(?:"
    r"(?:send|forward|mail) (?!it\b|that\b|this\b|them\b|(?:\w+ ){1,2}(?:the|an?|my|this|that|your)\b)(?!.*\b(?:to|off|again|back|now|today|tomorrow|saying)\b)|"
    r"(?:move|drag|rename|change|turn|switch|set) (?!.*\b(?:to|into|as|up|down|on|off|in|out|left|right|back|over|above|below|under|behind|next|away|for|at|around|by|\d+)\b)(?!(?:the )?(?:page|tabs|windows|sides)$)|"
    r"put (?!.*\b(?:in|on|at|into|onto|next|under|below|above|behind|between|beside|before|after|to|back|away|up|down|off|over|here|there|together|first|last|side)\b)|"
    r"(?:put|move|drag) (?!(?:it|this|that|them) \w+$).+ (?:in|at|by|next|behind)$|"
    r"make (?:it|this|that|them|(?:the|my|these|those) \w+)$|"
    r"(?:tell|ask|warn|text|message|email|dm)(?: (?!an?\b|yes\b|no\b|hi\b|hello\b|thanks\b|more\b|again\b|everything\b)\w+){1,2}$|"
    r"remind me\b(?!.*\b(?:to|about|that|of|when|if)\b)|"
    r"(?:reply|respond|get back|write|(?:write|draft|compose|start|send) (?:an?|the) (?:\w+ )?(?:mail|email|message|note|text|letter|reply)) to(?: \w+){1,3}$|"
    r"add (?!(?:an?|another|the|it|this|that|these|those|them|my|\d+)\b)(?!.*\b(?:to|in|on|for|and|at|with|as)\b)|"
    r"(?:book|schedule|reserve) (?!.*\b(?:for|at|on|from|to|today|tonight|tomorrow|next)\b)|"
    r"(?:send|delete|find|rename|move|copy|add|call|write|put|set|change|make|show(?: me)?|tell(?: me)?|ask|turn|search|google|look (?:up|for|at)|remove|give me)$|"
    r"(?:which of (?:these|those|them|the \w+)|(?:which|whose|how many|how much) (?!1|one|ones|longer|more)\w+)$)")
# More words an order begins with than ORDER has: here a wrong one costs nothing but a third of a second of patience.
BIDS = re.compile(LEAD + r"(?:archive|merge|assign|star|shuffle|forward|duplicate|write|take|give|set|change|make|swap|replace|join|check|use|enter|fill|remove|share|print|save|download|upload|rate|pin|group|sort|order|buy|book|count|list|insert|"
                  r"attach|calculate|convert|call|add|send|move|put|open|close|play|show|find|delete|tell|turn|switch|start|stop|go|look|read|search|copy|paste|rename|reply|keep|leave|let|bring|pick|choose|select|mark|hide|try) \w")
# "The keys are", "I think we should". Not "show me what you have".
HANGS = re.compile(r"^(?!.*\b(?:(?:you|i) c(?:an|ould)$|what|where|who|how|which|that|it|there|here|than|as|everything|all|one|yes)\b).*\b(?:are|is|was|were|will|would|can|could|should|must|has|have|had)$|\b(?:any|every|another|between|than|which|whose|per|by|near|onto|without|against|during|until|(?:the|an?|my) (?!day|night|week|month|year|time|one)\w+ (?:before|after|when|where|who|that))$")
UNTIL = re.compile(r"^(?:(?:and|then|but|so) )*(?:if|unless|once|after|before|whenever|while|until|as (?:soon|long) as|when (?!do|does|did|is|are|was|were|will|can|could|should|would|has|have))\b")      # and what then?


def lacks(text):
    """Something has to follow, though it could pass for a whole sentence. The speech model puts a full stop behind everything he pauses after, so the words have to tell."""
    parts = [" ".join(numbers(p)) for p in re.split(r"(?<=[.!?\u2026])\s+", text) if clean(p)]
    if not parts or tongue.code != "en":
        return False
    begins = max((n for n, p in enumerate(parts) if ORDER.match(p) or QUESTION.match(p)), default=0)
    said = " ".join(parts[begins:])             # "Send the invoice. To Karen." is one order
    after = said.split()
    return bool(LACKS.match(said) or HANGS.search(said) or not begins and "?" not in text and UNTIL.match(said) and not any(ORDER.match(" ".join(after[n:])) for n in range(3, len(after))))


def patience(text, sure=None):
    """How many seconds of quiet after these words close his request; a quarter of a second is over already when they arrive.
    sure: how certain a model is, 0 to 1, that this was the end, judged by the sound. There is none yet, see ears.Ears."""
    more = re.sub(r"(?i)^\W*(?:(?:no|actually|sorry|wait|okay|ok|oh|well)\W+)+", "", text)
    text = more if BIDS.match(" ".join(clean(more))) else text      # "Actually, make it blue."
    wait, said = settles(text) + 1.2 * breaks_off(text), clean(text)
    if wait >= 1.8:
        return wait
    if sure is not None:
        return .1 if sure >= .7 else max(1.4, wait) if sure <= .3 else wait
    if tongue.code != "en":
        return wait
    if lacks(text) or text.rstrip().endswith(","):
        return max(1.1, wait)                   # the brain needs about as long, so if that was all after all, he hardly notices
    asks = ("?" in last(text) or QUESTION.match(" ".join(clean(last(text))))) and len(said) > 3 and not re.search(r"\b(?:is|are) there (?:an?|any)(?: \w+){1,2}$", " ".join(said))
    return .1 if wait <= .5 and 2 < len(said) < 17 and said[0] != "i" and (asks or has_order(text) or BIDS.match(" ".join(clean(last(text))))) else wait


# Taking back in other words than a stop: "scratch that", "no, forget the form", "actually, open the calculator instead".
HEDGE = r"(?:no|nah|nope|wait|okay|ok|oh|um|uh|hey|terp ?pilot|terp|actually|sorry|hold on|you know what|i mean|please|just) "
EVEN_SO = rf"(?:{HEDGE}|(?!(?:uh|um) ){SIGHS})"           # both of them, and each word in one place only
DROPS = re.compile(rf"^(?:{EVEN_SO}|(?:yeah(?! no )|yep|yes|(?:can|could|would|will) you|you can) )*(?:(?:(?:scratch|drop|never ?mind|forget about) (?:it|that|this|all (?:of )?that)|don't (?:bother|do (?:it|that|this)))|"
                   # said while nothing runs, "cancel this" is about what is on the screen
                   r"(?:stop|cancel) (?:it|that|this|the whole thing|all (?:of )?(?:it|that|this))(?: (?:please|now|right now|right away|already|terp ?pilot|terp|thanks|thank you))*)$")
FORGETS = re.compile(rf"^(?:{HEDGE})*(?:never ?mind|forget|drop) (?:about )?(?:the|that|this|my) ((?:\S+ ?){{1,4}})$")
WRITES = r"(?:type|write|say|tell|send|message|text|email|reply|answer|post|tweet|ask|note|remember|remind|dictate)\b"        # an "instead" behind these may be part of what is written
RATHER = re.compile(rf"^((?:{HEDGE})*(?:no|nah|nope|wait|actually) (?:{HEDGE})*)(?!{WRITES}|(?:make|change|set|put|call|do) (?:it|that|them|this|those)\b).+ instead$")
PIECE = re.compile(r"(?!(?:this|that|these|those) (?:is|was|are|were|isn't|wasn't|aren't|looks|does|doesn't|did|didn't|won't|can't)\b|the wrong\b|(?:the|that) other one\b)(?:the|an?|my|your|this|that|these|those|all|\w+ing)\b(?!')")
# "Uh, hold on" stops a job. It is no stop for everybody else: while he counts aloud it is only a pause
HOLDS = re.compile(rf"^{EVEN_SO}*(?:hold|hang) on$")
# The same with how long, or why: "hold on a second", "give me a sec", "hang on, somebody's at the door". For a question of ours it is no answer. "One minute" alone can be the end of "set a timer for"
MOMENT = re.compile(rf"^{EVEN_SO}*(?:(?:(?:hold|hang) on|give me|wait)(?: (?:for )?(?:a|one|just a))? (?:second|sec|minute|min|moment)|(?:one|just a) sec|just a (?:second|moment)|(?:hold|hang) on)(?: (?:please|wait|man|bro|dude|terp ?pilot|terp))*"
                    r"(?: (?:(?:somebody|someone)(?:'s| is)\b.*|let me (?:check|think|see|look)\b.*|i (?:gotta|have to|need to|got to) (?:take|get) (?:this|that|the (?:door|phone))\b.*))?$")
WAITS = re.compile(r"(?:hold|hang|wait|give|per[ao]|esper|calma|agu|attend|aspett|dammi|dame|warte)")          # "un momento" alone is no stop
# Nothing else than a stop can be meant by these while it works
PANIC = re.compile(rf"^(?:(?:(?:no|wait|whoa|oh) ){{2,}}(?:no|wait|whoa)|(?:(?:no|oh|wait|please) )*(?:don't|quit it)|(?:{EVEN_SO})*(?:that's enough|enough enough))(?: (?:please|now|thanks|thank you|terp ?pilot|terp))*$")
# In front of a stop: "that's not it, stop", "wrong one, stop"
AMISS = re.compile(rf"^{EVEN_SO}*(?:(?:that|this|it)(?:'s| is| was) (?:all |totally |so |completely |just )?(?:not|wrong|the wrong)\b.*|(?:that|this|it) (?:isn't|wasn't|doesn't|didn't)\b.*|(?:not|(?:the )?wrong) \w+(?: \w+)?)$")
# The same: "what are you doing? Stop!", "okay, that's enough. Stop."
FED_UP = re.compile(rf"^{EVEN_SO}*(?:(?:that's |that is |that was )?enough|i(?:'ve)? changed my mind|what (?:the (?:hell|fuck|heck) )?(?:are you|is it|is that|is this|did you)\b.*)$")
# And without a mark in between: "that's the wrong folder stop". "That's the wrong bus stop" is about a bus
WRONG_STOP = re.compile(rf"^{EVEN_SO}*(?:that|this|it)(?:'s| is| was) (?:wrong|not (?:it|right|that|this|the right (?!bus|train|tram|metro|next)\w+)|the wrong (?!bus|train|tram|metro|next|full|pit)\w+) (?:please |just )?(?:stop|cancel)(?: (?:it|that|please|now))*$")
# Why he says stop, with no mark in front of it either: "stop you're deleting my essay", "never mind I found it", "stop don't send it". "Stop the music", "stop when it's done" and "stop at row ten" are something else
BECAUSE = re.compile(r"(?:i|i'm|i'll|i've|i'd|i didn't|you|you're|you've|it's|it is|that's|that is|that was|that isn't|this is|this isn't|they're|we're|there's|don't|do not|because|wrong|not (?:that|this)|let me) \S")
# Behind a stop, and nothing to do: what older people, children and angry people say, and what the ears write when nobody says anything
ASIDE = re.compile(r"(?:(?:thank(?: you|s)(?: (?:so|very) much)?(?: for (?:watching|listening))?|yeah|yes|okay|ok|hello|sorry|my bad|dear|love|darling|honey|sweetie|mate|buddy|bruh|i said(?: stop)?|(?:you |damn |stupid )*(?:idiot|moron|machine|thing)|damn(?: it)?|dammit|god|jesus(?: christ)?|"
                   r"for (?:god's|fuck's|christ's|heaven's) sake|oh my god|mom|mum|mommy|mama|dad|daddy|grandma|grandpa|man|bro|dude|please|now|terp ?pilot|terp)(?: |$))+$")
STORY = re.compile(r"^(?:(?:and|then|but|so) )*(?:if|unless|once|after|before|when|whenever|while|until|wait (?:for|until|till))\b")
ONWARD = re.compile(r"^(?:(?:and|just|please|then|no) )*(?:keep (?:going|at it)|go on|go ahead|continue|carry on|don't stop)\b")


WORK = re.compile(rf"^(?:{EVEN_SO}|(?:can|could|would|will) you |you can )*(?:(?:stop|quit|cancel|abort) (?:the |all the |all this )?(\w{{2,}}ing)((?: \S+){{0,5}})|(?:stop|cancel|abort) (?:(?:the|this|that) )?(\w+)(?: (?:please|now))*)$")
AROUND = set("it them that this those these the my a an to of up down from everything all file files thing things stuff photo photos please now already right for so much".split())
HANDS = {"typing", "clicking", "deleting", "sending", "moving", "posting", "buying", "printing"}         # what is done with the mouse and the keys, whatever he called it


def same_work(said, doing):
    """"Stop printing", "stop deleting my files", "cancel the push": is that what is running? Then nothing but a stop is meant. "Stop the music" is not, and neither is "stop reading chat" while a form is filled in."""
    m, does = doing and WORK.match(said), clean(doing) if doing else []
    if not m:
        return False
    if m[1]:
        root = m[1][:-3]
        same = {root, root + "e"} | ({root[:-1]} if root[-1:] == root[-2:-1] else set())
        return (m[1] in HANDS or m[1] in does or not same.isdisjoint(does)) and set(m[2].split()) <= AROUND | (set(does) if m[1] not in HANDS or not same.isdisjoint(does) else set())
    first = {w for n, w in enumerate(does) if not n or does[n - 1] in ("and", "then", "please", "you", "to", "just")}
    return m[3] in first and m[3] not in ("play", "set") or m[3] in {a + b for a, b in zip(does, does[1:]) if a in first}      # "cleanup" of "clean up my downloads"


def breathless(text):
    """A comma between a stop and the reason for it, if the ears wrote none."""
    each = text.split()
    for n in range(1, min(len(each), 8)):
        front, rest = " ".join(each[:n]), " ".join(clean(" ".join(each[n:])))
        if front[-1] in ".,;:!?\u2026\u2014":
            break
        if (BECAUSE.match(rest) or tongue.reason(rest)) and is_stop(front) and not re.search(r"(?i)\b(?:hold on|(?:forget|cancel) (?:about )?that|(?:and|then))$", front):       # "forget that I said tomorrow"
            return front + ", " + " ".join(each[n:])
    return text


def called_off(text, doing="", asked=False, amiss=False):
    """"Cancel that and go home": he takes back what is running, and this gives the words behind that. "" if there are none, None if he takes nothing back.
    doing: the request that is running. "Forget the form" is about it only if there is a form in it, and "forget the customer name" is only about a part of it. asked: a question of ours is open, and then only a stop counts. amiss: it looks behind a complaint already, "that's wrong, stop", and does not do so at every comma again."""
    if is_stop(text):
        return ""
    text = breathless(steady(text)) if len(text) < 500 else text
    whole = " ".join(clean(tongue.en(text))) if len(text) < 200 else ""
    if HOLDS.match(whole) or WRONG_STOP.match(whole) or not asked and (MOMENT.match(whole) and (tongue.code == "en" or WAITS.match(tongue.plain(text))) or PANIC.match(whole) or "?" not in text[:-1] and same_work(whole, doing)):
        return ""
    joint = r"and|then" if tongue.code == "en" else tongue.known(tongue.code).join.pattern
    for m in re.finditer(rf"[.!?,;:\u2026\u2014]+\s+|\s+(?:{joint})\s+|$", text, re.I):
        front, rest, joined = clean(text[:m.start()]), text[m.end():], m[0].strip().isalpha()
        said = " ".join(front)
        if len(front) > 10:
            break
        thing, word = FORGETS.match(said), front[-1] if front else ""
        if not joined and rest and not amiss and (is_complaint(said) or AMISS.match(said) or FED_UP.match(said) or tongue.amiss(text[:m.start()], m[0])) and (again := called_off(rest, doing, asked, True)) is not None:
            return again
        if joined and (word in ("cancel", "abort") or (word == "stop" or len(front) == 1) and not has_order(rest)) or word in ("stop", "cancel", "abort") and PIECE.match(" ".join(clean(rest))):
            continue                            # "cancel and refund it", "stop and think", and "Stop . the music", as the voice service writes it
        if is_stop(text[:m.start()]) and front[-2:] != ["hold", "on"] or not asked and (DROPS.match(said) or thing and set(thing[1].split()) <= set(clean(doing))):
            rest = re.sub(r"(?i)^(?:(?:and|then|so|just|instead)\b[\s,]*)+", "", rest)
            rest = "" if set(clean(rest)) <= FILLER or ASIDE.match(" ".join(clean(rest))) else rest          # "can you stop that, please"
            if ONWARD.match(" ".join(clean(rest))):
                return None
            again = called_off(rest, doing, asked, amiss) if len(rest) < 200 else None        # "stop, stop, stop"
            if again is not None:
                return again
            return rest if re.search(rf"(?i)\b{WRITES}", rest) else re.sub(r"(?i)[\s,]+instead(?=\W*$)", "", rest)
    *front, end = [x for x in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if clean(x)] if whole else [""]
    before = " ".join(front)
    if front and len(clean(before)) <= 10 and is_stop(end) and not has_order(before) and not re.search(rf"(?i)\b{WRITES}", before) and not STORY.match(" ".join(clean(front[-1]))) and not any(trails(x) for x in front):
        return ""                               # "I don't like this at all. Stop!"
    m = not asked and len(text) < 500 and RATHER.match(" ".join(clean(text)))
    rest = re.sub(r"(?i)[\s,]+instead(?=\W*$)", "", tail(text, len(clean(text)) - len(m[1].split()))) if m else ""
    return rest if has_order(rest) else None


def stops_all(text):
    """Not only the job on the PC, also who works on beside it: "stop, everybody". Whatever stands behind what he takes back is not looked at."""
    rest, said = called_off(text), clean(text)
    return rest is not None and bool(re.search(r"\b(?:stop|cancel) (?:everything|everybody|everyone|all of)\b", " ".join(said[:len(said) - len(clean(rest))])))


def quotes(text):
    """"Write to Sam that": what comes next is part of a message, whatever it says."""
    return trails(text) and bool(re.search(rf"(?i)\b{WRITES}", text))


# A new sentence that is still about the one before it: "and make it urgent", "no, make that five", "send it".
ABOUT_IT = re.compile(r"^(?:(?:um|uh|oh|please|just|actually) )*(?:(?:and|or|but|with|for|to|no|not|wait|actually|instead|except|make it|make that)\b|(?!is\b|was\b|does\b|did\b)\w+ (?:it|that|them|those)\b)")


# What is not to be done belongs to what is being done: "don't save it", "but please do not press send". "Don't worry", "don't forget the milk" and what he wants kept to from now on ("don't look at this site") do not
DONT = re.compile(r"(?:(?:um|uh|oh|okay|ok|hey|wait|well|no|but|and|so|please|just|actually) )*(?:don't|dont|do not) (?!.*\b(?:(?:when|whenever|if) i|from now on|any ?more|ever|yourself|with windows)\b)"
                  r"(?!(?:you|we|they|i|he|she|worry|mind|bother|forget|know|think|even|care|ask|be|stop|panic|sweat|laugh|talk|disturb|get me wrong|do (?:it|that|this)$|look|listen|watch|track|remember|limit|read|check my|(?:tell|let) (?:me|us)|(?:un)?mute)\b)\w")


def goes_on(first, second):
    """He was silent for a second or two in between. Is the second part more of the same request? Not if it stands by itself: another order, a question, an answer, or what a listener says."""
    said = " ".join(clean(second))
    dont = "?" not in second and DONT.match(said)
    kept = dont or len(said.split()) > 2 and re.match(r"(?:(?:but|and|no|actually|please|just) )*(?:don't|dont|not)\b", said)       # "but don't send it": no answer to anything, and the most important half
    if not said or any(is_stop(" ".join(said.split()[:n])) for n in range(1, 5)) or only_answer(second) and not kept or is_um(second) or is_nod(second) or is_goodbye(second) or mode(second) or only_complaint(second):
        return False
    if settles(first) >= 1.8:
        return True                             # "find me a", "the invoice in": whatever comes is the rest of it
    if dont:
        return True                             # also "Don't send it. Save it as a draft."
    if "?" in second or QUESTION.match(re.sub(r"^(?:and|but|so|then|oh) ", "", said)):
        return False
    return bool(ABOUT_IT.match(said)) or not has_order(second)


def corrects(text):
    """"No, the other one", "wait, the blue one", "actually make it five", "don't save it": what is being done is not what he wants. That is about the job that runs, however long ago he asked for it."""
    said = " ".join(clean(text))
    if DONT.match(said):
        return True
    no = re.match(r"(?:(?:um|uh|oh|okay|ok) )*(?!(?:no|not) (?:problem|worries|idea|way|bad|really|yet)\b)(?:no|nope|nah|not|wait|sorry|actually|i meant?) .", said) or tongue.verdict(text) is False and not tongue.only_answer(text)
    return bool(no) and (not has_order(text) or bool(re.search(r"\b(?:it|that|them|those|these|ones?)\b", said)))


AGAIN = re.compile(r"\b(\w[\w']*(?: [\w']+){0,2})(?: \1\b)+")


def is_stop(text):
    text = steady(text)
    said = " ".join(clean(text))
    if STOP.match(said) or tongue.stops(text):
        return True
    once = AGAIN.sub(r"\1", said) if len(said) < 80 and any(x in said for x in ("stop", "cancel", "mind", "forget", "abort")) else said       # "never mind never mind", "can you can you stop"
    return once != said and bool(STOP.match(once))
