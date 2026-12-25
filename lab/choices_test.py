"""Choosing what TerpPilot runs on, in the window: what is found, trying, switching while it runs, and what must never happen.
Pretend model servers on this PC, so it costs nothing, and no real sign-in, key or setup file is touched.

    python lab/choices_test.py
"""
import json, os, psutil, socket, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HOME = Path(tempfile.mkdtemp()); FILE = HOME / "data" / "setup.toml"; os.environ["TERPPILOT_SETUP"] = str(FILE)
SECRET = "sk-" + "test-0123456789abcdef-not-a-key"
for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "AIMLAPI_API_KEY", "MARTLLM_API_KEY"): os.environ.pop(k, None)
os.environ["OPENROUTER_API_KEY"] = SECRET
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, app, choices, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


class Pretend(BaseHTTPRequestHandler):
    """A model server. `have`: its models, `plan`: what it says, `got`: what came in. It answers with its own name, so it is clear who was asked."""
    def log_message(self, *_): pass

    def give(self, status, out):
        out = json.dumps(out).encode(); self.send_response(status); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

    def do_GET(self):
        self.got.append((self.path, dict(self.headers), None)); self.give(200 if self.path.endswith("/models") else 404, dict(data=[dict(id=m) for m in self.have]))

    def do_POST(self):
        self.got.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        if self.plan.get("status"): return self.give(self.plan["status"], dict(error=dict(message=self.plan.get("why", "no"))))
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        put = lambda delta, end=None: (self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=delta, finish_reason=end)])).encode() + b"\n\n"), self.wfile.flush())
        try:
            for w in self.plan["say"]: put(dict(content=w)); time.sleep(self.plan.get("slow", 0))
            put({}, "stop"); self.wfile.write(b"data: [DONE]\n\n")
        except OSError: pass                    # stopped in the middle, on purpose


def serve(name, *have):
    kind = type(name, (Pretend,), dict(plan=dict(say=[f"Hello from {name}."]), got=[], have=have))
    s = ThreadingHTTPServer(("127.0.0.1", 0), kind); threading.Thread(target=s.serve_forever, daemon=True).start()
    return kind, f"http://127.0.0.1:{s.server_port}/v1"


def others():
    """Runs as a program of its own: a model server and a speech server at ports nobody expects, and everything else that can sit behind a port. It says what each was asked."""
    E, e = serve("Erik", "extra-large", "text-embed"); S, s = serve("Sound", "whisper-1"); P, p = serve("Page"); R, r = serve("Bounce"); L, l = serve("Locked", "secret-one"); M, m = serve("Camera")
    P.do_GET = lambda self: (self.send_response(200), self.send_header("Content-Type", "text/html"), self.end_headers(), self.wfile.write(b"<h1>My photos</h1>"))
    R.do_GET = lambda self: (self.send_response(302), self.send_header("Location", e + "/models"), self.send_header("Content-Length", "0"), self.end_headers())
    L.do_GET = lambda self: self.give(401, dict(error="key"))
    def film(self):
        self.send_response(200); self.send_header("Content-Type", "multipart/x-mixed-replace"); self.end_headers()
        try:
            while True: self.wfile.write(b"x" * 1000); time.sleep(.01)
        except OSError: pass                    # nobody watches any more
    M.do_GET = film
    B, b = serve("Both", "whisper-1", "chat-too"); D, d = serve("Drip")          # speech and a chat model in one, as KoboldCpp does; and one whose answer never ends
    def drip(self):
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        try:
            while True: self.wfile.write(b" "); time.sleep(.05)
        except OSError: pass
    D.do_GET = drip
    mute = socket.create_server(("127.0.0.1", 0)); rude = socket.create_server(("127.0.0.1", 0))        # one never says a word, one talks before it is asked, as a database does
    def talk():
        while True: k, _ = rude.accept(); k.sendall(b"\x4a\x00\x00\x00\x0a8.0.36\x00" * 9); k.close()
    threading.Thread(target=talk, daemon=True).start()
    print(json.dumps(dict(pid=os.getpid(), chat=e, sound=s, both=b, rest=[p, r, l, m, d] + [f"http://127.0.0.1:{x.getsockname()[1]}/v1" for x in (mute, rude)])), flush=True)
    for _ in sys.stdin: print(json.dumps([path for path, _, _ in E.got]), flush=True)


