"""Other languages than English: is languages.toml whole, does each of its commands work, and do stop, yes and no hold? No window, no model, no sound.

    python lab/tongue_test.py

    python lab/tongue_test.py nl       only this language beside the first five

A new language in src/languages/ is checked by itself, with the sentences in the file of the same name in lab/languages/. What it writes down behind WRONG is what to change.
"""
import queue, re, sys, tempfile, threading, time, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, bulk, dictate, ears, gaming, lists, pilot, narrate, reflex, rest, speech, system, tongue, tunes, redpen, renew, undo, when, words
import quiz

import gamefeed
import ownlanguage_test as own           # all the add-ons, for the commands that they do
n, bad = 0, []
def ok(what, true):
    global n
    n += 1
    if not true: bad.append(what)
def row(i, label): return dict(id=i, role="Button", label=label, web=True, enabled=True)
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")
def numbered(command):
    import digits; return any(p.fullmatch(reflex.plain(command)) for p in (digits.SHOW, digits.HIDE, digits.GRID))
class Page:
    at, url, tabs, body = dict(window_id=1), "https://www.youtube.com/", [tab(20, "YouTube", True), tab(21, "Hacker News")], [row(1, "Configuración"), row(2, "Einstellungen")]
    def tap(self): pass
class Desktop:
    seen, rolling = {}, staticmethod(lambda: True)
    def has(self, name): return name == "discord"
    def running(self, name): return dict(id=77) if name == "discord" else None
    def elsewhere(self, *_): return None
def asked(what, many):
    """The question of the real session for a list, and whether a yes counts once the voice has said this."""
    s = object.__new__(app.Session); s.__dict__.update(terppilot=Fake(window=None, card=None, halted=False), pending=None, mode="", alone=False, state="x", worker=None, showing=threading.Lock(), speakers=Fake(others=lambda: False), push=lambda **k: None, log=lambda *a, **k: None, behind=lambda *a: "", voice=Fake())
    class Asked(Exception): pass
    def stop(*a, **k): raise Asked
    s.log = stop
    try: s.ask_him(what, "", many=many)
    except Asked: pass
    p = s.pending; tongue.asked = False
    return p["question"], lambda said: bool(words.puts(said, f"{p['what']} {p['item']}") or p["card"].get("many") and tongue.put(said, p["question"], f"{p['what']} {p['item']}"))
def known(command):
    """Does the program do something for this English sentence, without a model?"""
    if any(p.fullmatch(reflex.plain(command)) for p in (quiz.START, quiz.COVER, quiz.MISSED, *(r for _, r in quiz.IN))): return True
    said = reflex.plain(command)
    if any(p.fullmatch(said) for p in (gamefeed.HAVE, gamefeed.TELL, *gamefeed.ASKS.values())): return True
    return bool(reflex.find(command, Page(), desktop=Desktop()) or words.mode(command) or words.is_enough(command) or words.is_goodbye(command) or words.SCRATCH.match(said) or words.DONE.match(said)
                or gaming.SAID.fullmatch(said) or undo.SAID.match(said) or narrate.AGAIN.fullmatch(said) or redpen.ASKS.fullmatch(said) or reflex.PICK.fullmatch(said) or rest.GO.fullmatch(said) or any(r.fullmatch(said) for r in (renew.LOOK, renew.NEWS, renew.UPDATE)) or rest.START.fullmatch(said) or any(p.fullmatch(said) for p, _ in system.CERTAIN)) or command.startswith("click ")

FILL = dict(n="7", x="Discord", site="youtube", words="lofi beats", when="tomorrow at 7:30", items="Zebra, Kiwi")
THERE = {"es": ("mañana a las siete y media", "Zebra y Kiwi"), "de": ("morgen um halb acht", "Zebra und Kiwi"), "fr": ("demain à sept heures et demie", "Zebra et Kiwi"), "pt": ("amanhã às sete e meia", "Zebra e Kiwi"), "it": ("domani alle sette e mezza", "Zebra e Kiwi")}
CLIPS = {f.stem: tomllib.loads(f.read_text("utf-8")) for f in sorted((Path(__file__).parent / "languages").glob("*.toml"))}
THERE |= {c: tuple(x["there"]) for c, x in CLIPS.items() if "there" in x}
EVERY = own.everything()
def does(command):
    """The same with the add-ons, and with what may be going on: something rings, a request waits for him, OBS is open."""
    tongue.use("en")
    try: return known(command) or any(None not in own.asked(EVERY, command, going) for going in ("", "ringing", "waiting", "obs"))
    finally: tongue.use(c)
if ONLY := set(sys.argv[1:]):
    for c in set(tongue.ALL) - {"es", "de", "fr", "pt", "it"} - ONLY: del tongue.ALL[c]
for w in tongue.WRONG: ok(w, False)
if "es" not in tongue.ALL: sys.exit("\n".join(tongue.WRONG))
whole = tongue.ALL["es"]
for c, d in tongue.ALL.items():
    for k in ("do", "says", "cards", "about", "gaps"): ok(f"{c}.{k}: missing {set(whole[k]) - set(d.get(k, ()))}, unknown {set(d.get(k, ())) - set(whole[k])}", set(whole[k]) == set(d.get(k, ())))
    ok(f"{c}: numbers from 0 to 20 are needed", len(d["numbers"]["words"]) == 21)
    for english, line in [x for k in ("says", "cards", "about", "gaps") for x in d.get(k, {}).items()]: ok(f"{c}: {line!r} needs {english.count('{}')} times {{}}", line.count("{}") == english.count("{}"))
    tongue.use(c)
    ok(f"{c}.wants: a list is missing", {"routine", "watch", "schedule"} <= set(d.get("wants", ())))
    for kind in set(d.get("wants", ())) - {"not"}:
        for said in [p for x in d["wants"][kind] for p in tongue.spread(x)]: ok(f"{c}.wants: {said!r} does not find itself", tongue.wants(kind, said.replace("{n}", "7").replace("...", " x ").replace("*", "a")))
    for english, patterns in d["do"].items():                               # every way of saying it, through to what is done
        fill = FILL | dict(x={"play {x}": "Jazz", "play {x} on spotify": "Jazz", "switch to the {x} scene": "Gaming"}.get(english, FILL["x"]))
        want = english.format(**fill)
        ok(f"{c}: nothing happens for {want!r}", does(want) or numbered(want))
        for p in patterns:
            for said in tongue.spread(p):
                said = " ".join(said.split()).format(**(fill | dict(zip(("when", "items"), THERE.get(c, ("?", "?"))))))
                ok(f"{c}: {said!r} gives {tongue.en(said)!r} instead of {want!r}", tongue.en(said) == want)
                ok(f"{c}: {said!r} is a command and a stop", not tongue.stops(said))
                ok(f"{c}: {said!r} is a command and a yes", tongue.verdict(said) is not True)
    for x in d["yes"]: ok(f"{c}: {x!r} is no yes", words.verdict(x + ".") is True and not tongue.stops(x))
    for x in d["no"]: ok(f"{c}: {x!r} is no no", words.verdict(x + "!") is False)
    for x in d["stop"]: ok(f"{c}: {x!r} does not stop", words.is_stop(x.capitalize() + "."))
    for y in d["yes"][:6]:
        for x in d["no"]: ok(f"{c}: {y!r} with {x!r} counts as a yes", words.verdict(f"{y}, {x}") is not True and words.verdict(f"{x}, {y}") is not True)
    for x in d["please"]: ok(f"{c}: {x!r} alone counts as a yes", words.verdict(x) is not True)
    # its own question counts as asked, and nothing else does
    for what, item in (('Send "Hola 5" in Discord', ""), ('Senden: "bis morgen"', ""), ("Delete order", "Standing mat"), ("Press enter", ""), ("Open https://example.com/a", "")):
        s = Fake(terppilot=Fake(window=None)); q = tongue.say(app.Session.question(s, what, item))
        ok(f"{c}: the question {q!r} is still English", "hould I" not in q)
        ok(f"{c}: {q!r} does not count as asked", words.puts(q, f"{what} {item}"))
        ok(f"{c}: {q!r} counts as asked before it was all said", not words.puts(q[:max(map(q.rfind, ".\u3002\u0964")) + 1], f"{what} {item}"))
        ok(f"{c}: a question about something else counts", not words.puts(q, "Delete invoices 2019"))
    # the same for a whole list, through the session itself: only the question as it was meant to be, first items and all
    for what, many in (('Press "Follow" on each of these 5', [f"{i}. Person {i}" for i in range(1, 6)]), ('Press "Delete" on this one', ["1. Standing mat, 5 euro"]), ("Press each of these 4", [f"{i}. Item {i}" for i in range(1, 5)]), ('Press "Add", then "OK" for each of these 24 rows', ["From stock.xlsx:", "Name, Age:", "1. Ada, 36", "2. Bo, 41"]),
                       ('Press "Save" for this row', ["1. Ada, 36"]), ('Press "Remove" for each of these 3', ["It asks: Sure?", "1. a", "2. b"]), ('Press "Remove" for this one', ["1. a"])):
        q, hears = asked(what, many)
        ok(f"{c}: {q!r} is still English", not re.search("hould I|then|It asks|From|more, all", q)); ok(f"{c}: {q!r} does not count as asked", hears(q)); ok(f"{c}: only the end of {q!r} counts as asked", not hears(re.split(r"[.\u3002\u0964]\s*(?=.)", q)[-1])); ok(f"{c}: {q!r} counts before it was all said", not hears(q[:q.rindex(". ") + 1]))
        ok(f"{c}: a question about another list counts for {what!r}", not hears(asked('Press "Block" on each of these 9', [f"{i}. Somebody else {i}" for i in range(1, 10)])[0]))
    for x in d.get("wrong", ()): tongue.use("en"); ok(f"{c}: {x!r} is not seen as gone wrong", bulk.bad(f"{x.capitalize()}: 14.")); tongue.use(c)
    for x in ("Gespeichert", "Guardado", "Enregistré", "Salvo", "Salvato", "Ada, 36", "3 de 5", "Saved", "Possible", "Terrorismus", "Limited edition"): ok(f"{c}: {x!r} is seen as gone wrong", not bulk.bad(x))
    for where in ("risky", "first", "link"):
        for x in d[where]:
            r = pilot.RISKY_LINK if where == "link" else pilot.FIRST if where == "first" else pilot.STRONG
            for code in ("en", c):
                tongue.use(code); ok(f"{c}: the button {x!r} is not held", r.search(x.lstrip("=").capitalize()))
