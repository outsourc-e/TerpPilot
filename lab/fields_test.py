"""Routines with several blanks: finding them, filling them, hearing them. No windows, no model.

    python lab/fields_test.py
"""
from here import LAB, ROOT
import sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import fields, words
from fields import blank, fill, heard, missing, names

count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:58}", note)


def refused(do):
    try: do()
    except ValueError as e: return str(e)
    return ""


def key(text): return " ".join(words.clean(text))


UPDATE = ["message {who}", "say {topic} is ready"]
TRIP = ["search flights to {city}", "find a hotel for {nights} nights"]
PLAY = ["make a playlist called {title}", "send it to {friend}"]
MEET = ["invite {who}", "put {topic} in the calendar", "set the day to {day}"]
ODD = ["open {tool}", "put it next to the {thing}"]
IT = ["search Google for {it}", "open YouTube"]
BOTH = ["call {client}", "write about the {it}"]
YES = [
    ("send update", UPDATE, "send update to Sam about the launch", dict(who="Sam", topic="the launch")),
    ("send update", UPDATE, "Hey, please send update to Sam Lee about the Q3 launch, please.", dict(who="Sam Lee", topic="the Q3 launch")),
    ("Send Update", ["message {who}", "write on {topic}"], "Send update to Sam on the launch", dict(who="Sam", topic="the launch")),
    ("send update", UPDATE, "run send update for Sam about lunch", dict(who="Sam", topic="lunch")),
    ("send update", UPDATE, "start the send update routine with Priya about lunch", dict(who="Priya", topic="lunch")),
    ("send update", UPDATE, "send update to Sam and Priya about lunch", dict(who="Sam and Priya", topic="lunch")),
    ("send update", UPDATE, "send update to Sam", dict(who="Sam")),
    ("send update", UPDATE, "send update about the launch", dict(topic="the launch")),
    ("send update", UPDATE, "send update to my mom about dinner thanks", dict(who="my mom", topic="dinner")),
    ("send update", UPDATE, "send update to Sam about the trip to Rome", dict(who="Sam", topic="the trip to Rome")),
    ("send update", UPDATE, "send update to Sam about lunch with Priya on the roof", dict(who="Sam", topic="lunch with Priya on the roof")),
    ("send update", UPDATE, "send update to Sam about {who}", dict(who="Sam", topic="{who}")),
    ("send update", UPDATE, "send update to O’Brien about C++", dict(who="O’Brien", topic="C++")),
    ("send update", UPDATE, 'send update to Sam about "the big launch".', dict(who="Sam", topic="the big launch")),
    ("send update", UPDATE, "send update to Zoë about Köln", dict(who="Zoë", topic="Köln")),
    ("send update", UPDATE, "send update to Sam about the $5 e-mail", dict(who="Sam", topic="the $5 e-mail")),
    ("send update", UPDATE, "send update to who about topic", dict(who="who", topic="topic")),
    ("send update", UPDATE, "send update to everyone about the launch", dict(who="everyone", topic="the launch")),
    ("send update", UPDATE, "can you send update to Sam, about salt and pepper", dict(who="Sam", topic="salt and pepper")),
    ("trip", TRIP, "trip to Rome for three", dict(city="Rome", nights="three")),
    ("trip", TRIP, "trip to New York for 3", dict(city="New York", nights="3")),
    ("trip", TRIP, "trip to Rome", dict(city="Rome")),
    ("trip", TRIP, "trip for three", dict(nights="three")),
    ("new playlist", PLAY, "new playlist for Sam called Road Trip to Hell", dict(friend="Sam", title="Road Trip to Hell")),
    ("new playlist", PLAY, "new playlist called Road Trip", dict(title="Road Trip")),
    ("new meeting", MEET, "new meeting with Sam on Friday about the budget", dict(who="Sam", day="Friday", topic="the budget")),
    ("new meeting", MEET, "new meeting to Sam on Friday", dict(who="Sam", day="Friday")),
    ("new meeting", MEET, "new meeting with Sam about the budget", dict(who="Sam", topic="the budget")),
    ("new meeting", MEET, "new meeting with Sam for Friday about the budget", dict(who="Sam", day="Friday", topic="the budget")),
    ("start work", UPDATE, "start work for Sam about lunch", dict(who="Sam", topic="lunch")),
    ("start work", UPDATE, "please start work to Sam", dict(who="Sam")),
    ("follow up", ["ping {person}", "mention the {subject}"], "follow up with Dana about the invoice", dict(person="Dana", subject="the invoice")),
    ("follow up", ["text {x}", "mention {topic}"], "follow up with Dana about the invoice", dict(x="Dana", topic="the invoice")),
    ("brief", ["write {topic}"], "brief for the board", dict(topic="the board")),
    ("brief", ["write {theme}"], "brief about the move to Rome", dict(theme="the move to Rome")),
    ("check in", BOTH, "check in with Acme about the bill", dict(client="Acme", it="the bill")),
    ("research mode", IT, "research mode for quantum computing", dict(it="quantum computing")),
    ("research mode", IT, "Start research mode on Quantum Computing", dict(it="Quantum Computing")),
    ("research mode", IT, "research mode about flights to Rome tomorrow", dict(it="flights to Rome tomorrow")),
]
NO = [
    ("send update", UPDATE, "send update about the trip to Rome", "Rome, or the trip to Rome?"),
    ("send update", UPDATE, "send update about the launch to Sam", "the same shape"),
    ("send update", UPDATE, "send update about the trip to Rome to Sam", ""),
    ("send update", UPDATE, "send update", "nothing given"),
    ("send update", UPDATE, "send update to", ""),
    ("send update", UPDATE, "send update to Sam about", ""),
    ("send update", UPDATE, "send update to Sam about the", ""),
    ("send update", UPDATE, "send update Sam", "no small word"),
    ("send update", UPDATE, "send update now to Sam", ""),
    ("send update", UPDATE, "send updates to Sam", "another word"),
    ("send update", UPDATE, "don't send update to Sam", ""),
    ("send update", UPDATE, "did you send update to Sam", ""),
    ("send update", UPDATE, "send update to him about that", "the model knows who"),
    ("send update", UPDATE, "send update to someone about lunch", ""),
    ("send update", UPDATE, "send update to Sam about it", ""),
    ("send update", UPDATE, "send update to Sam at nine", "a schedule"),
    ("send update", UPDATE, "send update to Sam about lunch tomorrow", ""),
    ("send update", UPDATE, "send update to Sam every Friday", ""),
    ("send update", UPDATE, "send update to Sam about lunch when Priya comes online", "a watcher"),
    ("send update", UPDATE, "send update to Sam that I'm late", "a message"),
    ("send update", UPDATE, "send update to Sam on Discord about lunch", "Discord is not what it is about"),
    ("send update", UPDATE, "send update to Sam on Discord", ""),
    ("send update", UPDATE, "send update for the launch", "the launch is nobody"),
    ("send update", UPDATE, "send update with the numbers", ""),
    ("new meeting", MEET, "new meeting for the board", ""),
    ("send update", UPDATE, "send update to Sam about the launch and open OBS", "two requests"),
    ("send update", UPDATE, "send update to Sam to Priya", ""),
    ("message", ["message {who}"], "message Sam", "an ordinary request"),
    ("message", ["message {who}"], "message to Sam on Discord", ""),
    ("two", ["fly from {a} to {b}", "drive to {c}"], "two to Rome", "b or c"),
    ("two", ODD, "two for salt", "tool or thing"),
    ("trip", TRIP, "trip to Rome to Paris", ""),
    ("note", ["write about {topic}", "file it for {project}"], "note for Apollo about fuel", "Apollo about fuel can be one thing"),
    ("order", ["find {dish}", "send it to {address}"], "order on Discord", "no sign that it is the dish"),
    ("research mode", IT, "research mode", ""),
    ("research mode", IT, "research mode to salt", "as in habits.py"),
    ("stream mode", ["open OBS"], "stream mode for Sam", "no blanks"),
]
for name, steps, text, want in YES:
    got = heard(key(text), name, steps, text)
    ok(text[:58], got == want, got)
