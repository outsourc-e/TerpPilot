"""Which parts TerpPilot runs on: the brain, the thinker, the voice, the ears and the add-ons.

It is read once, at the start, from data/setup.toml. Without that file everything is as the owner has it: Claude and ChatGPT on his own
plans, no keys. setup.example.toml shows every choice. A key itself never goes in the file, only the name of the variable that holds it.
"""
import math
import os
import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

import silent

HERE = Path(__file__).resolve().parent
FILE = Path(os.environ.get("TERPPILOT_SETUP") or HERE.parent / "data" / "setup.toml")
BRAINS = ("claude", "chatgpt", "api", "local")
MODELS = dict(claude=("claude-sonnet-5-6", "claude-opus-5-6"), chatgpt=("gpt-6.2-sol", "gpt-6.3-astra"), anthropic=("claude-sonnet-5-6", "claude-opus-5-6"))      # who plans, who thinks
MIND = dict(use=str, model=str, effort=str, maker=str, address=str, key=str, context=int, sees=bool, rules=str, extra=dict)
FIELDS = dict(brain=MIND, thinker=MIND, voice=dict(use=str, name=str, engine=str, speed=int, address=str, model=str, speaker=str), ears=dict(use=str, device=str, address=str, model=str), addons=dict(use=list, leave_out=list, extra=list))
SERVER = ("command", "args", "keys")
CHOICES = {("brain", "rules"): ("auto", "short", "full"), ("brain", "use"): BRAINS, ("thinker", "use"): BRAINS, ("brain", "maker"): ("anthropic", "openai"), ("thinker", "maker"): ("anthropic", "openai"),
           ("voice", "use"): ("chatgpt", "local", "none"), ("voice", "engine"): ("auto", "windows", "kokoro", "piper", "server"), ("ears", "use"): ("auto", "elevenlabs", "large", "small", "tiny", "server", "off"), ("ears", "device"): ("auto", "gpu", "cpu")}


def version():
    """Which TerpPilot this is. The file VERSION is the one place that says so, and CHANGELOG.md tells what is new in it."""
    for at in HERE, HERE.parent:            # the public version keeps the program in src/, below it
        if (at / "VERSION").is_file():
            return (at / "VERSION").read_text("utf-8").strip()
    return "unknown"


class Wrong(RuntimeError):
    """The file says something that cannot be. The text is for him."""


def read(path=None, said=None):
    """said: what would be in the file, to find out whether it is right before it is."""
    path = Path(path or FILE)
    try:
        said = tomllib.loads(path.read_text("utf-8-sig")) if said is None else said
    except FileNotFoundError:
        said = {}
    except (OSError, ValueError) as e:
        raise Wrong(f"{path.name} cannot be read: {str(e)[:120]}")
    for table, fields in said.items():
        if table == "servers":
            servers(fields, path)
            continue
        if table == "options":
            options(fields, path)
            continue
        if table not in FIELDS or not isinstance(fields, dict):
            raise Wrong(f"{path.name}: there is no part called [{table}]. There are {', '.join([*FIELDS, 'servers.NAME', 'options.NAME'])}")
        for name, value in fields.items():
            kind = FIELDS[table].get(name)
            if kind is None:
                raise Wrong(f"{path.name}: [{table}] has no setting called {name}. It has {', '.join(FIELDS[table])}")
            if type(value) is not kind:
                raise Wrong(f"{path.name}: {name} in [{table}] should be {dict(str='text in quotes', int='a number', bool='true or false', list='a list', dict='a table')[kind.__name__]}")
            choices = CHOICES.get((table, name))
            if choices and value not in choices:
                raise Wrong(f"{path.name}: {name} in [{table}] can be {', '.join(choices)}, not {value}")
    out = {t: dict(said.get(t, {})) for t in [*FIELDS, "servers", "options"]}
    out["brain"] = mind(out["brain"], 0, path)
    out["thinker"] = mind(out["thinker"], 1, path) if out["thinker"].get("use") else thinks(out["thinker"], out["brain"], path)
    out["voice"].setdefault("use", "chatgpt")
    out["ears"].setdefault("use", "auto")
    out["ears"].setdefault("device", "auto")
    if not 50 <= out["voice"].get("speed", 100) <= 300:
        raise Wrong(f"{path.name}: speed in [voice] can be 50 to 300 percent, not {out['voice']['speed']}")
    if out["voice"]["use"] == "local" and out["ears"]["use"] == "off":
        raise Wrong(f"{path.name}: the local voice needs this PC's ears, and [ears] is off")
    for table, field in (("ears", "use"), ("voice", "engine")):
        if out[table].get(field) == "server" and not web(out[table].get("address", "")):
            raise Wrong(f"{path.name}: say where the speech server for [{table}] is, as address = \"http://other-pc:8000/v1\"")
    return out


