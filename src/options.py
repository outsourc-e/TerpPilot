"""What the user can set for an add-on that somebody else wrote: which currency, which folder, which feeds.

The add-on names each one in its addon.toml, under [options], with what it is until he says otherwise. He says otherwise in data/setup.toml, under
[options.NAME]. The add-on gets them as host.options, to read and not to change, and never those of another one. A key or a password is never an option.
"""
import math
import re
from types import MappingProxyType

FIELDS = ("is", "about", "one_of")
SECRET = r"(?i)(?:^|_)(?:keys?|pins?|auth|credentials?|pass|pwd)(?:$|_)|api_?key|passw|passphrase|passcode|token|secret"
IN_WORDS = r"(?i)\b(?:api[ -]?keys?|passwords?|passphrases?|passcodes?|secrets?|(?:access|api|bearer|bot|auth) tokens?)\b"       # the same in the line about it
A_KEY = r"(?:sk-|sk_|gh[pousr]_|github_pat_|xox[a-z]-|glpat-|ntn_|hf_|AKIA|AIza)(?=\S*\d)[\w-]{16,}"
ELSE = "A key or a password is never an option: the user puts it in an environment variable, and the add-on reads it there"


class Off(ValueError):
    """What is wrong with it, in plain words."""


def kind(v):
    """How to say what it has to be, or nothing if no option can be that."""
    if isinstance(v, list):
        return "a list of texts in quotes" if all(isinstance(x, str) for x in v) else ""
    if isinstance(v, float) and not math.isfinite(v):
        return ""
    return {str: "a text in quotes", bool: "true or false", int: "a whole number", float: "a number"}.get(type(v), "")


def fits(v, like):
    """Is it of the same kind? A whole number does where any number does, but not the other way round."""
    return bool(kind(v)) and (type(v) is type(like) or type(v) is int and type(like) is float)


def among(v, some):
    return all(x in some for x in v) if isinstance(v, list) else v in some


def declared(said):
    """Is [options] in an addon.toml right? Raises Off when it is not."""
    if not isinstance(said, dict):
        raise Off("options has to be a part of its own, called [options]")
    for name, o in said.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
            raise Off(f"the option {name[:40]} needs a name in small letters, such as home_currency")
        if re.search(SECRET, name):
            raise Off(f"the option {name} sounds like a key or a password. {ELSE}. If it is something else, give it another name")
        if not isinstance(o, dict) or "is" not in o:
            raise Off(f'the option {name} does not say what it is without the user. Write it as {name} = {{is = "...", about = "..."}}')
        if odd := next((k for k in o if k not in FIELDS), None):
            raise Off(f"the option {name} has something called {odd}. There are {', '.join(FIELDS)}")
        about, some = o.get("about"), o.get("one_of")
        if not isinstance(about, str) or not about.strip() or len(about) > 120 or not about.isprintable():
            raise Off(f"the option {name} needs an about: one line for the user, 120 letters at most")
        if re.search(IN_WORDS, about) and "environment variable" not in about:          # the name of one is no secret
            raise Off(f"the option {name} asks for a key or a password. {ELSE}")
        if not kind(o["is"]):
            raise Off(f"the option {name} can be a text, a number, true or false, or a list of texts")
        if "one_of" in o:
            one = "" if isinstance(o["is"], list) else o["is"]
            if type(one) is bool or not isinstance(some, list) or len(some) < 2 or not all(fits(x, one) for x in some):
                raise Off(f"one_of of the option {name} has to be a list of two or more, each of the same kind as what it is")
            if not among(o["is"], some):
                raise Off(f"the option {name} is not one of its own one_of")
        if a_key(o["is"]):
            raise Off(f"the option {name} has a key in it. {ELSE}")


def a_key(v):
    return any(isinstance(x, str) and re.fullmatch(A_KEY, x.strip()) for x in (v if isinstance(v, list) else [v]))


def chosen(name, has, said):
    """What the add-on called name works with. has: what its addon.toml declares. said: what the user set. Raises Off when he set something that cannot be."""
    where = f"[options.{name}] in data/setup.toml"
    if odd := next((k for k in said if k not in has), None):
        raise Off(f"{where} sets {odd}, which it does not have. " + (f"It has {', '.join(has)}" if has else "It has no options"))
    out = {}
    for k, o in has.items():
        v, some = said.get(k, o["is"]), o.get("one_of")
        if not fits(v, o["is"]):
            raise Off(f"{k} in {where} should be {kind(o['is'])}")
        if a_key(v):                            # the value is not said: it is one
            raise Off(f"{k} in {where} looks like a key itself. Put it in an environment variable")
        if some and not among(v, some):
            raise Off(f"{k} in {where} can be {', '.join(map(shown, some))}")
        out[k] = tuple(v) if isinstance(v, list) else float(v) if type(o["is"]) is float else v
    return MappingProxyType(out)


def shown(v):
    """The way he reads it on the settings page."""
    if isinstance(v, (list, tuple)):
        return ", ".join(v) or "nothing yet"
    return str(v).lower() if isinstance(v, bool) else str(v) or "nothing yet"