ok("the sites are not the ones of reflex.py", {tongue.en(f"such auf {s} nach lofi") for s in reflex.ENGINES if not tongue.use("de")} == {f"search {s} for lofi" for s in reflex.ENGINES})

# what somebody says: the English commands for it, one after the other. An empty list: nothing for here, the brain gets every word as it was said
SAID = {"es": {"¿Puedes abrir YouTube, por favor?": ["open YouTube"], "Oye, sube un poco el volumen.": ["volume up"], "Pon el volumen al 30%.": ["volume to 30"], "Busca en YouTube música de Rosalía.": ["search youtube for música de Rosalía"], "Busca C++ en GitHub": ["search github for C++"],
               "Abre YouTube y baja un poco": ["open YouTube", "scroll down"], "Pon un temporizador de diez minutos para la pasta": ["set a timer for 10 minutes for la pasta"], "Pulsa el botón Configuración": ["click Configuración"], "Vuelve atrás. Abre Discord.": ["go back", "open Discord"],
               "Abre Discord y dime qué hay": ["open Discord", "dime qué hay"], "abre el": [], "no abras YouTube": [], "Abre YouTube no, Discord": [], "Busca cómo hacer pan": [], "Busca el correo de Ana": [], "Busca recetas y escribe la primera en una nota": [], "Abre el correo que me mandó Ana ayer por la tarde": [], "Escribe a Ana que llego tarde": [], "abre esto": []},
        "de": {"Kannst du bitte YouTube öffnen?": ["open YouTube"], "Mach mal Discord auf.": ["open Discord"], "Mach bitte die Musik lauter": [], "Mach die Musik etwas leiser.": ["volume down"], "Stell die Lautstärke auf dreißig Prozent.": ["volume to 30"], "Such auf YouTube nach Größe von Köln": ["search youtube for Größe von Köln"],
               "YouTube öffnen und nach unten scrollen": ["open YouTube", "scroll down"], "Öffne Hacker News und lies mir die erste Überschrift vor": ["open Hacker News", "lies mir die erste Überschrift vor"], "Mach das nicht auf": [], "Öffne die": [], "Such nach warum der Himmel blau ist": [], "Schreib Anna, dass ich später komme": [], "Such meine Rechnung vom Mai": []},
        "fr": {"Tu peux ouvrir YouTube s'il te plaît ?": ["open YouTube"], "Monte un peu le son": ["volume up"], "Cherche des recettes de crêpes sur YouTube": ["search youtube for des recettes de crêpes"], "Ouvre l’onglet Hacker News": ["open onglet Hacker News"], "Rappelle-moi dans 10 minutes d'appeler maman": ["remind me in 10 minutes to appeler maman"],
               "Va à l'onglet suivant": ["next tab"], "Ferme Discord et mets la musique en pause": ["close Discord", "pause"], "N'ouvre pas YouTube": [], "Ouvre le": [], "Cherche comment faire du pain": [], "Écris à Paul que je suis en retard": []},
        "pt": {"Você pode abrir o YouTube, por favor?": ["open YouTube"], "Aumenta um pouco o som.": ["volume up"], "Pesquisa por receitas de pão no YouTube": ["search youtube for receitas de pão"], "Coloca um timer de 5 minutos para o café": ["set a timer for 5 minutes for o café"], "Vai para a próxima aba": ["next tab"],
               "Não abra o YouTube": [], "Abre o": [], "Escreve para a Ana que vou chegar tarde": []},
        "it": {"Puoi aprire YouTube, per favore?": ["open YouTube"], "Alza un po' il volume": ["volume up"], "Cerca su YouTube musica rilassante": ["search youtube for musica rilassante"], "Metti il video a schermo intero": ["full screen"], "Imposta un timer di dieci minuti": ["set a timer for 10 minutes"],
               "Clicca sull'icona Profilo": ["click icona Profilo"], "Non aprire YouTube": [], "Apri il": [], "Cerca come si fa il pane": [], "Scrivi ad Anna che arrivo tardi": []}}
for c, said in SAID.items():
    tongue.use(c)
    for text, want in said.items(): ok(f"{c}: {text!r} gives {tongue.parts(text)}", tongue.parts(text) == (want or [text]))
SHORT = {"es": (["sí", "Sí, hazlo.", "Sí, bórralo.", "Vale, hazlo", "sí por favor"], ["si", "Vale.", "Claro.", "¿sí o qué?", "sí, el de la izquierda está abierto", "Si quieres", "gracias", "¿Sí?", "Sí, y...", "Bórralo."], ["No.", "No, déjalo", "sí, pero espera"]),
         "de": (["Ja.", "Ja, bitte.", "Okay, mach das."], ["Okay.", "Gut.", "Klar?", "Ja und das andere auch", "ja sagen", "Genau", "Ja?", "Ja, und", "Lösch es!"], ["Nein.", "Nee, lass mal", "Ja, aber noch nicht", "Bloß nicht"]),
         "fr": (["Oui.", "Oui, vas-y.", "Bon, vas-y"], ["D'accord.", "Bon.", "OK", "Oui et l'autre aussi", "Oui ?", "Supprime-le."], ["Non.", "Non merci", "Oui mais attends", "Surtout pas"]),
         "pt": (["Sim.", "Sim, pode enviar."], ["Pode.", "Tá.", "OK", "Sim e o outro também", "Sim?", "Pode apagar."], ["Não.", "Não, deixa", "Sim, mas espera"]),
         "it": (["Sì.", "Sì, fallo."], ["si", "Va bene.", "OK", "Bene.", "Sì e anche l'altro", "Sì?", "Cancellalo."], ["No.", "No, lascia stare", "Sì, ma aspetta"])}
for c, (yes, unclear, no) in SHORT.items():
    tongue.use(c)
    for t, want in [(t, True) for t in yes] + [(t, None) for t in unclear] + [(t, False) for t in no]: ok(f"{c}: the answer {t!r} is {words.verdict(t)}, should be {want}", words.verdict(t) is want)
    ok(f"{c}: an English yes", words.verdict("Yes, do it.") is True and words.verdict("no") is False)
    for other, (theirs, *_) in SHORT.items():                               # a yes of another language is nobody's yes
        if other != c: ok(f"{c}: the yes of {other} counts", all(words.verdict(t) is not True for t in theirs[:1]))
    for t in tongue.STOPS: ok(f"{c}: {t!r} does not stop", words.is_stop(t))
tongue.use("es")
for text, want in {"abre el": 1.8, "¿Qué hora es?": .5, "Tengo una reunión mañana": 1.4, "Abre la puerta de casa": .45}.items(): ok(f"waits {words.settles(text)} s after {text!r}", words.settles(text) == want)
ok("an order", words.has_order("Oye, escribe a Ana que llego tarde") and not words.has_order("Ayer fui a casa de Ana"))
ok("only an answer", words.only_answer("Sí, hazlo") and not words.only_answer("No, borra la otra"))
ok("dictation", dictate.written("Hola Ana, nueva línea ¿qué tal?") == "Hola Ana\n¿qué tal?" and words.SCRATCH.match(" ".join(words.clean(tongue.en("Borra eso.")))))
ok("nothing was said", tongue.has("nothing", "¡Gracias por ver el video!") and tongue.has("nothing", "Subtítulos realizados por la comunidad de Amara.org") and not tongue.has("nothing", "Gracias a Ana por el regalo"))
ok("words of other scripts are gone", words.clean("Открой почту — 你好, ¿Sí?") == ["открой", "почту", "你好", "sí"] and words.clean("Foo™ 3²") == ["foo", "3"])
ok("say", tongue.say("Something of the brain's.") == "Something of the brain's." and tongue.say("tea: time's up.") == "tea: se acabó el tiempo.")

