"""One long request, taken apart: "First open OBS, then start the recording, after that open Twitch and finally mute Discord".

    steps(raw)      the requests in it, one after the other, each in his own words. [] unless it is clearly a list of three or more

A cut in the wrong place acts on half a sentence, and [] only leaves the sentence to the model. So every doubt ends in one of two ways:
  no cut        what leans on the step before stays with it: "open the report and send it to Sam" is one step
  []            what is no plain list at all: conditions, times, questions, corrections, stories, and text he dictates with more behind it

It is for longer lists than reflex.parts, which cuts two short commands apart and lets each be tried at once. Here a step may run minutes after he said it, so it has to make sense alone.
"""
import re

import reflex
import tongue

MOST_WORDS, MOST = 250, 20
any_of = lambda names: "|".join(sorted(map(re.escape, names), key=len, reverse=True))
rule = lambda text: re.compile(text, re.I)

KNOWN = any_of({*reflex.HOMES, *"obs|obs studio|discord|slack|teams|zoom|steam|spotify|chrome|edge|firefox|word|excel|powerpoint|outlook|notepad|paint|notion|figma|vs code|visual studio|photoshop|premiere|blender|task manager|calculator|file explorer|explorer|telegram|whatsapp|signal|skype|onenote|"
                "youtube|youtube music|twitch|gmail|google docs|google drive|google maps|google calendar|vlc|itunes|obsidian|cursor|lightroom|audacity".split("|")})
MEDIA = r"youtube|youtube music|spotify|netflix|vlc|itunes|soundcloud|twitch|tidal"
N = rf"(?:\d+|an?|{any_of([*reflex.NUMBERS, *reflex.TENS])})"
A = r"(?:the|my|a|an|all|our|every|some|both)"

# ---- what is not a plain list ----------------------------------------------
NO = rule("|".join((
    r"\b(?:if|unless|when|whenever|while|until|till|once|as soon as|before|after(?! (?:that|this)\b)|every|each|in case|where|wherever|or|otherwise|depending)\b",       # a condition or a choice. "After that" only counts on
    r"\b(?:no|nope|nah|not|never|nevermind|don't|dont|doesn't|won't|can't|cannot|without|except|instead|rather|actually|sorry|oops|whoops|i mean|i meant|hold on|hang on|scratch|forget|cancel|but|correction)\b",
    rf"\bwait\b(?! (?:for )?(?:about )?{N}(?: {N})? (?:seconds?|minutes?)\b)",
    rf"\b(?:at|by|around|past) (?:about |around |exactly |like )?(?:{N}\b(?! (?:time|once))|noon|midnight|half|quarter)|\b\d+(?::\d\d)? ?[ap]\.?m\b|\bo'?clock\b|\b\d+:\d\d\b",
    rf"\b(?:in|after|within) (?:about |like )?(?:half an|a few|a couple(?: of)?|{N}(?: {N})?)(?: more)? (?:seconds?|secs?|minutes?|mins?|hours?|days?|weeks?|months?)\b|\bfrom now\b",
    r"\b(?:tomorrow|tonight|later|daily|hourly|nightly|weekly|monthly|weekdays?|weekends?|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|(?:this|in the|next) (?:morning|afternoon|evening|week|month))\b",
    r"\b(?:remind|wake|alarm|let me know|notify|alert|ping|warn|watch (?:me|for|out|this|the)|keep|monitor|look out)\b",
    r"\b(?:routines?|macros?|shortcuts?|means?|(?:i|i'm) (?:say|saying)|from now on|teach|learn|remember|steps?|(?:call|name) (?:it|this|that)|save (?:it|this|that) as|modes? (?:called|named|that|to|should|is))\b",
    r"\b(?:at the same time|at once|simultaneously|together|respectively|repeat|loop|twice|times|over and over|vice versa)\b",
    r"\b(?:imagine|pretend|suppose|story|joke|poem|lyrics|recipe|for example|for instance|the plan|supposed)\b",
    r"\w[-\u2013](?=\s|$)|\u2014|\.\.|\u2026")))                                                                     # he broke off: "open the downl- open Discord"
