"""Lists in boxes whose editor has ideas of its own: it shows a dot for a dash, and begins the next line with a sign by itself.

    python lab/bullets_test.py words              the comparison only, no window
    python lab/aside.py lab/bullets_test.py       a page with several editors (bullets.html) in the test Chrome, on the hidden desktop. "first" or "second": only that half of it
"""
from here import LAB, ROOT
import functools, http.server, re, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page
from steps import Flow
good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, "" if ok else f"| {str(more)[:600]}", flush=True)


# ---- is it the text that was typed?
for want, now, yes in (("- milk\n- eggs", "• milk\n• eggs", True), ("- milk\n- eggs", "• milk • eggs", True), ("- milk\n- eggs", "milk\neggs", True), ("- milk\n- eggs", "milkeggs", False), ("- [ ] milk\n- [x] eggs", "• milk\n• eggs", True), ("- [ ] milk\n- [x] eggs", "- [ ] milk\n- [x] eggs", True), ("- [ ] milk", "- [ ] - [ ] milk", False), ("1. milk\n2. eggs", "1. milk\n2. eggs", True), ("# Title\ntext", "Title\ntext", True), ("> so\nit is", "so\nit is", True),
                       ("Buy:\n- milk\nThanks", "Buy:\n• milk\nThanks", True), ("- milk\n- eggs", "• milk", False), ("- milk\n- eggs", "• milk\n• milk\n• eggs", False), ("- milk\n- eggs", "• milk\n- eggs", True), ("- milk\n- eggs", "• milk\n• - eggs", False), ("- milk", "• - milk", False), ("- 5 eggs", "• eggs", False), ("1. pay 20", "1. pay 2", False),
                       ("5 - 3 = 2", "5 3 = 2", False), ("a - b", "a • b", False), ("it costs 3. Good", "it costs Good", False), ("-5 degrees", "5 degrees", False), ("#one of them", "one of them", False), ("", "• ", False), ("- Check 5 - 3 = 2", "• Check 5 + 3 = 2", False), ("- Meet at 5.", "• Meet at", False), ("- 1.", "", False), ("- milk\n1. step", "• milk\n1. step", True),
                       ("- milk\n1. step", "• milk\n• step", False), ("- Meet @ada at 5", "• Meet Ada Lovelace at 5", True), ("- ok :+1:\n- go", "• ok \ufffc • go", True), ("> said\n# Big", "said Big", True), ("- a - b", "• a - b", True), ("- a - b", "• a b", False),
                       ("- @ada hello", "• @ada hello", True), ("- @ada hello", "• Ada Lovelace hello", True), ("1. @ada hi", "1. Ada Lovelace hi", True), ("> @ada", "Ada", True), ("- @ada hello", "• Bob hello", False)):
    check(f"{want!r} and the box shows {now!r}: {'the same' if yes else 'not the same'}", bool(page.same(want, now)) == yes)
for want, now, yes in (("- jam", "• milk • jam", True), ("- jam", "• • jam", False), ("- jam\n- salt", "• jam • - salt", False), ("- jam\n- salt", "Buy: • jam • salt. Bye", True), ("- jam", "• milk", False), ("jam", "• jam", True)):
    check(f"  {want!r} is a part of {now!r}: {'yes' if yes else 'no'}", bool(page.same(want, now, True)) == yes)
check("  'Thanks' is not where another number stands in front of it", not page.same("Thanks", "3Thanks", "start") and bool(page.same("Thanks", "Thanks 5", "start")))
at = time.perf_counter(); page.same("\n".join(["- - -"] * 60), "\n".join(["• - -"] * 59 + ["x"])); took = time.perf_counter() - at; check("sixty entries made of dashes: known at once", took < .5, took)
want = "\n".join(f"- thing number {i}" for i in range(80))
for what, sign, end, yes in (("nothing for the dash, and another end", "", "X", False), ("dots, and another end", "• ", "X", False), ("nothing for the dash", "", "79", True), ("dots", "• ", "79", True)):
    at = time.perf_counter(); got = bool(page.same(want, "\n".join(f"{sign}thing number {i}" for i in range(79)) + f"\n{sign}thing number {end}")); took = time.perf_counter() - at; check(f"a list of 80, the box shows {what}: known at once", got == yes and took < .5, (got, took))
check("what stands behind a word that is written longer in small letters", page.beyond("Straße", "Straße und Haus") == " und Haus" == page.beyond("Haus", "haus und Haus") and page.beyond("Haus", "Maus") == "Maus", page.beyond("Straße", "Straße und Haus"))