for name, steps, text, why in NO:
    got = heard(key(text), name, steps, text)
    ok("not: " + text[:52], got is None, got or why)
ok("without the raw text: small letters", heard("send update to sam about lunch", "send update", UPDATE) == dict(who="sam", topic="lunch"))
ok("a name was mended on the way", heard("send update to sam about obs", "send update", UPDATE, "Send update to Sam about O.B.S.") == dict(who="Sam", topic="obs"))

ok("names, in order, once", names(["a {who} {Topic}", "{it} {who}", "{ } {} {1} {It}"]) == ["who", "topic", "it"], names(["a {who} {Topic}", "{it} {who}", "{ } {} {1} {It}"]))
ok("filled", fill(UPDATE, dict(who="Sam", topic="the launch")) == ["message Sam", "say the launch is ready"])
ok("in one go", fill(["{who} {topic}"], dict(who="{topic}", topic="{who} {topic} {")) == ["{topic} {who} {topic} {"])
ok("signs of a regular expression", fill(["say {topic}"], dict(topic=r"\1 \g<0> $1")) == [r"say \1 \g<0> $1"])
for what in ("salt", "the {it}", "the end", "a\\b", "C++"):
    ok(f"{{it}} as habits.py does it: {what}", fill(["search the {it} and {it}", "open {It}"], what) == [x.replace("{it}", what) for x in ["search the {it} and {it}", "open {It}"]])