PROSE = rule(r"\b(?:i|i'm|i'll|i've|i'd|we|we're|we'll|he|he's|she|she's|they|they're|you|your|you're|it's|that's|there's|is|are|was|were|has|had|have|been|do|does|did|would|should|could|can|will|might|must|because|cause|since|so|although|though|than|which|who|why)\b")
WONDERS = rule(r"\b(?:how|whether|ways? to)\b|(?<!tell me )(?<!check )(?<!read me )\bwhat\b|\bwhat\b(?!'s| (?:it|the)\b)")                  # "how to open a jar then close it" has no clear end
DICTATES = rule(r"(?:type|write|say|tell (?!me\b)|text|message|dm|e-?mail|mail|reply|respond|answer|post|tweet|dictate|jot|note|draft|ask|translate|explain|compose|comment|spell|sing|sign|describe|(?:make|take|leave|add|create)(?: me)? (?:a|an|another) (?:\w+ )?(?:note|reminder|list|message|comment|script|program|prompt|event|task)|"
                r"send (?!(?:the|my|this|that|it|them|these|those)\b)|(?:add|put)\b(?!.*\b(?:to|on|in|into) (?:the|my|our)\b)|(?:set|change) .*\btitle)\b|.*\b(?:saying|(?<!it )says|telling|asking|to say|to tell|subject|prompt)\b")
FREE = rule(r"(?:search|google|look up|look for|find|play|watch|listen|add|put|show me|rename)\b|.*\b(?:called|named|about|titled)\b")       # it ends with words of his own, and "cozy, open world games" is no order

# ---- where one step ends and the next begins --------------------------------
KIND = r"(?:please|just|quickly|now|go ahead and|go and|can you|could you|would you|will you|i want you to|i need you to|i'd like you to|let's|for me)"
COUNTS = r"(?:second(?:ly)?|third(?:ly)?|fourth|fifth|next|also|finally|lastly|last of all|last thing|(?:number )?(?:two|three|four|five|six|seven|eight|nine|ten)(?=[,:])|\d\d?[.)](?=\s))"
ON = r"(?:and then|and|then|after that|after this|afterwards?|finally|lastly)"
SEP = rule(rf"(?:[\s,.;!?]*\b{ON}\b|(?<!\bthe)(?<!\bmy)(?<!\bclick)(?<!\bpress)(?<!\bhit)(?<!\bto)(?<!\bplay)[\s,]+(?:next|also)(?=\s)|[,;]|[.!?]+(?=\s))(?:[\s,:]+|\b{ON}\b|\b{COUNTS}|\bplus\b|\b{KIND}\b)*")
FIRM = rule(r"\b(?:then|after|afterwards?)\b|[.!?;]")                        # behind these something new has to begin, or the sentence is not understood
CLEAR = rule(r"\b(?:then|after|afterwards?|finally|lastly|next|second(?:ly)?|third(?:ly)?|also|last|two|three|four|five|six)\b|[.!?;]|\d[.)]")
LEAD = rule(rf"(?:[\s,:.!]+|(?:hey|hi|hello|ok|okay|alright|all right|so|now|well|terp ?pilot|terp|{KIND}|first(?:ly)?(?: of all| off| up)?(?! (?:person|class|aid)\b)|to start(?: with| off)?|start by(?= )|number one(?=[,: ])|one(?=[,:])|"
            r"(?:(?:can|could) you |please |i need you to |i want you to )?(?:do )?(?:(?:a )?(?:few|couple(?: of)?)|a bunch of|two|three|four|five|six|these|the following|some)(?: \w+)? things(?: for me)?(?: in (?:this |that )?order)?(?: please)?(?=[\s,:.])|"
            r"(?:do|here's what i (?:need|want)(?: you to do)?|i need|do the following|do this)(?=[:]))\b)*")