def web(address):
    """Could a server be there?"""
    try:
        u = urlsplit(address)
        return u.scheme in ("http", "https") and bool((u.hostname or "").encode("idna")) and (u.port is None or u.port > 0) and not u.username and not u.query
    except ValueError:                          # a port or a name that cannot be
        return False


def servers(said, path):
    """Other people's MCP servers, see servers.py."""
    for name, s in said.items() if isinstance(said, dict) else [("", None)]:
        if not isinstance(s, dict) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,23}", name):
            raise Wrong(f"{path.name}: a server is a part of its own, called [servers.NAME], with NAME in small letters")
        if odd := next((k for k in s if k not in SERVER), None):
            raise Wrong(f"{path.name}: [servers.{name}] has no setting called {odd}. It has {', '.join(SERVER)}")
        if not isinstance(s.get("command"), str) or not s["command"].strip():
            raise Wrong(f"{path.name}: [servers.{name}] does not say its command")
        if any(not isinstance(s.get(k, []), list) or not all(isinstance(x, str) for x in s.get(k, [])) for k in ("args", "keys")):
            raise Wrong(f"{path.name}: args and keys in [servers.{name}] should be lists of texts in quotes")
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", k) or re.match(r"(?:sk|gh[pousr]|github_pat|xox[a-z]|glpat|ntn|secret)_?-?(?=.{16})[\w-]*[a-z\d]$", k) for k in s.get("keys", [])):
            raise Wrong(f"{path.name}: keys in [servers.{name}] are names of environment variables, never a key itself")


def options(said, path):
    """What the user set for add-ons that others wrote. Only its shape: which options there are, the add-on says itself, see options.py."""
    plain = lambda v: isinstance(v, (str, bool, int)) or isinstance(v, float) and math.isfinite(v)
    for name, own in said.items() if isinstance(said, dict) else [("", None)]:
        if not isinstance(own, dict) or not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
            raise Wrong(f"{path.name}: what you set for an add-on is a part of its own, called [options.NAME], with the add-on's name in small letters")
        if odd := next((k for k, v in own.items() if not plain(v) and not (isinstance(v, list) and all(isinstance(x, str) for x in v))), None):
            raise Wrong(f"{path.name}: {odd} in [options.{name}] should be a text in quotes, a number, true or false, or a list of texts in quotes")


def thinks(own, brain, path):
    """Without a [thinker] of its own, the same source as the brain does the hard thinking too, with its stronger model where one is known."""
    source = brain.get("maker") if brain["use"] == "api" else brain["use"]
    same = {k: v for k, v in brain.items() if (k != "model" or source not in MODELS) and (k, v) != ("effort", "none")}       # planning without thinking first is one thing, a hard question another
    return mind({**same, **own}, 1, path)