def boxes():
    import lab_chrome as lc; from hands import Hands
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=LAB)); threading.Thread(target=web.serve_forever, daemon=True).start()
    h = Hands("bulletslab"); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{web.server_port}/bullets.html"); time.sleep(1); tab = lc.Tab(next(p for p in lc.pages() if "bullets" in p["url"])["webSocketDebuggerUrl"]); P = page.Page(h, pid, hwnd)
    box = lambda name: next(r for r in P.read().body if r["role"] == "Edit" and r["label"] == name)
    shows = lambda name: tab.js({"Notes": "lines.join('\\n')", "Post": "[...post.querySelectorAll('li')].map(x=>'• '+x.innerText).join('\\n')||post.innerText", "Message": "plain.value", "Readme": "readme.value"}[name]).rstrip("\n")

    def flow(r, text, add=False, late=0):
        """As from a model: a few letters at a time, also in the middle of a sign."""
        f = Flow(""); f.may = lambda _: None
        def writes():
            time.sleep(late)
            for i in range(0, len(text), 3): f.more(text[:i + 3]); time.sleep(.012)
            f.end()
        threading.Thread(target=writes, daemon=True).start(); P.pour(r, f, add, False, lambda: None)

    def said(do):
        try: do()
        except page.Stop as e: return str(e)
        return ""
    try:
        if "first" not in sys.argv: more(P, tab, box, shows, flow, said)
        if "second" in sys.argv: return
        for how, put in (("typed at once", lambda r, t: P.set(r, t)), ("typed while it is written", flow)):
            for text, notes in (("- milk\n- eggs\n- tea", "• milk\n• eggs\n• tea"), ("Buy:\n1. milk\n2. eggs\nThanks", "Buy:\n1. milk\n2. eggs\nThanks"), ("- milk\n- eggs\n\nThanks, Ada", "• milk\n• eggs\n\nThanks, Ada"), ("No list here - only 2 lines.\nThat is all.", "No list here - only 2 lines.\nThat is all."),
                                ("* 3 apples\n* 2 pears", "• 3 apples\n• 2 pears"), ("9. nine\n10. ten\n11. eleven", "9. nine\n10. ten\n11. eleven")):
                for name in ("Notes", "Post", "Message"):          # each over what the last one left
                    at = time.perf_counter(); why = said(lambda: put(box(name), text)); took = time.perf_counter() - at; now = shows(name); want = notes if name == "Notes" else text
                    if name == "Post": now, want = (" ".join(re.sub(r"(?<!\S)(?:[-+*•]|\d+[.)])(?!\S)", " ", x).split()) for x in (now, want))
                    check(f"{name}, {how}: {text[:24]!r} is there, no sign twice and none missing, after {took:.1f} s", not why and now == want and took < 4, (why, now))
        slow = tab.js("slow=60"); why = said(lambda: P.set(box("Notes"), "- milk\n- eggs\n- tea")); check("the editor takes a moment for its sign: still no sign twice", not why and shows("Notes") == "• milk\n• eggs\n• tea", (why, shows("Notes"))); tab.js("slow=0")
        for how, add in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
            for name, first in (("Notes", "•"), ("Message", "-")):
                said(lambda: P.set(box(name), "- milk\n- eggs")); why = said(lambda: add(box(name), "- jam\n- salt")); check(f"{name}: two more behind the list, {how}", not why and shows(name) == f"{first} milk\n{first} eggs\n{first} jam\n{first} salt", (why, shows(name)))
                why = said(lambda: add(box(name), "\nThat is all.")); check(f"  and a line that is no entry", not why and shows(name).endswith(f"{first} salt\nThat is all."), (why, shows(name)))
        for name in ("Notes", "Post", "Message"):
            said(lambda: P.set(box(name), "- milk\n- eggs")); why = said(lambda: P.set(box(name), "")); check(f"{name}: emptied, and no sign is left behind", not why and shows(name).strip() == "", (why, shows(name)))
        tab.js("lines=['Dear Ada'];show();keys.length=0"); P.set(box("Notes"), "Hello"); check("a text without a list gets no backspace first", shows("Notes") == "Hello" and tab.js("keys.join()") == ",".join(["insertText"] * 5), (shows("Notes"), tab.js("keys.join()")))
        for text, want in (("- milk\n1. step one", "• milk\n1. step one"), ("1. First\n- sub", "1. First\n• sub"), ("1) note\n- milk\n- eggs", "1) note\n• milk\n• eggs"), ("- milk\n-5 degrees", "• milk\n-5 degrees"), ("- milk\n---", "• milk\n---"), ("- a - b\n- c • d", "• a - b\n• c • d")):
            for how, put in (("at once", lambda r, t: P.set(r, t)), ("while it is written", flow)): why = said(lambda: put(box("Notes"), text)); check(f"{text!r}, {how}: each line keeps the kind of sign it has", not why and shows("Notes") == want, (why, shows("Notes")))
        for name in ("Notes", "Message"): said(lambda: P.set(box(name), "Buy:")); why = said(lambda: flow(box(name), "milk\neggs", True, .35)); check(f"{name}: behind what is there, and the first word comes late: still in a new line", not why and shows(name) == "Buy:\nmilk\neggs", (why, shows(name)))
        tab.js("slow=180"); said(lambda: P.set(box("Notes"), "- milk\n- eggs")); why = said(lambda: P.add(box("Notes"), "- jam\n- salt")); now = shows("Notes"); tab.js("slow=0"); check("an editor that is very late with its sign: no sign twice, or he is told", now == "• milk\n• eggs\n• jam\n• salt" or why, (why, now))
        why = said(lambda: P.set(box("Notes"), "  - set in\n- milk\n- eggs\n- tea")); check("a dash that is set in is left alone there, and the ones after it are not", not why and shows("Notes") == "  - set in\n• milk\n• eggs\n• tea", (why, shows("Notes")))
        # a list has opened under the box, and the page says that the cursor is on an entry of it
        tab.js("notes.insertAdjacentHTML('afterend','<div id=people role=listbox><div id=ada role=option>Ada Lovelace</div></div>')")
        for how, names in (("which it names", "notes.setAttribute('aria-controls','people')"), ("which it names, and says that it is open", "notes.ariaExpanded='true'"), ("which it does not name, and says that it offers one", "notes.removeAttribute('aria-controls');notes.setAttribute('aria-haspopup','listbox')")):
            tab.js(f"notes.setAttribute('aria-activedescendant','ada');{names}"); why = said(lambda: P.set(box("Notes"), "- milk\n- eggs\n\nThanks")); check(f"a list is open under the box, {how}: it goes on", not why and shows("Notes") == "• milk\n• eggs\n\nThanks", (why, shows("Notes")))
        tab.js("notes.removeAttribute('aria-activedescendant');notes.setAttribute('aria-controls','people');notes.ariaExpanded='true'")
        for id_, what, at_ in (("letter", "a letter that does not say it is a box", "letter.innerText"), ("mail", "a mail in a list", "mail.gone")):          # there a backspace would take a letter, or the mail
            for where in ("mark", "signed"):
                tab.js("letter.innerText='Important';mail.gone=0"); said(lambda: P.set(box("Notes"), "- milk\n- eggs")); real, left = getattr(P, where), [1]
                def goes(*a):
                    got = real(*a)
                    if left and (where == "mark" or got): left.pop(); tab.js(f"(e=>{{e.focus();if(e.isContentEditable){{const r=document.createRange();r.selectNodeContents(e);r.collapse(false);getSelection().removeAllRanges();getSelection().addRange(r)}}}})({id_})"); time.sleep(.08)
                    return got
                setattr(P, where, goes)
                try: why = said(lambda: P.set(box("Notes"), "" if where == "mark" else "- jam\nThanks"))
                finally: delattr(P, where)
                check(f"he goes to {what} {'while it is emptied' if where == 'mark' else 'before a sign is taken back'}: nothing goes there, and he is told", why and not left and tab.js(at_) == (0 if id_ == "mail" else "Important"), (left, tab.js(at_), why, shows("Notes")))
        for how, put in (("at once", lambda r, t: P.set(r, t)), ("while it is written", flow), ("it is only to be emptied", lambda r, t: P.set(r, ""))):           # his click comes between the selecting and the first key
            real, left = P.mark, [1]; said(lambda: P.set(box("Notes"), "- milk\n- eggs")); tab.js("plain.value='1. Mine'")
            def leaves(*a): real(*a); left and left.pop() and (tab.js("plain.focus();plain.setSelectionRange(7,7)"), time.sleep(.05))
            P.mark = leaves
            try: said(lambda: put(box("Notes"), "- jam\n- salt"))
            finally: del P.mark
            check(f"he clicks into another box at that moment, {how}: nothing of his is taken away", tab.js("plain.value").startswith("1. Mine"), tab.js("plain.value"))
    finally: tab.close(); h.close(); lc.stop()