TAIL = rule(r"(?:[\s,.;!?]+(?:please|thanks|thank you|thanks(?: \w+){1,4}|for me|that's it|that's all|that is all|in that order|in this order|okay|ok|and))*[\s,.;!?]*$")
VERBS = rule(r"(?:(?:open|close|launch|start|stop|quit|exit|kill|mute|unmute|pause|unpause|resume|play|skip|minimi[sz]e|maximi[sz]e|turn|switch|set|lower|raise|increase|decrease|dim|change|show|find|search|google|look up|look for|look at|check|read|tell|give|pull up|bring up|go|take|make|create|move|copy|"
             r"paste|cut|rename|delete|remove|empty|clear|download|upload|install|export|import|save|print|share|send|attach|submit|click|press|hit|tap|type|write|say|text|message|email|reply|post|tweet|ask|call|join|leave|log|sign|scroll|select|pick|choose|fill|drag|drop|put|add|undo|zoom|refresh|"
             r"reload|crop|resize|rotate|highlight|draw|translate|summari[sz]e|explain|compare|lock|connect|disconnect|enable|disable|activate|deactivate|snap|full ?screen|wait|watch|listen|run|record|stream|calculate|convert|unzip|zip|note|draft|restart|focus|hide|order|buy|book|pay|sort|format|insert|use|enter|dictate)\b(?!'))")
NOUNS = rule(r"(?:open (?:world|source|office|ai|table|sea|mic|air|issues?|tabs?|windows?|beta|end|ended)|close (?:up|combat|call|friends|to|by)|start (?:menu|screen|button|up|page|date)|stop (?:motion|sign|watch)|play (?:store|station|button|list|lists|games?|by)|search (?:bar|box|engine|results?|and|history|field)|"
             r"find my(?! \w+ \w)|google (?:docs?|drive|chrome|maps|calendar|sheets|slides|meet|photos|play|earth|translate|home|keep|chat)|print screen|show (?:desktop|notes|time)|type c|call (?:of|center|centre|log|history)|check (?:lists?|box|boxes|out|in|point)|text (?:edit|editor|box|file|files)|turn (?:based|table|left|right|around|over|into)|"
             r"set (?:list|theory|pieces?)|cut (?:the rope|scenes?)|drop (?:box|down)|read (?:me|only)$|message board|save (?:game|file|files|data)|post (?:malone|office|it)|go (?:pro|kart|daddy|figure)|copy (?:cat|right|paste|and)|draw (?:io|the line)|mark ?down|sign (?:in|up) (?:page|form|sheet)|"
             r"run time|record (?:label|player|deal)|stream (?:deck|labs|elements|mode)|zoom (?:meetings?|calls?)|book (?:club|store)|order of|make up|take (?:out|away|that)|hide and|move (?:on|along)|go (?:home|away|on|ahead|for it|crazy|nuts)|post (?:production|its?))\b")
SURE = rule(rf"(?:mute|unmute|launch|minimi[sz]e|maximi[sz]e|quit|turn (?:on|off|up|down)|turn (?:the|my|all) (?:\w+ ){{1,3}}(?:on|off|up|down)|go to (?:{KNOWN})|switch to (?:{KNOWN})|(?:open|close|pause|start|check|show)(?: up)? (?:the |my )?(?:{KNOWN})|(?:start|stop) (?:the )?(?:recording|streaming|stream)|take a screenshot|set (?:the|my) volume)\b")
PLAIN = rule(rf"(?:\w+|pull up|bring up|look (?:up|for|at)|go to|switch to|open up|tell me|show me|give me) (?:{A}|{KNOWN})\b")
BARE = rule(r"(?:open|close|launch|start|stop|quit|exit|kill|mute|unmute|minimi[sz]e|maximi[sz]e|turn|switch|set|lower|raise|increase|decrease|change|show|find|search|google|look (?:up|for|at)|check|read|tell|give|pull up|bring up|go|take|make|create|move|copy|cut|rename|delete|remove|clear|download|upload|export|share|send|"
            r"type|write|say|text|message|email|ask|call|join|pick|choose|put|add|wait|watch|run|play|use|enter|order|buy|install|connect|enable|disable)(?: (?:me|up|the|to))?")