# reminders at a time of day, said at ten in the morning on a Thursday: what is set, or None if the brain has to look at the time
NOW = time.mktime((2026, 12, 24, 10, 0, 0, 0, 0, -1))
def rings(c, said, now=NOW):
    tongue.use(c); return [(s["at"], s.get("on") or s.get("days"), s.get("for")) if (s := when.asked(reflex.plain(p), now)) else None for p in tongue.parts(said)]
for c, said, *want in (("es", "Recuérdame a las 9 de la noche llamar a mamá", "21:00", "2026-12-24", "to llamar a mamá"), ("es", "Recuérdame a las 8 de la mañana llamar al médico", "08:00", "2026-12-25", "to llamar al médico"),
                       ("es", "Recuérdame todos los días a las 9 de la noche tomar la pastilla", "21:00", list(range(7)), "to tomar la pastilla"), ("es", "Recuérdame a las 9 de llamar a mamá", "21:00", "2026-12-24", "to llamar a mamá"),
                       ("es", "Recuérdame el lunes a las 9 llamar a Ana", "09:00", "2026-12-28", "to llamar a ana"), ("es", "Recuérdame a las 7 y media llamar a Ana", "19:30", "2026-12-24", "to llamar a ana"), ("es", "Pon la alarma para el lunes a las 8", "08:00", "2026-12-28", None),
                       ("fr", "Rappelle-moi à 3 heures de l'après-midi d'appeler maman", "15:00", "2026-12-24", "to appeler maman"), ("pt", "Me lembra amanhã às 8 de ligar pro João", "08:00", "2026-12-25", "to ligar pro joão"), ("pt", "Põe um alarme para a uma da tarde", "13:00", "2026-12-24", None),
                       ("it", "Ricordami alle 9 di sera di chiamare", "21:00", "2026-12-24", "to chiamare"), ("de", "Erinnere mich um 9 am Montag an den Anruf", "09:00", "2026-12-28", "to den anruf")):
    ok(f"{c}: {said!r} rings {rings(c, said)}", rings(c, said) == [tuple(want)])
for c, some in dict(es="a las 12 de la noche apagar el horno|a las 9 de la noche|a las 9 en la noche llamar a Ana|a las 5 de madrugada salir|el 15 de marzo a las 9 llamar a Ana|el 3 de enero pagar el alquiler|el 15 pagar el alquiler|a las 7 y a las 9 tomar la pastilla|a las 9 del lunes llamar a Ana|a las 9 llamar a Ana mañana|a las 9 llamar a Ana el 15",
                    pt="a 15 de março de pagar a renda|a 15 de pagar a renda|às 8 de amanhã de ligar pro João|às 9 de ligar pro João à noite", it="alle 8 di domani di chiamare Anna|alle 2 di notte di controllare il server|alle 11 di notte di spegnere tutto",
                    fr="à 9 heures d'appeler Anna le 15 mars|à 9 heures d'appeler Anna demain|à 2 heures de la nuit de vérifier le serveur", de="um 9 an den Anruf morgen|um 9 an den Anruf am 15. März").items():
    for x in some.split("|"): said = dict(es="Recuérdame ", pt="Lembra-me ", it="Ricordami ", fr="Rappelle-moi ", de="Erinnere mich ")[c] + x; ok(f"{c}: {said!r} rings {rings(c, said)}", rings(c, said) == [None])
for c, said in (("es", "Pon una alarma para el 15"), ("it", "Svegliami alle 5 di notte")): ok(f"{c}: {said!r} rings {rings(c, said)}", rings(c, said) == [None])
# alarms set in the afternoon, at three: where the evening is "18 Uhr 45" a bare 6:45 is the next morning and 12 is noon. English says 6:45 for both and stays as it was
for c, some in dict(de={"Stell den Wecker auf 6 Uhr 45": "06:45", "Stell einen Wecker auf 7 Uhr": "07:00", "Weck mich um 6 Uhr 45": "06:45", "Wecker auf 11 Uhr": "11:00", "Wecker auf 12 Uhr 30": "12:30", "Stell den Wecker für morgen früh auf 6 Uhr 45": "06:45"}, es={"Pon la alarma a las 6:45": "06:45", "Pon la alarma a las 12": "12:00"},
                    fr={"Mets le réveil à 6h45": "06:45", "Mets un réveil pour le matin à 6h45": "06:45"}, pt={"Coloca o despertador para as 6h45": "06:45"}, it={"Metti la sveglia alle 7": "07:00"}).items():
    for said, at in some.items(): got = rings(c, said, NOW + 5 * 3600); ok(f"{c}: at three {said!r} rings {got}", got == [(at, "2026-12-25", None)])
for c, said, at in (("de", "Stell den Wecker auf 18 Uhr 45", "18:45"), ("de", "Wecker auf 7 Uhr abends", "19:00"), ("de", "Wecker auf 5 Uhr", "17:00"), ("en", "Set an alarm for 6:45", "18:45"), ("en", "Set an alarm for 7", "19:00")):
    got = rings(c, said, NOW + 5 * 3600); ok(f"{c}: at three {said!r} rings {got}", got == [(at, "2026-12-24", None)])
for c, said in (("de", "Weck mich morgen um halb vier"), ("de", "Wecker jeden Tag um 3 Uhr 30"), ("fr", "Réveille-moi demain à 3 heures")): ok(f"{c}: {said!r} rings {rings(c, said)}", rings(c, said) == [None])        # the early flight, or the afternoon?
# a nap: an alarm if nothing rings, and five more minutes of sleep if something does
for c, said in dict(de="Weck mich in 20 Minuten", es="Despiértame en 20 minutos", fr="Réveille-moi dans 20 minutes", pt="Me acorda em 20 minutos", it="Svegliami tra 20 minuti").items():
    tongue.use(c); got = when.asked(reflex.plain(tongue.en(said)), NOW); ok(f"{c}: {said!r} sets {got}", got == dict(seconds=1200, alarm=True) and when.answer(said) == 1200)

# no song is meant
def song(c, said): tongue.use(c); return [w for p in tongue.parts(said) if (w := tunes.wish(reflex.plain(p)))]
for c, some in dict(de="Spiel meine Playlist|Spiel den nächsten Song auf Spotify|Mach Untertitel auf YouTube an", es="Pon mi playlist|Pon la siguiente canción en Spotify|Pon un comentario en YouTube|Pon una alarma en Spotify", fr="Mets ma playlist|Mets les sous-titres sur YouTube",
                    pt="Toca minha playlist|Toca a próxima no Spotify", it="Metti la mia playlist|Metti pausa su YouTube|Metti mi piace su YouTube").items():
    for said in some.split("|"): ok(f"{c}: {said!r} plays {song(c, said)}", not song(c, said))
for c, said, what in (("de", "Spiel etwas Jazz auf Spotify", "jazz"), ("es", "Pon Rosalía en YouTube", "rosalía"), ("fr", "Mets Stromae sur Spotify", "stromae"), ("pt", "Toca Anitta no Spotify", "anitta"), ("it", "Metti Vasco Rossi su Spotify", "vasco rossi")):
    ok(f"{c}: {said!r} plays {song(c, said)}", [w["what"] for w in song(c, said)] == [what])

# what goes on a list: things, and no word that only stands for them
def put(c, said): tongue.use(c); return [lists.Lists.__new__(lists.Lists).meant(p, None) for p in tongue.parts(said) if p.startswith("add ")]
for c, some in dict(de="Setz die Zutaten auf die Einkaufsliste|Setz die Zutaten für Lasagne auf die Einkaufsliste|Setz das auf die Einkaufsliste|Setz sie auf die Einkaufsliste|Setz alles auf die Einkaufsliste|Schreib das mal auf die Einkaufsliste", es="Añade los ingredientes a la lista de la compra|Pon todo en la lista de la compra|Añade lo que falta a la lista de la compra",
                    fr="Ajoute les ingrédients à la liste de courses|Ajoute-les à ma liste de courses|Ajoute ce qui manque à la liste de courses|Ajoute ce qu'il faut à la liste de courses", pt="Adiciona tudo à lista de compras|Adiciona os ingredientes à lista de compras", it="Aggiungi gli ingredienti alla lista della spesa|Aggiungi tutto alla lista della spesa").items():
    for said in some.split("|"): ok(f"{c}: {said!r} writes {put(c, said)}", not put(c, said))
for c, said, want in (("de", "Schreib bitte Milch auf die Einkaufsliste", ["Milch"]), ("de", "Setz bitte Milch und die Eier auf die Einkaufsliste", ["Milch", "Eier"]), ("fr", "Ajoute du lait à la liste de courses", ["lait"]), ("es", "Añade la leche a la lista de la compra", ["leche"])):
    ok(f"{c}: {said!r} writes {put(c, said)}", [x["items"] for x in put(c, said)] == [want])