def mind(m, at, path):
    """One brain, with everything filled in."""
    use = m.setdefault("use", "claude")
    if use == "api":
        m.setdefault("maker", "openai" if m.get("address") else "anthropic")
        m.setdefault("key", dict(anthropic="ANTHROPIC_API_KEY", openai="OPENAI_API_KEY")[m["maker"]])
    if use == "local":
        m.setdefault("address", "http://127.0.0.1:11434/v1")            # Ollama; LM Studio has 1234
        m.setdefault("context", 32768)
        m.setdefault("sees", False)
        m["extra"] = {"temperature": .3, **m.get("extra", {})}          # steps, not stories
    known = MODELS.get(m.get("maker") if use == "api" else use)
    if known:
        m.setdefault("model", known[at])
    if not m.get("model"):
        raise Wrong(f"{path.name}: say which model to use, as model = \"...\"")
    if use == "api" and m["key"].startswith(("sk-", "sk_")):
        raise Wrong(f"{path.name}: that is a key itself. Put it in an environment variable, and only the variable's name here")
    m.setdefault("sees", True)
    m.setdefault("effort", "low" if use != "local" else "")
    return m


NOW = None


def now():
    """The choices in force. They hold until he chooses others on the settings page, see choices.py, or changes the file and starts again."""
    global NOW
    if NOW is None:
        NOW = read()
    return NOW


def shown():
    """For the windows. They have to open when the file is wrong as well, to say so. Nothing is started from this."""
    try:
        return now()
    except Wrong:
        return read(said={})


def called(model):
    """"claude-sonnet-5-6" the way people say it."""
    m = re.fullmatch(r"claude-([a-z]+)-(\d+)(?:-(\d+))?", model)
    if m:
        return f"Claude {m[1].title()} {m[2]}" + (f".{m[3]}" if m[3] else "")
    m = re.fullmatch(r"gpt-([\d.]+)(?:-([a-z]+))?", model)
    return f"GPT {m[1]}" + (f" {m[2].title()}" if m[2] else "") if m else model


def cloud(m):
    """Ollama lists models that run on its own servers beside the ones on this PC, at the same address. Only the name tells them apart."""
    return m["use"] == "local" and bool(re.search(r"(?i)[:-]cloud$", m.get("model", "")))


def at_home(m):
    """Does this model run on this PC itself, not just on one nearby?"""
    return (urlsplit(m.get("address", "")).hostname or "") in ("127.0.0.1", "localhost", "::1")


def stays(setup=None):
    """Is every part on this PC? Then nothing it does may reach out."""
    s = setup or now()
    return not any(goes(s[role]) for role in ("brain", "thinker")) and s["voice"]["use"] != "chatgpt" and not any(served(s).values())


def served(s):
    """The speech servers that are not on this PC itself, and ElevenLabs: where what he says goes, and where what it answers goes to be spoken. Empty if that stays here."""
    far = lambda table, on: urlsplit(table["address"]).hostname if on and not at_home(table) else ""
    ears = s.get("ears", {})
    return dict(ears="ElevenLabs" if ears.get("use") == "elevenlabs" else far(ears, ears.get("use") == "server"), voice=far(s["voice"], s["voice"]["use"] == "local" and s["voice"].get("engine") == "server"))


MARTLLM = ('MartLLM (martllm.com), and through it to an independent seller or provider, who gets what is on your screen and may be able to read it. '
           'By default that can be one MartLLM has not verified. To allow only verified providers, turn on "Verified providers only" for the key in Keys at martllm.com')


def goes(m):
    """Who gets to see what this model is asked. Nothing if it runs on this PC."""
    if cloud(m):
        return "Ollama's cloud"
    if m["use"] == "local":
        return "" if at_home(m) else f"another PC of yours, {urlsplit(m['address']).hostname}"
    if m["use"] == "claude" or m.get("maker") == "anthropic":
        return "Anthropic"
    host = urlsplit(m.get("address", "")).hostname or "api.openai.com"
    return {"api.openai.com": "OpenAI", "openrouter.ai": "OpenRouter (openrouter.ai), and through it to whoever runs the model",
            "api.aimlapi.com": "AI/ML API (aimlapi.com), and through it to whoever runs the model",
            "api.martllm.com": MARTLLM}.get(host, host)