def nearby():
    """Look again: every model server on this PC, wherever it listens, and no harm to what else does."""
    choices.SERVERS = {"http://127.0.0.1:9/v1": "vLLM"}; accounts.state = lambda who: "missing"; choices.heard_by = lambda use: True
    it = subprocess.Popen([sys.executable, __file__, "others"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); there = json.loads(it.stdout.readline())
    choices.SPEECH = [there["both"]]          # a usual port of speech servers
    asked = lambda: (it.stdin.write("\n"), it.stdin.flush(), json.loads(it.stdout.readline()))[-1]
    real = psutil.net_connections; psutil.net_connections = lambda kind: [c for c in real(kind) if c.pid == there["pid"]]          # nothing else that runs on this PC is asked
    try:
        write(""); w = Quiet(); page = choices.Choices(w); rows = lambda: {r["id"]: r for r in w.last["brains"] if r["id"].startswith("at ")}; chat, sound, both = "at " + there["chat"], "at " + there["sound"], "at " + there["both"]; heard = lambda: sorted(x["id"] for x in w.last["speech"]["ears"])
        page.asked(dict(do="look")); check("opening the page asks only the usual ports", not rows() and asked() == [], (rows(), asked()))
        root = os.environ["SystemRoot"]; os.environ["SystemRoot"] = str(Path(psutil.Process(there["pid"]).exe()).parent); page.asked(dict(do="look", wide=True)); os.environ["SystemRoot"] = root
        check("Windows' own programs are left alone", not rows() and asked() == [], (rows(), asked()))
        start = time.time(); page.asked(dict(do="look", wide=True)); took = time.time() - start
        check("Look again finds a model server at any port, and the chat models in it", rows().get(chat, {}).get("models") == ["extra-large"] and rows()[chat]["name"] == "Model server on port " + there["chat"].split(":")[2].split("/")[0] and "unless that program passes it on" in rows()[chat]["about"], rows())
        check("and nothing that is something else, also not one that wants a key", sorted(rows()) == sorted([chat, both]), list(rows()))
        check("a chat model beside the speech at a usual port of those", rows().get(both, {}).get("models") == ["chat-too"], rows())
        check("a speech server is offered for the ears, and not for thinking", heard() == sorted([sound, both]) and sound not in rows(), w.last["speech"])
        check("one that never answers and one that never ends hold nothing up", took < 8, took)
        n = len(asked()); fresh = choices.Choices(w); fresh.asked(dict(do="look", wide=True)); check("one that was just found is not asked for its models twice, only once more for its speech", len(asked()) - n <= 3, asked()[n:])
        page.asked(dict(do="look")); check("it stays on the page", sorted(rows()) == sorted([chat, both]) and heard() == sorted([sound, both]), (rows(), w.last["speech"]))
        page.asked(dict(do="look", wide=True)); check("and is there once, however often he looks", len([r for r in w.last["brains"] if r["id"] == chat]) == 1 and heard() == sorted([sound, both]), w.last["speech"])
        late = choices.Choices(w); late.looks.acquire(); threading.Timer(1, late.looks.release).start(); late.asked(dict(do="look", wide=True)); check("pressed while it was still looking by itself: his look comes behind that, and is not lost", chat in rows(), rows())
        page.asked(dict(do="use", what="brain", id=chat, model="extra-large")); check("one click, and it is in use", parts.read()["brain"].get("address") == there["chat"] and parts.now()["brain"]["model"] == "extra-large", FILE.read_text("utf-8"))
        again = choices.Choices(w); again.asked(dict(do="look")); check("after a new start it still has a name", rows()[chat]["name"].startswith("Model server on port"), rows())
        kept, page.known = page.known, {"at http://127.0.0.1:80801/v1": dict(use="local", address="http://127.0.0.1:80801/v1", model="x")}; w.out.clear(); page.asked(dict(do="look", wide=True)); check("an address with a port that cannot be does not spoil the page", chat in rows(), w.out[-1:]); page.known = kept
        psutil.net_connections = lambda kind: (_ for _ in ()).throw(psutil.AccessDenied()); page.asked(dict(do="look", wide=True)); check("a PC that does not tell its ports: the rest is still found", chat in rows(), (rows(), w.last.get("note")))
    finally:
        psutil.net_connections = real; it.kill()


def until(ok, wait=20):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.03)
    return ok()