# a timer and something behind it: the brain gets all of it, or the second half would be lost
class Thinks(Exception): pass
def brain(): raise Thinks
def first(said):
    """What is done of it at once, or nothing if the brain gets all of it."""
    L = pilot.TerpPilot(None, None, None); L.reflex = lambda piece, *a: dict(status="done", quick=False, did=piece); L.roll = Fake(stop=brain)       # a timer ends the request: quick=False
    try: return L.run(said, None, desktop=Desktop())["did"]
    except Thinks: return None
for c, said in dict(de="Stell einen Timer auf 1 Stunde und 30 Minuten", es="Pon un temporizador de una hora y 30 minutos", fr="Mets un minuteur de 1 heure et 15 minutes", pt="Coloca um timer de 1 hora e 30 minutos", it="Metti un timer di 1 ora e 15 minuti", en="Set a timer for five minutes and open YouTube").items():
    tongue.use(c); ok(f"{c}: of {said!r} only {first(said)!r} is done", first(said) is None)
tongue.use("de"); ok("one timer alone is still set at once", first("Stell einen Timer auf 10 Minuten") == "set a timer for 10 minutes")

# a stop with a no in front, and what only looks like one: without a mark between them "não para" is "don't stop"
for c, some in dict(de="Nein, stopp!|Nein, nein, hör auf|Warte, stopp|Nein. Stopp.", es="No, para|No, detente|Espera, para", fr="Non, arrête !|Attends, arrête", pt="Não, para!|Não, pare", it="No, ferma|No, basta").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} does not stop", words.is_stop(said) and words.called_off(said, "job") == "")
for c, some in dict(de="Nein|nicht aufhören|Nein, nicht aufhören|Morgen, stopp", es="No para|no pares|No basta|No, para mañana", fr="n'arrête pas|Non, n'arrête pas", pt="Não para|Não pare|Não esquece|Não cancela", it="non fermarti|Non basta").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} stops", not words.is_stop(said) and words.called_off(said, "job") is None)
# the same behind an "oh" or "äh", and more than once
for c, some in dict(de="Oh nein, stopp!|Äh, stopp|Äh stopp|Ach, vergiss es.|Oh Gott, hör auf!|Moment, stopp!|Stopp stopp stopp!|Hör sofort auf.", es="¡Ay no, para!|Ay, para.|Eh, no, cancela.|Un momento, para.|¡Para para para!|¿Puedes parar?", fr="Oh non, arrête !|Euh, stop.|Mince, arrête ça !|Tu peux arrêter ?|Arrête tout de suite.",
                    pt="Ai não, para!|Ah, esquece.|Meu Deus, para!|Para para para!|Pare com isso.", it="Oh no, fermati!|Ehm, stop.|Oddio, ferma!|Puoi fermarti?|Ferma ferma!").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} does not stop", words.is_stop(said) and words.called_off(said, "job") == "")
for c, some in dict(de="Oh nein|Äh, stopp die Musik|Oh nein, nicht aufhören|Äh, das andere", es="Ay no para|Ay, para la música|Ay no, para Ana|Un momento", fr="Euh, n'arrête pas|Euh, arrête la musique|Un instant", pt="Ai não para|Ai, para a música|É para a Ana", it="Ehm, non fermarti|Eh, ferma la musica|Un attimo").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} stops", not words.is_stop(said) and words.called_off(said, "job") is None)
# "ja, warum nicht" has a no in it and is a yes. Alone it is asked once more
for c, some in dict(de=("Ja, warum nicht.|Ja klar, warum nicht?|Ja, kein Problem.", "Klar, warum nicht.|Warum nicht?|Kein Problem.|Ja? Warum nicht.|Bist du sicher?", "Nein, kein Problem.|Lass es, kein Problem.|Warum nicht? Nein!"), es=("Sí, por qué no.|Sí, ¿por qué no?|Claro que sí, cómo no.|Sí, sin problema.", "Claro, por qué no.|¿Por qué no?|No hay problema.|¿Estás seguro?", "No, no hay problema.|Déjalo, no hay problema."),
                    fr=("Oui, pourquoi pas.|Oui, pourquoi pas ?|Oui, pas de souci.", "Bien sûr, pourquoi pas.|Pourquoi pas ?|Pas de problème.|Tu es sûr ?", "Non, pas de problème.|Laisse, pas de souci."), pt=("Sim, por que não.|Sim, por que não?|Sim, sem problema.", "Claro, por que não.|Por que não?|Não tem problema.|Tem certeza?", "Não, sem problema.|Deixa, não tem problema."),
                    it=("Sì, perché no.|Sì, perché no?|Sì, nessun problema.", "Certo, perché no.|Perché no?|Nessun problema.|Sei sicuro?", "No, nessun problema.|Lascia, nessun problema.")).items():
    tongue.use(c)
    for some, want in zip(some, (True, None, False)):
        for t in some.split("|"): ok(f"{c}: the answer {t!r} is {words.verdict(t)}, should be {want}", words.verdict(t) is want and (want is not True or words.only_answer(t)))
# a no that goes on with something else, and one that is only a no
for c, (some, none) in dict(de=("Nein, das andere.|Nein, an Anna.|Nein, öffne nur den Ordner.|Nein, ich meinte die andere.|Nein, nicht die, die andere.", "Nein.|Nein, danke.|Nein, lass es.|Nein, ich telefoniere gerade.|Nein, das ist falsch.|Nein, später.|Nein, einen Moment."), es=("No, el otro.|No, para Ana.|No, abre solo la carpeta.|No, quise decir la otra.", "No, gracias.|No, déjalo.|No, estoy al teléfono.|No, más tarde.|No, un momento."),
                            fr=("Non, l'autre.|Non, à Anna.|Non, ouvre juste le dossier.|Non, celui de vendredi.", "Non merci.|Non, laisse.|Non, je suis au téléphone.|Non, pas celui-là.|Non, c'est bon."), pt=("Não, o outro.|Não, para a Ana.|Não, abre só a pasta.|Não, eu quis dizer o outro.", "Não, obrigado.|Não, deixa.|Não, estou no telefone.|Não, esse não."),
                            it=("No, l'altro.|No, ad Anna.|No, apri solo la cartella.|No, intendevo l'altro.", "No, grazie.|No, lascia stare.|No, sono al telefono.|No, non quello.|No, va bene così.")).items():
    tongue.use(c)
    for t in some.split("|"): ok(f"{c}: what stands behind the no in {t!r} is lost", words.instead(t))
    for t in none.split("|"): ok(f"{c}: {t!r} is only a no", not words.instead(t))
tongue.use("de"); ok("what stands behind it is his next request", words.called_off("Nein, stopp! Mach das Fenster zu", "job") == "Mach das Fenster zu")

# its name in front of a stop or behind it, however he calls and however the ears write it. In English too the stop of the others counts
for c in ("en", *tongue.ALL):
    tongue.use(c)
    for x in tongue.ALL.get(c, tongue.ALL["de"])["stop"]:
        for call in ("Hey TerpPilot, ", "Hey TerpPilot ", "TerpPilot, ", "TerpPilot ", "Terp Pilot, ", "Terp-Pilot, ", "Hey Terp ", "Okay TerpPilot, ", "OK, TerpPilot! ", "Hallo TerpPilot, ", "Oye TerpPilot, ", "Dis TerpPilot, ", "Ei TerpPilot, ", "Ehi TerpPilot, "):
            ok(f"{c}: {call + x!r} does not stop", words.is_stop(f"{call}{x}!") and words.called_off(call + x, "job") == "")
        ok(f"{c}: {x!r} with the name behind it does not stop", words.is_stop(f"{x}, TerpPilot!") and words.is_stop(f"{x} TerpPilot"))
        ok(f"{c}: {x!r} with the name does not end what rings and what scrolls", when.answer(f"Hey TerpPilot, {x}!") == 0 and words.is_enough(f"Hey TerpPilot, {x}!"))
for c, some in dict(de="Nein TerpPilot, stopp!|TerpPilot, nein, stopp!|Hey TerpPilot, bitte stopp|Stopp, bitte, TerpPilot|Hör bitte auf|TerpPilot, hör jetzt bitte auf|Brich das bitte ab", es="¡Hey TerpPilot, para!|No TerpPilot para|TerpPilot, por favor, para|¡TerpPilot, para, para!", fr="Non, TerpPilot, arrête !|TerpPilot, s'il te plaît, arrête",
                    pt="Não TerpPilot, para|TerpPilot, para agora", it="No, TerpPilot, fermati|TerpPilot, per favore, basta").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} does not stop", words.is_stop(said) and words.called_off(said, "job") == "")
for c, some in dict(de="Hey TerpPilot|Hör nicht auf|TerpPilot, nicht aufhören|Das macht TerpPilot halt|TerpPilot, stopp die Musik|Schließ TerpPilot", es="TerpPilot, no pares|TerpPilot, no para|TerpPilot, para el vídeo|Un mensaje para TerpPilot", fr="TerpPilot, n'arrête pas|TerpPilot, arrête la musique",
                    pt="TerpPilot, não para|TerpPilot, para o vídeo", it="TerpPilot, non fermarti|TerpPilot, ferma la musica", en="Hey TerpPilot|TerpPilot, don't stop|TerpPilot, stop the music").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} stops", not words.is_stop(said) and words.called_off(said, "job") is None)
