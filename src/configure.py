"""Chooses what TerpPilot runs on, and writes data/setup.toml. install.cmd starts it; it also works by itself.

    python src/configure.py                                   asks
    python src/configure.py --brain local --voice local       finds the model server on this PC by itself
    python src/configure.py --brain local --address http://my-server:8080/v1 --model NAME
    python src/configure.py --brain api --address https://openrouter.ai/api/v1 --key OPENROUTER_API_KEY --model NAME
    python src/configure.py --servers                         which model servers answer, and what they have
    python src/configure.py --speaker kokoro                  a more natural voice on this PC, or piper. Says what it downloads, and asks first
    python src/configure.py --ears gpu --languages            the speech models, and the one that understands more than English (cpu without an NVIDIA card)

--key takes the NAME of an environment variable, never the key. What you do not name stays as it was. An older setup.toml is kept as setup.before.toml.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from urllib.parse import urlsplit

import parts

SERVERS = (("Ollama", 11434), ("LM Studio", 1234), ("llama.cpp", 8080), ("vLLM", 8000))
ROOM = 32768                    # tokens. The rules alone are about 12,000
OWN = "terppilot-"              # what the copies that this program makes in Ollama are called
SERVICES = dict(OPENROUTER="https://openrouter.ai/api/v1", GROQ="https://api.groq.com/openai/v1", MISTRAL="https://api.mistral.ai/v1",
                DEEPSEEK="https://api.deepseek.com/v1", GEMINI="https://generativelanguage.googleapis.com/v1beta/openai", AIMLAPI="https://api.aimlapi.com/v1",
                MARTLLM="https://api.martllm.com/v1")      # by the name of the key
WEIGHT = {"distil-large-v3": "1.5 GB", "small.en": "480 MB", "base.en": "145 MB", "tiny.en": "75 MB",
          "large-v3-turbo": "1.6 GB", "small": "480 MB", "tiny": "75 MB"}
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))           # a company's proxy cannot reach this PC itself


def get(url, send=None, wait=2):
    ask = urllib.request.Request(url, json.dumps(send).encode() if send is not None else None, {"Content-Type": "application/json"})
    with (DIRECT.open if parts.at_home(dict(address=url)) else urllib.request.urlopen)(ask, timeout=wait) as r:
        return json.loads(r.read() or b"{}")


def base(address):
    """What people type, as the address of an OpenAI-style service."""
    address = address if "://" in address else "http://" + address
    return address.rstrip("/") if urlsplit(address).path.strip("/") else address.rstrip("/") + "/v1"


def models(address):
    """The chat models a server has, or None if nothing answers."""
    try:
        got = get(address + "/models")
        return [m["id"] for m in got.get("data") or [] if not re.search(r"(?i)embed|rerank|whisper", m["id"])]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def servers():
    out = []
    for name, port in SERVERS:
        address = f"http://127.0.0.1:{port}/v1"
        have = models(address)
        if have is not None:
            out.append((name, address, have))
    return out


def ollama(address):
    """Is this Ollama? Then its own address, without /v1."""
    root = address.removesuffix("/v1")
    try:
        return root if "version" in get(root + "/api/version") else None
    except (OSError, ValueError):
        return None


def roomy(root, model):
    """Ollama gives a model 4,000 tokens on most cards, and silently cuts off the rest. So the model gets a second name with enough room.
    It shares the files of the first one, and takes no more space."""
    if model.startswith(OWN):
        return model
    name = OWN + re.sub(r"[^a-z0-9._-]+", "-", model.lower().removesuffix(":latest")).strip("-")
    get(root + "/api/create", dict(model=name, **{"from": model}, parameters=dict(num_ctx=ROOM), stream=False), wait=120)
    return name


def can(root, model):
    """What Ollama says about it: vision, thinking, ..."""
    try:
        return get(root + "/api/show", dict(model=model)).get("capabilities") or []
    except (OSError, ValueError):
        return []


def sizes(root):
    """How big Ollama's models are, in GB."""
    try:
        return {m["name"]: m["size"] / 1e9 for m in get(root + "/api/tags")["models"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def card():
    """Memory of the NVIDIA card in GB, or 0. Other makers' cards are not seen here."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=0x08000000)
        return round(int(r.stdout.split()[0]) / 1024)
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return 0


def quick(address, model):
    """Should this model plan without thinking first? Only where that was measured to be better: Qwen 3.x of about 27B did all 22 test tasks that way,
    in half the time. Gemma 12B changed the wrong thing in 7 of 22. And only if this server really does it."""
    if not re.search(r"(?i)qwen[-_ .]?3[\W_]?\d?.*?(?<!\d)(?:2[7-9]|3[0-2])b(?!-a\d)", model):
        return False
    try:
        got = get(address + "/chat/completions", dict(model=model, messages=[dict(role="user", content="Reply with the one word: ready")], max_tokens=30, reasoning_effort="none"), wait=180)
        said = got["choices"][0]["message"]
        return "ready" in (said.get("content") or "").lower() and "<think" not in said["content"] and not (said.get("reasoning_content") or said.get("reasoning"))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False


def choose(question, choices, yes, at=0):
    """One of [(value, what to show)]."""
    if yes or len(choices) == 1:
        return choices[at][0]
    print(f"\n    {question}")
    for i, (_, text) in enumerate(choices, 1):
        print(f"      {i}  {text}")
    while True:
        said = input(f"    Number [{at + 1}]: ").strip() or str(at + 1)
        if said.isdigit() and 0 < int(said) <= len(choices):
            return choices[int(said) - 1][0]
        print(f"    A number from 1 to {len(choices)}, please. Enter alone takes the one in brackets")


def stop(text):
    print(f"\n    {text}")
    raise SystemExit(1)


def waited(look, yes, text):
    """What look() finds. If that is nothing, there is time to start the server first."""
    while not (found := look()):
        if yes:
            stop(text)
        print(f"\n    {text}")
        input("    Then press Enter, and I look again. Ctrl+C stops: ")
    return found


def local(a):
    """Which model, where. Returns the [brain] table."""
    if a.address:
        address = base(a.address)
        have = waited(lambda: models(address), a.yes, f"No model answers at {address}. Start your model server with a model in it. docs/LOCAL.md shows how for each one.")
    else:
        found = waited(lambda: [s for s in servers() if s[2]], a.yes,
                       "No model server with a model in it answers on this PC. Start Ollama, LM Studio, llama.cpp or vLLM with a model: docs/LOCAL.md shows how.")
        address = choose("Which one?", [(s[1], f"{s[0]}, {len(s[2])} model{'s' * (len(s[2]) != 1)}") for s in found], a.yes)
        have = next(s[2] for s in found if s[1] == address)
    shown = [m for m in have if not m.startswith(OWN)] or have
    if a.model and a.model not in have and a.model + ":latest" not in have:
        stop(f"{address} has no model called {a.model}. It has: {', '.join(shown) or 'none'}")
    if not a.model and a.yes and len(shown) > 1:
        stop(f"There are several models, so say which one with -Model: {', '.join(shown)}")
    look, root = [], ollama(address)
    big, room = sizes(root) if root else {}, card() if parts.at_home(dict(address=address)) else 0
    heavy = lambda m: room and big.get(m, big.get(m + ":latest", 0)) + 2 > room             # 2 GB for what it has to keep in mind
    model = a.model or choose("Which model?", [(m, m + (f", {big[m]:.0f} GB" if m in big else "") + (f". Too big for your {room} GB card, so slow" if heavy(m) else "")) for m in shown], a.yes)
    if heavy(model):
        print(f"    {model} does not fit into your {room} GB card, so part of it runs on the processor and every answer takes long. docs/LOCAL.md says what fits")
    if root:
        look = can(root, model)
        try:
            first, model = model, roomy(root, model)
            if model != first:
                print(f"    Ollama now also has {model}: the same files, with room for {ROOM:,} tokens")
        except (OSError, ValueError) as e:
            print(f"    Ollama could not make room by itself ({str(e)[:80]}). Set its context length to {ROOM} in its settings.")
    out = dict(use="local", address=address, model=model, context=ROOM, sees="vision" in look)
    if quick(address, model):
        out["effort"] = "none"
        print("    It plans without thinking first: with this model that is quicker and was more accurate too. Hard questions still get thought about")
    return out


def api(a):
    key = a.key or (input("\n    Name of the environment variable that holds your key, never the key itself [ANTHROPIC_API_KEY]: ").strip() if not a.yes else "") or "ANTHROPIC_API_KEY"
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{2,60}", key) or key.startswith("sk"):
        stop("That has to be the NAME of an environment variable, such as OPENROUTER_API_KEY. Never put the key itself here.")
    maker = a.maker or ("openai" if a.address or "ANTHROPIC" not in key.upper() else "anthropic")
    out = dict(use="api", maker=maker, key=key)
    address = a.address or next((at for name, at in SERVICES.items() if maker == "openai" and name in key.upper()), "")
    if not address and maker == "openai" and "OPENAI" not in key.upper() and not a.yes:
        address = input("    Address of the service [https://api.openai.com/v1]: ").strip()
    if address:
        out["address"] = base(address)
    if not os.environ.get(key):
        print(f"    {key} is not set on this PC yet. {set_it(key)}")
    if a.model:
        out["model"] = a.model
    elif maker == "openai":
        stop("Say which model as well, with -Model.") if a.yes else out.update(model=input("    Model name: ").strip())
    return out


def set_it(key):
    return f"Press the Windows key, type environment variables, open 'Edit environment variables for your account', and add one called {key} with your key as its value. Then start TerpPilot again"


def before():
    """What the file says now, word for word. Nothing if there is none, or if it is broken."""
    try:
        parts.read()
        return tomllib.loads(parts.FILE.read_text("utf-8-sig"))
    except (parts.Wrong, OSError, ValueError):
        return {}


def toml(v):
    return "{ " + ", ".join(f"{json.dumps(k)} = {toml(x)}" for k, x in v.items()) + " }" if isinstance(v, dict) else json.dumps(v, ensure_ascii=False)


def write(tables):
    text = "# Written by install.cmd. setup.example.toml shows everything that can stand here.\n" + "".join(
        f"\n[{name}]\n" + "".join(f"{k} = {toml(v)}\n" for k, v in table.items()) for name, table in tables.items() if table)
    parts.FILE.parent.mkdir(parents=True, exist_ok=True)
    new = parts.FILE.with_name("setup.new.toml")
    new.write_text(text, "utf-8")
    try:
        parts.read(new)                         # the program itself has to accept it
    except parts.Wrong as e:
        new.unlink()
        stop(str(e).replace("setup.new.toml", "setup.toml"))
    if parts.FILE.is_file():
        shutil.copyfile(parts.FILE, parts.FILE.with_name("setup.before.toml"))
    os.replace(new, parts.FILE)


def ears(device, said, languages=False):
    """Downloads the speech models that the setup needs, and says in the setup which one it is. said: he chose the card or the processor himself. languages: also the one for more than English."""
    had = before()
    own = dict(had.get("ears", {}))
    if device == "gpu" and own.get("use") == "small":       # only small because no card was known
        own["use"] = "auto"
    if said:
        own["device"] = "cpu" if device == "cpu" else "auto"
    if own != had.get("ears", {}):
        write({**had, "ears": own})
    want = parts.read()["ears"]["use"]
    names = dict(large=["distil-large-v3"], small=["small.en"], tiny=["tiny.en"], off=[]).get(want) or (["distil-large-v3", "base.en"] if device == "gpu" else ["base.en"])
    if want == "off":
        names = []
    elif languages:
        names.append(dict(small="small", tiny="tiny").get(want) or ("large-v3-turbo" if device == "gpu" else "small"))
    os.environ.update(HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1")
    try:
        from faster_whisper import download_model
        for n in names:
            print(f"    {n}, {WEIGHT[n]}", end=" ", flush=True)
            download_model(n)
            print("is here")
    except Exception as e:                      # a library, the network or the disk: he can do the same about all of them
        stop(f"That did not work: {str(e).strip().splitlines()[0][:200] if str(e).strip() else type(e).__name__}\n    Check the internet connection and run install.cmd -Keep. It goes on where it stopped.")


SPEAKERS = dict(        # package, its licence, its size, where the voice comes from, the voice's licence, its files and how many MB
    kokoro=("kokoro-onnx", "MIT, and it brings espeak-ng and phonemizer, both GPL-3", "about 30 MB with what it needs, and a newer numpy if yours is older than 2.0.2", "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/", "Apache 2.0",
            {"kokoro-v1.0.int8.onnx": 114, "voices-v1.0.bin": 28}),
    piper=("piper-tts", "GPL-3", "35 MB", "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/high/", "public domain",
           {"en_US-ljspeech-high.onnx": 114, "en_US-ljspeech-high.onnx.json": 0}))


def speaker(which, yes):
    """Puts a better voice for "local" on this PC. Nothing is fetched before he has read what it is and said yes."""
    package, terms, size, place, voice_terms, files = SPEAKERS[which]
    room = parts.HERE.parent / "data" / "voices"
    print(f"\n    {which.title()} talks on this PC. No sound and no text leaves it.\n    Package: {package} from pypi.org ({terms}; {size})\n    Voice:   {', '.join(files)} from {place} ({voice_terms}; {sum(files.values())} MB)\n    Goes to: {room}")
    if not yes and input("    Download and install it? y or n [n]: ").strip().lower() not in ("y", "yes"):
        stop("Nothing was downloaded.")
    own = parts.HERE.parent / ".venv/Scripts/python.exe"        # TerpPilot's own Python, whichever one runs this
    if subprocess.run([str(own) if own.is_file() else sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", package]).returncode:
        stop(f"{package} could not be installed. The lines above say why.")
    room.mkdir(parents=True, exist_ok=True)
    for f in files:
        if not (room / f).is_file():
            print(f"    {f}", end=" ", flush=True)
            part = room / (f + ".part")         # half a file never looks like a whole one
            try:
                with urllib.request.urlopen(place + f, timeout=60) as r, open(part, "wb") as out:
                    shutil.copyfileobj(r, out, 1 << 20)
                    if out.tell() != int(r.headers.get("Content-Length") or out.tell()):
                        raise OSError("it broke off")
            except OSError as e:
                part.unlink(missing_ok=True)
                stop(f"could not be downloaded: {str(e)[:120]}. Run this again.")
            os.replace(part, room / f)
            print("is here")
    print("    Start TerpPilot again, and it talks with it" + ("" if parts.read()["voice"]["use"] == "local" else ' once [voice] in data/setup.toml says use = "local"'))


def uses():
    s = parts.read()
    out = {s[r]["use"] for r in ("brain", "thinker")} & {"claude", "chatgpt"}
    out |= {"home"} if any(s[r]["use"] == "local" and parts.at_home(s[r]) for r in ("brain", "thinker")) else set()             # a model shares this PC's card
    return out | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set()) | ({"ears"} if s["voice"]["use"] != "none" and s["ears"]["use"] != "off" else set())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in "brain voice model address key maker ears".split():
        p.add_argument("--" + n, default="", choices=dict(brain=["", *parts.BRAINS], voice=["", "chatgpt", "local", "none"], ears=["", "gpu", "cpu"]).get(n))
    p.add_argument("--speaker", default="", choices=["", *SPEAKERS])
    for n in ("yes", "uses", "servers", "device", "languages"):
        p.add_argument("--" + n, action="store_true")
    a = p.parse_args()
    if a.uses:
        return print(*sorted(uses()))
    if a.ears:
        return ears(a.ears, a.device, a.languages)
    if a.speaker:
        return speaker(a.speaker, a.yes)
    if a.servers:
        return print("\n".join(f"{n}  {at}  {', '.join(have) or 'no models yet'}" for n, at, have in servers()) or "No model server answers on this PC.")
    had = before()
    was = had.get("brain") or {}
    source, spoke = was.get("use", "claude"), had.get("voice", {}).get("use", "chatgpt")
    more = a.model or a.address or a.key or a.maker         # something else about the brain
    if parts.FILE.is_file() and not (a.brain or a.voice or more) and (had or a.yes):
        told = parts.told(parts.read())                     # with a mistake in it, this stops and says which
        if choose("It is set up already.", [(True, f"Leave it as it is: {told['brain']}; voice: {told['voice']}"), (False, "Choose again")], a.yes):
            return print("    data/setup.toml stays as it is")
    asked = not a.brain and not (had and (a.voice or more))
    gb = 0 if a.yes or not asked else card()
    fits = f"Your {gb} GB card is enough for a good one" if gb >= 23 else f"With your {gb} GB card it works, but slowly" if gb else "Needs a good graphics card, and no NVIDIA card was found"
    brain = a.brain or (choose("Who should do the thinking?", [("claude", "Your Claude plan. Best tested, fastest"), ("chatgpt", "Your ChatGPT plan"),
                               ("local", f"A model on your own PC or network. {fits}"), ("api", "An API key: Anthropic, OpenAI, OpenRouter and others")], a.yes) if asked else source)
    if more and not a.brain and had:                        # the same service, with something else about it
        a.address, a.key, a.maker = a.address or was.get("address", ""), a.key or was.get("key", ""), a.maker or was.get("maker", "")
    voices = [("chatgpt", "Live voice, on your ChatGPT plan. Sounds best"), ("local", "On this PC only: Whisper hears you, Windows' own voice answers"), ("none", "Typing only")]
    voice = a.voice or (spoke if had and not a.brain and not asked else
                        choose("How do you want to talk to it?", voices, a.yes, 1 if brain == "local" else [v for v, _ in voices].index(spoke)))
    same = had and not a.brain and not more and not asked                  # only the voice is new
    table = dict(was) if same else local(a) if brain == "local" else api(a) if brain == "api" else dict(use=brain, **(dict(model=a.model) if a.model else {}))
    hears = had.get("ears") or (dict(use="small") if voice == "local" else {})
    if voice == "local" and hears.get("use") == "off":
        hears = dict(hears, use="small")
    write(dict(had, brain=table, thinker=had.get("thinker", {}) if brain == source else {}, voice=dict(dict(had.get("voice", {})) if voice == spoke else {}, use=voice), ears=hears))
    if had.get("thinker") and brain != source:
        print("    The separate [thinker] is gone from the settings, because the brain changed. The old settings are in data/setup.before.toml")
    told = parts.told(parts.read())
    print(f"\n    Brain: {told['brain']}\n    Voice: {told['voice']}\n    Kept in data/setup.toml")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except parts.Wrong as e:
        stop(str(e))
    except (KeyboardInterrupt, EOFError):
        stop("Stopped. Nothing was changed.")