def leaves(setup=None):
    """What goes out of this PC with these parts, in plain words."""
    s = setup or now()
    to, live = list(dict.fromkeys(x for x in (goes(s["brain"]), goes(s["thinker"])) if x)), s["voice"]["use"] == "chatgpt"
    if "Anthropic" not in to and "workers" in addons(["workers"], s):
        to.append("Anthropic, for your background agents")
    sky = " If you ask for the weather, the town goes to Open-Meteo.com." if addons(["weather"], s) else ""
    sky += " Once a day it asks GitHub for the newest version of TerpPilot, unless you turned that off, and nothing about you goes along." if addons(["renew"], s) and not stays(s) else ""           # see renew.py: with every part here it only looks when he asks
    other = s["addons"].get("extra", [])
    theirs = f" What somebody else's add-on sends is up to its author: {', '.join(other)}." if other else ""
    ran = list(s.get("servers") or {}) if "servers" in addons(["servers"], s) else []
    theirs += f" A server you connected gets what you have it look up or do, and what it sends on is up to its maker: {', '.join(ran)}." if ran else ""
    other, far = other or ran, served(s)
    if not to and not live and not any(far.values()):
        return ("TerpPilot sends nothing you say, and nothing in your windows, out of this PC." if other else "Nothing you say, and nothing in your windows, leaves this PC.") + " Websites you open and messages you send still do." + sky + theirs
    asked = "What you ask, the text or a picture of the window it is about, passages of your own documents when you ask about those, which windows are open, and what Terp remembers about you go to " + " and to ".join(to) + "." if to else "Planning and thinking stay on this PC."
    mine = "What you dictate" if s["voice"]["use"] == "none" else "Your voice"
    hears = f" In a call your voice goes to ElevenLabs{', as well' if live else ''}, with up to a hundred short names from the window in front." if s.get("ears", {}).get("use") == "elevenlabs" else \
        f" {mine} goes to your speech server, {far['ears']}{', as well' if live else ''}." if far["ears"] else " Your voice stays on this PC." if s["voice"]["use"] == "local" else ""
    says = f" What it says aloud goes to {'that server' if far['voice'] == far['ears'] else 'your speech server, ' + far['voice']}, to be spoken." if far["voice"] else ""
    return asked + (" During a call your voice goes to OpenAI, live from your microphone, with the title of the window in front, what Terp remembers about you and what it answers." if live else "") + hears + says + sky + theirs


def told(setup=None, whose="your"):
    """The parts in plain words: for the settings page, and for the voice when he asks what it runs on."""
    s = setup or now()

    def one(m):
        where = dict(claude=f"on {whose} Claude plan", chatgpt=f"on {whose} ChatGPT plan", api=f"with {whose} own key").get(m["use"]) or (
            "in Ollama's cloud" if cloud(m) else f"on {whose} own PC" if at_home(m) else f"on {whose} own network")
        return f"{called(m['model'])}, {where}"
    server = lambda m: f"{whose} speech server, {'on this PC' if at_home(m) else 'on another PC'}" + (f": {m['model']}" if m.get("model") else "")
    return dict(brain=one(s["brain"]), thinker=one(s["thinker"]),
                voice=dict(chatgpt=f"ChatGPT live voice, on {whose} plan", local=server(s["voice"]) if s["voice"].get("engine") == "server" else f"speech on {whose} own PC", none="off, typing only")[s["voice"]["use"]],
                ears=server(s["ears"]) if s["ears"]["use"] == "server" else dict(auto="the best this PC can run", elevenlabs=f"ElevenLabs Scribe v3 Live, with {whose} own key", large="the large model", small="the small model", tiny="the smallest model", off="off")[s["ears"]["use"]])