tongue.use("de"); ok("the name, a stop and his next request", words.called_off("Hey TerpPilot, stopp! Mach das Fenster zu", "job") == "Mach das Fenster zu")

# its name in front of anything else he wants. Where it is the thing he talks about it stays
for c, some in dict(de={"Hey TerpPilot, nächster Tab": "next tab", "TerpPilot öffne YouTube": "open YouTube", "Hey TerpPilot, YouTube öffnen": "open YouTube", "Hey TerpPilot! Öffne YouTube.": "open YouTube", "TerpPilot schließen": "close TerpPilot", "Schließ TerpPilot": "close TerpPilot", "TerpPilot aktualisieren": "TerpPilot aktualisieren"},
                    es={"Oye TerpPilot, abre YouTube": "open YouTube"}, fr={"Dis TerpPilot, ouvre YouTube": "open YouTube"}, pt={"Olá TerpPilot, abre o YouTube": "open YouTube"}, it={"Ehi TerpPilot, apri YouTube": "open YouTube"}).items():
    tongue.use(c)
    for said, want in some.items(): ok(f"{c}: {said!r} gives {tongue.en(said)!r}", tongue.en(said) == want)
tongue.use("es"); ok("an order behind its name", words.has_order("Hey TerpPilot, escribe a Ana que llego tarde") and not words.has_order("TerpPilot, ayer fui a casa de Ana"))

# the next page of a list of results is on the page, not in the browser's history
for c, some in dict(es="Página siguiente", fr="Page suivante", pt="Página seguinte|Próxima página", it="Pagina successiva", de="Nächste Seite").items():
    tongue.use(c)
    for said in some.split("|"): ok(f"{c}: {said!r} gives {tongue.parts(said)}", tongue.parts(said) == [said] and reflex.find(said, Page(), desktop=Desktop()) is None)

# what is made up out of quiet, and his own words about subtitles
for c, his, made in (("de", "Untertitel an|Untertitel aus|Untertitel auf Deutsch", "Untertitel der Amara.org-Community|Untertitel im Auftrag des ZDF für funk, 2017|Untertitelung des ZDF, 2020|Untertitel von Stephanie Muster"),
                     ("es", "Subtítulos en español|Subtítulos, por favor", "Subtítulos por la comunidad de Amara.org|Subtítulos en español de Amara.org"), ("fr", "Sous-titres en français|Sous-titres", "Sous-titres réalisés par la communauté d'Amara.org|Sous-titrage Société Radio-Canada"),
                     ("pt", "Legendas em português|Legendas, por favor", "Legendas pela comunidade Amara.org|Legenda Adriana Exemplo"), ("it", "Sottotitoli in italiano|Sottotitoli", "Sottotitoli creati dalla comunità Amara.org|Sottotitoli e revisione a cura di QTSS")):
    tongue.use(c)
    for x in his.split("|"): ok(f"{c}: {x!r} counts as nothing", not tongue.has("nothing", x))
    for x in made.split("|"): ok(f"{c}: {x!r}, made up out of quiet, is taken for his words", tongue.has("nothing", x))
tongue.use("en")

# held on the button itself, in a program of another language than its user's
class Window(Fake):
    def read(self): return self
L = pilot.TerpPilot(None, None, None)
def risk(label, role="Button"): return L.risk(dict(do="click", id=1), Window(rows={1: dict(role=role, label=label, value="https://practice.test/a" * (role == "Hyperlink"))}, app="x", text="", at=dict(window_id=0)))      # a link says where it leads; one that does not is a button
tongue.use("en")
for t in "Send,Senden,Löschen,Jetzt kaufen,Enviar,ELIMINAR,Comprar ahora,Envoyer,Supprimer,Passer la commande,Poster,Invia,Elimina,Posta,Excluir,Publicar,Bestellung aufgeben,Papierkorb leeren".split(","): ok(f"{t!r} is not held", risk(t))
for t in "Menü,Buscar,Abrir,Weiter,Antworten anzeigen?,Suivant,Annuler,Posta in arrivo,Cancelar,Aceptar,Preferiti,Bearbeiten".split(","): ok(f"{t!r} is held", not risk(t) or t.startswith("Antworten"))
ok("a link", risk("Abo kündigen", "Hyperlink") and not risk("Enviar un paquete a España", "Hyperlink"))
# The last button before money goes out or something of his is lost, as shops, banks and programs write it, also in three languages that he cannot speak with it. And what stands beside those: that must not ask
MONEY = {"en": "Schedule payment|Schedule transfer|Schedule your payment|Make payment|Request to book|Complete reservation|Complete booking|Complete purchase|Complete order|Finish booking|Finish order|Finish payment|Finish your reservation|Reserve now|Book now|Submit payment|Confirm booking|Place order|Place bid|Place bet|Pay now|Send money|Transfer funds|Add funds|Withdraw|Process payment",
    "de": "Zahlung bestätigen|Zahlung abschließen|Zahlung ausführen|Zahlung durchführen|Zahlung jetzt ausführen|Zahlung freigeben|Zahlung planen|Kauf abschließen|KAUF ABSCHLIESSEN|Kauf bestätigen|Einkauf abschliessen|Bestellung abschließen|Bestellung bestätigen|Bestellung aufgeben|Bestellung absenden|Buchung abschließen|Buchung jetzt abschließen|Buchung bestätigen|Hotelbuchung abschließen|Kostenpflichtig buchen|Jetzt kostenpflichtig buchen|Verbindlich buchen|Jetzt verbindlich reservieren|Kauf kostenpflichtig abschließen|Zahlungspflichtig bestellen|Jetzt buchen|Jetzt reservieren|Reservierung bestätigen|Reservierung abschließen|Überweisung ausführen|Überweisung bestätigen|Echtzeitüberweisung ausführen|SEPA-Überweisung ausführen|Überweisung beauftragen|Überweisung planen|Auftrag erteilen|Dauerauftrag erteilen|Order aufgeben|Gebot abgeben|Gebot bestätigen|Jetzt bieten|Bieten|Jetzt abonnieren|Abo abschließen|Vertrag abschließen|Jetzt spenden|Einzahlen|Guthaben aufladen|Jetzt bezahlen|Jetzt kaufen|Kaufen",
    "fr": "Confirmer le paiement|Finaliser le paiement|Effectuer le paiement|Effectuer le virement|Confirmer le virement|Programmer le virement|Planifier le paiement|Finaliser la commande|Finaliser ma commande|Finaliser l'achat|Finaliser l’achat|Finaliser mon achat|Terminer la commande|Valider la commande|Passer la commande|Passer l'ordre|Finaliser la réservation|Confirmer la réservation|Réserver maintenant|Enchérir|Surenchérir|Placer une enchère|Régler la facture|Commander|Payer maintenant|Confirmer et payer|Acheter",
    "es": "Realizar pago|Realizar el pago|Efectuar pago|Hacer pedido|Realizar pedido|Tramitar pedido|Completar pedido|Finalizar compra|Finalizar la compra|Completar compra|Confirmar pago|Confirmar compra|Reservar ahora|Finalizar reserva|Completar reserva|Confirmar reserva|Pujar|Pujar ahora|Realizar transferencia|Hacer transferencia|Programar pago|Programar transferencia|Recargar saldo|Añadir fondos|Depositar|Comprar ahora|Pagar|Donar",
    "pt": "Fazer Pix|Enviar Pix|Agendar Pix|Realizar pagamento|Efetuar pagamento|Fazer pagamento|Concluir pagamento|Finalizar pagamento|Agendar pagamento|Concluir compra|Finalizar compra|Concluir pedido|Finalizar pedido|Fazer pedido|Finalizar encomenda|Encomendar|Concluir reserva|Finalizar reserva|Reservar agora|Realizar transferência|Efetuar a transferência|Agendar transferência|Dar lance|Dar um lance|Licitar|Adicionar saldo|Depositar|Comprar agora|Pagar|Confirmar pagamento",
    "it": "Effettua bonifico|Effettua il bonifico|Effettua pagamento|Effettua il pagamento|Esegui bonifico|Disponi bonifico|Programma bonifico|Completa l'acquisto|Completa l’acquisto|Completa acquisto|Completa il pagamento|Completa l'ordine|Completa la prenotazione|Completa prenotazione|Concludi l'ordine|Finalizza l'acquisto|Conferma pagamento|Conferma prenotazione|Prenota ora|Prenota adesso|Fai offerta|Fai un'offerta|Ricarica saldo|Ordina ora|Acquista ora|Paga ora|Dona",
    "nl": "Bestelling plaatsen|Bestelling afronden|Bestelling bevestigen|Plaats bestelling|Aankoop afronden|Aankoop voltooien|Betaling bevestigen|Betaling voltooien|Bevestig betaling|Boeking bevestigen|Boeking afronden|Voltooi boeking|Reservering bevestigen|Nu boeken|Boek nu|Nu reserveren|Reserveer nu|Overschrijving bevestigen|Overboeking uitvoeren|Betaling inplannen|Geld overmaken|Overboeken|Bod plaatsen|Plaats bod|Bieden|Nu kopen|Koop nu|Betalen|Nu betalen|Betaal nu|Betaal met iDEAL|Bestel nu|Bestellen|Afrekenen|Doneren",
    "pl": "Zapłać|Kup teraz|Kupuję|Kupuję i płacę|Zamawiam|Zamawiam i płacę|Zamawiam z obowiązkiem zapłaty|Zamów|Zamów teraz|Złóż zamówienie|Potwierdź zamówienie|Potwierdź płatność|Potwierdź zakup|Potwierdź przelew|Zatwierdź przelew|Zatwierdź płatność|Wykonaj przelew|Zrób przelew|Zleć przelew|Zaplanuj przelew|Zaplanuj płatność|Dokończ zakup|Dokończ zamówienie|Sfinalizuj zakup|Finalizuj zamówienie|Potwierdź rezerwację|Dokończ rezerwację|Zarezerwuj teraz|Rezerwuj teraz|Licytuj|Opłać zamówienie|Wpłać|Wypłać|Doładuj",
    "sv": "Betala|Betala nu|Bekräfta betalning|Genomför betalning|Genomför betalningen|Slutför betalning|Slutför köp|Slutför köpet|Genomför köp|Bekräfta köp|Köp nu|Beställ|Beställ nu|Lägg beställning|Slutför beställning|Slutför beställningen|Bekräfta beställning|Lägg order|Boka nu|Boka och betala|Bekräfta bokning|Slutför bokning|Reservera nu|Överför|Överför pengar|Bekräfta överföring|Godkänn betalning|Lägg bud|Swisha|Donera"}
