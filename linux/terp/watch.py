"""Looking at a window before and after. Press: what came of the last thing that was pressed. Watch: waits until something in a window has happened.
Both only compare and pass on. What they find can never approve anything."""
from __future__ import annotations

import re
import time
from itertools import count

from .core import Row, Screen, Step, Trouble, cut, flat, quote


def clean(text: str) -> str:
    from . import words
    return words.clean(text)


def row_of(s: Screen, id: int | None) -> Row | None:
    return None if id is None else next((r for r in s.rows if r.id == id), None)


def text_of(s: Screen) -> str:
    """Everything that can be read in it, a line for each control."""
    return "\n".join(f"{r.label} {r.value}".strip() for r in s.rows if r.label or r.value)


def looks_of(s: Screen) -> dict[int, str]:
    return {r.id: r.looks for r in s.rows}


# Words that say no, in what came up. A wrong guess costs one more look, never a wrong step.
WRONG = re.compile(r"""\b(?:errors?|invalid|incorrect|wrong|fail(?:ed|ure|s)?|denied|expired|rejected|declined|unavailable|unable to|required|mandatory|missing|cannot|(?:can|could|did|does|do|is|was|were|has|have|must|may|should)(?:n['’]t| not)|not (?:yet |been )?(?:\w+ed|sent|found|possible|valid|a valid)|too (?:long|short|large|big|small|many|few|weak)|already (?:taken|exists?|in use|used|booked)|must (?:be|have|contain|match)|has to be|try again|(?:log|sign) in (?:again|to|first)|please (?:enter|select|choose|fill|check|provide|correct|add|pick|tick|specify|complete)|no longer|no such|not permitted|fehler\w*|ungültig\w*|erforderlich|fehlgeschlagen|bitte (?:geben|wählen|füllen)|pflichtfeld|obligatori[oa]s?|inválid[oa]s?|erreurs?|invalides?|obligatoires?|échoué\w*|errore|obbligatori[oa]|verplicht|ongeldig\w*|obrigatóri[oa])\b""", re.I)
FINE = re.compile(r"\b(?:no|0|zero|without(?: any)?)\s+(?:\w+\s+)?(?:errors?|problems?|failures?|issues?)\b", re.I)
WAITS = re.compile(r"\W*(?:please wait|one moment|(?:loading|saving|sending|submitting|uploading|processing|working|verifying|checking|posting|updating|deleting|creating|connecting|publishing|signing in|placing)(?: (?!was|is|done)[\w'’]+){0,4})\s*(?:\.{2,3}|…)\W*", re.I)
# Twice is not the same as once, even when the first press can be seen to have done something.
COMMITS = re.compile(r"\b(?:save|add|create|send|submit|post|publish|book|order|pay|buy|confirm|register|sign up|upload|import|apply|insert|duplicate|delete|remove|invite|reply|share)\b", re.I)
HARMLESS = re.compile(r"\b(?:more|next|previous|back|forward|open|show|view|expand|collapse|menu|refresh|reload|search|close|dismiss|cancel|play|pause|zoom|scroll)\b", re.I)
SILENT = re.compile(r"\b(?:copy|play|pause|mute|unmute|next|previous|volume|print|refresh|reload|bold|italic|underline)\b", re.I)


def bad(t: str) -> bool:
    """Does it read like a no?"""
    return bool(WRONG.search(FINE.sub(" ", t)))


class Press:
    """The last thing that was pressed, and the window right before it. A press can go nowhere without a word: something lies over the button, the form says
    no, a message comes up, the page is not ready. This is found by comparing, and costs no question to a brain. What came up is passed on word for word."""

    def __init__(self, step: Step, row: Row | None, s: Screen):
        self.step, self.kind, self.key, self.title, self.url, self.asked = step, row.kind if row else None, s.key, s.title, s.url, s.dialog is not None
        path = step.get("path")
        self.name = cut(flat(row.name if row else str(path[-1]) if step.act == "menu" and isinstance(path, list) and path else str(step.get("keys") or "")), 60)
        self.looks, self.words = looks_of(s), {t.lower() for t in self._texts(s)}
        self.written = [w for r in s.rows if r.holds_text and len(w := flat(r.value).lower()) > 2]
        self.edited = False             # something was written since, so the same press again is a new one
        self.doubt = False              # the brain said it was done, and the window did not show it
        self.told: set[str] = set()     # what was passed on already
        self.no: str | None = None      # the last thing that read like a no
        self.silent, self.commits = bool(SILENT.search(self.name)), bool(COMMITS.search(self.name))

    @staticmethod
    def _texts(s: Screen) -> list[str]:
        return [t for r in s.rows if r.kind == "text" and (t := flat(r.label or r.value))]

    def _fresh(self, s: Screen) -> list[str]:
        seen, out = set(self.words), []
        for t in self._texts(s):
            if t.lower() not in seen:
                seen.add(t.lower())
                out.append(t)
        return out

    def moved(self, s: Screen) -> bool:
        """Did anything in the window become different?"""
        return s.key != self.key or s.title != self.title or s.url != self.url or (s.dialog is not None) != self.asked or looks_of(s) != self.looks or bool(self._fresh(s))

    def busy(self, s: Screen) -> bool:
        """Does it say itself that it is not finished yet?"""
        return s.key == self.key and any(WAITS.fullmatch(t) for t in self._fresh(s))

    def dialog(self, s: Screen) -> str | None:
        """A dialog that was not there before, in its own words."""
        if s.dialog is None or s.key == self.key and self.asked:
            return None
        return cut(flat(" ".join(s.dialog)) or flat(s.title), 300)

    def complaint(self, s: Screen) -> str | None:
        """What came up and reads like a no, or like a question. None if there is so much new that it is another page."""
        if d := self.dialog(s):
            return d if bad(d) or "?" in d else None
        new = self._fresh(s)
        if s.key != self.key or s.url != self.url or len(new) > 14:
            return None

        def hit(t: str) -> bool:
            k = t.lower()               # the user's own words, now shown as a message or in a list, can say "wrong" as well
            if len(t) > 240 or any(k in w and (2 * len(k) > len(w) or len(k) > 11) for w in self.written):
                return False
            for w in self.written:
                k = k.replace(w, " ")
            return bad(k)
        hits = [t for t in new if hit(t)]
        return cut(" / ".join(hits[:2]), 300) if hits else None

    def again(self, step: Step, row: Row | None, s: Screen) -> bool:
        """The same control once more, although nobody knows what came of the first time?"""
        if self.edited or s.key != self.key or step.act != self.step.act or HARMLESS.search(self.name):
            return False
        if step.act == "click":
            return self.kind == "button" and row is not None and row.kind == "button" and cut(flat(row.name), 60) == self.name and step.id == self.step.id
        return step.act == "menu" and step.get("path") == self.step.get("path")