def write(text):
    FILE.parent.mkdir(parents=True, exist_ok=True); FILE.write_text(text, "utf-8"); parts.NOW = None


def told():
    """Everything the file can say comes back as it was, and his own notes stay."""
    text = '# mine\n[brain]   # plans\nuse = "claude"\n# a note\n\n[voice]\nuse = "local"   # he likes this one\n\n[addons]\nleave_out = ["media"]\n'
    import tomllib
    said = dict(tomllib.loads(text), brain=dict(use="local", model='odd "name" \\ ö', context=9, sees=False, extra=dict(temperature=.3, stop=["a", "b"])))
    out = choices.edited(text, said)
    check("another brain: the file says so", tomllib.loads(out) == said, out)
    check("and the rest of it stays word for word", "# mine\n[brain]   # plans\n" in out and "# a note" in out and 'use = "local"   # he likes this one' in out, out)
    for odd in ('brain = { use = "claude" }\n', '[brain]\nuse="local"\nmodel="x"\n[brain.extra]\ntop_k=3\n', "[brain", '  [brain]\nuse="claude"\n', "", '[brain]\nmodel = """\n[voice]\n"""\n'):
        got = choices.edited(odd, said); check(f"however he wrote it: {odd[:24]!r}", tomllib.loads(got) == said, got)
    check("a choice taken back leaves nothing behind", tomllib.loads(choices.edited(text, dict(voice=dict(use="local"), addons=dict(leave_out=["media"])))) == dict(brain={}, voice=dict(use="local"), addons=dict(leave_out=["media"])))
    example = (Path(parts.HERE) / "setup.example.toml") if (Path(parts.HERE) / "setup.example.toml").is_file() else Path(parts.HERE).parent / "setup.example.toml"
    got = choices.edited(example.read_text("utf-8"), dict(brain=dict(use="chatgpt"))); check("the example file with its help keeps its help", tomllib.loads(got)["brain"] == dict(use="chatgpt") and got.count("#") == example.read_text("utf-8").count("#"), got[:500])
    s = lambda t: parts.read(said=tomllib.loads(t))
    check("what leaves the PC: Claude and the live voice", all(x in parts.leaves(s("")) for x in ("Anthropic", "voice goes to OpenAI")), parts.leaves(s("")))
    check("everything at home: nothing", parts.leaves(s('[brain]\nuse="local"\nmodel="q"\n[voice]\nuse="local"')).startswith("Nothing you say"), 0)
    out = parts.leaves(s('[brain]\nuse="local"\nmodel="q"\n[voice]\nuse="local"\n[addons]\nextra=["dice"]')); check("somebody else's add-on is not answered for", out.startswith("TerpPilot sends nothing") and out.endswith("its author: dice."), out)
    check("a model on another PC is not nothing", "another PC of yours, far" in parts.leaves(s('[brain]\nuse="local"\nmodel="q"\naddress="http://far:1/v1"\n[voice]\nuse="none"')), 0)
    check("agents that stay on Claude are not kept quiet", "background agents" in parts.leaves(s('[brain]\nuse="local"\nmodel="q"\n[voice]\nuse="local"\n[addons]\nuse=["workers"]')), 0)
    out = s('[brain]\nuse="local"\nmodel="gpt-oss:120b-cloud"\n[voice]\nuse="none"'); check("a model that Ollama runs on its own servers is not called at home", "go to Ollama's cloud" in parts.leaves(out) and "own PC" not in parts.told(out)["brain"], (parts.leaves(out), parts.told(out)))
    check("a key says whose", "OpenRouter" in parts.leaves(s('[brain]\nuse="api"\nmaker="openai"\nkey="K"\nmodel="m"\naddress="https://openrouter.ai/api/v1"')), 0)
    name, more = choices.KEYS["AIMLAPI_API_KEY"]
    check("an AI/ML API key: by its name, to its own host, and said so", name == "AI/ML API" and more == dict(maker="openai", address="https://api.aimlapi.com/v1") and parts.goes(dict(use="api", **more)).startswith("AI/ML API (aimlapi.com)")
          and [parts.goes(dict(use="api", maker="openai", address=a)) for a in ("https://api.aimlapi.com.example.test/v1", "https://aimlapi.com/v1")] == ["api.aimlapi.com.example.test", "aimlapi.com"], (name, more))
    name, more = choices.KEYS["MARTLLM_API_KEY"]
    check("a MartLLM key: by its name, to its own host, and said so", name == "MartLLM" and more == dict(maker="openai", address="https://api.martllm.com/v1") and parts.goes(dict(use="api", **more)).startswith("MartLLM (martllm.com)")
          and [parts.goes(dict(use="api", maker="openai", address=a)) for a in ("https://api.martllm.com.example.test/v1", "https://martllm.com/v1")] == ["api.martllm.com.example.test", "martllm.com"], (name, more))