HANGS = (reflex.UNFINISHED | reflex.DANGLING) - {"this", "that", "so", "like", "new"} | {"your", "our", "into", "from", "by", "me", "some"} - {"me"}

# ---- what leans on a step before it -----------------------------------------
MANY = rule(r"\b(?:them|these|those|they|both|all three|the (?:two|three|rest|others?|same)|other|others|else|same|again|another|back)\b|\bthe (?:first|second|third|last|latter|former|cheapest|best|newest|latest)$")
POINTS = rule(r"\b(?:it|its|this|that|there|here|him|her|his|one|ones|inside|whatever)\b")
THING = r"(?:files?|documents?|docs?|pages?|videos?|links?|results?|buttons?|tabs?|texts?|titles?|pictures?|images?|photos?|names?|windows?|chats?|messages?|channels?|servers?|scenes?|playlists?|albums?|songs?|menus?|inbox|settings|preferences|options|form|fields?|box|cells?|columns?|rows?|sheet|slides?|fonts?|colou?rs?|sizes?|" \
        r"status|comments?|repl(?:y|ies)|sections?|story|stories|articles?|headlines?|attachments?|versions?|copy|copies|output|category|description|thumbnail|app|program|site|website|profile|cart|header|table|chart|layer|draft|summary|selection|clip|clips|item|items|total|answer)"
VAGUE = rule(rf"\b(?:the|an?|all|all the|new|some)(?: (?:new|first|second|third|last|next|top|right|left|latest|newest|other|whole|entire|current|bottom|blank|empty))? {THING}\b(?! (?:manager|explorer|editor|folder|library))|^(?:open|show|close|check|join|go to)(?: up)?(?: my)? (?:settings|preferences|options|chat|inbox|menu|status|profile)\b|"
             r"\bmy (?:status|cart|draft|profile|selection)\b|\b(?:first|second|third|last|next|top|previous|latest|newest) \w+|\bnew (?:\w+)$|\b(?:channel|server|scene|playlist|tab|section|category|page|button|chat)$")
HERE = rule(r"(?:click|press|hit|tap|type|enter|scroll|paste|select|pick|choose|fill|submit|save|copy|cut|drag|drop|put|add|undo|zoom|refresh|reload|crop|resize|rotate|highlight|insert|attach|log|sign|skip|format|sort|leave|say|write|draw|post|reply|comment|use|enter|full ?screen|resume|unpause|summari[sz]e|translate|explain|compare|import|dictate|confirm|"
            r"exit$|go (?:back|down|up|full)|(?:play|pause|mute|unmute|search|print|share|record|stream|run|zip|unzip|export|download|upload|delete|clear|maximi[sz]e|minimi[sz]e)$)\b")