def more(P, tab, box, shows, flow, said):
    """What Neon, looking for gaps, found: letters for signs, signs that cannot be read, spaces in front, an empty entry, and the cursor going elsewhere in the middle."""
    ways = ("at once", lambda r, t: P.set(r, t)), ("while it is written", flow)
    for how, put in ways:
        for text in ("Buy:\n1. milk\n2. eggs\nThanks", "9. nine\n10. ten\nDone", "- [ ] milk\n- [x] eggs\n- [ ] tea", "- fruit\n  - apple\n  - pear\n- bread", "- milk\n- eggs\n\nThanks", "- milk\n- eggs\n", "1. milk\n2. eggs\n- tea\n- jam"):
            why = said(lambda: put(box("Readme"), text)); check(f"Readme, {how}: {text!r} stands there as it was said", not why and shows("Readme") == text.rstrip("\n"), (why, shows("Readme")))
        why = said(lambda: put(box("Notes"), "- milk\n- eggs\n")); check(f"Notes, {how}: a new line at the end of the list leaves no sign behind", not why and shows("Notes") == "• milk\n• eggs", (why, shows("Notes")))
        tab.js("drawn=1;lines=[''];show()"); why = said(lambda: put(box("Notes"), "- milk\n- eggs\n\nThanks")); check(f"dots that are drawn and cannot be read, {how}: none twice", not why and shows("Notes") == "• milk\n• eggs\n\nThanks", (why, shows("Notes"))); tab.js("drawn=0;lines=[''];show()")
    for name, sign in (("Readme", "2."), ("Notes", "2."), ("Message", "2.")):
        said(lambda: P.set(box(name), "1. milk\n2. eggs")); why = said(lambda: P.add(box(name), "\nThanks")); check(f"{name}: a line behind a numbered list, and no number is left in front of it", not why and shows(name) == "1. milk\n2. eggs\nThanks", (why, shows(name)))
    for name, js, want in (("Notes", "lines=['• milk','• '];show()", "• milk\n• jam"), ("Readme", "readme.value='- milk\\n- '", "- milk\n- jam"), ("Message", "plain.value='Version\\n5.'", "Version\n5.\njam")):
        for how, put in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
            tab.js(js); time.sleep(.2); why = said(lambda: put(box(name), "jam")); check(f"{name}, {how}: {'behind a sign that waits for it' if name != 'Message' else 'a number at the end that is no sign'}", not why and shows(name) == want, (why, shows(name)))
    # he goes away in the middle of it: into another box, and into the address field
    long = "\n".join(f"- item {i}" for i in range(12)); clean = page.clean
    for how, put in ways:
        for where in ("another box", "the address field"):
            tab.js("lines=[''];show();plain.value='1. Mine'"); real, n = P.chord, [0]
            def chord(keys):
                real(keys); n[0] += keys == "shift+enter"
                if n[0] == 4: n[0] = 99; tab.js("plain.focus();plain.setSelectionRange(7,7)") if where == "another box" else real("ctrl+l"); time.sleep(.15)
            P.chord = chord; url = page.field(P.at["window_id"]).GetCurrentPropertyValue(page.VALUE)
            try: why = said(lambda: put(box("Notes"), long)) if how == "at once" else said(lambda: put(box("Notes"), long))
            finally: del P.chord
            now, at_ = tab.js("plain.value"), page.field(P.at["window_id"]).GetCurrentPropertyValue(page.VALUE); whole = shows("Notes") == long.replace("- ", "• ")
            check(f"he goes to {where} in the middle, {how}: nothing goes there, and it is all in its box or he is told", now == "1. Mine" and at_ == url and (why or whole), (now, at_, why, shows("Notes")))
            real("escape"); box("Notes")
    tab.js("notes.insertAdjacentHTML('afterend','<div id=folk role=listbox><div id=bob role=option>Bob</div></div>');notes.setAttribute('aria-controls','folk');notes.ariaExpanded='true';lines=[''];show();notes.setAttribute('aria-activedescendant','bob')")
    why = said(lambda: flow(box("Notes"), "- milk\n- eggs")); check("a list is open under the box while it is written: it goes on", not why and shows("Notes") == "• milk\n• eggs", (why, shows("Notes"))); tab.js("folk.remove();['aria-controls','aria-expanded','aria-activedescendant'].map(x=>notes.removeAttribute(x));lines=[''];show()")


if "words" not in sys.argv: boxes()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