class Watch:
    """Looks at one window now and then until something in it has happened. It only looks: nothing is ever pressed.

    look() -> ("nothing", ""), ("happened", "Firefox now says “Ready”") or ("lost", why). Call it every few seconds, never on the thread of the window.
    After "happened" and "lost" it is over."""
    PAUSE = 10.0                        # seconds between two long looks at a window too large for a short one
    MOST = 6 * 3600
    _ids = count(1)

    def __init__(self, s: Screen, shows: str | None = None, gone: str | None = None):
        """`shows`, `gone`: words that will be there, or not be there any more. Neither: the one progress bar in this window that is still moving."""
        self.screen, self.app, self.key, self.shows, self.gone = s.twin(), s.app, s.key, shows, gone
        self.id, self.since, self.whole = next(self._ids), time.monotonic(), time.monotonic()
        self.missed = self.sure = 0
        self.bar: int | None = None
        self.progress = ""
        s = self.screen
        s.read()
        if s.partial:
            s.read_all()
        if shows is not None:
            if not clean(shows):
                raise Trouble("say which words will show up")
            if self.there(shows, s):
                raise Trouble(f"the window already says {quote(shows)}")
            self.what = f"“{cut(shows, 40)}” in {self.app}"
        elif gone is not None:
            if not clean(gone) or not self.there(gone, s):
                raise Trouble(f"the window does not say {quote(gone)} now")
            self.what = f"“{cut(gone, 40)}” to go from {self.app}"
        else:
            bars = [r for r in s.rows if r.kind == "progress" and r.value != "100%"]
            if len(bars) != 1:
                raise Trouble(f"there are {len(bars)} progress bars in {self.app}" if bars else f"I see no progress bar in {self.app}")
            self.bar, self.progress = bars[0].id, bars[0].value
            self.what = f"{cut(bars[0].label, 40) or 'the progress bar'} in {self.app}"

    @staticmethod
    def there(want: str, s: Screen) -> bool:
        """Exactly these words, one after the other: "build not complete" is not "build complete"."""
        w = f" {clean(want)} "
        for r in s.rows:                # of a long text, such as the log in a terminal, the end counts. What stands in a field was written by the user
            value = "" if r.kind == "field" else s.whole(r)[-6000:] if r.kind == "area" else r.value
            if w in f" {clean(r.label)} {clean(value)} ":
                return True
        return False

    def same(self, o: "Watch") -> bool:
        return (self.key, self.shows, self.gone, self.bar) == (o.key, o.shows, o.gone, o.bar)

    def _open(self, s: Screen) -> bool:
        """Is it still undecided after a short look?"""
        return not self.there(self.shows, s) if self.shows is not None else not self.there(self.gone, s) if self.gone is not None else row_of(s, self.bar) is None

    def look(self) -> tuple[str, str]:
        s = self.screen
        if time.monotonic() - self.since > self.MOST:
            return "lost", f"I stopped waiting for {self.what} after six hours"
        try:
            s.read()
            # In a large window the ordinary look ends before all of it was read. Then a long one now and then, and at once to be sure of something.
            if s.partial and self._open(s):
                if not self.sure and time.monotonic() - self.whole < self.PAUSE:
                    return "nothing", ""
                self.whole = time.monotonic()           # also after one that failed, the next waits its turn
                s.read_all()
            self.missed = 0
        except Exception:                               # whatever a window does while it closes
            self.missed, self.sure = self.missed + 1, 0
            return ("lost", f"I can't see {self.app} any more, so I don't know whether it finished") if self.missed > 4 else ("nothing", "")
        done = None
        if self.shows is not None:
            if self.there(self.shows, s):
                done = f"{self.app} now says “{cut(self.shows, 60)}”"
        elif s.partial and (self.gone is not None or row_of(s, self.bar) is None):      # what is missing may only not have been read
            self.sure = 0
            return "nothing", ""
        elif self.gone is not None:
            if not self.there(self.gone, s):
                done = f"“{cut(self.gone, 60)}” is gone from {self.app}"
        elif b := row_of(s, self.bar):
            self.progress = b.value
            if b.value == "100%":
                done = f"It's done in {self.app}"
        else:                                           # cancelled looks the same
            n = re.match(r"\d+", self.progress)
            done = f"The progress bar in {self.app} is gone" + (f". It was at {self.progress}" if self.progress else "") + (". That looks finished, but have a look" if not n or int(n[0]) > 80 else ". Please check it")
        self.sure = self.sure + 1 if done else 0        # twice in a row, or a window that is just being drawn anew would count
        return ("happened", done) if done and self.sure > 1 else ("nothing", "")