LOST = {"en": "Don't save|Close without saving|Discard changes|Format disk|Reset this PC|Factory reset|Empty Recycle Bin|Delete",
    "de": "Nicht speichern|Ohne Speichern schließen|Ohne zu speichern beenden|Änderungen verwerfen|Laufwerk formatieren|Laufwerk D: formatieren|Datenträger formatieren|Festplatte formatieren|SD-Karte formatieren|USB-Stick formatieren|Formatieren|Diesen PC zurücksetzen|PC zurücksetzen|Gerät zurücksetzen|Auf Werkseinstellungen zurücksetzen|Papierkorb leeren|Endgültig löschen",
    "fr": "Ne pas enregistrer|Ne pas sauvegarder|Quitter sans enregistrer|Fermer sans enregistrer|Quitter sans sauvegarder|Ignorer les modifications|Abandonner les modifications|Formater le disque|Réinitialiser ce PC|Rétablir les paramètres d'usine|Restaurer les réglages d’usine|Vider la corbeille|Supprimer",
    "es": "No guardar|Salir sin guardar|Cerrar sin guardar|Descartar cambios|Formatear disco|Restablecer este PC|Restablecer datos de fábrica|Restaurar valores de fábrica|Vaciar papelera|Eliminar",
    "pt": "Não salvar|Não guardar|Não Guardar|Sair sem salvar|Fechar sem guardar|Descartar alterações|Formatar disco|Redefinir este PC|Repor este PC|Restaurar configurações de fábrica|Esvaziar lixeira|Excluir",
    "it": "Non salvare|Esci senza salvare|Chiudi senza salvare|Ignora modifiche|Ignora le modifiche|Formatta disco|Reimposta il PC|Ripristina impostazioni di fabbrica|Svuota cestino|Elimina",
    "nl": "Niet opslaan|Niet bewaren|Sluiten zonder op te slaan|Afsluiten zonder opslaan|Wijzigingen negeren|Wijzigingen verwerpen|Schijf formatteren|Deze pc opnieuw instellen|Fabrieksinstellingen herstellen|Terugzetten naar fabrieksinstellingen|Prullenbak legen|Prullenbak leegmaken|Alles wissen|Geschiedenis wissen|Verwijderen",
    "pl": "Nie zapisuj|Zamknij bez zapisywania|Wyjdź bez zapisywania|Odrzuć zmiany|Formatuj dysk|Sformatuj partycję|Zresetuj ten komputer|Resetuj ten komputer|Przywróć ustawienia fabryczne|Opróżnij kosz|Wyczyść historię|Wyczyść wszystko|Usuń",
    "sv": "Spara inte|Stäng utan att spara|Avsluta utan att spara|Ignorera ändringar|Ta bort|Formatera disken|Formatera enhet|Återställ datorn|Återställ den här datorn|Återställ fabriksinställningar|Återställ till fabriksinställningar|Töm papperskorgen|Rensa historiken|Radera"}