def about(setup=None, short=False):
    """For questions about TerpPilot itself. Without it, the planner said it could not confirm that TerpPilot works with local models."""
    t = told(setup, "their")
    if short:
        return (f"\n\nabout: you are TerpPilot (Terp), a free, open source Windows assistant by OnlyTerp. Brain: a Claude or ChatGPT plan, an API key or a local model. "
                f"This copy: {t['brain']}; voice {t['voice']}. More: licence, all it can do.")
    return ("\n\nAbout yourself, only for when somebody asks: TerpPilot, called Terp, is a free voice assistant for Windows by OnlyTerp, open source under Apache 2.0, at github.com/OnlyTerp/TerpPilot. "
            "Its brain can be a Claude plan, a ChatGPT plan, any model with an API key, or a local model through Ollama, LM Studio, llama.cpp or vLLM. Its voice can be ChatGPT's, one on the PC itself, or a speech server of their own, which can hear as well. With all of it on the PC, nothing leaves the PC. "
            "It works in apps and browsers in the background, draws on the screen, messages other AI agents and runs its own, and other agents can use it through MCP. It asks before it sends, posts, buys or deletes. "
            f"This copy runs on: planning {t['brain']}; hard thinking {t['thinker']}; voice {t['voice']}; speech recognition {t['ears']}.")


VOICE = "ChatGPT", "chatgpt.com", 443


def where(m):
    """Where this brain is asked: (what to call it, host, port)."""
    if m["use"] == "chatgpt":
        return VOICE
    if m["use"] == "claude" or m.get("maker") == "anthropic":
        return "Claude", "api.anthropic.com", 443
    u = urlsplit(m.get("address") or "https://api.openai.com")
    port = u.port or (443 if u.scheme == "https" else 80)
    return f"{u.hostname}:{port}" if m["use"] == "local" else u.hostname, u.hostname, port


def reaches(setup=None):
    """Everything outside this program that has to be there."""
    s = setup or now()
    out = [where(s["brain"]), where(s["thinker"])]
    if s["voice"]["use"] == "chatgpt" and not silent.on:
        out.append(VOICE)
    return list(dict.fromkeys(out))


def door(host, port):
    """Where to knock to see whether it is there: at the address itself, or at the proxy that everything has to go through on a company's PC."""
    import urllib.request
    way = "" if at_home(dict(address=f"//{host}")) else urllib.request.getproxies().get("https" if port == 443 else "http", "")
    if not way or urllib.request.proxy_bypass(host):
        return host, port
    u = urlsplit(way if "://" in way else "http://" + way)
    return u.hostname, u.port or 80


def way_out():
    """The proxy that stands in Windows' settings, as the variables Claude Code goes by: it does not look into those settings, and behind a company's proxy or a VPN program it would reach
    nobody. Nothing where he set the variables himself, or when that proxy does not answer: a VPN that was closed leaves its address behind."""
    import socket, urllib.request
    if os.environ.get("HTTPS_PROXY") or os.environ.get("ALL_PROXY"):
        return {}
    way = urllib.request.getproxies_registry().get("https", "")
    u = urlsplit(way)
    if u.scheme not in ("http", "https") or not u.hostname or urllib.request.proxy_bypass_registry("api.anthropic.com"):
        return {}
    try:
        socket.create_connection((u.hostname, u.port or 80), 1).close()
    except (OSError, ValueError):
        return {}
    return dict(HTTPS_PROXY=way, HTTP_PROXY=way, NO_PROXY=os.environ.get("NO_PROXY") or "localhost,127.0.0.1,::1")


def addons(names, setup=None):
    """Which of these add-ons are wanted."""
    s = setup or now()
    only, out = s["addons"].get("use"), s["addons"].get("leave_out", [])
    if "claude" not in (s["brain"]["use"], s["thinker"]["use"]) and not only:
        out = out + ["workers"]                 # its agents are Claude's own
    if not s.get("servers"):
        out = out + ["servers"]                 # none is connected
    return [n for n in names if (not only or n in only or n == "privacy") and n not in out]