AT_PLACE = rule(rf"\b(?:on|in|with|from|using|through) (?:the |my )?(?:{KNOWN}|web|internet|downloads?|documents?|desktop)\b|^(?:search|google)(?: on| in)? (?:{KNOWN}) for\b|^google\b")
HUNTS = rule(r"(?:search|find|look (?:up|for))\b")
TELLS = rule(r"(?:tell|give|read|show|look at|check)\b")
OWN = rule(r"\b(?:my (?!name)|weather|news|time|date|battery|forecast|calendar|scores?|price)\b|\b(?:price|score) of\b")
GOES = rule(r"(?:go|switch|get|jump)(?: over)? to (?:the |my )?(.+)")
GIVES = rule(rf"(?:open|find|create|make|download|export|pull up|bring up|show me|copy|cut|record|print|save|send|move|rename)(?: up)? (?:{A}|{N}) |(?:search|find|look (?:up|for)|google|take a)\b|.*\.\w{{2,4}}$")
HANDS_ON = rule(r"(?:send|share|upload|e-?mail|attach|post|put|move|save|drop|copy|rename|delete|print|zip|read|summari[sz]e|translate|crop|edit|insert|import)\b")
CLIP = rule(r"\b(?:copy|cut|screenshot)\b")
LEVEL = rule(r"\b(?:volume|brightness|sound|music|play|lights?|heat|heating)\b")
QUOTES = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d|\u201e[^\u201c\u201d]*[\u201c\u201d]|\u00ab[^\u00bb]*\u00bb|(?<!\w)\'[^\']+\'(?!\w)')
UMS = re.compile(r'("[^"]*"|\u201c[^\u201d]*\u201d)|(,?)\s*\b(?:um+|uh+|uhm|erm?|hmm+)\b[,.]*\s*', re.I)


def hidden(text):
    """The same letters with what stands in quotes blotted out, so a word in there is no order. Nothing if a quote never ends."""
    out = QUOTES.sub(lambda m: "\u0001" + "q" * (len(m[0]) - 2) + "\u0001", text.replace("\u2019", "'"))
    return None if re.search(r'["\u201c-\u201e\u00ab\u00bb]', out) else out


def dictates(said):
    """Is this text of his that only ends when he stops? In quotes it has an end, and so has "email it to Anna"."""
    return bool(DICTATES.match(said)) and not re.search(r"^\S+ (?:it|this|that|them)(?: (?:to|in|into|for) \w+)?$", said) and not re.search(r"\u0001(?: (?:to|in|on|into|for) (?:\w+ ?){1,4})?$", said)


def stays(said):
    """Does it lean on what is before it anyway? Then a cut in front of it does no harm, it is put back."""
    return bool(HERE.match(said) or re.match(rf"(?:\w+ ){{1,3}}?{POINTS.pattern}", said))


def begins(said, sep, before):
    """Does a new request begin here? Behind a mere comma or "and" it has to look like one, the more so if words of his own came before."""
    if not VERBS.match(said) or NOUNS.match(said):
        return False
    if CLEAR.search(sep) or stays(said):
        return True
    if FREE.match(before) or "," not in sep:
        return bool(SURE.match(said) or not FREE.match(before) and PLAIN.match(said))
    return True


def whole(said):
    """Is it all there? "Open" and "send the" are not."""
    last = said.split()[-1:]
    return bool(last) and not BARE.fullmatch(said) and (last[0] not in HANGS or last[0] in ("on", "in") and bool(re.match(r"(?:turn|log|sign|switch|zoom)\b", said)))


def leans(said, before):
    """The first of the steps before that this one cannot do without, or None if it makes sense alone."""
    last = len(before) - 1
    if MANY.search(said):
        return 0
    if re.match(r"paste\b", said):
        return next((n for n in range(last, -1, -1) if CLIP.search(before[n])), 0)
    if re.match(r"(?:turn|bring|crank) (?:it|that) (?:up|down)\b", said):
        return next((n for n in range(last, -1, -1) if LEVEL.search(before[n])), max(last, 0))
    points, vague = POINTS.search(said), VAGUE.search(said)
    if points or vague:
        if HANDS_ON.match(said) or last >= 0 and not re.match(r"(?:open|go|launch|find|search|google|look|play|show|pull|bring|create|make|take|start|switch|check|download|export|copy)\b", before[last]):
            return next((n for n in range(last, -1, -1) if GIVES.match(before[n])), 0)          # "open the report, open Discord, send it to Sam": it is the report
        return max(last, 0)
    named = re.findall(r"\bthe ((?!and\b)\w+)", said)
    for n, one in enumerate(before):                    # "make a folder ... move the invoice to the folder"
        if named and set(named) & set(re.findall(r"\b(?:an?|new|another) (?:new )?(\w+)", one)):
            return n
    place = AT_PLACE.search(said)
    if re.match(r"play\b", said) and not place:
        return next((n for n in range(last, -1, -1) if re.search(rf"\b(?:{MEDIA})\b", before[n])), 0 if HERE.match(said) else None)
    to = GOES.match(said)
    alone = not HERE.match(said) and not (HUNTS.match(said) and not place) and not (TELLS.match(said) and not OWN.search(said) and not re.fullmatch(rf"check (?:{KNOWN})", said) and not place) and not (
        to and not re.fullmatch(rf"(?:{KNOWN})|\S+\.\w{{2,}}(?:/\S*)?", to[1]))
    return None if alone else max(last, 0)