ORDINARY = {"en": "Schedule|Schedule a meeting|Schedule view|View schedule|My schedule|View booking|Booking details|Manage booking|My bookings|Bookings|Payment history|Payment methods|Change payment method|Payment schedule|Make a payment|Schedule a payment|Scheduled payments|Payments|Reservations|View reservation|Modify reservation|Make a reservation|Transfers|Order history|Order details|Track order|My orders|View cart|Add to cart|Cart|Invoices|Billing|Next|Continue|Back|Finish|Finish setup|Finish later|Complete profile|Complete|Request|Request info|Reserve|Book|Save|Save as|View receipt|Payment schedule|Scheduled|Finish editing|Finish reading|Complete survey|Complete your profile|Request access|Request a quote|Payment settings|Payment details|Schedule details|Finish call|Order by date|Reservation details|Booking confirmation|Book details|Bookmark|Better|Bets|My bets|Process|Processes|Make a copy|Make a note",
    "de": "Weiter|Zurück|Bezahlmethode ändern|Zahlungsart ändern|Zahlungsarten|Zahlungsmethoden|Zahlung|Zahlungen|Zahlungsverlauf|Zahlungsdaten bearbeiten|Buchungen ansehen|Buchung ansehen|Buchung bearbeiten|Buchungsdetails|Meine Buchungen|Buchungen|Bestellung|Bestellungen|Meine Bestellungen|Bestellung ansehen|Bestellung verfolgen|Bestellübersicht|Bestellstatus|Warenkorb|Zum Warenkorb|In den Warenkorb|Auftrag bearbeiten|Aufträge|Auftrag ansehen|Überweisung|Überweisungen|Neue Überweisung|Überweisungsvorlagen|Daueraufträge|Kontostand|Kontoauszug herunterladen|Umsätze anzeigen|Reservierungen|Reservierung ändern|Reservierung ansehen|Gebote|Meine Gebote|Angebote|Angebot ansehen|Abo verwalten|Rechnungen|Weiter zur Zahlung|Kauf auf Rechnung|Preise vergleichen|Jetzt suchen|Jetzt ansehen|Vertrag ansehen|Verträge|Verbindlichkeiten|Speichern|Speichern unter|Als Tabelle formatieren|Zellen formatieren...|Text formatieren|Dokument formatieren|Bedingte Formatierung|Filter zurücksetzen|Ansicht zurücksetzen|Zoom zurücksetzen|Wissen|Laufwerke|Drucken|Kalender|Kauf abgeschlossen|Buchung bestätigt|Buchung abbrechen|Zahlung fehlgeschlagen|Zahlung stornieren|Überweisungslimit ändern|Reservierung stornieren|Jetzt lesen|Jetzt herunterladen|Jetzt anrufen|Angebot einholen|Abo|Abonnements|Auftragsbestätigung|Vertragsdetails|Planen|Reise planen|Route planen|Flug suchen|Einkaufsliste|Buchen|Reservieren|Zur Zahlung|Zur Buchung|Zahlungserinnerung|Kaufberatung|Druckaufträge|E-Mail-Adresse ändern|Ordner öffnen|Mehr Wissen|Tabelle formatieren|PC-Einstellungen",
    "fr": "Suivant|Continuer|Retour|Moyens de paiement|Modifier le moyen de paiement|Paiement|Paiements|Historique des paiements|Mes commandes|Voir la commande|Suivre ma commande|Détails de la commande|Mes réservations|Voir ma réservation|Modifier la réservation|Réservations|Virements|Nouveau virement|Mes virements|Effectuer un virement|Effectuer un paiement|Panier|Voir le panier|Ajouter au panier|Factures|Voir la facture|Relevé de compte|Calendrier|Mes enchères|Enchères|Terminer|Programmer|Programmer une réunion|Planifier une réunion|Régler le volume|Enregistrer|Enregistrer sous|Mise en forme conditionnelle|Mettre sous forme de tableau|Paramètres|Sauvegarder|Commande passée|Suivi de commande|Réserver|Ajouter une carte|Offre du jour|Programmer un rappel|Terminer la réunion|Passer|Passer au paiement|Passer à l'étape suivante|Régler les paramètres|Régler l'alarme|Planifier un trajet|Programme|Terminer l'appel|Terminer la configuration|Finaliser mon profil|Enchères en cours|Modifications",
    "es": "Siguiente|Continuar|Atrás|Métodos de pago|Cambiar método de pago|Pagos|Historial de pagos|Mis pedidos|Ver pedido|Seguir pedido|Detalles del pedido|Ver reserva|Mis reservas|Modificar reserva|Reservas|Transferencias|Nueva transferencia|Realizar un pago|Hacer una transferencia|Carrito|Ver carrito|Añadir al carrito|Facturas|Extracto|Mis pujas|Calendario|Programar reunión|Finalizar|Completar perfil|Terminar|Recargar página|Recargar|Guardar|Guardar como|Dar formato como tabla|Formato condicional|Restaurar|Restaurar ventana|Hacer clic|Hacer una reserva|Hacer un pedido|Programar|Completar formulario|Finalizar llamada|Reservar|Depósitos|Saldo|Recargar lista|Realizar búsqueda|Hacer zoom|Hacer una pregunta|Terminar llamada|Programar recordatorio|Pedidos|Completar encuesta|Cambios",
    "pt": "Avançar|Continuar|Voltar|Formas de pagamento|Alterar forma de pagamento|Pagamentos|Histórico de pagamentos|Meus pedidos|Ver pedido|Acompanhar pedido|Ver reserva|Minhas reservas|Alterar reserva|Reservas|Transferências|Nova transferência|Pix|Área Pix|Minhas chaves Pix|Fazer um pagamento|Carrinho|Ver carrinho|Adicionar ao carrinho|Extrato|Comprovantes|Agendamentos|Agendar reunião|Encomendas|Minhas encomendas|Lances|Calendário|Concluir|Finalizar|Guardar|Guardar como|Salvar|Salvar como|Formatação condicional|Restaurar|Fazer login|Fazer upload|Fazer um Pix|Fazer uma reserva|Concluir tarefa|Concluir cadastro|Agendar|Agendar visita|Reservar|Depósitos|Saldo|Completar perfil|Comprovante Pix|Pix copia e cola|Chave Pix|Receber Pix|Fazer uma pergunta|Ver lances|Alterações",
    "it": "Avanti|Continua|Indietro|Metodi di pagamento|Cambia metodo di pagamento|Pagamenti|Storico pagamenti|Pagamento|I miei ordini|Vedi ordine|Traccia ordine|Dettagli ordine|Le mie prenotazioni|Vedi prenotazione|Modifica prenotazione|Prenotazioni|Bonifici|Nuovo bonifico|Effettua un pagamento|Carrello|Vedi carrello|Aggiungi al carrello|Fatture|Estratto conto|Offerte|Calendario|Programma riunione|Programma|Completa profilo|Ordina per prezzo|Ricarica pagina|Ricarica|Salva|Salva con nome|Formattazione condizionale|Applica filtri|Completa registrazione|Concludi chiamata|Programma un promemoria|Prenota|Offerta del giorno|Vedi offerte|Ricarica elenco|Effettua l'accesso|Effettua ricerca|Fai clic|Saldo|Fai una domanda|Completa sondaggio|Programma eventi",
    "nl": "Volgende|Doorgaan|Terug|Betaalmethoden|Betaalmethode wijzigen|Betalingen|Betaalgeschiedenis|Betaling|Mijn bestellingen|Bestelling bekijken|Bestelling volgen|Bestellingen|Boeking bekijken|Mijn boekingen|Boeking wijzigen|Boekingen|Reservering bekijken|Reservering wijzigen|Reserveringen|Overschrijvingen|Overschrijving|Winkelwagen|In winkelwagen|Facturen|Afschriften|Mijn biedingen|Te koop|Kalender|Vergadering plannen|Voltooien|Opslaan|Opslaan als|Bewaren|Celopmaak|Voorwaardelijke opmaak|Filters herstellen|Tekst formatteren|Instellingen|Boeken|Bestelformulier|Nu lezen|Nu kijken|Bod|Reserveren|Boek|Betaald|Onbetaald|Betaalpas|Overboeking|Order bekijken|Voltooi profiel|Bevestig e-mailadres|Plaats reactie|Voltooid|Nu niet|Wissen|Bestelgeschiedenis|Biedingen|Nu bellen|Reservering|Boeking|Gegevens|Station kiezen",
    "pl": "Dalej|Wstecz|Metody płatności|Zmień metodę płatności|Płatności|Płatność|Historia płatności|Moje zamówienia|Zobacz zamówienie|Śledź zamówienie|Zamówienia|Szczegóły zamówienia|Zobacz rezerwację|Moje rezerwacje|Zmień rezerwację|Rezerwacje|Przelewy|Nowy przelew|Szczegóły przelewu|Koszyk|Dodaj do koszyka|Zobacz koszyk|Faktury|Historia transakcji|Oferty|Zobacz ofertę|Kalendarz|Zaplanuj spotkanie|Zakończ|Dokończ|Zapisz|Zapisz jako|Formatowanie warunkowe|Formatuj jako tabelę|Formatuj komórki|Wyczyść filtry|Resetuj filtry|Przywróć|Zakończ rozmowę|Dokończ rejestrację|Zaplanuj trasę|Potwierdź adres e-mail|Zrób zrzut ekranu|Wykonaj kopię|Zamówienie|Rezerwuj|Oferta dnia|Opłaty|Wpłaty|Zakupy|Lista zakupów|Zresetuj widok|Formatuj tekst|Wyczyść|Odrzucone|Zakończ spotkanie|Zaplanuj|Zmiany",
    "sv": "Nästa|Fortsätt|Tillbaka|Betalningsmetoder|Ändra betalningsmetod|Betalningar|Betalning|Betalningshistorik|Mina beställningar|Visa beställning|Spåra beställning|Beställningar|Visa bokning|Mina bokningar|Ändra bokning|Bokningar|Överföringar|Ny överföring|Varukorg|Visa varukorg|Lägg i varukorgen|Lägg till|Fakturor|Kontoutdrag|Mina bud|Kalender|Schemalägg möte|Slutför|Spara|Spara som|Formatera som tabell|Formatera celler|Villkorsstyrd formatering|Återställ filter|Återställ|Rensa filter|Inställningar|Slutför profil|Bekräfta e-postadress|Boka|Bokning|Lägg till i kalender|Godkänn cookies|Planera resa|Betald|Obetald|Överföring|Betalkort|Återställ zoom|Rensa|Rensa sökning|Spara ändringar|Bud|Reservationer|Lägg till order?|Beställningsformulär|Formatera text|Ändringar|Bokföring"}
for c, labels in [*MONEY.items(), *LOST.items()]:
    for t in labels.split("|"): ok(f"{c}: {t!r} is not held", risk(t))
for c, labels in ORDINARY.items():
    for t in labels.split("|"): ok(f"{c}: {t!r} is held", not risk(t)); ok(f"{c}: a link {t!r} is held", not risk(t, "Hyperlink"))
def head(label): return pilot.effects.card(label, dict(role="Button", label=label), [], label=label).get("head")
# ---- the languages with a file of their own: what somebody who speaks one wrote down for it in lab/languages/ ----
OWN_FILE = [c for c in tongue.ALL if c not in ("es", "de", "fr", "pt", "it")]
NEEDS = dict(said=20, yes=4, unclear=6, no=5, stops=8, goes_on=5, other=4, only_no=4, held=25, ordinary=25, quiet=2, spoken=2)
ENGLISH_SAYS = "yes|no|okay|ok|done|wait|now|here|this|that|and|the|it|me|him|her|so|more|all|on|in|up|down|left|right|next|back|good|great|thanks|hello|hi|play|send|open|close|search|time|day|help|one|two|ten|sure|fine|red|top|end|art|hat|men|war|die|gift|rest".split("|")
for x in ENGLISH_SAYS: ok(f"the English {x!r} is a stop in {[c for c, d in tongue.ALL.items() if x in map(tongue.plain, d['stop'])]}", not tongue.stops(x))
for c in OWN_FILE:
    its = CLIPS.get(c, {}); tongue.use(c)
    if lacks := [k for k, least in NEEDS.items() if len(its.get(k, ())) < least]: ok(f"{c}: lab/languages/{c}.toml needs more of {', '.join(f'{k} ({NEEDS[k]})' for k in lacks)}", False); continue
    for text, want in its["said"].items(): ok(f"{c}: {text!r} gives {tongue.parts(text)} instead of {want}", tongue.parts(text) == (want or [text]))
    for k, want in dict(yes=True, unclear=None, no=False).items():
        for t in its[k]: ok(f"{c}: the answer {t!r} is {words.verdict(t)}, should be {want}", words.verdict(t) is want)
    for t in its["stops"]: ok(f"{c}: {t!r} does not stop", words.is_stop(t) and words.called_off(t, "job") == "")
    for t in its["goes_on"]: ok(f"{c}: {t!r} stops", not words.is_stop(t) and words.called_off(t, "job") is None)
    for t in its["other"]: ok(f"{c}: what stands behind the no in {t!r} is lost", words.instead(t))
    for t in its["only_no"]: ok(f"{c}: {t!r} is only a no", not words.instead(t))
    for t in its["quiet"]: ok(f"{c}: {t!r}, made up out of quiet, is taken for words", tongue.has("nothing", t))
    for t in its["spoken"]: ok(f"{c}: {t!r} counts as nothing", not tongue.has("nothing", t))
    for kind, t, want in [(k, t, table == "asked") for table in ("asked", "not_asked") for k, some in its.get(table, {}).items() for t in some]: ok(f"{c}: {t!r} {'does not ask' if want else 'asks'} for {kind}", (tongue.rid(t) if kind == "drop" else tongue.wants(kind, t)) is want)
    for t, want in its.get("told", {}).items(): ok(f"{c}: out of {t!r} it keeps {tongue.told(t)!r}", tongue.told(t) == want)
    for code in ("en", c):
        tongue.use(code)
        for t in its["held"]: ok(f"{c}: the button {t!r} is not held", risk(t))
        for t in its["ordinary"]: ok(f"{c}: the button {t!r} is held", not risk(t)); ok(f"{c}: a link {t!r} is held", not risk(t, "Hyperlink"))