class Quiet:
    """The server without its windows: keeps what it would have sent to them."""
    def __init__(self): self.out, self.session, self.stuck, self.learned, self.closed = [], None, None, 3, threading.Event()
    def push(self, **m): self.out.append(json.loads(json.dumps(m)))
    last = property(lambda self: next(m for m in reversed(self.out) if m["t"] == "choices"))


def rules():
    A, a = serve("Anna", "small-one", "big-one", "text-embed"); B, b = serve("Bert", "only-one"); C, c = serve("Cloud", "maker/model-x")
    choices.SERVERS = {a: "Ollama", b: "LM Studio", "http://127.0.0.1:9/v1": "vLLM"}; choices.SPEECH = []; choices.KEYS["OPENROUTER_API_KEY"] = ("OpenRouter", dict(maker="openai", address=c))
    accounts.state = lambda who: dict(claude="missing", chatgpt="out")[who]; choices.heard_by = lambda use: use != "tiny"
    write(""); w = Quiet(); page = choices.Choices(w); page.asked(dict(do="look")); m = w.last; rows = {r["id"]: r for r in m["brains"]}
    check("it finds the servers that run and what is in them", [rows["at " + x]["models"] for x in (a, b)] == [["small-one", "big-one"], ["only-one"]] and m["absent"] == ["vLLM"], m["brains"])
    check("a key by its name, and what it costs", "Key in OPENROUTER_API_KEY" in rows["key OPENROUTER_API_KEY"]["about"] and "Costs per use" in rows["key OPENROUTER_API_KEY"]["about"] and "key OPENAI_API_KEY" not in rows, rows)
    check("signed out is offered a sign-in", rows["chatgpt"]["fix"] == "Sign in to ChatGPT" and m["live"] == "Sign in to ChatGPT", rows["chatgpt"])
    check("speech models that are not here say so", [h["id"] for h in m["hears"] if h["fix"]] == ["tiny"], m["hears"])
    page.asked(dict(do="try", what="brain", id="at " + a, model="big-one")); got = w.last["tried"]["brain at " + a]
    check("trying: a real question, its answer and the time", got["said"] == "Hello from Anna." and got["ms"] >= 0 and A.got[-1][2]["model"] == "big-one" and A.got[-1][2]["messages"][-1]["content"] == choices.QUESTION, got)
    check("trying changes nothing", FILE.read_text("utf-8") == "" and parts.now()["brain"]["use"] == "claude", parts.now())
    page.asked(dict(do="use", what="brain", id="at " + a, model="big-one"))
    check("choosing: in force at once, and in the file", parts.now()["brain"]["model"] == "big-one" and parts.read()["thinker"]["model"] == "big-one" and w.last["brain"] == "at " + a, FILE.read_text("utf-8"))
    A.plan.update(status=500); before = FILE.read_text("utf-8"); B.plan.update(status=404); page.asked(dict(do="use", what="brain", id="at " + b, model="only-one"))
    check("one that does not answer is not taken", FILE.read_text("utf-8") == before and parts.now()["brain"]["model"] == "big-one" and "no model called" in w.last["tried"]["brain at " + b]["wrong"], w.last["tried"]); A.plan.pop("status"); B.plan.pop("status")
    page.asked(dict(do="use", what="thinker", id="at " + b, model="only-one"))
    check("another one for hard questions", (parts.read()["brain"]["model"], parts.read()["thinker"]["model"], w.last["thinker"]) == ("big-one", "only-one", "at " + b), FILE.read_text("utf-8"))
    page.asked(dict(do="use", what="thinker", id="at " + a, model="small-one")); row = next(r for r in w.last["brains"] if r["id"] == "at " + a)
    check("a small and a large model from the same server, each in its place", row["model"] == dict(brain="big-one", thinker="small-one") and parts.read()["brain"]["model"] == "big-one", row)
    page.asked(dict(do="use", what="thinker", id="same")); check("and back to the same as planning", parts.read()["thinker"]["model"] == "big-one" and w.last["thinker"] == "same", FILE.read_text("utf-8"))
    # keys
    n = len(C.got); page.asked(dict(do="use", what="brain", id="key OPENROUTER_API_KEY")); check("a key without a model asks for one, and sends nothing", "which model" in w.last["tried"]["brain key OPENROUTER_API_KEY"]["wrong"] and len(C.got) == n, w.last["tried"])
    R, r = serve("Bounce"); O, o = serve("Elsewhere", "x"); R.do_GET = lambda self: (R.got.append((self.path, dict(self.headers), None)), self.send_response(302), self.send_header("Location", o + "/models"), self.send_header("Content-Length", "0"), self.end_headers())
    choices.get(r + "/models", key="OPENROUTER_API_KEY")
    check("a key goes to the address it is for, and does not follow a redirect elsewhere", [h.get("Authorization") for _, h, _ in R.got] == ["Bearer " + SECRET] and len(O.got) == 1 and "Authorization" not in O.got[0][1], (R.got, O.got))
    R.do_GET = lambda self: (self.send_response(302), self.send_header("Location", "http://192.0.2.1/v1/models"), self.send_header("Content-Length", "0"), self.end_headers()); start = time.time()
    try: choices.get(r + "/models"); said = "followed"
    except OSError as e: said = getattr(e, "code", repr(e))
    check("a server on this PC cannot send a question on to another one", said == 302 and choices.models(r) is None and time.time() - start < 1.5, (said, time.time() - start))
    T, t = serve("Typed"); T.do_GET = lambda self: self.give(200, dict(data=[dict(id="chat-a", type=choices.CHAT), dict(id="chat-a", type="anthropic/messages"), dict(id="pics", type="openai/image-generations"), dict(id="clips", type="internal/video-generations/submit"), dict(id="base-b", type="base"), dict(id="plain")]))
    check("a service that says what each model is for: only the chat models, each once", choices.models(t) == ["chat-a", "base-b", "plain"], choices.models(t))
    page.asked(dict(do="models", id="key OPENROUTER_API_KEY")); check("it can list the models behind a key", next(r for r in w.last["brains"] if r["id"].startswith("key"))["models"] == ["maker/model-x"], w.last["brains"])
    page.asked(dict(do="use", what="brain", id="key OPENROUTER_API_KEY", model="maker/model-x")); asked = [g for g in C.got if g[2]]
    check("with a key: one question, not two", len(asked) == 1 and asked[0][1]["Authorization"] == "Bearer " + SECRET and parts.read()["brain"]["key"] == "OPENROUTER_API_KEY", (len(asked), w.last["tried"]))
    G, g_ = serve("Gate", "gate/only"); there_, n = page.known, len(C.got)
    page.known = {**there_, "key OPENROUTER_API_KEY": dict(use="api", maker="openai", key="OPENROUTER_API_KEY", address=g_.replace("127.0.0.1", "localhost") + "/", model="gate/only")}
    page.asked(dict(do="models", id="key OPENROUTER_API_KEY")); row_ = next(r for r in w.last["brains"] if r["id"].startswith("key"))
    check("a key with an address of its own is asked there and not at the usual service, and the page says so", len(C.got) == n and len(G.got) == 1 and row_["models"] == ["gate/only"] and "Goes to localhost" in row_["about"], (C.got[n:], G.got, row_)); page.known = there_
    kept_, there_, page.known = parts.FILE.read_text("utf-8"), page.known, {}; os.environ["OPENAI_API_KEY"] = SECRET; write('[brain]\nuse = "claude"\n[voice]\nuse = "local"\n'); w.out.clear(); page.show()
    check("a key that is not in use, with a voice on this PC: the page still opens", any(r["id"] == "key OPENAI_API_KEY" for r in w.last["brains"]), w.out); del os.environ["OPENAI_API_KEY"]; parts.FILE.write_text(kept_, "utf-8"); page.known = there_
    C.plan.update(status=401, why=f"Incorrect API key provided: {SECRET}"); page.asked(dict(do="try", what="brain", id="key OPENROUTER_API_KEY", model="maker/model-x")); check("a key that is refused: said plainly", "did not accept the key" in w.last["tried"]["brain key OPENROUTER_API_KEY"]["wrong"], w.last["tried"]); C.plan.pop("status")
    everything = json.dumps(w.out) + "".join(p.read_text("utf-8") for p in HOME.rglob("*") if p.is_file()); check("the key itself is on no page and in no file", SECRET not in everything and SECRET[8:20] not in everything)
    os.environ["PRIVATE_THING"] = "x"; page.asked(dict(do="try", what="brain", id="key PRIVATE_THING", model="m")); check("no other variable can be sent anywhere", "There is no such choice" in w.last["tried"]["brain key PRIVATE_THING"]["wrong"], w.last["tried"])
    # back, with everything as it was
    write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\neffort = "none"\nextra = {{ temperature = 0.7 }}\n'); page.asked(dict(do="use", what="brain", id="at " + b, model="only-one")); page.asked(dict(do="use", what="brain", id="at " + a, model="small-one"))
    check("going back brings his own settings back", (parts.read()["brain"]["effort"], parts.read()["brain"]["extra"]) == ("none", dict(temperature=.7)), FILE.read_text("utf-8"))
    D, d = serve("Dora", "far-one"); page.asked(dict(do="address", what="brain", id=d.removeprefix("http://").removesuffix("/v1"))); check("a server somewhere else, by its address", any(r["id"] == "at " + d for r in w.last["brains"]), w.last["brains"])
    page.asked(dict(do="address", what="brain", id="http://127.0.0.1:9")); check("and one that is not there", "Nothing answers" in w.last["last"]["wrong"], w.last["last"])
    page.asked(dict(do="address", what="brain", id="file:///C:/Windows/x")); check("and nonsense", "not an address" in w.last["last"]["wrong"], w.last["last"])
    # add-ons, ears, voice
    page.asked(dict(do="use", what="addons", id="media", on=False)); check("an add-on off", parts.read()["addons"]["leave_out"] == ["media"], FILE.read_text("utf-8"))
    page.asked(dict(do="use", what="addons", id="media", on=True)); check("and on again", "media" in parts.addons(choices.ADDONS, parts.read()) and not parts.read()["addons"].get("leave_out"), FILE.read_text("utf-8"))
    write('[addons]\nuse = ["draw"]\n'); page.asked(dict(do="use", what="addons", id="draw", on=False)); check("the last one off is none, not all", parts.addons(choices.ADDONS, parts.read()) == ["privacy"], parts.read()["addons"])
    page.asked(dict(do="use", what="addons", id="nobody", on=True)); check("an add-on that is not there", "no add-on called" in w.last["last"]["wrong"], w.last["last"])
    write('[ears]\nuse = "off"\n'); page.asked(dict(do="use", what="voice", id="local", name="Zira")); check("the voice on this PC switches its ears on", (parts.read()["voice"], parts.read()["ears"]["use"]) == (dict(use="local", name="Zira"), "auto"), FILE.read_text("utf-8"))
    page.asked(dict(do="use", what="ears", id="off")); check("and they cannot be taken from it", "needs this PC's ears" in w.last["last"]["wrong"] and parts.read()["ears"]["use"] == "auto", w.last["last"])
    # a call goes on, a mistake in the file is said
    w.session = type("S", (), dict(state="live", host=type("H", (), dict(failed={}))))(); done = threading.Thread(target=page.asked, args=(dict(do="use", what="voice", id="none"),)); done.start(); time.sleep(.5)
    check("in a call the voice waits for its end", w.last["note"] == "Changes when this call ends" and parts.read()["voice"]["use"] == "local", w.last.get("note")); w.session = None; done.join(5); check("then it changes", parts.read()["voice"]["use"] == "none", FILE.read_text("utf-8"))
    write('[brain]\nmodle = "x"\n'); page.asked(dict(do="look")); check("a mistake in the file is on the page", "no setting called modle" in w.last["wrong"], w.last["wrong"])
    page.asked(dict(do="use", what="brain", id="at " + b, model="only-one")); check("and a click there repairs it, with the old one beside", w.last["wrong"] == "" and parts.now()["brain"]["model"] == "only-one" and "modle" in FILE.with_name("setup.before.toml").read_text("utf-8"), FILE.read_text("utf-8"))
    # what is chosen at a bad moment
    write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n'); parts.now(); page.asked(dict(do="look")); FILE.write_text("[brain\n# his note\n", "utf-8"); page.asked(dict(do="look")); check("a mistake made while it runs is said as well", "cannot be read" in w.last["wrong"], w.last["wrong"])
    page.asked(dict(do="use", what="addons", id="media", on=False)); page.asked(dict(do="use", what="addons", id="draw", on=False)); check("and the next click does not turn the rest back to the cloud", (parts.now()["brain"]["use"], parts.read()["brain"]["model"], parts.now()["voice"]["use"]) == ("local", "small-one", "none"), FILE.read_text("utf-8"))
    check("two clicks later his own file is still there", "# his note" in FILE.with_name("setup.before.toml").read_text("utf-8"), FILE.with_name("setup.before.toml").read_text("utf-8"))
    live = type("S", (), dict(state="live", host=type("H", (), dict(failed={}))))(); w.session = live; two = [threading.Thread(target=page.asked, args=(d,)) for d in (dict(do="use", what="ears", id="small"), dict(do="use", what="voice", id="none", name="Zira"))]
    for t in two: t.start(); time.sleep(.2)
    w.session = None; [t.join(5) for t in two]; check("ears and a voice chosen in the same call: both", (parts.read()["ears"]["use"], parts.read()["voice"].get("name")) == ("small", "Zira"), FILE.read_text("utf-8"))
    with page.starts:
        t = threading.Thread(target=page.asked, args=(dict(do="use", what="ears", id="off"),)); t.start(); time.sleep(.4); check("while it starts nothing is changed under it", parts.now()["ears"]["use"] == "small" and "has started" in w.last["doing"]["say"], w.last["doing"])
    t.join(5); check("and afterwards it is", parts.now()["ears"]["use"] == "off", parts.now()["ears"])
    B.plan.update(say=["a "] * 400, slow=.05); before = FILE.read_text("utf-8"); t = threading.Thread(target=page.asked, args=(dict(do="use", what="brain", id="at " + b, model="only-one"),)); t.start(); time.sleep(.8); page.asked(dict(do="stop")); t.join(8)
    check("stopped in the middle: nothing changed", not t.is_alive() and "Stopped" in w.last["last"]["wrong"] and FILE.read_text("utf-8") == before and parts.now()["brain"]["model"] == "small-one", w.last["last"])
    page.asked(dict(do="look")); check("an address he typed is still there after looking again", any(r["id"] == "at " + d for r in w.last["brains"]), w.last["brains"])
    class Mind:
        def __init__(self, name): self.name, self.shut = name, False
        def close(self): self.shut = True
    made, new = [], lambda: (made.append(Mind(parts.now()["brain"]["model"])), time.sleep(.4), made[-1])[-1]
    s = type("S", (), dict(terppilot=type("L", (), dict(busy=threading.Lock(), brain=Mind("old"), sent=0))(), host=type("H", (), dict(addons={}))(), goals=0, thinker=Mind("old"), searcher=None, log=lambda *_, **k: None, new_brain=lambda _: new(), new_thinker=lambda _: new(), search_brain=lambda _: new()))()
    for do, now in ((app.Session.refresh, lambda: s.terppilot.brain.name), (app.Session.renew, lambda: s.thinker.name), (app.Session.warm_search, lambda: s.searcher and s.searcher.name)):
        parts.NOW = parts.read(said=dict(brain=dict(use="claude"))); made.clear(); t = threading.Thread(target=do, args=(s,)); t.start(); until(lambda: made); parts.NOW = parts.read(said=dict(brain=dict(use="local", model="mine"))); until(lambda: made[0].shut and now() in ("mine", None)); time.sleep(.2); t.join()
        check(f"{do.__name__}: the model he left does not come back", now() in ("mine", None) and made[0].shut, (now(), [(m.name, m.shut) for m in made]))
    parts.NOW = None; choices.WAITS["local"] = 1; B.plan.update(say=["a "] * 400, slow=.05); start = time.time(); page.asked(dict(do="try", what="brain", id="at " + b, model="only-one"))
    check("one that hangs is given up, and nothing goes on", "too long" in w.last["last"]["wrong"] and time.time() - start < 8 and w.last["doing"] is None, (w.last["last"], time.time() - start))


if __name__ == "__main__":
    if sys.argv[1:] == ["others"]: others(); sys.exit()
    told(); nearby(); rules(); print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(int(bad > 0))