ok("the the", fill(["open the {topic} now"], dict(topic="the plan")) == ["open the plan now"])
ok("the my", fill(["open the {topic}"], dict(topic="theatre")) == ["open the theatre"])
ok("one text for the only blank", fill(["message {who}"], "Sam") == ["message Sam"])
ok("other braces stay", fill(['type {"a": 1} {who}'], "Sam") == ['type {"a": 1} Sam'])
ok("an open blank is never done", refused(lambda: fill(UPDATE, dict(who="Sam"))) == "What is the topic?")
ok("but can be shown", fill(UPDATE, dict(who="Sam"), rest="...") == ["message Sam", "say ... is ready"])
ok("steps are not changed", UPDATE == ["message {who}", "say {topic} is ready"])

for steps, values, want in ((UPDATE, dict(who="Sam", topic="x"), ""), (UPDATE, {}, "Who is it for, and what is the topic?"), (UPDATE, dict(topic="x", who="  "), "Who is it for?"), (TRIP, dict(city="Rome"), "What should I put for nights?"),
                            (IT, "", "What is it for?"), (IT, "salt", ""), (["open OBS"], {}, ""), (MEET, None, "Who is it for, what is the topic, and what is the day?")):
    ok(f"asked: {want or 'nothing'}", missing(steps, values) == want, missing(steps, values))

DONE = ["message Sam", "say the launch is ready", "Send Sam's notes to Samuel about the Launch"]
ok("words become blanks", blank(DONE, dict(who="sam", topic="the launch")) == ["message {who}", "say {topic} is ready", "Send {who}'s notes to Samuel about {topic}"], blank(DONE, dict(who="sam", topic="the launch")))
ok("and get a name of their own", blank(["message Sam", "write about lunch", "open Paint"], ["Sam", "lunch", "Paint"]) == ["message {who}", "write about {topic}", "open {what}"])
ok("a second one of a kind", blank(["message {who}", "call Sam"], "Sam") == ["message {who}", "call {who2}"])
ok("the longer one first", blank(["message Sam Lee and Sam"], dict(a="Sam", b="Sam Lee")) == ["message {b} and {a}"])
ok("not inside a blank", blank(["say {topic} topic"], dict(who="topic")) == ["say {topic} {who}"])
ok("he says the, the step does not", blank(["open budget"], dict(file="the budget")) == ["open {file}"])
ok("not in the steps", "none of the steps" in refused(lambda: blank(DONE, "Priya")))
ok("no words", refused(lambda: blank(DONE, ["the"])) and refused(lambda: blank(DONE, "")))
ok("no name for a blank", "cannot be the name" in refused(lambda: blank(DONE, {"a{b": "Sam"})))
ok("there and back", fill(blank(DONE[:2], dict(who="Sam", topic="the launch")), dict(who="Sam", topic="the launch")) == DONE[:2])

at = time.perf_counter()
for text in ("send update to " + "sam to " * 1000, "send update about " + "the a to for " * 300, "send update " + "to a about b " * 4, "please " * 1000 + "send update", "send update to sam about " + "now please " * 500 + "x", "send update to sam about " + "in a b " * 15):
    heard(" ".join(text.split()), "send update", UPDATE + [f"open {{x{n}}}" for n in range(4)], text)
fill(["the " * 5000 + "{" * 5000], {}, rest="...")
took = time.perf_counter() - at
ok("long ones are quick", took < 1, f"{took * 1000:.0f} ms")
print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