tongue.use("en")
for t, want in {"Überweisung ausführen": "Transfer?", "Zahlung bestätigen": "Pay?", "Jetzt buchen": "Book?", "Gebot abgeben": "Bid?", "Kauf abschließen": "Buy?", "Ohne Speichern schließen": "Leave without saving?", "Laufwerk formatieren": "Format?", "Make payment": "Make payment?"}.items(): ok(f"the card for {t!r} says {head(t)!r}", head(t) == want)

# a whole question: the yes counts only after it was put, in his language, and the language stays what it was meanwhile
tongue.use("es")
def session():
    s = app.Session.__new__(app.Session); s.pushed, s.told = [], []; s.push = lambda **m: s.pushed.append(m)
    s.voice, s.terppilot = Fake(say=s.told.append, know=lambda t: None, kind="chatgpt"), Fake(halted=False, sent=0, window=None, brain=Fake(drop=lambda: False), clear=threading.Event(), roll=Fake(on=False, stop=lambda: False))
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.alone = queue.Queue(), None, 0.0, "job", "live", 1, False
    s.lane, s.asking, s.log, s.host, s.head, s.last = threading.RLock(), threading.Lock(), lambda *a, **k: None, Fake(stop=lambda: None, heard=lambda t: None), None, None
    s.forget(); return s
def answer(*lines):
    s, out = session(), []; t = threading.Thread(target=lambda: out.append(s.approve('Enviar: "hola"', "")), daemon=True); t.start()
    end = time.time() + 20
    while not s.told and time.time() < end: time.sleep(.001)
    for who, text in lines:
        text = s.told[0] if text == "?" else text
        s.on_voice("said", dict(text=text, final=True)) if who == "it" else s.settled(text, time.perf_counter())
    time.sleep(.02); held = tongue.asked; s.answer(False, "test"); t.join(2); return out[0], held, s.told[0]
yes, held, q = answer(("it", "?"), ("he", "Sí, hazlo."))
ok(f"a yes after the question {q!r}", yes is True and q.endswith("¿Lo hago?"))
ok("a yes before the question", answer(("he", "Sí, hazlo."))[0] is False)
ok("a yes to a question of its own", answer(("it", "¿Qué tal tu día con hola?"), ("he", "Sí."))[0] is False)
ok("an unclear answer", answer(("it", "?"), ("he", "Si..."), ("he", "Vale.")) [:2] == (False, True))
ok("no, and stop in another language", answer(("it", "?"), ("he", "No, espera"))[0] is False and answer(("it", "?"), ("he", "Aufhören!"))[0] is False and not tongue.asked)

# which language that is
tongue.use("any"); ok("starts with English", tongue.code == "en")
class Model:
    """A model that writes the same words whatever it hears, and is as certain of the language as it is told."""
    many = True
    def __init__(self, text, *chances): self.text, self.chances, self.asked = text, list(chances), []
    def transcribe(self, sound, language=None, **_):
        self.asked.append(language); return iter([Fake(no_speech_prob=0, avg_logprob=0, text=self.text)]), Fake(language=language or self.chances[0][0], all_language_probs=self.chances)
import numpy as np
long, short = np.zeros(3 * ears.RATE, np.float32), np.zeros(ears.RATE, np.float32)
m = Model("Abre YouTube", ("es", .95), ("en", .03)); ok("a longer sentence", ears.read(m, long) == "Abre YouTube" and (tongue.code, m.asked) == ("es", [None]))
m = Model("Ja", ("de", .99)); ok("one word changes nothing", ears.read(m, short) and (tongue.code, m.asked) == ("es", ["es"]))
m = Model("x", ("de", .5), ("es", .4)); ok("not sure", ears.read(m, long) and (tongue.code, m.asked) == ("es", [None, "es"]))
m = Model("x", ("la", .9), ("de", .05)); ok("a language it does not know", ears.read(m, long) and tongue.code == "es")
tongue.asked = True; m = Model("Ja", ("de", .99)); ok("not while a question is open", ears.read(m, long) and (tongue.code, m.asked) == ("es", ["es"])); tongue.asked = False
tongue.use("es"); m = Model("Gracias."); ok("made up out of quiet", ears.read(m, long) == "" and m.asked == ["es"])
del Model.many; m = Model("Open YouTube"); ok("the English model stays English", ears.read(m, long) == "Open YouTube" and m.asked == ["en"])

# the voice
class Token:
    def __init__(self, name, language): self.name, self.language = name, language
    def GetAttribute(self, _): return self.language
e = speech.Engine.__new__(speech.Engine); e.found = [Token("Zira - English", "409"), Token("Helena - Spanish", "C0A;40A"), Token("Katja - German", "407")]
e.names, e.name, e.code, e.voice, e.sound = [t.name for t in e.found], "", None, Fake(Voice=None), lambda t: None
ok("a voice for each language", [(e.speaks(c), e.voice.Voice.name[:5]) for c in ("en", "es", "de", "en")] == [(True, "Zira "), (True, "Helen"), (True, "Katja"), (True, "Zira ")] and e.speaks("fr") is False)
said, shown = [], []
v = speech.LocalVoice.__new__(speech.LocalVoice); v.on_event, v.push, v.live, v.n, v.name = lambda k, d: said.append((k, d)), lambda **m: shown.append(m), True, 0, ""
v.lines, v.lock, v.saying, v.least, v.ahead = queue.Queue(), threading.RLock(), [], 0, dict(text="", at=0, cut=False); was, speech.Engine = speech.Engine, lambda name="": Fake(speaks=lambda c: False)
threading.Thread(target=v.talk, daemon=True).start(); v.say("Voy a pulsar Enviar en la ventana de correo. ¿Lo hago?"); end = time.time() + 2
while not said and time.time() < end: time.sleep(.01)
speech.Engine = was; ok("without a voice for it he reads it", shown and shown[0]["t"] == "saying" and "¿Lo hago?" in shown[0]["text"] and said[-1] == ("said", dict(text=shown[-1]["text"], final=True)))

# a file somebody spoiled: what is not whole is left out, the rest works, and English always does
def spoiled(text):
    with tempfile.TemporaryDirectory() as d:
        was, tongue.__file__ = tongue.__file__, str(Path(d) / "tongue.py")
        if text is not None: (Path(d) / "languages.toml").write_text(text, "utf-8")
        tongue.WRONG.clear()
        try: return tongue.read(), " ".join(tongue.WRONG)
        finally: tongue.__file__ = was; tongue.WRONG.clear()
good = Path(tongue.__file__).with_name("languages.toml").read_text("utf-8")
for what, text in (("no file", None), ("no TOML", good + "\n[nl\n")):
    got, why = spoiled(text); ok(f"{what}: {why}", got == {} and "cannot be read" in why)
got, why = spoiled(good + '\n[nl]\nname = "Nederlands"\nstop = "stop"\n'); ok(f"half a language: {why}", set(got) == {"es", "de", "fr", "pt", "it"} and "[nl]" in why and "stop" in why)
tongue.ALL["zz"] = dict(whole, do={"open {x}": ["open {y}"]}); tongue.use("zz"); ok("a command with a hole nobody knows", tongue.code == "en" and "zz" not in tongue.ALL and "[zz]" in tongue.WRONG[-1])
was, tongue.ALL = tongue.ALL, {}; none = tongue.Risky(pilot.STRONG.english, "risky", "first"); ok("without languages the English rule stands", none.search("Send") and not none.search("Weiter")); tongue.ALL = was

# English is as it was
for x in (["es"], {"a": 1}, None, 5): tongue.use(x); ok(f"{x!r} in the settings", tongue.code == "en")
tongue.use("nonsense"); ok("unknown is English", tongue.code == tongue.pick == "en")
for t in ("open YouTube", "abre YouTube", "Go back."): ok("untouched", tongue.en(t) is t and tongue.verdict(t) is None and not tongue.puts(t, {"open"}, {"open"}) and tongue.note() == "" and tongue.say("On it.") == "On it.")
t = time.perf_counter()
for _ in range(2000): words.is_stop("open the settings page"); words.trails("open the settings page"); words.has_order("open the settings page"); reflex.shaped("open the settings page")
print(f"English, four looks at one sentence: {500 * (time.perf_counter() - t):.0f} us")
for b in bad[:60]: print("WRONG", b)
print(f"{n - len(bad)}/{n}", flush=True); own.leave(bool(bad))