def steps(raw):
    """What he asked for, one request after the other. [] when it is not clearly a list of at least three things that can be done one by one."""
    text = " ".join(re.sub(r"\s*\n\s*", lambda m: ". ", str(raw or "").strip()).split())
    if tongue.code != "en" or not 5 < len(text.split()) <= MOST_WORDS or len(text) > 3000:
        return []
    text = UMS.sub(lambda m: m[1] or (", " if m[2] else " "), text).strip()
    if re.match(r"\W*1[.)] ", text):                    # "1. Open Slack 2. Close Steam"
        text = re.sub(r"\W*1[.)] ", "", text, count=1)
        for n in range(2, MOST + 1):
            text = re.sub(rf"[\s,.;]+{n}[.)] ", ". ", text, count=1)
    said = hidden(text)
    if not said:
        return []
    said = said.casefold() if len(said.casefold()) == len(said) else said.lower()
    if len(said) != len(text):
        return []
    said = said.replace("do not disturb", "q" * 14)     # the name of a switch, and no "not"
    end = TAIL.search(said).start()
    asked = "?" in said[end:]
    start = at = LEAD.match(said, 0, end).end()
    if "?" in said[:end] or asked and not re.search(r"\b(?:can|could|would|will) you\b", said[:start]) or ":" in re.sub(r"https?:", "", said[start:end]) or NO.search(said) or reflex.WHOLE.match(said[start:end]):
        return []
    if not VERBS.match(said, at) or NOUNS.match(said[at:end]):
        return []
    spans = []
    for m in SEP.finditer(said, at, end):
        now, rest = said[at:m.start()].strip(" ,.;"), said[m.end():end]
        if not begins(rest, m[0], now):
            if FIRM.search(m[0]):
                return []
            continue
        if dictates(now) and not CLEAR.search(m[0]) and stays(rest):
            continue                                    # "type hello and press enter"
        if dictates(now) or WONDERS.search(now):         # who knows whether that still belongs to what he dictates
            return []
        if not whole(now):
            if CLEAR.search(m[0]):
                return []
            continue
        spans.append((at, m.start()))
        at = m.end()
    spans.append((at, end))
    if not whole(said[at:end]):
        return []
    out, last = [], len(spans) - 1
    for n, (a, b) in enumerate(spans):
        one = re.sub(r"(?<!the)(?<!my) first$", "", said[a:b].strip(" ,.;"))         # "open Discord first, then ..."
        b = a + len(one)
        if not (n == last and dictates(one)) and PROSE.search(one) or n < last and re.search(r"\btimer\b", one):         # "a ten minute timer and open Twitch": now, or then?
            return []
        back = leans(one, [said[x:y] for x, y in out])
        if back is None:
            out.append((a, b))
        elif not out:
            return []                                   # it leans on what is on the screen now, or on what was said before
        else:
            out[back:] = [(out[back][0], b)]
    got = [text[a:b].strip(" ,.;") for a, b in out]
    return got if 3 <= len(got) <= MOST and len({x.casefold() for x in got}) == len(got) else []
