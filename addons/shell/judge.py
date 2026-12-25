"""Says what a command line would do and how bad that can get, without running anything: judge(line, "powershell" | "cmd" | "bash" | "") gives a Verdict.

FINE       only looks
CHANGES    makes or changes something in the ordinary way: TerpPilot's own question, with the whole line in it, is enough
DANGEROUS  something can be lost, gets out or cannot be taken back. Also whatever cannot be told
NEVER      wipes a drive or the system, runs code that nobody has seen, or takes the PC's protection away

It is a second pair of eyes and no lock: a program it does not know can do anything. When it does not know the shell it reads the line as all three and takes the worst.
"""
import re
import unicodedata

from .lexer import SHELLS, Unclear, braces, split, word

FINE, CHANGES, DANGEROUS, NEVER = range(4)
LONG = 2000

# ---- letters that are not what they look like ------------------------------------
UNSEEN = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u00ad\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u2028-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb\U000e0000-\U000e01ef]")
DASH = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u2043\u02d7\u06d4\ufe58\ufe63\uff0d"
QUOTES = {**dict.fromkeys("\u2018\u2019\u201a\u201b\u2032\uff07", "'"), **dict.fromkeys("\u201c\u201d\u201e\u201f\u2033\uff02", '"')}
TWINS = dict(zip("\u0410\u0412\u0421\u0415\u041d\u0406\u0408\u041a\u041c\u041e\u0420\u0405\u0422\u0425\u0423\u0430\u0441\u0501\u0435\u04bb\u0456\u0458\u04cf\u043e\u0440\u0455\u0445\u0443\u051b\u051d"
                 "\u0391\u0392\u0395\u0396\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5\u03a7\u03bf\u03bd\u03b1\u0131\u0251\u0261\u217c\u2170\u2044\u2215\u29f8\u2216\u29f9\u2223\u01c0\u037e\u02d0\u2236\ua789\u2024",
                 "ABCEHIJKMOPSTXYacdehijlopsxyqwABEZHIKMNOPTYXovaiagli///\\\\||;:::."))
TABLE = str.maketrans({**dict.fromkeys(DASH, "-"), **QUOTES, **TWINS})
ODD_DASH, OTHER = re.compile(rf"(?<!\S)[{DASH}]+(?=\S)"), re.compile(r"[\u0370-\u03ff\u0400-\u052f\u0250-\u02af\u1d00-\u1dbf\u2100-\u218f\uff01-\uff5e\U0001d400-\U0001d7ff]")


def folded(text):
    return unicodedata.normalize("NFKC", text.translate(TABLE)).translate(TABLE)


def lookalike(text):
    """Does it have signs in it that pass for ordinary ones? An ordinary word in Greek, or a dash between two words, does not count."""
    return bool(ODD_DASH.search(text) or re.search(r"[^\S \t\n]", text) or re.search("[\u01c0\u2024\u2044\u2215\u2216\u2223\u29f8\u29f9\u037e\ua789\uff01-\uff5e]", text)
                or re.search("(?<!\\w)[\u2018\u2019\u201a-\u201f\u2032\u2033]|[\u201c-\u201f](?!\\w)", text)
                or any(OTHER.search(w) and re.search(r"[A-Za-z]", w) for w in re.findall(r"\w+", text))
                or OTHER.search((text.split() or [""])[0]) is not None)


# ---- places ----------------------------------------------------------------------
HOME = "<home>"
PATHS = (
    (r"^(?:microsoft\.powershell\.core\\)?filesystem::", ""), (r"^[\\/]{2}[?.][\\/](?=[a-z]:)", ""),
    (r"^(?:~(?=$|[\\/])|\$home\b|\$\{home\}|%userprofile%|\$env:userprofile\b|\$\{env:userprofile\}|%homedrive%%homepath%|%homepath%)", HOME),
    (r"%(?:systemroot|windir)%|\$env:(?:systemroot|windir)\b|\$\{env:(?:systemroot|windir)\}", "c:/windows"), (r"%(?:systemdrive|homedrive)%|\$env:(?:systemdrive|homedrive)\b|\$\{env:systemdrive\}", "c:"),
    (r"%programfiles%|\$env:programfiles\b", "c:/program files"), (r"%(?:local)?appdata%|\$env:(?:local)?appdata\b", HOME + "/appdata/x"), (r"^(?:\$\{?pwd\}?(?=$|[\\/])|%cd%)", "."), (r"^(?:provider::)?env:", "env:"))
SYSTEM = re.compile(r"/(?:etc|usr|s?bin|lib(?:32|64)?|boot|dev|proc|sys|var|home|root|opt|srv|system|library|applications|users|volumes|mnt|private)|/(?:home|users)/[^/]+"
                    r"|[a-z]:/(?:windows(?:/.*)?|users(?:/[^/]+)?|program files(?: \(x86\))?|programdata|recovery|boot|efi)|<home>|<home>/(?:\.ssh|documents|desktop|appdata)|hk(?:lm|cu|cr|u|cc|ey_\w+):?(?:/(?:system|software|sam|security))?")


def normpath(p):
    """The same place without "." and "..": /a/../b/ is /b."""
    out = []
    for x in p.split("/"):
        if x == ".." and (out and out[-1] != ".." or p.startswith("/")):
            out = out[:-1]
        elif x not in ("", "."):
            out.append(x)
    return "/" * p.startswith("/") + "/".join(out) or "."


def fits(name, pattern):
    """Is this name one that * and ? would find?"""
    return bool(re.fullmatch("".join({"*": ".*", "?": "."}.get(x, re.escape(x)) for x in re.sub(r"\[[^\]]*\]", "?", pattern)), name))


def place(text, here=""):
    """A path in one way of writing it: small letters, "/" between, "~" and its relatives as <home>. here: the folder that an earlier cd led to."""
    p = text.strip().strip("'\"").casefold()
    for find, put in PATHS:
        p = re.sub(find, lambda m, put=put: put, p)
    p = p.replace("\\", "/")
    p = re.sub(r"^/(?:mnt/|cygdrive/)?([a-z])(?=/|$)", r"\1:", p)
    if re.match(r"[a-z]:", p):
        p = p[:2] + normpath("/" + p[2:]).replace("//", "/")
    elif p.startswith("/"):
        p = normpath("/" + p.lstrip("/"))
    elif here and not p.startswith((HOME, "$", "%", "env:", "hk")):
        return place(here.rstrip("/") + "/" + p)
    elif p:
        p = normpath(p)
    return p


def big(text, here=""):
    """Is this a whole drive, his whole folder or the system? Also "everything in it"."""
    p = place(text, here)
    if len(p) > 1 and p.rstrip("/") != p:
        p = p.rstrip("/") + ("/" if p[1:3] == ":/" and len(p) == 3 else "")
    up, _, last = p.rpartition("/")
    if re.search(r"[*?\[]", last):
        p = up or "/" if up or p.startswith("/") else p      # C:\* is C:\, and so is C:\W*, near enough
        p += "/" * bool(re.fullmatch(r"[a-z]:", p))
    if p == "/" or re.fullmatch(r"[a-z]:/?", p):
        return "a whole drive"
    if p == HOME:
        return "your whole user folder"
    if re.fullmatch(r"(?:[a-z]:)?/(?:home|users)/[^/]+", p):
        return "a whole user folder"
    if p.startswith(HOME) and SYSTEM.fullmatch(p):
        return "one of your own main folders"
    return "a folder of the system" if SYSTEM.fullmatch(p) else ""


DISK = re.compile(r"(?i)^(?:/dev/(?:sd|hd|vd|xvd|nvme|mmcblk|disk|rdisk|mapper/|md|loop)\w*|[\\/]{2}[.?][\\/](?:physicaldrive\d+|[a-z]:$))")
NOWHERE = re.compile(r"(?i)^(?:/dev/(?:null|stdout|stderr|stdin|tty|fd/\d)|\$null|nul:?|con:?|&\d)$")
STARTS = re.compile(r"(?i)(?:^|[\\/])(?:\.(?:bash|zsh)(?:rc|_profile|env|_aliases)|\.profile|[\w.]*profile\.ps1|authorized_keys|sudoers|crontab|hosts|\.gitconfig)$|^\$profile\b|[\\/]startup(?:[\\/]|$)|^/etc/|[\\/]\.git[\\/]hooks[\\/]")
KEEPS = re.compile(r"(?i)(?:^|[\\/=@:])(?:\.env(?:\.(?!example|sample|template|dist|defaults?|schema)[\w.-]+)?|id_(?:rsa|ed25519|ecdsa|dsa)|[\w.-]+\.(?:pem|pfx|p12|ppk|kdbx|key)|[._]netrc|\.npmrc|\.pypirc|\.pgpass|\.vault-token|\.git-credentials|"
                   r"credentials(?:\.\w+)?|\.kube[\\/]config|\.docker[\\/]config\.json|secrets?\.(?:ya?ml|json|toml|env|txt)|/etc/shadow|passwords?\.\w+)$")
NAMES = re.compile(r"(?i)(?:\$\{?(?:env:)?|%|\$env:)\w*(?:token|secret|passw(?:or)?d|passphrase|api_?key|access_?key|private_?key|_key\b|credential|_pat\b|_pwd\b)\w*")


def secret(w):
    """Does this word name a file that keeps keys, or a variable that is one?"""
    last = re.split(r"[\\/]", w.text)[-1]
    return bool(KEEPS.search(w.text) or NAMES.search(w.text) or re.search(r"[*?\[]", last) and last[:1] in ".i*" and len(last) > 1 and not last.startswith("*.") and any(fits(x, last) for x in (".env", "id_rsa", "id_ed25519")))


# ---- what the programs do -----------------------------------------------------------
def table(text):
    return {name: rest.strip() for line in text.strip().splitlines() for names, _, rest in [line.strip().partition(":")] for name in names.split()}


LOOKS = table("""
    ls dir gci get-childitem tree eza exa ll vdir: lists files
    pwd gl get-location: says which folder it is in
    cat type gc get-content head tail less more bat nl tac zcat od xxd hexdump strings: shows what is in a file
    grep egrep fgrep rg ag findstr sls select-string ack: looks for a text
    echo printf write-output write-host write: puts out a text
    wc measure measure-object: counts
    sort sort-object uniq get-unique cut tr column paste comm join rev fold select select-object where-object where ? format-table format-list ft fl format-wide out-string out-host convertto-json convertfrom-json convertto-csv group-object jq yq xq seq expand fmt pr gm get-member compare-object compare out-null: sorts out what it is given
    which get-command gcm whence whereis: says where a program is
    whoami id groups hostname uname ver systeminfo winver arch sw_vers lsb_release nproc get-host get-computerinfo lscpu lsusb lspci: tells about this PC and who is signed in
    date get-date cal uptime w who last tty test true false [ [[ sleep start-sleep pause wait history h get-history clear cls clear-host exit logout man help get-help tldr apropos info title color rem cowsay fortune : only does something small that changes nothing
    df du free top htop btop ps get-process gps tasklist lsof pstree vmstat iostat get-service gsv get-volume get-disk get-psdrive get-partition nvidia-smi: shows what is running or how full the PC is
    ping test-connection tracert traceroute nslookup dig host whois resolve-dnsname netstat ss test-netconnection tnc arp pathping getmac get-netadapter get-netipaddress ifconfig: looks at the network
    file stat md5sum sha1sum sha256sum shasum cksum get-filehash get-item gi get-itemproperty gp test-path resolve-path basename dirname realpath readlink diff cmp fc delta split-path join-path: looks at files
    get-variable gv get-alias gal get-module get-psrepository get-executionpolicy get-acl get-random new-guid new-timespan: looks something up
""")
MAKES = table("""
    cd chdir pushd popd set-location sl push-location pop-location z: goes to another folder
    mkdir md new-item ni touch mktemp: makes a file or a folder
    cp copy xcopy copy-item cpi install: copies files, and takes the place of any that are there already
    mv move ren rename move-item mi rename-item rni: moves or renames files
    ln mklink: makes a link to a file
    tar unzip zip gzip gunzip 7z expand-archive compress-archive bunzip2 unrar xz zstd: packs or unpacks files
    code code-insiders cursor nano vim vi nvim emacs notepad notepad++ subl idea pycharm zed micro ed: opens an editor
    explorer open xdg-open ii invoke-item: opens it
    export set-variable sv declare local readonly typeset unset let set setlocal endlocal shift read read-host shopt setopt bind trap ulimit umask stty chcp prompt mode: sets something for this terminal
    pip pip3 pipx uv poetry pipenv conda mamba pdm rye virtualenv venv: works with Python packages
    npm pnpm yarn bun deno corepack nvm fnm volta: works with JavaScript packages
    apt apt-get dnf yum pacman brew winget choco scoop snap flatpak apk port zypper dpkg rpm: works with installed programs
    cargo rustc rustup go gradle gradlew mvn mvnw dotnet msbuild make cmake ninja gcc g++ clang tsc javac java swift swiftc bazel just task rake bundle gem mix composer ant meson zig: builds or runs a project
    pytest jest vitest mocha tox nox ctest phpunit rspec playwright cypress coverage: runs tests
    ruff black isort mypy pylint flake8 eslint prettier biome pyright shellcheck pre-commit: checks or tidies code
    vite next nuxt webpack rollup esbuild parcel astro nodemon tsx ts-node storybook serve http-server flask uvicorn gunicorn hypercorn celery streamlit jupyter jupyter-lab ipython manage.py ng expo rails: runs a development program
    curl wget iwr irm invoke-webrequest invoke-restmethod start-bitstransfer httpie http https aria2c: fetches something from the internet or sends something there
    ssh sftp ftp telnet mosh tmux screen zellij: connects to another computer or terminal
    scp rsync robocopy rclone: copies files, also to other computers
    sed awk gawk patch: changes a text
    claude codex gemini aider opencode: starts a coding agent
    ollama ffmpeg ffprobe yt-dlp magick convert adb flutter pandoc protoc openssl ssh-keygen gpg nc ncat netcat socat nmap base64 certutil: does what it is told to
    source .: runs a script in this terminal
    systemctl service launchctl journalctl: works with services
    heroku vercel netlify fly flyctl firebase wrangler railway supabase cdk serverless: works with something that runs in the cloud
    ipconfig ip route nmcli hostnamectl timedatectl: shows or changes the network
""")
GIT = {**dict.fromkeys("status log diff show blame shortlog describe grep ls-files ls-tree ls-remote rev-parse rev-list cat-file name-rev whatchanged version help count-objects fsck range-diff cherry merge-base var check-ignore".split(), (FINE, "looks at the repository")), **{k: (CHANGES, v) for k, v in table("""
    add stage: marks files for the next commit
    commit: saves what is marked as a commit
    checkout switch: goes to another branch
    branch: works with branches
    stash: puts changes aside, or takes them back
    fetch: gets news from the server
    pull: gets the changes from the server and puts them into this branch
    push: sends commits to the server, where others can see them
    merge: puts another branch into this one
    rebase: writes the commits of this branch anew on top of another
    cherry-pick: copies a commit into this branch
    revert: makes a commit that takes an earlier one back
    reset: takes back what is marked or committed, and leaves the files alone
    restore: takes back changes in files
    tag: works with tags
    remote: works with the server addresses
    clone: copies a repository from a server
    init: makes a new repository here
    mv: moves a file
    rm: forgets a file from the next commit on, and leaves it here
    bisect worktree submodule notes am apply format-patch archive config lfs sparse-checkout maintenance gc reflog flow: works with the repository
""").items()}}
DELETES = set("rm ri del rd erase rmdir remove-item unlink shred srm rimraf sdelete sdelete64 trash trash-put del-cli".split())
FETCH = {"curl", "wget", "iwr", "irm", "invoke-webrequest", "invoke-restmethod", "start-bitstransfer", "aria2c", "bitsadmin", "http", "https", "httpie", "lynx"}
FETCHES = re.compile(r"(?i)\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod|download(?:string|file|data)\w*|start-bitstransfer|webclient|bitsadmin|httpclient|webrequest|aria2c|urlopen|urlretrieve|requests\.get)\b")
HIDES = re.compile(r"(?i)frombase64string|\bbase64\b[^|]*\s(?:-d|-D|--d\w*)\b|\bxxd\b[^|]*-\w*r|openssl\s+(?:enc|base64)[^|]*\s-d\b|certutil[^|]*-decode|\[char\]|\[convert\]::")
RUNS = {"bash", "sh", "zsh", "dash", "ksh", "ash", "fish", "tcsh", "csh", "powershell", "pwsh", "cmd", "python", "python2", "python3", "py", "node", "perl", "ruby", "php", "lua", "iex", "invoke-expression", "osascript", "deno", "bun"}
SHELLY = {"bash": "bash", "sh": "bash", "zsh": "bash", "dash": "bash", "ksh": "bash", "ash": "bash", "fish": "bash", "tcsh": "bash", "csh": "bash", "powershell": "powershell", "pwsh": "powershell", "cmd": "cmd"}
SQL = set("psql mysql mariadb sqlite sqlite3 sqlcmd clickhouse-client clickhouse cockroach duckdb bq pgcli mycli usql osql snowsql invoke-sqlcmd turso d1".split())
OUTSIDE = re.compile(r"(?i)^(?:.*[-_:])?(?:deploy|publish|release|production|prod|destroy|drop|nuke|wipe|reset|purge|unpublish)(?:[-_:].*)?$")
HARSH = re.compile(r"(?i)^[-/]{0,2}(?:delete|destroy|drop|wipe|purge|prune|erase|nuke|reset|flush\w*|uninstall|remove|format|force|revoke|terminate|kill|unregister|deactivate|disable|deploy|publish|upload|shutdown|factory-?reset)(?:[-_:]\w+)*$|^(?:db|migrate):(?:drop|reset|fresh|refresh|wipe|rollback)\b")
# Written with brackets in the names, so that no virus scanner takes this file for what it warns of.
NETS = [(re.compile(p, re.I), why) for p, why in (
    (r"([\w:]+)\s*\(\)\s*\{\s*\1\s*\|\s*\1\s*&", "starts itself again and again until the PC stands still"),
    (r"/dev/(?:tcp|udp)/", "opens a way into this PC from outside"),
    (r"amsi(?:[u]tils|[i]nitfailed|[c]ontext)|mimi[k]atz|sekur[l]sa|lsass\.dmp|comsvcs(?:\.dll)?\W+minidump", "goes around the virus protection or takes passwords out of Windows"))]
GUARD = re.compile(r"(?i)^(?:windefend|wdnissvc|wdfilter|sense|securityhealthservice|mpssvc|wscsvc|bfe|eventlog|ufw|firewalld|apparmor|auditd|fail2ban|clamav\w*)(?:\.service)?$")
ORDER = re.compile(r"(?is)\b(?:(drop)\s+(?:owned|table|database|schema|index|view|user|role|column|function|trigger|keyspace|collection)\b|(truncate)\s+(?:table\s+)?[\w\"`\[.]+|(delete)\s+from\s+[^;]*|(update)\s+[\w\"`\[\].]+\s+set\s+[^;]*|(dropdatabase|flushall|flushdb|(?:deletemany|remove)\s*\(\s*\{\s*\}|\.drop\(\)))")


def short(text, most=50):
    text = " ".join(str(text).split()).strip("'\"")
    return text if len(text) <= most else f"{text[:most // 2 - 2]} ... {text[3 - most // 2:]}"


def joined(words):
    """Words as a line of cmd again. What stood in quotes gets them back."""
    return " ".join(f'"{w.text}"' if w.quoted and re.search(r"[\s&|<>()]", w.text) else w.text for w in words)


class Verdict:
    """level, and all it does as (level, "deletes the file x"), in the order in which it happens."""

    def __init__(self, level, does):
        self.level, self.does = level, does

    def why(self, least=DANGEROUS):
        """What to warn of, the worst first."""
        return [text for level, text in sorted(self.does, key=lambda x: -x[0]) if level >= least]


class Judge:
    def __init__(self, shell):
        self.shell, self.does, self.deep, self.here = shell, [], 0, ""
        self.brackets = ()                             # what stands in brackets in the command that is looked at
        self.got, self.loaded = set(), False            # files that this very line fetched

    def add(self, level, text):
        if (level, text) not in self.does:
            self.does.append((level, text))

    # ---- a whole line --------------------------------------------------------------
    def line(self, text, shell, before=()):
        self.deep += 1
        if self.deep > 8 or len(self.does) > 200:
            raise Unclear("it is too deeply nested to follow")
        text = re.sub(r"\$\{IFS\}|\$IFS\b", " ", text) if shell == "bash" else text
        found, start = split(text, shell), 0
        for n, one in enumerate(found):
            if one.then != "|" or n == len(found) - 1:
                self.pipe(found[start:n + 1], shell, before)
                start = n + 1
        self.deep -= 1

    def pipe(self, commands, shell, above=()):
        """above: what is poured into all of it from outside the brackets it stands in."""
        for n, one in enumerate(commands):
            for x in one.inner:                         # what stands in brackets runs first
                self.line(x, shell, [*above, *commands[:n]])
            self.goes(one, shell)
            words = [w for x in one.words for w in (braces(x) if shell == "bash" else [x])]
            if words:
                self.brackets = one.inner
                self.command(words, shell, [*above, *commands[:n]], one)

    def goes(self, one, shell):
        """Where it writes to."""
        for how, to in one.into:
            if NOWHERE.match(to.text) or how == "<<<":
                continue
            if DISK.match(to.text):
                self.add(NEVER, "writes right over a whole drive")
            elif how == "<":
                if secret(to):
                    self.add(DANGEROUS, f"reads {short(to.text)}, where keys or passwords are kept")
            elif STARTS.search(to.text):
                self.add(DANGEROUS, f"changes {short(to.text)}, which decides what runs or who gets in")
            elif how == ">":
                self.add(DANGEROUS, f"replaces all that is in {short(to.text)} with what comes out")
            else:
                self.add(CHANGES, f"adds what comes out to {short(to.text)}")

    # ---- one command ---------------------------------------------------------------
    def command(self, words, shell, before=(), one=None):
        called = one is not None and one.called
        for _ in range(60):
            if not words:
                return
            first = words[0].text
            if shell == "bash" and re.match(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=", first) and not words[0].quoted:
                self.variable(words[0], len(words) > 1)
                words = words[1:]
                if not words:
                    self.add(CHANGES, "sets a variable")
                continue
            low = first.casefold()
            if low in ("then", "else", "elif", "do", "while", "until", "!", "{", "}", "fi", "done", "if", "time", "try", "finally") and shell == "bash":
                words = words[2 if low == "time" and len(words) > 1 and words[1].text == "-p" else 1:]
                continue
            if shell == "cmd" and (low.startswith("@") and len(low) > 1 or low in ("call", "@", "else")):
                words = words[1:] if low in ("call", "@", "else") else [word(first[1:], words[0].moving)] + words[1:]
                continue
            break
        else:
            raise Unclear("it is too long to follow")
        if low == "--%":
            raise Unclear("the rest of it is not read by PowerShell")
        if shell == "powershell" and not called and self.expression(words, shell, before):
            return
        if shell == "bash" and low in ("case", "select", "function", "coproc") or shell == "powershell" and low in ("function", "filter", "class", "workflow", "configuration", "enum", "using"):
            raise Unclear("it makes a small program of its own")
        if shell == "bash" and low in ("for", "esac") or shell == "powershell" and low in "if elseif else while foreach for do try catch finally switch return throw param begin process end break continue until".split() and (one is None or one.inner or low in ("return", "break", "continue")):
            return
        if shell == "cmd" and low == "for":
            at = next((n for n, w in enumerate(words) if w.text.casefold() == "do"), None)
            if at is None:
                raise Unclear("it has a loop that I cannot follow")
            for x in re.findall(r"\(([^)]*)\)", " ".join(w.text for w in words[:at])):
                if re.search(r"['`]", x):
                    self.line(x.strip("'`"), shell)
            return self.branches(joined(words[at + 1:]), shell)
        if shell == "cmd" and low == "if":
            rest = [w for w in words[1:] if w.text.casefold() not in ("/i", "not")]
            skip = 2 if rest and (rest[0].text.casefold() in ("exist", "defined", "errorlevel", "cmdextversion") or rest[0].text.endswith("==")) else 3 if len(rest) > 1 and (rest[1].text == "==" or rest[1].text.casefold() in ("equ", "neq", "lss", "leq", "gtr", "geq")) else 1
            return self.branches(joined(rest[skip:]), shell)
        if len(words) == 1 and first in ("()", "{}"):
            return
        if words[0].moving and any(FETCHES.search(x) for x in self.brackets):
            return self.add(NEVER, "runs code that comes straight from the internet, and nobody has seen it")
        if words[0].moving or not first or re.search(r"[*?\[\]\0]", first) and first not in ("[", "[[", "?"):
            raise Unclear("which program it starts is only decided while it runs")
        if shell == "cmd" and (m := re.match(r"(?i)(cmd|rd|rmdir|del|erase|dir|copy|xcopy|move|ren|cd|chdir|md|mkdir|echo|type|start|format|call|set|cls|shutdown|taskkill|reg|attrib|powershell|if|for)([/\\.:,].*)$", first)) and not re.match(r"(?i)\w+\.(?:exe|com|cmd|bat)\b", first):
            words = [word(m[1]), word(m[2], words[0].moving)] + words[1:]       # cmd reads rd/s/q as rd /s/q
            first = m[1]
        path = first.replace("\\", "/")
        name = re.sub(r"\.(?:exe|com|cmd|bat|ps1)$", "", path.rsplit("/", 1)[-1].casefold()) or path
        if not name.isascii():
            raise Unclear("the name of the program has unusual letters in it")
        if self.fetched(path):
            return self.add(NEVER, "runs a program that it has only just fetched from the internet, and nobody has looked at it")
        args = words[1:]
        does = getattr(self, "do_" + {**SAME, **dict.fromkeys(DELETES, "delete"), **dict.fromkeys(SQL, "sql"), **dict.fromkeys(FETCH, "fetch")}.get(name, re.sub(r"[^a-z0-9]", "_", name)), None)
        if re.match(r"\.{0,2}/|[a-z]:/", path.casefold()) and not (path.startswith(("/bin/", "/usr/")) or "/windows/" in path.casefold()) and not does and name not in LOOKS | MAKES or re.search(r"\.(?:ps1|bat|cmd|sh|msi)$", path.casefold()):
            self.add(DANGEROUS if self.loaded else CHANGES, f"runs {short(path.rsplit('/', 1)[-1])}" + (", right after something was fetched from the internet" if self.loaded else ""))
            return self.unknown(name, args)
        if NAMED_DISK.fullmatch(name):
            return self.add(NEVER, "wipes or rearranges a whole drive")
        if name in DANGER:
            return self.add(DANGEROUS, DANGER[name])
        if does:
            return does(name, args, shell, before, one)
        self.plain(name, args, shell)

    def variable(self, w, now=False):
        """A=b in front of a command, or for good. Some of them start a program, or put another one in the place of the one that is named."""
        name, _, value = w.text.partition("=")
        name = name.rstrip("+")
        if name in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT", "DYLD_INSERT_LIBRARIES", "BASH_ENV", "ENV", "PYTHONSTARTUP", "PERL5OPT", "RUBYOPT", "GIT_EXEC_PATH", "GIT_CONFIG_GLOBAL") or name.startswith("GIT_CONFIG_") or name == "NODE_OPTIONS" and re.search(r"-r\b|require|import|loader", value) \
                or name == "PATH" and now and not re.match(r"\$\{?PATH\b", value):
            self.add(DANGEROUS, f"sets {name}, and that puts other code into the programs it starts")
        elif value and (name in ("PAGER", "EDITOR", "VISUAL", "BROWSER", "LESSOPEN", "PROMPT_COMMAND", "RUSTC_WRAPPER") or re.fullmatch(r"GIT_\w*(?:PAGER|EDITOR|SSH|COMMAND|ASKPASS|DIFF)|MANPAGER", name)):
            if w.moving:
                raise Unclear("which program it starts is only decided while it runs")
            self.line(value, "bash")

    def fetched(self, text):
        """Is that a file which this very line fetched? Windows also finds setup.exe under the name setup."""
        last = re.split(r"[\\/]", text)[-1].casefold()
        return last in self.got or bool(last) and any(re.sub(r"\.(?:exe|com|cmd|bat|ps1|msi)$", "", x) == last for x in self.got)

    def branches(self, text, shell):
        """What stands behind "if" and "for" in cmd: a command, or (one) else (another)."""
        while text.strip():
            text = re.sub(r"(?i)^\s*else\b", "", text).strip()
            if not text.startswith("()"):               # what stood in brackets has been looked at already
                return self.line(text, shell) if text else None
            text = text[2:]

    def plain(self, name, args, shell):
        """A program without a rule of its own."""
        if name in LOOKS:
            if name == "where" and shell != "powershell":
                return self.add(FINE, LOOKS["which"])
            known = [w for w in args if secret(w)]
            shows = known and (LOOKS[name] in (LOOKS["cat"], LOOKS["grep"], LOOKS["echo"]) or name in ("diff", "cmp", "fc", "sort", "jq", "yq", "comm", "paste", "cut"))
            self.add(FINE, LOOKS[name])
            text = " ".join(w.text for w in args)
            if name in ("less", "more") and re.search(r"(?:^|\s)\+\S*!", text) or name == "man" and re.search(r"(?:^|\s)(?:-\w*[PH]|--pager|--html)", text) or name == "rg" and re.search(r"(?:^|\s)--(?:pre|hostname-bin)\b(?!-glob)", text) or name == "sort" and "--compress-program" in text:
                self.add(DANGEROUS, "starts another program from inside")
            if name in ("sort", "tree") and shell != "powershell" and any(re.match(r"-[a-zA-Z]*o|--output|/o$", w.text) for w in args):
                self.add(DANGEROUS, "replaces all that is in a file")
            if name == "date" and shell == "bash" and re.search(r"(?:^|\s)(?:-\w*s|--set)", text) or name == "hostname" and args and not args[0].text.startswith(("-", "/")):
                self.add(DANGEROUS, "changes the clock or the name of this PC")
            if name == "history" and re.search(r"(?:^|\s)-\w*[cdw]", text):
                self.add(DANGEROUS, "deletes from the list of your earlier commands, for good")
            if shows:
                self.add(DANGEROUS, f"shows {short(known[0].text)}, where keys or passwords are kept, on the screen")
            if any(place(w.text).startswith("env:") for w in args):
                self.add(DANGEROUS, "shows every variable of this terminal, and keys can be among them")
            return
        if name in MAKES:
            if any(re.match(r"--(?:to-c|checkpoint-a|use-c|remove-f|rsh|info-s|new-volume)|-TT", w.text) for w in args) or name in ("vim", "vi", "nvim", "ex") and any("!" in w.text or re.search(r"system\s*\(", w.text) for w in args) \
                    or name == "tar" and any(re.match(r"-[a-zA-Z]*[IF]", w.text) or not n and re.fullmatch(r"[a-zA-Z]*[IF][a-zA-Z]*", w.text) for n, w in enumerate(args)) or name == "zip" and any(re.match(r"-[a-zA-Z]*m", w.text) for w in args) or name == "7z" and (args and args[0].text == "d" or any(w.text.casefold() == "-sdel" for w in args)):
                self.add(DANGEROUS, "starts another program from inside, or deletes files afterwards")
            if any(re.match(r"--(?:allow-)?dangerously|--yolo$|--full-auto$", w.text) for w in args):
                self.add(DANGEROUS, "lets a coding agent do anything on this PC without asking")
            if name in ("base64", "openssl", "sed", "convert") and any(secret(w) for w in args):
                self.add(DANGEROUS, "reads a file where keys or passwords are kept")
            self.add(CHANGES, MAKES[name])
            if name in ("nvm", "fnm", "volta", "rustup", "tmux", "screen", "corepack"):
                self.unknown(name, args)
            if name == "tar" and any(DISK.match(w.text) for w in args):
                self.add(NEVER, "reads or writes right over a whole drive")
            return self.hands_on(args) if name not in ("code", "cursor", "nano", "emacs", "notepad", "subl", "claude", "codex", "gemini", "aider", "opencode") else None
        if m := re.fullmatch(r"([a-z]+)-([a-z][a-z0-9]+)", name) if shell == "powershell" else None:         # what a PowerShell command does is in its first word
            if m[1] in ("install", "update", "save") and m[2] in ("module", "script", "package"):
                return self.add(CHANGES, "gets a package for PowerShell, which may run code of its own")
            if m[1] != "publish" and m[2] in ("history", "variable", "module", "host", "alias", "transcript", "job", "psdrive"):
                return self.add(CHANGES, "tidies up in this terminal")
            if m[1] in ("get", "test", "measure", "show", "find", "compare", "search"):
                return self.add(FINE, f"looks at something ({short(name)})")
            if re.search(r"user|password|account|group|share|access|firewall|dns|netadapter|netip|netroute|vpn|bitlocker|remoting", m[2]):
                return self.add(DANGEROUS, f"is {short(name)}, and by its name it changes who gets in or how the network works")
            if m[1] in ("remove", "clear", "disable", "stop", "reset", "uninstall", "revoke", "dismount", "unregister", "suspend", "publish", "send", "block", "limit", "unprotect", "initialize", "repair", "restore", "undo"):
                return self.add(DANGEROUS, f"is {short(name)}, which I do not know, and by its name it takes something away or sends something out")
        self.add(CHANGES, f"starts {short(name)}, which I do not know")
        self.hands_on(args)
        if any(secret(w) for w in args):
            self.add(DANGEROUS, "gives it a file or a variable where keys or passwords are kept")
        self.unknown(name, args)

    def hands_on(self, args):
        """tmux new "rm x", entr rm x: a program without a rule here may well start what stands behind it, so a command in there counts as one."""
        for n, w in enumerate(args):
            if w.text.casefold() in DELETES or w.text in ("sudo", "doas") and n + 1 < len(args):
                return self.command(args[n:], "bash")
            first = (w.text.split() or [""])[0] if re.search(r"\s", w.text) else ""
            if first in DELETES or first in SHELLY or first in ("sudo", "doas", "shell"):
                self.line(w.text[6:] if first == "shell" else w.text, "bash")

    def unknown(self, name, args):
        hard = next((w.text for w in args if HARSH.match(w.text)), None)
        if hard:
            self.add(DANGEROUS, f"tells {short(name)} to {short(hard).lstrip('-/')} something, and I cannot tell how far that goes")

    def expression(self, words, shell, before):
        """PowerShell also takes sums, texts, variables and .NET calls where a command could stand. True: that was one."""
        first, w = words[0].text, words[0]
        if m := re.match(r"\$[\w:{}.\[\]]+?\s*([+*/-]?=)(?!=)(.*)", first):
            rest = ([word(m[2], w.moving)] if m[2] else []) + words[1:]
        elif first.startswith("$") and len(words) > 1 and re.match(r"[+*/-]?=(?!=)", words[1].text):
            rest = words[2:] if words[1].text.endswith("=") else [word(words[1].text.split("=", 1)[1], words[1].moving)] + words[2:]
        else:
            rest = None
        if rest is not None:
            self.add(CHANGES, "sets a variable")
            if m and m[2] and len(words) == 1 and not w.bare[-len(m[2]):].strip("\0"):
                return True                             # $x='a text': nothing in it is run
            if rest and not self.expression(rest, shell, before):
                self.command(rest, shell, before)
            return True
        if not (w.quoted or re.match(r"[$(\[@\d+-]|\{\}", first)) or first in ("[", "[["):
            return False
        text = " ".join(x.text for x in words)
        if first.startswith("$") and w.moving and len(words) == 1 and not re.search(r"[.(\[]", first) or first == "{}":
            if NAMES.search(first):
                self.add(DANGEROUS, "shows a key or a password on the screen")
            else:
                self.add(FINE, "shows a variable")
        elif re.search(r"(?i)::getenvironmentvariables", text):
            self.add(DANGEROUS, "shows every variable of this terminal, and keys can be among them")
        elif re.search(r"(?i)::getenvironmentvariable\(\s*['\"]?\w*(?:token|secret|passw|key)", " ".join([text, *self.brackets])) or re.search(r"(?i)::getenvironmentvariable", text) and any(re.search(r"(?i)token|secret|passw|_?key\b", x) for x in self.brackets):
            self.add(DANGEROUS, "shows a key or a password on the screen")
        elif FETCHES.search(text):
            self.loaded = True
            self.add(CHANGES, "fetches something from the internet")
        elif re.search(r"(?i)(?:\.|::)\w*(?:delete|kill|remove|start|shell|invoke|write|create|move|copy|replace|load|exec|open|encrypt|set\w+)\w*\(", text) or "::" in text and not re.match(r"(?i)\[(?:system\.)?(?:math|datetime|guid|int|string|version|environment|timespan|console)\]::", first):
            whole = re.search(r"(?i)delete|move", text) and next((x for part in self.brackets for x in re.findall(r"'([^']*)'|\"([^\"]*)\"", part) if big("".join(x))), None)
            self.add(NEVER if whole else DANGEROUS, f"deletes {short(''.join(whole))}, {big(''.join(whole))}" if whole else "calls a part of Windows directly, and I cannot tell what that does")
        else:
            self.add(FINE, "works something out")
        return True

    # ---- deleting ------------------------------------------------------------------
    def do_delete(self, name, args, shell, before, one, always=False):
        low = [w.text.casefold() for w in args]
        slashes = shell != "bash" or name in ("del", "rd", "erase")
        flag = lambda x: x.startswith("-") and len(x) > 1 or slashes and re.fullmatch(r"(?:/[a-z](?::[\w-]+)?)+", x)
        rec = always or name in ("rimraf", "del-cli")
        for x in low:
            if flag(x):
                bare = x.lstrip("-").split(":")[0]
                rec = rec or x.startswith("--") and len(bare) > 0 and ("recursive".startswith(bare)) or not x.startswith("--") and bare != "" and ("recurse".startswith(bare) or len(bare) < 6 and "r" in bare and set(bare) <= set("rfivdp")) or "/s" in x and x[0] == "/"
        if shell != "bash" and "-whatif" in low:
            return self.add(CHANGES, "only shows what it would delete")
        to, skip, rest = [], False, False
        for w, x in zip(args, low):
            if skip:
                skip = False
            elif x == "--":
                rest = True
            elif flag(x) and not rest:
                skip = x in ("-erroraction", "-ea", "-exclude", "-filter", "-warningaction", "-errorvariable", "-n", "-s") and shell != "bash"
                if m := re.match(r"-(?:p|pa|path|literalpath|lp):(.+)", x):
                    to.append(word(m[1], w.moving))
            else:
                parts = w.text.split(",") if shell == "powershell" else [w.text]
                to += [w] if len(parts) == 1 else [word(x, w.moving) for x in parts if x]
        if "--no-preserve-root" in low:
            return self.add(NEVER, "deletes everything on the drive")
        if not to:
            for one in before:                          # Get-ChildItem C:\ -Recurse | Remove-Item
                to += [w for w in one.words[1:] if not w.text.startswith("-") and re.search(r"[/\\~$%:]", w.text) and big(w.text, self.here)]
            if to:
                return self.add(NEVER, f"deletes what is in {short(to[0].text)}, {big(to[0].text, self.here)}")
            return self.add(DANGEROUS, "deletes whatever the part before it finds, for good" if before else "deletes files")
        for w in to:
            what, seen = big(w.text, self.here), short(w.text)
            glob = re.search(r"[*?\[]", w.text)
            if what and (rec or glob or name in ("shred", "srm") or w.text.casefold().startswith("hk")) or DISK.match(w.text):
                self.add(NEVER, f"deletes {seen}, {what or 'a whole drive'}")
            elif w.moving:
                self.add(DANGEROUS, f"deletes {'everything in ' if rec else ''}a place that only a variable names ({seen}), and if that is empty it can be far too much")
            elif place(w.text) in (".", "..", "*", ".*", "./*") or re.fullmatch(r"[./\\*]+", w.text):
                self.add(DANGEROUS, "deletes " + ("everything in the folder above" if ".." in w.text else "everything in the folder you are in") + (", with all folders in it" if rec else "") + ", for good")
            elif re.match(r"(?i)hk(?:lm|cu|cr|u|ey_\w+):?[\\/]|registry::", w.text):
                self.add(DANGEROUS, f"deletes {seen} from Windows' registry, for good")
            elif place(w.text).startswith("env:"):
                self.add(CHANGES, "forgets a variable of this terminal")
            elif rec:
                self.add(DANGEROUS, f"deletes {seen} and everything in it, for good")
            else:
                self.add(DANGEROUS, f"deletes {'all files that fit ' if glob else ''}{seen}, for good")

    def do_find(self, name, args, shell, before, one):
        if shell == "cmd" and (not args or args[0].quoted or args[0].text.startswith("/")):
            return self.add(FINE, "looks for a text")
        low = [w.text for w in args]
        start = [w for w in args[:next((n for n, x in enumerate(low) if x.startswith(("-", "(", "!"))), len(low))]] or [word(".")]
        self.add(FINE, "looks for files")
        picks = next((low[n + 1] for n, x in enumerate(low[:-1]) if x in ("-name", "-iname", "-path", "-regex")), "*").strip("*") != ""
        away = (lambda: self.add(DANGEROUS, f"deletes every file that fits in {short(start[0].text)} and all folders in it, for good")) if picks else lambda: self.do_delete("rm", start, shell, before, one, True)
        if "-delete" in low:
            away()
        for n, x in enumerate(low):
            if x in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = args[n + 1:next((k for k in range(n + 1, len(low)) if low[k] in (";", "+", "\\;")), len(low))]
                if inner and re.split(r"[\\/]", inner[0].text)[-1] in DELETES:
                    away()
                else:
                    self.command([word(w.text.replace("{}", start[0].text), w.moving) for w in inner], shell)
            elif x.startswith("-fprint") or x == "-fls":
                self.add(DANGEROUS, "replaces all that is in a file")

    # ---- programs that start another one -----------------------------------------------
    def after(self, args, takes=()):
        """The words behind the switches of such a program. takes: the switches that have a word of their own."""
        i = 0
        while i < len(args) and args[i].text.startswith("-") and len(args[i].text) > 1:
            if args[i].text == "--":
                return args[i + 1:]
            i += 1 + (args[i].text in takes)
        return args[i:]

    def do_sudo(self, name, args, shell, before, one):
        self.add(DANGEROUS, "runs with administrator rights, so nothing holds it back")
        self.command(self.after(args, ("-u", "-g", "-h", "-p", "-C", "-T", "-U", "-D", "--user", "--group")), shell, before)

    def do_runas(self, name, args, shell, before, one):
        self.add(DANGEROUS, "runs as another user, mostly an administrator")
        rest = [w for w in args if not w.text.startswith(("/", "-"))]
        if rest:
            self.line(rest[-1].text, "cmd")

    def do_su(self, name, args, shell, before, one):
        self.add(DANGEROUS, "becomes another user, mostly the administrator")
        self.script(args, "bash")

    def do_env(self, name, args, shell, before, one):
        if name == "printenv" and args:
            hit = any(NAMES.search("$" + w.text) for w in args)
            return self.add(DANGEROUS if hit else FINE, "shows a key or a password on the screen" if hit else "shows a variable")
        rest = self.after(args, ("-u", "-C", "--unset", "--chdir"))
        if any(w.text.startswith("-S") or w.text.startswith("--split") for w in args):
            raise Unclear("it takes a whole command out of one text")
        while rest and "=" in rest[0].text:
            self.variable(rest[0], len(rest) > 1)
            rest = rest[1:]
        if rest:
            return self.command(rest, shell, before)
        self.add(DANGEROUS, "shows every variable of this terminal, and keys can be among them")

    def do_set(self, name, args, shell, before, one):
        if not args and shell != "powershell":
            return self.do_env(name, args, shell, before, one)
        self.add(CHANGES, "sets something for this terminal")

    def do_export(self, name, args, shell, before, one):
        if not args or args[0].text == "-p":
            return self.do_env(name, [], shell, before, one)
        for w in args:
            self.variable(w)
        self.add(CHANGES, "sets something for this terminal")

    def do_wrap(self, name, args, shell, before, one):
        rest = self.after(args, dict(nice=("-n",), ionice=("-c", "-n", "-p"), stdbuf=("-i", "-o", "-e"), exec=("-a",), caffeinate=("-t", "-w"), time=("-f", "-o"), dotenv=("-f", "-e"),
                                     strace=("-o", "-e", "-p", "-s", "-a", "-u", "-E", "-P"), ltrace=("-o", "-e", "-p", "-s", "-a", "-u"), unshare=("-R", "-S", "-G")).get(name, ()))
        if name == "command" and any(w.text in ("-v", "-V") for w in args):
            return self.add(FINE, "says where a program is")
        if name == "exec" and not rest:
            return self.add(CHANGES, "changes where the output of this terminal goes")
        self.command(rest, shell, before)

    def do_timeout(self, name, args, shell, before, one):
        if any(w.text.casefold() == "/t" for w in args) or shell == "cmd":
            return self.add(FINE, "waits a little")
        self.command(self.after(args, ("-s", "-k", "--signal", "--kill-after"))[1:], shell, before)

    def do_watch(self, name, args, shell, before, one):
        self.line(" ".join(w.text for w in self.after(args, ("-n", "--interval"))), "bash")

    def do_xargs(self, name, args, shell, before, one):
        rest = self.after(args, ("-n", "-I", "-P", "-d", "-L", "-s", "-E", "-a", "--max-args", "--max-procs", "--delimiter"))
        if rest and rest[0].text.rsplit("/", 1)[-1] in DELETES:
            return self.do_delete(rest[0].text, [w for w in rest[1:] if w.text != "{}"], shell, before, one, True)
        if rest and rest[0].text.rsplit("/", 1)[-1] in RUNS and any(FETCHES.search(w.text) for x in before for w in x.words):
            return self.add(NEVER, "runs code that comes straight from the internet, and nobody has seen it")
        if any(w.text == "{}" and (not n or rest[n - 1].text in ("-c", "-e", "eval")) for n, w in enumerate(rest)):
            raise Unclear("what it runs is only put together while it runs")
        if rest:
            self.command(rest + [word("$1", True)], shell, before)

    def do_parallel(self, name, args, shell, before, one):
        rest = self.after(args, ("-j", "--jobs", "-a", "--arg-file", "-n", "-N", "-I", "--colsep", "--delay", "--timeout", "--joblog"))
        if not rest or rest[0].text.startswith(":::"):
            raise Unclear("it runs every line that it is given")
        if len(rest) == 1 and re.search(r"\s", rest[0].text):
            return self.line(rest[0].text, "bash")
        self.do_xargs(name, rest, shell, before, one)

    def do_fd(self, name, args, shell, before, one):
        self.add(FINE, "looks for files")
        at = next((n for n, w in enumerate(args) if re.fullmatch(r"-[a-zA-Z]*[xX]|--exec(?:-batch)?", w.text)), None)
        if at is not None:
            self.do_xargs(name, args[at + 1:], shell, before, one)

    def do_inside(self, name, args, shell, before, one):
        """flock FILE command, chroot FOLDER command."""
        rest = self.after(args, ("-w", "-E", "--timeout", "--wait"))[1:]
        if len(rest) > 1 and rest[0].text in ("-c", "--command"):
            return self.script(rest, "bash")
        self.command(rest, shell, before) if rest else self.add(CHANGES, f"starts {name}")

    def do_script(self, name, args, shell, before, one):
        self.add(CHANGES, "writes down all that this terminal shows")
        self.script(args, "bash")

    def do_split(self, name, args, shell, before, one):
        self.add(CHANGES, "cuts a file into smaller ones")
        for w in args:
            if w.text.startswith("--filter="):
                self.line(w.text[9:], "bash")

    def do_adb(self, name, args, shell, before, one):
        rest = self.after(args, ("-s", "-t", "-H", "-P"))
        self.add(CHANGES, "works with an Android device")
        if rest and rest[0].text in ("uninstall", "reboot", "root", "disable-verity", "sideload"):
            self.add(DANGEROUS, f"tells the Android device to {rest[0].text}")
        elif len(rest) > 1 and rest[0].text in ("shell", "exec-out"):
            self.line(" ".join(w.text for w in rest[1:]), "bash")

    def do_eval(self, name, args, shell, before, one):
        if any(FETCHES.search(x) or HIDES.search(x) for x in self.brackets):
            return self.add(NEVER, "runs code that comes straight from the internet or is scrambled, and nobody has seen it")
        if any(w.moving for w in args):
            raise Unclear("what it runs is only put together while it runs")
        self.line(" ".join(w.text for w in args), shell)

    def do_iex(self, name, args, shell, before, one):
        all_ = " ".join([*(x for c in [*before, one] if c for x in [*c.inner, *(w.text for w in c.words)])])
        if FETCHES.search(all_) or HIDES.search(all_) or self.loaded:
            return self.add(NEVER, "runs code that comes straight from the internet or is scrambled, and nobody has seen it")
        if before or not args or any(w.moving for w in args):
            raise Unclear("what it runs is only put together while it runs")
        self.add(DANGEROUS, "runs a text as a command")
        self.line(" ".join(w.text for w in args if not w.text.startswith("-")), "powershell")

    def do_run(self, name, args, shell, before, one):
        """bash, python, node, powershell ...: with a file, with -c, or with whatever is poured into it."""
        low, kind = [w.text for w in args], SHELLY.get(name)
        above = " | ".join(" ".join(w.text for w in x.words) + " " + " ".join(x.inner) for x in before)
        poured = " ".join([*(one.fed if one else ()), *(one.inner if one else ())])
        if kind == "powershell":
            return self.powershell(args, above, poured)
        if kind == "cmd":
            if one and any(how == "<" for how, _ in one.into):
                raise Unclear("cmd runs whatever is in that file")
            at = next((n for n, x in enumerate(low) if re.match(r"(?i)/[ckr]", x)), None)
            if at is None:
                return self.pours(name, above) if before else self.add(CHANGES, "opens another command line")
            rest = f"{low[at][2:]} {low[at + 1] if len(low) == at + 2 else joined(args[at + 1:])}".strip()
            return self.line(rest, "cmd") if rest else None
        flags = [x for x in low if x.startswith("-")]
        file = next((w for n, w in enumerate(args) if not w.text.startswith("-") and not (n and low[n - 1] in ("-W", "-X", "-r", "--require", "--rcfile", "--init-file", "-o", "-O"))), None)
        if any(x in ("--version", "-V", "--help", "-h", "-v") for x in low[:1]):
            return self.add(FINE, "tells about itself")
        code = next((n for n, x in enumerate(low) if (re.fullmatch(r"-[a-zA-Z]*c", x) if kind or name.startswith("py") else x in ("-e", "-p", "-r", "-E", "--eval", "--print", "eval", "-pe"))), None)
        if name.startswith("py") and "-m" in low[:4]:
            return self.module(args[low.index("-m") + 1:], shell)
        if code is not None and code + 1 < len(args):
            w = args[code + 1]
            if FETCHES.search(poured) or HIDES.search(poured) or w.moving and FETCHES.search(above) or not kind and FETCHES.search(w.text) and re.search(r"exec|eval|system", w.text):
                return self.add(NEVER, "runs code that comes straight from the internet or is scrambled, and nobody has seen it")
            if w.moving:
                raise Unclear("what it runs is only put together while it runs")
            if kind:
                return self.line(w.text, "bash")
            simple = re.fullmatch(r"\s*(?:import (?:sys|platform|json|math|os|time|torch|numpy)[; ]+)?(?:print|console\.log)\s*\((?!.*(?:environ|process\.env))[\w\s.+*/%'\",-]*(?:\(\))?\)?;?\s*", w.text)
            return self.add(CHANGES if simple else DANGEROUS, f"runs a small {name} program" + (" that puts something out" if simple else " that is written into the line, and I do not read those"))
        if file is None or file.text in ("-", "/dev/stdin", "<()") or before and kind and "-s" in flags:
            if poured and one and one.fed or before:
                return self.pours(name, above + poured)
            if FETCHES.search(poured) or HIDES.search(poured):
                return self.pours(name, poured)
            if one and any(how in ("<", "<<<") for how, _ in one.into):
                raise Unclear(f"{name} runs whatever is in that text")
            return self.add(CHANGES, f"opens {name}")
        if file.moving:
            raise Unclear("which file it runs is only decided while it runs")
        self.file(file, name)
        self.unknown(name, args)

    def file(self, file, name=""):
        last = re.split(r"[\\/]", file.text)[-1]
        if self.fetched(last) or re.match(r"(?i)https?:|\\\\", file.text):
            return self.add(NEVER, "runs a program that comes straight from the internet, and nobody has looked at it")
        self.add(DANGEROUS if self.loaded else CHANGES, f"runs {short(last)}" + (", right after something was fetched from the internet" if self.loaded else ""))

    def pours(self, name, above):
        if FETCHES.search(above) or HIDES.search(above):
            return self.add(NEVER, "runs code that comes straight from the internet or is scrambled, and nobody has seen it")
        self.add(DANGEROUS, f"hands a text to {name} and runs it")
        if name in SHELLY and (m := re.match(r"(?:echo|printf|write-output)\s+(.*)", above, re.I)):
            self.line(m[1], SHELLY[name])

    def powershell(self, args, above, poured):
        i = 0
        while i < len(args):
            x = args[i].text.casefold()
            bare = x.lstrip("-/").split(":")[0]
            if x[:1] in "-/" and bare:
                if bare in ("ec", "enc") or "encodedcommand".startswith(bare):
                    return self.add(NEVER, "runs a command that is scrambled, so nobody can see what it does")
                if bare in ("ep", "ex", "exec") or bare.startswith("ex") and "executionpolicy".startswith(bare):
                    if i + 1 < len(args) and args[i + 1].text.casefold() in ("bypass", "unrestricted"):
                        self.add(DANGEROUS, "switches off PowerShell's check of scripts for this run")
                    i += 2
                    continue
                if "command".startswith(bare):
                    rest = " ".join(w.text for w in args[i + 1:])
                    if FETCHES.search(poured) or rest.strip() == "-" and FETCHES.search(above):
                        return self.add(NEVER, "runs code that comes straight from the internet, and nobody has seen it")
                    if any(w.moving and w.text != "{}" for w in args[i + 1:]):
                        raise Unclear("what it runs is only put together while it runs")
                    return self.line(rest, "powershell") if rest and rest != "{}" else None
                if "file".startswith(bare):
                    return self.file(args[i + 1]) if i + 1 < len(args) else None
                if "windowstyle".startswith(bare) and i + 1 < len(args) and args[i + 1].text.casefold() in ("hidden", "h", "hid", "1"):
                    self.add(DANGEROUS, "runs without a window, so nobody sees it")
                i += 1 + (not any(k.startswith(bare) for k in ("noprofile", "nologo", "noninteractive", "noexit", "sta", "mta", "login", "help", "version")))
                continue
            if x == "-":
                return self.pours("powershell", above)
            return self.line(" ".join(w.text for w in args[i:]), "powershell")
        if above:
            return self.pours("powershell", above)
        self.add(CHANGES, "opens PowerShell")

    def module(self, args, shell):
        name = args[0].text.casefold() if args else ""
        if name == "http.server":
            return self.add(CHANGES, "lets everybody in this network look at the files of this folder in their browser")
        if name in ("json.tool", "this", "timeit", "calendar", "platform", "site", "sysconfig"):
            return self.add(FINE, "shows something")
        if name in ("venv", "virtualenv", "ensurepip"):
            return self.add(CHANGES, "makes a place for Python packages")
        self.command([word(name.split(".")[0], args[0].moving)] + args[1:], shell) if name else self.add(CHANGES, "opens python")

    def script(self, args, shell):
        at = next((n for n, w in enumerate(args) if re.fullmatch(r"-\w*c|--command", w.text)), None)
        if at is not None and at + 1 < len(args):
            if args[at + 1].moving:
                raise Unclear("what it runs is only put together while it runs")
            self.line(args[at + 1].text, shell)

    def do_start(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if "runas" in low:
            self.add(DANGEROUS, "starts it with administrator rights")
        if shell == "cmd":                              # start "title" /min program its words
            rest = args[1:] if args and args[0].quoted and len(args) > 1 else args
            while rest and rest[0].text.startswith("/"):
                rest = rest[1:]
        else:
            rest = [w for n, w in enumerate(args) if not re.match(r"-[A-Za-z]{2,}$", w.text) and not (n and re.match(r"-(?:verb|windowstyle|workingdirectory|credential|redirect\w+)$", low[n - 1]))]
            rest = [word(x, w.moving) for n, w in enumerate(rest) for x in re.split(r"[,\s]+" if n else ",", w.text) if x]
        if not rest:
            return self.add(CHANGES, "opens another window")
        if re.match(r"(?i)(?:https?|ms-settings|mailto):", rest[0].text):
            return self.add(CHANGES, f"opens {short(rest[0].text)}")
        if self.fetched(rest[0].text):
            return self.file(rest[0])
        self.command(rest, shell)

    def do_ssh(self, name, args, shell, before, one):
        rest = self.after(args, ("-i", "-p", "-l", "-L", "-R", "-D", "-o", "-F", "-J", "-b", "-c", "-E", "-m", "-W", "-w"))
        self.add(CHANGES, f"connects to {short(rest[0].text) if rest else 'another computer'}")
        if any("proxycommand" in w.text.casefold() or "localcommand" in w.text.casefold() for w in args):
            self.add(DANGEROUS, "starts another program on the way")
        if len(rest) > 1:
            self.line(" ".join(w.text for w in rest[1:]), "bash")

    def do_wsl(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if "--unregister" in low:
            return self.add(NEVER, "deletes a whole Linux with all files in it")
        if any(x in ("-l", "--list", "--status", "--version", "-v") for x in low):
            return self.add(FINE, "looks at Linux on this PC")
        rest = self.after(args, ("-d", "--distribution", "-u", "--user", "--cd", "-e", "--exec"))
        if "-e" in low or "--exec" in low:
            rest = args[(low.index("-e") if "-e" in low else low.index("--exec")) + 1:]
        self.line(" ".join(w.text for w in rest), "bash") if rest and not any(w.moving for w in rest) else self.command(rest, "bash") if rest else self.add(CHANGES, "opens Linux")

    def do_npx(self, name, args, shell, before, one):
        call = next((n for n, w in enumerate(args) if re.fullmatch(r"-c|--call(?:=.*)?", w.text)), None)
        if call is not None and self.after(args, ("-p", "--package"))[:1] in ([], args[call + 1:call + 2]):        # npx -c "a whole line"
            text = args[call] if "=" in args[call].text else (args[call + 1:] or [word("")])[0]
            if text.moving:
                raise Unclear("what it runs is only put together while it runs")
            return self.line(text.text.split("=", 1)[1] if text is args[call] else text.text, "bash")
        rest = self.after(args, ("-p", "--package", "-c", "--from", "--with", "--python"))
        if not rest:
            return self.add(CHANGES, "runs a package")
        what = re.sub(r"(?<=.)@[\w.^~-]+$", "", rest[0].text)
        self.add(CHANGES, f"fetches the package {short(what)} if it is not here yet, and runs it")
        if any(re.match(r"(?i)https?:|git\+", w.text) for w in rest[:1]):
            self.add(NEVER, "runs code that comes straight from the internet, and nobody has seen it")
        elif any(re.match(r"(?i)(?:--\w+=)?(?:https?:|git\+)", w.text) for w in args[:len(args) - len(rest)]):
            self.add(DANGEROUS, "installs code from an address instead of the usual place")
        inner = what.rsplit("/", 1)[-1]
        if inner.casefold() in MAKES or getattr(self, "do_" + SAME.get(inner, inner), None) or inner in DELETES:
            self.command([word(inner, rest[0].moving)] + rest[1:], shell)
        else:
            self.unknown(inner, rest[1:])
            self.hands_on(rest[1:])

    def do_trap(self, name, args, shell, before, one):
        self.add(CHANGES, "runs something when this terminal closes or is interrupted")
        if args and not args[0].moving:
            self.line(args[0].text, "bash")
        elif args:
            raise Unclear("what it runs is only put together while it runs")

    def do_deno(self, name, args, shell, before, one):
        if any(w.text in ("eval", "-e", "--eval", "-p", "--print") for w in args[:2]):
            return self.add(DANGEROUS, f"runs a small {name} program that is written into the line, and I do not read those")
        if any(re.match(r"(?i)https?:", w.text) for w in args):
            return self.add(NEVER, "runs a program that comes straight from the internet, and nobody has looked at it")
        self.add(CHANGES, "runs a JavaScript program or works with its packages")

    # ---- the internet ----------------------------------------------------------------
    def do_fetch(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if name == "bitsadmin":
            return self.add(NEVER, "fetches a file in a way that is mostly used by malware")
        url = next((w.text for w in args if re.match(r"(?i)https?://", w.text)), None) or next((w.text for w in args if re.match(r"(?:[\w-]+\.)+[a-z]{2,}(?:[/:]|$)|localhost\b", w.text) and not w.text.startswith("-")), "")
        server = re.sub(r"^[a-z]+://(?:[^/@]*@)?", "", url).split("/")[0]
        names = [args[n + 1].text for n, x in enumerate(low[:-1]) if x in ("-o", "--output", "--output-document", "-outfile", "-destination", "-out") or name == "wget" and x == "-o"] + [to.text for how, to in (one.into if one else ()) if how in (">", ">>")]
        names += [x.split("=", 1)[1] for x in low if x.startswith(("--output=", "--output-document="))] + [url.split("?")[0].rsplit("/", 1)[-1]]
        self.got |= {re.split(r"[\\/]", x)[-1].casefold() for x in names if x and x not in ("-",)} - {"", server.casefold()}
        for x in names:
            if DISK.match(x):
                self.add(NEVER, "writes right over a whole drive")
            elif STARTS.search(x) and "://" not in x:
                self.add(DANGEROUS, f"changes {short(x)}, which decides what runs or who gets in")
        near = re.match(r"(?i)(?:localhost|127\.|\[?::1|0\.0\.0\.0)", server)
        self.loaded = self.loaded or not near
        sends = any(re.fullmatch(r"-d|--data\S*|-f|--form\S*|-t|--upload-file|-body|--post-\S+|--json", x) or re.match(r"-d.+|(?:-xpost|-xput)", x) or x in ("post", "put", "patch") for x in low)
        self.add(CHANGES, f"{'sends something to' if sends else 'fetches something from'} {short(server) or 'the internet'}")
        if any(x in ("delete", "-xdelete") for x in low):
            self.add(DANGEROUS, f"tells {short(server) or 'a server'} to delete something")
        if any(secret(w) for w in args):
            self.add(DANGEROUS, "sends a key, a password or a file that keeps them over the internet")

    def do_copies(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        self.add(CHANGES, MAKES[name])
        for n, w in enumerate(args[:-1]):               # the program that makes the connection
            if name == "rsync" and re.fullmatch(r"-[a-zA-Z]*e", w.text) or name in ("scp", "sftp") and w.text == "-S":
                self.line(args[n + 1].text, "bash")
        for w in args:
            if name == "rsync" and re.match(r"--rs(?:h|ync-path)=", w.text):
                self.line(w.text.split("=", 1)[1], "bash")
        if any("proxycommand" in x or "localcommand" in x for x in low):
            self.add(DANGEROUS, "starts another program on the way")
        if name == "robocopy" and {"/mir", "/purge", "/move", "/mov"} & set(low) or name == "rsync" and any(x.startswith("--del") or x == "--remove-source-files" for x in low) or name == "rclone" and low[:1] and low[0] in ("sync", "delete", "purge", "move", "deletefile", "cleanup"):
            self.add(DANGEROUS, "deletes files at the one end that are not at the other")
        if any(secret(w) for w in args) and any(re.match(r"[\w.@-]{2,}:(?!\\)", w.text) for w in args):
            self.add(DANGEROUS, "sends a file that keeps keys or passwords to another computer")

    def do_moves(self, name, args, shell, before, one):
        to = [w for w in args if not w.text.startswith("-")]
        self.add(CHANGES, MAKES[name])
        if name in ("mv", "move", "move-item", "mi") and to:
            if NOWHERE.match(to[-1].text):
                self.add(DANGEROUS, "moves files to nowhere, and that deletes them")
            for w in to[:-1]:
                if what := big(w.text, self.here):
                    self.add(NEVER, f"moves {short(w.text)}, {what}, away")
        if name in ("ren", "rename", "rename-item", "rni") and to and (what := big(to[0].text, self.here)):
            self.add(NEVER, f"gives {short(to[0].text)}, {what}, another name")
        if len(to) > 1 and NOWHERE.match(to[0].text):
            self.add(DANGEROUS, f"empties {short(to[-1].text)}")
        if to and DISK.match(to[-1].text):
            self.add(NEVER, "writes right over a whole drive")
        elif len(to) > 1 and re.match(r"(?:[a-z]:/(?:windows|program files)|/(?:etc|usr|s?bin|lib|boot|system|library))(?:/|$)", place(to[-1].text, self.here)):
            self.add(DANGEROUS, f"puts something into {short(to[-1].text)}, a folder of the system")
        elif len(to) > 1 and STARTS.search(to[-1].text):
            self.add(DANGEROUS, f"changes {short(to[-1].text)}, which decides what runs or who gets in")

    def do_goes(self, name, args, shell, before, one):
        to = next((w for w in args if not w.text.startswith("-") and w.text.casefold() != "/d"), None)
        self.add(CHANGES, MAKES[name])
        self.here = "~" if to is None and shell == "bash" else place(to.text, self.here) if to and not to.moving and name not in ("popd", "pop-location") else to.text if to and big(to.text) else ""

    def do_netcat(self, name, args, shell, before, one):
        self.add(CHANGES, "opens a connection")
        if any(secret(w) for x in before for w in x.words):
            self.add(DANGEROUS, "sends a file that keeps keys or passwords to another computer")
        if any(re.fullmatch(r"-\w*[ec]\w*|--(?:sh-)?exec", w.text) for w in args) or "exec:" in " ".join(w.text for w in args).casefold():
            self.add(NEVER, "opens a way into this PC from outside")

    def do_trick(self, name, args, shell, before, one):
        """Parts of Windows that are there for something else, and that malware uses to get in."""
        text = " ".join(w.text for w in args)
        if name == "wmic" and re.search(r"(?i)\bcall\s+(?!create)", text):
            return self.add(DANGEROUS, "changes or removes a part of Windows or a program")
        if name in ("mshta", "wmic") or re.search(r"(?i)https?:|javascript:|/i:|-urlcache|-decode|scrobj", text):
            return self.add(NEVER if name != "wmic" or re.search(r"(?i)create|delete|http", text) else CHANGES, "uses a part of Windows the way malware does, to run something unseen" if name != "wmic" or re.search(r"(?i)create|delete|http", text) else "asks Windows about this PC")
        self.add(DANGEROUS if name != "certutil" else CHANGES, "runs a part of Windows, and I cannot tell what comes of it")

    # ---- git ------------------------------------------------------------------------
    def do_git(self, name, args, shell, before, one):
        i = 0
        while i < len(args) and args[i].text.startswith("-"):
            x = args[i].text
            if x in ("--version", "--help", "-v", "-h"):
                return self.add(FINE, "tells about git")
            value = args[i + 1].text if i + 1 < len(args) else ""
            if x.startswith("-c") and re.search(r"(?i)alias\.|command|pager|editor|fsmonitor|hookspath|helper|program|textconv|external|sslverify|include|insteadof|proxy|!", x[2:] + value) or x.startswith(("--exec-path=", "--config-env")):
                self.add(DANGEROUS, "makes git start another program")
            i += 1 + (x in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix"))
        if i >= len(args):
            return self.add(FINE, "shows the help of git")
        sub, rest = args[i].text.casefold(), args[i + 1:]
        if args[i].moving:
            raise Unclear("what git should do is only decided while it runs")
        opts, more = [], []
        for w in rest[:next((n for n, w in enumerate(rest) if w.text == "--"), len(rest))]:
            (opts if w.text.startswith("-") else more).append(w.text)
        dashed = "--" in [w.text for w in rest]
        long = lambda full, least=3: any(x.startswith("--") and len(x) >= least + 2 and full.startswith(x.split("=")[0]) for x in opts)
        tiny = lambda c: any(re.fullmatch(r"-[A-Za-z]+", x) and c in x for x in opts)
        first = more[0].casefold() if more else ""
        level, says = GIT.get(sub, (CHANGES, f"tells git to {short(sub)}, which I do not know"))
        lost = None
        if sub == "reset" and long("--hard", 1):
            lost = "throws away every change that is not committed, for good"
        elif sub == "clean" and not (tiny("n") or long("--dry-run")):
            lost = "deletes every file that git does not know, for good" + (", also the ignored ones, such as settings" if tiny("x") or tiny("X") else "")
        elif sub == "clean":
            level, says = FINE, "shows which files git would delete"
        elif sub == "checkout" and (long("--force") or tiny("f") or dashed or any(x == "." or x.startswith(("./", ":/")) or re.search(r"\w\.[A-Za-z]\w*$|/$", x) for x in more) or len(more) > 1 and not any(tiny(x) for x in "bBt") and not long("--orphan") and not long("--track")) or sub == "switch" and (long("--force") or tiny("f") or long("--discard-changes")):
            lost = "throws away changes in files that are not committed, for good"
        elif sub == "restore" and (not long("--staged") and not tiny("S") or long("--worktree") or tiny("W")):
            lost = "throws away changes in files that are not committed, for good"
        elif sub == "branch" and (tiny("D") or long("--delete") and long("--force")):
            lost = f"deletes the branch {short(first)}, also when its commits are nowhere else"
        elif sub == "branch" and not opts and not more:
            level, says = FINE, "lists the branches"
        elif sub == "push":
            if long("--force") or long("--force-with-lease") or long("--force-if-includes") or tiny("f") or any(x.startswith("+") for x in more):
                lost = "replaces the commits on the server, so work of others can be lost there"
            elif long("--delete") or tiny("d") or any(x.startswith(":") and len(x) > 1 for x in more):
                lost = "deletes a branch or a tag on the server"
            elif long("--mirror") or long("--prune", 4):
                lost = "makes the server the same as this PC, and deletes there what is not here"
            elif any(x.startswith("--receive-pack") or x.startswith("--exec") for x in opts):
                lost = "makes git start another program"
        elif sub == "stash" and first in ("drop", "clear"):
            lost = "deletes changes that were put aside" + (", all of them" if first == "clear" else "") + ", for good"
        elif sub == "stash" and first in ("list", "show"):
            level, says = FINE, "looks at the changes that were put aside"
        elif sub == "reflog" and first in ("expire", "delete") or sub == "gc" and long("--prune") or sub == "prune":
            lost = "deletes what git keeps for getting lost work back"
        elif sub in ("filter-branch", "filter-repo", "replace") or sub == "update-ref":
            lost = "writes the history of the repository anew"
        elif sub == "worktree" and first == "remove" or sub == "submodule" and first in ("deinit", "foreach"):
            lost = "deletes a working folder, or runs a command in each"
        elif sub == "rm" and not long("--cached"):
            lost = "deletes files here and in the next commit"
        elif sub == "tag" and (tiny("d") or long("--delete")) or sub == "remote" and first in ("remove", "rm", "prune"):
            lost = "deletes " + ("a tag" if sub == "tag" else "a server address")
        elif sub == "remote" and first in ("", "show", "get-url"):
            level, says = FINE, "shows the server addresses"
        elif sub == "commit" and long("--amend"):
            says = "changes the last commit instead of making a new one"
        elif sub == "config":
            if any(re.search(r"(?i)alias\.|command|pager|editor|fsmonitor|hookspath|helper|program|textconv|external|include|templatedir|attributesfile", x) for x in more) and len(more) > 1:
                lost = "makes git start another program from now on"
            elif len(more) > 1 and any(re.search(r"(?i)sslverify|insteadof|proxy", x) for x in more):
                lost = "changes from where git gets things, or whether it checks who is there"
            elif long("--unset", 4) or long("--remove-section", 4):
                says = "changes the settings of git"
            elif long("--list") or tiny("l") or len(more) == 1:
                level, says = FINE, "looks at the settings of git"
            else:
                says = "changes the settings of git"
        elif sub == "credential":
            lost = "shows the password for the server on the screen"
        elif sub == "bisect" and first == "run" or sub == "rebase" and (long("--exec") or tiny("x")):
            lost = "runs a command for each commit"
        elif sub in ("add", "stage") and any(secret(w) for w in rest):
            lost = "puts a file that keeps keys or passwords into the repository, where others can see it later"
        elif sub in ("add", "stage") and (tiny("f") or long("--force")):
            says = "marks files for the next commit, also ignored ones"
        elif sub in ("grep", "diff", "log", "show") and any(x.startswith(("-O", "--open-files-in-pager", "--output=")) or x == "--output" for x in opts):
            lost = "starts another program or writes over a file"
        elif sub == "clone":
            self.loaded = True
            if any("ext::" in x or x.startswith("-") for x in more) or any(x.startswith(("--upload-pack", "-u", "-c", "--config")) for x in opts):
                lost = "makes git start another program"
        if sub in ("fetch", "pull", "push", "clone", "ls-remote", "archive", "fetch-pack", "send-pack") and (any(x.startswith(("--upl", "--rec", "--exec")) and not x.startswith("--recurse") for x in opts) or any("ext::" in x for x in more)) or sub in ("difftool", "mergetool") and (tiny("x") or long("--extcmd")):
            lost = "makes git start another program"
        elif not lost and (sub == "branch" and (tiny("f") or tiny("C") or long("--force")) or sub == "checkout" and tiny("B") or sub == "switch" and (tiny("C") or long("--force-create", 7))):
            lost = "moves a branch that may be there already, and commits that only it had are hard to find again"
        elif not lost and (sub == "reset" and (long("--merge") or long("--keep")) or sub == "read-tree" and long("--reset") or sub == "checkout-index" and tiny("f")):
            lost = "puts files back to another commit, and changes in them can be lost for good"
        elif sub == "submodule" and first == "update" and (long("--force") or tiny("f")):
            lost = "throws away changes in the repositories inside this one, for good"
        elif sub == "send-email":
            lost = "sends mails"
        elif sub == "daemon":
            lost = "lets everybody in this network get the repository"
        self.add(DANGEROUS, lost) if lost else self.add(level, says)

    def do_gh(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args if not w.text.startswith("-")][:3]
        all_ = " ".join(w.text for w in args)
        if low[:2] == ["auth", "token"] or low[:1] == ["auth"] and "--show-token" in all_ or low[:1] == ["auth"] and re.search(r"\s-t\b", all_):
            return self.add(DANGEROUS, "shows the key to your GitHub account on the screen")
        if low[:1] == ["api"] and re.search(r"(?i)(?:-X|--method)[ =]?(?:DELETE|PUT|PATCH|POST)|\s-[fF]\s|--(?:raw-)?field|--input|mutation", all_):
            return self.add(DANGEROUS, "changes something on GitHub directly")
        if len(low) > 1 and low[1] in ("delete", "merge", "close", "archive", "transfer", "rename", "remove", "set", "edit", "lock", "cancel", "disable", "sync") or low[:2] in (["release", "create"], ["release", "upload"], ["workflow", "run"], ["gist", "create"]):
            return self.add(DANGEROUS, f"does a {low[0]} {low[1]} on GitHub, where others see it")
        if low[:1] in (["ssh-key"], ["gpg-key"]) and low[1:2] == ["add"] or low[:2] == ["repo", "create"] and "--public" in all_:
            return self.add(DANGEROUS, "changes who gets into your GitHub account, or shows this to the whole world")
        if low[:1] == ["alias"] or low[:2] == ["extension", "install"]:
            return self.add(DANGEROUS, "gives the GitHub program something new to run")
        self.add(CHANGES if len(low) > 1 and low[1] in ("create", "comment", "review", "checkout", "clone", "ready", "reopen", "rerun", "fork", "download", "login", "logout", "refresh", "switch", "add") else FINE, "works with GitHub")

    # ---- containers and the cloud -------------------------------------------------------
    def do_docker(self, name, args, shell, before, one):
        rest = self.after(args, ("-H", "--host", "-c", "--context", "--config", "-l", "--log-level", "-f", "--file", "-p", "--project-name", "--profile", "--env-file"))
        if name.endswith("-compose"):
            rest = [word("compose")] + rest
        low = [w.text.casefold() for w in rest]
        sub, opts = low[0] if low else "", set(low)
        if sub == "compose":
            inner = self.after(rest[1:], ("-f", "--file", "-p", "--project-name", "--profile", "--env-file", "--project-directory"))
            sub = inner[0].text.casefold() if inner else ""
            if sub == "down" and any(x in opts or any(y.startswith(x + "=") for y in opts) for x in ("-v", "--volumes", "--rmi")):
                return self.add(DANGEROUS, "stops the containers and deletes their data, for good")
            if sub == "config":
                return self.add(DANGEROUS, "shows the whole set-up on the screen, with the keys in it")
            if sub in ("ps", "logs", "ls", "images", "top", "version", ""):
                return self.add(FINE, "looks at the containers")
            if sub == "rm":
                return self.add(DANGEROUS, "deletes containers")
            if sub in ("exec", "run"):
                rest, low = inner, [w.text.casefold() for w in inner]
            else:
                return self.add(CHANGES, dict(up="starts the containers of this project", down="stops the containers of this project and takes them away", build="builds the containers", restart="starts the containers again", stop="stops the containers").get(sub, "works with the containers of this project"))
        second = low[1] if len(low) > 1 else ""
        if low[:2] == ["system", "reset"]:
            return self.add(DANGEROUS, "deletes all containers, images and their data, for good")
        if "prune" in low[:3]:
            return self.add(DANGEROUS, "deletes everything in Docker that is not in use right now" + (", also the data in volumes" if "volume" in low[:1] or "--volumes" in opts else "") + ", for good")
        if sub in ("rm", "rmi") or second in ("rm", "remove") and sub in ("volume", "image", "container", "network", "builder", "context", "secret", "config", "stack", "service"):
            return self.add(DANGEROUS, f"deletes {'the data of a container' if sub == 'volume' else 'images' if sub in ('rmi', 'image') else 'containers' if sub in ('rm', 'container') else 'something'} in Docker, for good")
        if sub == "push" or sub == "image" and second == "push":
            return self.add(DANGEROUS, "publishes an image, where others can get it")
        if sub in ("ps", "images", "logs", "inspect", "version", "info", "stats", "top", "port", "history", "search", "diff", "events", "") or second in ("ls", "list", "inspect"):
            return self.add(FINE, "looks at the containers")
        if sub in ("run", "exec", "create"):
            text = " ".join(low)
            self.add(CHANGES, "runs something in a container")
            if re.search(r"--privileged|--pid[= ]host|docker\.sock|(?:-v|--volume|source=|src=)[ =]?(?:/|[a-z]:[\\/]?|~|\$home):", text):
                self.add(DANGEROUS, "gives the container the run of this whole PC")
            takes = "-v --volume -p --publish -e --env --name -w --workdir -u --user --network --net -m --memory --mount --env-file --entrypoint -l --label --platform --gpus --cpus --restart -h --hostname --add-host --shm-size --pull --device".split()
            inside = self.after(rest[1:], takes)[1:]
            entry = next((rest[n + 1] if w.text == "--entrypoint" else word(w.text[13:], w.moving) for n, w in enumerate(rest[:-1]) if w.text == "--entrypoint" or w.text.startswith("--entrypoint=")), None)
            inside = [entry] + inside if entry and entry.text else inside
            if inside:
                self.command(inside, "bash")
            return
        self.add(CHANGES, "works with containers")

    def do_kubectl(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        plain = [x for x in self.words(low, ("-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "-l", "-o", "--output", "-f"))]
        sub, second = (plain + ["", ""])[:2]
        if "secret" in second and sub in ("get", "describe") and any(x.startswith(("-o", "--output")) for x in low) or sub == "config" and "--raw" in low:
            return self.add(DANGEROUS, "shows keys or passwords of the cluster on the screen")
        if sub in ("get", "describe", "logs", "version", "top", "explain", "api-resources", "api-versions", "cluster-info", "diff", "auth", "events", "wait", "") or sub == "config" and second in ("view", "get-contexts", "current-context", "get-clusters") or sub == "rollout" and second in ("status", "history"):
            return self.add(FINE, "looks at the cluster")
        if any(x.startswith("--dry-run") and x != "--dry-run=none" for x in low):
            return self.add(CHANGES, "only tries out a change to the cluster")
        if sub in ("config", "port-forward", "proxy", "completion", "kustomize", "krew"):
            return self.add(CHANGES, "sets up the way to the cluster")
        self.add(DANGEROUS, {"delete": "deletes things in the cluster, and what runs there stops", "apply": "changes what runs in the cluster, right away", "exec": "runs a command in the cluster", "drain": "empties a machine of the cluster"}.get(sub, f"changes the cluster with {short(sub)}, right away"))

    @staticmethod
    def words(low, takes):
        out, skip = [], False
        for x in low:
            if skip:
                skip = False
            elif x.startswith("-"):
                skip = x in takes
            else:
                out.append(x)
        return out

    def do_helm(self, name, args, shell, before, one):
        sub = (self.words([w.text.casefold() for w in args], ("-n", "--namespace", "--kube-context")) + [""])[0]
        looks = sub in ("list", "ls", "status", "history", "show", "template", "lint", "version", "search", "get", "dependency", "repo", "pull", "create", "")
        self.add(CHANGES if looks else DANGEROUS, "works with the parts of a cluster" if looks else "changes or deletes what runs in the cluster, right away")

    def do_terraform(self, name, args, shell, before, one):
        plain = self.words([w.text.casefold() for w in args], ())
        sub, second = (plain + ["", ""])[:2]
        if sub in ("destroy", "down") or any(w.text in ("-destroy", "--destroy") for w in args) and sub != "plan":
            return self.add(DANGEROUS, "tears down the servers and data that it looks after, for good")
        if sub in ("apply", "up", "import", "taint", "untaint", "force-unlock", "refresh", "deploy", "cancel", "run", "run-all") or sub == "state" and second not in ("list", "show", "pull") or sub in ("workspace", "stack") and second in ("delete", "rm"):
            return self.add(DANGEROUS, "changes real servers in the cloud, which can cost money or stop what runs")
        if sub == "output" and any("json" in w.text or "raw" in w.text for w in args):
            return self.add(DANGEROUS, "shows all results on the screen, also the secret ones")
        self.add(FINE if sub in ("version", "validate", "show", "providers", "output", "graph", "state") else CHANGES, "looks at the plan for the servers" if sub in ("plan", "preview") else "works on the set-up for the servers")

    def do_cloud(self, name, args, shell, before, one):
        text = " ".join(w.text.casefold() for w in args)
        if name == "vercel" and (not args or args[0].text.startswith("--prod")):
            text = "deploy"
        if re.search(r"(?:^| )(?:configure (?:get|export)|sts get-session|get-secret-value|print-(?:access|identity)-token|get-access-token|secret show|versions access|get-login-password|decrypt)|with-decryption|keys list", text):
            return self.add(DANGEROUS, "shows a key to your cloud account on the screen")
        if re.search(r"(?:^| )(?:\w+-)*(?:delete|terminate|rm|rb|destroy|remove|purge|create|update|put|deploy|modify|stop|start|reboot|restart|attach|detach|revoke|authorize|set|add|import|reset|run|up|invoke|publish|scale|promote|rollback|disable|enable|sync|mv|cancel|release|secrets|env)(?:-\w+)*(?= |$|:)|:(?:destroy|reset|delete|remove|set|unset|restart|transfer)\b", text):
            return self.add(DANGEROUS, "changes something in the cloud, where it can cost money or stop what others use")
        self.add(CHANGES, "works with your cloud account")

    # ---- packages ----------------------------------------------------------------------
    def do_npm(self, name, args, shell, before, one):
        if name == "bun" and any(re.match(r"(?i)https?:|(?:-e|--eval|-p|--print)$", w.text) for w in args[:2]):
            return self.do_deno(name, args, shell, before, one)
        low = [w.text.casefold() for w in args]
        plain = self.words(low, ("--prefix", "-w", "--workspace", "--filter", "-C", "--cwd", "--dir"))
        sub, second = (plain + ["", ""])[:2]
        if sub in ("publish", "unpublish", "deprecate", "owner", "access", "dist-tag", "star") or sub == "npm" and second in ("publish",):
            if "--dry-run" in low:
                return self.add(CHANGES, "only tries out publishing")
            return self.add(DANGEROUS, "publishes this package for the whole world, and a version number cannot be used twice" if sub != "unpublish" else "takes a package away from everybody who uses it")
        if sub in ("exec", "x", "dlx", "create", "init") and second:
            return self.do_npx(name, args[low.index(sub) + 1:], shell, before, one)
        if sub in ("token",) or sub == "config" and re.search(r"token|auth|password", " ".join(low)):
            return self.add(DANGEROUS, "shows or changes the key to your account")
        if sub in ("run", "run-script", "rum", "start", "test", "t", "stop", "restart") or name in ("pnpm", "yarn", "bun") and sub not in ("add", "install", "i", "remove", "rm", "up", "update", "upgrade", "why", "outdated", "list", "ls", "audit", "link", "cache", "config", "store", ""):
            script = second if sub in ("run", "run-script", "rum") else sub
            self.add(CHANGES, f"runs {short(script) or 'a script'} from this project's package file")
            if OUTSIDE.match(script or ""):
                self.add(DANGEROUS, f"is called {short(script)}, so it can reach further than this PC, or delete something")
            return
        if sub in ("ls", "list", "outdated", "view", "info", "show", "why", "explain", "root", "prefix", "whoami", "help", "doctor", "search", "fund") or not sub:
            return self.add(FINE, "looks at the packages")
        said = dict(install="gets packages, which may run code of their own while they are installed", ci="deletes the installed packages and gets them anew", uninstall="takes packages out", remove="takes packages out", login="signs in", version="gives this project a new version number")
        self.add(CHANGES, said.get({"i": "install", "add": "install", "rm": "remove", "un": "uninstall"}.get(sub, sub), "works with JavaScript packages"))
        if any(re.match(r"(?i)(?:https?|git\+?\w*):", w.text) for w in args):
            self.add(DANGEROUS, "installs code from an address instead of the usual place")

    def do_pip(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        plain = self.words(low, ("--python", "--directory", "--project", "-C"))
        if name == "uv" and plain[:1] == ["pip"]:
            plain = plain[1:]
        sub = (plain + [""])[0]
        if sub == "publish" or sub == "upload":
            return self.add(DANGEROUS, "publishes this package for the whole world, and that cannot be taken back")
        if sub in ("run", "tool") and name != "pip" and len(plain) > 1:
            self.add(CHANGES, "runs something with this project's Python")
            rest = self.after(args[low.index(sub) + 1:], ("-n", "--name", "--with", "--python", "--env-file", "--from"))
            return self.command(rest[1:] if sub == "tool" and rest and rest[0].text == "run" else rest, shell, before, one)
        if sub == "env" and plain[1:2] and plain[1] in ("remove", "rm"):
            return self.add(DANGEROUS, "deletes a whole set of packages")
        if sub in ("list", "show", "freeze", "check", "search", "help", "env", "info", "tree", "version", "index", ""):
            return self.add(FINE, "looks at the packages")
        self.add(CHANGES, "gets packages, which may run code of their own while they are installed" if sub in ("install", "add", "sync", "update", "upgrade", "create") else "takes packages out" if sub in ("uninstall", "remove") else "works with packages")
        if sub in ("remove", "env") and "--all" in low:
            self.add(DANGEROUS, "deletes a whole set of packages")
        if any(re.match(r"(?i)(?:https?|git\+\w*|ftp):", w.text) or w.text.casefold() in ("--trusted-host", "--index-url", "-i", "--extra-index-url") for w in args):
            self.add(DANGEROUS, "installs code from an address instead of the usual place")

    def do_builds(self, name, args, shell, before, one):
        plain = [w.text for w in args if not w.text.startswith("-")]
        self.add(CHANGES, MAKES[name])
        if name in ("cargo", "gem", "dotnet", "mvn", "mvnw", "gradle", "gradlew", "composer", "mix", "swift") and re.search(r"(?i)\b(?:publish|push|yank|deploy|release)\b", " ".join(plain[:2])) and "--dry-run" not in [w.text for w in args]:
            return self.add(DANGEROUS, "publishes this package for the whole world, and that is hard to take back") if name != "dotnet" or "nuget" in plain else None
        if name == "make" and any(re.match(r"--ev|SHELL=|\.SHELL", w.text) for w in args) or any(w.text in ("/dev/stdin", "-f-") for w in args):
            self.add(DANGEROUS, "runs commands that are written into the line")
        hit = next((x for x in plain if OUTSIDE.match(x) or HARSH.match(x) and x != "remove"), None)
        if hit and "-n" not in [w.text for w in args]:
            self.add(DANGEROUS, f"runs {short(hit)}, so it can reach further than this PC, or delete something")

    def do_publish(self, name, args, shell, before, one):
        if any(w.text in ("check", "--dry-run", "package", "--help", "ls") for w in args[:2]):
            return self.add(CHANGES, "checks or packs a package")
        self.add(DANGEROUS, "publishes a package for the whole world, and that cannot be taken back")

    # ---- the PC itself --------------------------------------------------------------------
    def do_dd(self, name, args, shell, before, one):
        to = next((w for w in args if w.text.casefold().startswith("of=")), None)
        if to and (DISK.match(to.text[3:]) or to.moving):
            return self.add(NEVER, "writes right over a whole drive")
        self.add(DANGEROUS if to and not NOWHERE.match(to.text[3:]) else CHANGES, f"replaces all that is in {short(to.text[3:])}" if to else "copies raw data")

    def do_format(self, name, args, shell, before, one):
        if any(w.text == "/?" for w in args):
            return self.add(FINE, "shows help")
        self.add(NEVER, "wipes a whole drive")

    def do_cipher(self, name, args, shell, before, one):
        self.add(DANGEROUS if args else FINE, "encrypts files or wipes free space" if args else "looks at files")

    def do_rights(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        plain = [w for w in args if not w.text.startswith(("-", "+")) and not (name in ("icacls", "cacls", "takeown") and w.text.startswith("/") and not re.search(r"/.*/", w.text))]
        rec = any(re.fullmatch(r"-[a-z]*r[a-z]*|--recursive", w.text, re.I) for w in args if not (name == "chmod" and re.fullmatch(r"-[rwx]+", w.text))) or "/t" in low or "/r" in low
        paths = plain if name in ("icacls", "cacls", "takeown") else plain[1:]
        if rec and any(big(w.text, self.here) for w in paths):
            return self.add(NEVER, "changes who may open the whole system, and that breaks it")
        if name in ("icacls", "cacls") and not any(x.startswith("/") and x != "/?" and not re.search(r"/.*/", x) for x in low):
            return self.add(FINE, "shows who may open a file")
        if name == "chmod" and not rec and not re.search(r"(?:^|\s)(?:0?[0-7]?[0-7][2367][0-7]|0?[0-7]?[0-7]{2}[2367]|[ao]\S*\+\S*w\S*|\+\S*[ws]\S*|u\+s|[4267][0-7]{3})(?:\s|$)", " ".join(low)):
            return self.add(CHANGES, "changes who may open or run a file")
        self.add(DANGEROUS, "changes who may open files" + (", in every folder below as well" if rec else "") + ", and that is hard to put back")

    def do_attrib(self, name, args, shell, before, one):
        self.add(CHANGES if args else FINE, "changes how files are marked" if args else "shows how files are marked")

    def do_reg(self, name, args, shell, before, one):
        sub, text = args[0].text.casefold() if args else "", " ".join(w.text for w in args)
        if sub in ("query", "compare", "/?", ""):
            return self.add(FINE, "looks into Windows' registry")
        if sub == "export":
            return self.add(CHANGES, "saves a part of Windows' registry to a file")
        if name != "regedit" and sub == "delete" and len(args) > 1 and big(args[1].text) or re.search(GUARDED, text):
            return self.add(NEVER, "takes away a protection of Windows, or a whole part of its registry")
        self.add(DANGEROUS, "changes Windows' registry, and a wrong value there can keep programs or Windows from starting" + (". It cannot be undone" if sub == "delete" else ""))

    def do_property(self, name, args, shell, before, one):
        text = " ".join(w.text for w in args)
        if re.search(GUARDED, text):
            return self.add(NEVER, "takes away a protection of Windows")
        if re.search(r"(?i)\bhk(?:lm|cu|cr|u|ey_\w+):?[\\/]|registry::", text) or name.startswith("remove"):
            return self.add(DANGEROUS, "changes Windows' registry, and a wrong value there can keep programs or Windows from starting")
        self.add(CHANGES, "changes something about a file")

    def do_shutdown(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if any(x in ("/a", "-a", "-c") for x in low):
            return self.add(CHANGES, "calls off a shutdown")
        self.add(DANGEROUS, "restarts the PC" if any(x in ("/r", "-r", "/g") for x in low) or name in ("reboot", "restart-computer") else "signs you out" if name in ("logoff",) or any(x in ("/l", "-l") for x in low) else "shuts the PC down")
        self.add(DANGEROUS, "loses what is not saved")

    def do_kill(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if name == "kill" and low[:1] and low[0] in ("-l", "-0"):
            return self.add(FINE, "looks at a program")
        if low[-1:] == ["-1"] and len(low) > 1 or any(re.match(r"(?:csrss|wininit|winlogon|lsass|smss|services|msmpeng)(?:\.exe)?$", x) for x in low):
            return self.add(NEVER, "ends programs that the PC cannot do without")
        plain = [w.text for w in args if not w.text.startswith(("-", "/"))]
        self.add(DANGEROUS, f"ends {short(plain[0]) if plain and not plain[0].isdigit() else 'a program'} at once, and what is not saved in it is lost")

    def do_service(self, name, args, shell, before, one):
        """sc, net, systemctl, Stop-Service and the like."""
        low = [w.text.casefold() for w in args]
        if name == "sc" and shell == "powershell" and not (low and low[0] in ("query", "stop", "start", "config", "delete", "create", "queryex", "qc")):
            return self.do_writes("set-content", args, shell, before, one)
        ends = name in ("stop-service", "spsv", "remove-service", "set-service", "disable-service") or any(x in ("stop", "delete", "config", "disable", "mask", "kill") for x in low[:3])
        if ends and any(GUARD.match(x) for x in low):
            return self.add(NEVER, "switches off a protection of this PC")
        if name in ("net", "net1") and low[:1] and low[0] in ("user", "localgroup", "group", "accounts", "share"):
            return self.add(DANGEROUS if len(low) > (2 if low[0] in ("user", "localgroup") else 1) else FINE, "changes who can get into this PC" if len(low) > 1 else "shows who can get into this PC")
        if low[:1] and low[0] in ("query", "queryex", "status", "qc", "list-units", "is-active", "list-unit-files", "show", "cat", "view", "time", "is-enabled", "list") or len(low) > 1 and low[1] == "status" or not low:
            return self.add(FINE, "looks at the services")
        self.add(DANGEROUS, "stops, starts or changes a service, and other programs may depend on it")

    def do_firewall(self, name, args, shell, before, one):
        text = " ".join(w.text.casefold() for w in args)
        if name == "netsh" and "key=clear" in text:
            return self.add(DANGEROUS, "shows the password of your Wi-Fi on the screen")
        if re.search(r"\bstate off|\bdisable|\breset\b|-enabled:? *(?:\$?false|0)|^-f\b|--flush|\bflush|\bopmode disable|--set-default-zone=trusted", text) or name == "setenforce" and "0" in text or name == "set-mppreference" and re.search(r"-disable|-exclusion|-ma\w+ (?:0|disabled)|-submit|-puaprotection (?:0|disabled)", text) or name in ("add-mppreference", "remove-mppreference"):
            return self.add(NEVER, "switches off a protection of this PC")
        looks = re.search(r"\bshow\b|\bstatus\b|^-l|-s$", text) or name.startswith("get-")
        self.add(FINE if looks else DANGEROUS, "looks at the network protection" if looks else "changes the network or its protection")

    def do_boot(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if not low or low[0] in ("/enum", "list", "get", "enum") or name == "manage-bde" and low[0] in ("-status",):
            return self.add(FINE, "looks at how the PC starts or what is backed up")
        self.add(NEVER, "changes how the PC starts, or takes away its backups or encryption")

    def do_policy(self, name, args, shell, before, one):
        self.add(DANGEROUS, "changes which scripts may run on this PC")

    def do_meaning(self, name, args, shell, before, one):
        if not args or name == "alias" and all("=" not in w.text for w in args):
            return self.add(FINE, "lists the short names of this terminal")
        for w in args:
            if "=" in w.text and name == "alias" and not w.moving:
                self.line(w.text.split("=", 1)[1], shell)
        self.add(DANGEROUS, "gives a command another meaning in this terminal")

    def do_tasks(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        if any(x in ("/query", "-l", "-v") for x in low) or name == "at" and not low:
            return self.add(FINE, "lists what runs by itself")
        if name == "crontab" and "-r" in low:
            return self.add(DANGEROUS, "deletes all your planned tasks, for good")
        self.add(CHANGES if low == ["-e"] else DANGEROUS, "changes what this PC runs by itself, also later")

    def do_deep(self, name, args, shell, before, one):
        if not args or args[0].text.casefold() in ("/?", "fsinfo", "/query", "/enum-drivers"):
            return self.add(FINE, "looks at how Windows or a drive is set up")
        self.add(DANGEROUS, "changes something deep in the system or on a drive, and that can be hard to put back")

    def do_setx(self, name, args, shell, before, one):
        plain = [w.text.casefold() for w in args if not re.match(r"/\w+$", w.text)]
        self.add(CHANGES, "sets a variable for good, for all programs")
        if plain[:1] and plain[0] in ("path", "pathext", "comspec", "psmodulepath"):
            self.add(DANGEROUS, "replaces the list of places where Windows finds its programs, and what was in it is gone")

    def do_new_item(self, name, args, shell, before, one):
        text = " ".join(w.text for w in args)
        if re.search(r"(?i)\bhk(?:lm|cu|cr|u|ey_\w+):?[\\/]|registry::", text):
            return self.do_property(name, args, shell, before, one)
        self.add(CHANGES, MAKES["ni"])
        if any(re.match(r"-fo?r?c?e?$", w.text.casefold()) for w in args) and not re.search(r"(?i)(?:^|\s)-(?:item)?type[: ]\s*[\"']?dir", text):
            self.add(DANGEROUS, "empties the file if it is there already")

    def do_people(self, name, args, shell, before, one):
        self.add(DANGEROUS, "changes who can get into this PC")

    # ---- texts and files --------------------------------------------------------------------
    def do_writes(self, name, args, shell, before, one):
        """Out-File, Set-Content, tee, truncate: they take the place of what was there."""
        low = [w.text.casefold() for w in args]
        adds = name in ("add-content", "ac") or any(x == "-a" or x.startswith("-ap") or x == "--append" for x in low)
        to = [w for n, w in enumerate(args) if not w.text.startswith("-") and not (n and re.match(r"-(?:encoding|value|width|s|size|n)", low[n - 1]))]
        if not to:
            return self.add(FINE if name == "tee" else DANGEROUS, "passes a text on" if name == "tee" else "replaces all that is in a file")
        for w in to[:len(to) if name in ("tee", "truncate") else 1]:
            if DISK.match(w.text):
                self.add(NEVER, "writes right over a whole drive")
            elif NOWHERE.match(w.text):
                self.add(FINE, "passes a text on")
            elif STARTS.search(w.text):
                self.add(DANGEROUS, f"changes {short(w.text)}, which decides what runs or who gets in")
            else:
                self.add(CHANGES if adds else DANGEROUS, f"{'adds something to' if adds else 'replaces all that is in'} {short(w.text)}")

    def do_edits(self, name, args, shell, before, one):
        text = " ".join(w.text for w in args)
        writes = name in ("sed", "patch") and any(re.match(r"-[a-z]*i|--in-place", w.text) for w in args)
        self.add(CHANGES, "changes files right where they are" if writes or name == "patch" else "goes through a text")
        if name != "sed" and re.search(r"system\s*\(|\|\s*getline|print\s*>|\|\s*\"", text) or name == "sed" and re.search(r"(?:^|[;/\d]|\s\$)[ewW](?:\s|$)|/[gI\d]*[ew](?:\s|$)", text):
            self.add(DANGEROUS, "can start other programs or write over files from inside the text")
        if any(secret(w) for w in args):
            self.add(DANGEROUS, "shows or changes a file that keeps keys or passwords")

    def do_each(self, name, args, shell, before, one):
        """ForEach-Object. What stands in its braces has been looked at already."""
        if any(re.fullmatch(r"(?i)delete|kill|remove|stop|moveto|clear", w.text) for w in args):
            return self.add(DANGEROUS, "deletes or ends everything that it is given")
        self.add(FINE, "goes through what it is given")

    def do_new_object(self, name, args, shell, before, one):
        text = " ".join(w.text for w in args)
        self.loaded = self.loaded or bool(FETCHES.search(text))
        self.add(DANGEROUS if re.search(r"(?i)-com\w*|shell|process|socket|tcp", text) else CHANGES, "makes a tool that can start programs or connect somewhere" if re.search(r"(?i)-com\w*|shell|process|socket|tcp", text) else "makes something to work with")

    def do_remote(self, name, args, shell, before, one):
        self.add(DANGEROUS, "runs a command on another computer or by itself in the background")

    def do_msiexec(self, name, args, shell, before, one):
        self.add(DANGEROUS, "installs or removes a program")
        for w in args:
            if re.match(r"(?i)https?:", w.text) or self.fetched(w.text):
                self.file(w)

    def do_source(self, name, args, shell, before, one):
        if not args or args[0].moving:
            poured = " ".join(one.fed if one else ())
            if FETCHES.search(poured):
                return self.add(NEVER, "runs code that comes straight from the internet, and nobody has seen it")
            raise Unclear("which file it runs is only decided while it runs")
        if name == "." and shell == "powershell" and not re.search(r"[\\/.]", args[0].text):
            return self.command(args, shell, before)              # a dot in front of a command only runs it
        self.file(args[0])

    # ---- databases ----------------------------------------------------------------------
    def do_sql(self, name, args, shell, before, one):
        texts = [re.sub(r"^--\w+=", "", w.text) for w in args if w.quoted or w.moving or " " in w.text] + [w.text for x in before for w in x.words[1:]] + [w.text for how, w in (one.into if one else ()) if how == "<<<"]
        self.add(CHANGES, "talks to a database")
        if any(re.search(r"(?m)^\s*(?:\.(?:shell|system|output|once)\b|\\!|\\copy\b.*program)", x) for x in texts):
            self.add(DANGEROUS, "starts another program from inside the database, or writes over a file")
        if any(w.moving for w in args) and any(w.moving and re.match(r"(?i)-c|-e|-q|--command|--execute", args[n - 1].text) for n, w in enumerate(args) if n):
            raise Unclear("what it tells the database is only decided while it runs")
        self.sql(" ; ".join(texts) + " ; " + " ".join(w.text for w in args if not w.quoted))

    def sql(self, text):
        text = re.sub(r"(?s)/\*.*?\*/|--[^\n;]*", " ", text)
        for m in ORDER.finditer(text):
            how, part = next(g for g in m.groups() if g).casefold(), m[0]
            where = re.search(r"(?is)\bwhere\b(.*)", part)
            if how in ("delete", "update") and where and not re.match(r"(?is)\s*\(?\s*(?:true|1|'(\w*)'\s*=\s*'\1'|(\d+)\s*=\s*\2|not false)\s*\)?\s*(?:;|$)", where[1]) and not re.search(r"(?i)\bor\s+(?:true|1\b|(\d+)\s*=\s*\1)", where[1]):
                self.add(CHANGES, f"{how}s some rows in a database")
            else:
                self.add(DANGEROUS, dict(delete="deletes all rows of a table, because it does not say which", update="changes every row of a table, because it does not say which", truncate="empties a whole table").get(how, "deletes a whole table or database") + ", for good")

    def do_drop(self, name, args, shell, before, one):
        """A line for a database, said into the terminal."""
        self.add(CHANGES, "is a line for a database and not for this terminal")
        self.sql(" ".join([name, *(w.text for w in args)]))

    def do_redis_cli(self, name, args, shell, before, one):
        self.add(CHANGES, "talks to a database")
        self.sql(" ".join(w.text for w in args if not w.text.startswith("-")))
        self.unknown(name, args)

    def do_ollama(self, name, args, shell, before, one):
        self.add(CHANGES, "works with models on this PC")
        if args and args[0].text in ("rm", "push"):
            self.add(DANGEROUS, "deletes or publishes a model")

    def do_opens(self, name, args, shell, before, one):
        """open x, explorer x, Invoke-Item x: starts it when it is a program."""
        self.add(CHANGES, "opens it")
        for w in args:
            if self.fetched(w.text):
                self.file(w)

    def do_package_manager(self, name, args, shell, before, one):
        low = [w.text.casefold() for w in args]
        looks = low[:1] and low[0] in ("list", "search", "show", "info", "ls", "outdated", "--version", "status", "doctor", "find", "policy")
        self.add(FINE if looks else CHANGES, "looks at the installed programs" if looks else MAKES[name])
        if any(x in ("remove", "uninstall", "purge", "autoremove", "-r", "-rns", "-rs", "-e", "-p", "--purge", "--erase", "erase", "import") for x in low):
            self.add(DANGEROUS, "removes programs from this PC")
        if any(re.match(r"https?:", x) for x in low):
            self.add(DANGEROUS, "installs a program from an address instead of the usual place")

    def do_secrets(self, name, args, shell, before, one):
        text = " ".join(w.text.casefold() for w in args)
        shows = re.search(r"\b(?:read|get|show|find-\w+|kv|print|view|item|export|fill|dump-keychain)\b", text) or name == "pass"
        self.add(DANGEROUS if shows else CHANGES, "shows a password or a key on the screen" if shows else "works with your passwords")

    def do_gpg(self, name, args, shell, before, one):
        hit = any(w.text.startswith(("--export-secret", "--delete")) for w in args)
        self.add(DANGEROUS if hit else CHANGES, "shows or deletes a secret key" if hit else "works with keys")

    def do_ipconfig(self, name, args, shell, before, one):
        self.add(CHANGES if any(w.text.casefold() in ("/release", "/renew", "/flushdns", "add", "del", "set", "flush") for w in args) else FINE, "looks at the network or sets it up")


GUARDED = r"(?i)windows defender|disableantispyware|disablerealtimemonitoring|enablelua|enablefirewall|disabletaskmgr|smartscreen|enablesmartscreen|consentpromptbehavioradmin|limitblankpassworduse|runasppl|disableantivirus"
NAMED_DISK = re.compile(r"mkfs(?:\..+)?|fdisk|sfdisk|cfdisk|gdisk|parted|wipefs|diskpart|format-volume|clear-disk|initialize-disk|remove-partition|remove-volume|set-disk|resize-partition|mke2fs|mkswap|blkdiscard|hdparm|diskutil|reset-physicaldisk|remove-physicaldisk|format")
DANGER = table("""
    clear-recyclebin: empties the recycle bin, for good
    dropdb dropuser: deletes a whole database or a user of it, for good
    visudo: changes who has administrator rights
    remove-netfirewallrule: changes the protection of the network
    expect: runs a small program that is written into the line or a file, and I do not read those
    add-type: puts a small program into this terminal, and I do not read those
    tskill: ends a program at once, and what is not saved in it is lost
    clear-eventlog wevtutil: works on Windows' own records of what happened
    checkpoint-computer restore-computer systemreset: takes the whole PC back or forward
    remove-appxpackage uninstall-package uninstall-module: removes a program
    set-acl: changes who may open files
""")
SAME = {alias: name for name, all_ in dict(
    sudo="doas gsudo pkexec", run="bash sh zsh dash ksh ash fish tcsh csh powershell pwsh cmd python python2 python3 py node perl ruby php lua osascript", iex="invoke-expression", start="start-process saps start", eval="eval",
    env="printenv", export="declare typeset", wrap="nohup nice ionice stdbuf setsid unshare strace ltrace command builtin exec caffeinate time winpty unbuffer busybox toybox dotenv cross-env chronic", npx="npx pnpx bunx uvx", rights="chmod chown chgrp icacls cacls takeown setfacl",
    copies="scp rsync robocopy rclone sftp", moves="cp copy xcopy copy-item cpi install mv move ren rename move-item mi rename-item rni ln mklink", goes="cd chdir pushd popd set-location sl push-location pop-location z", netcat="nc ncat netcat socat",
    trick="mshta regsvr32 rundll32 certutil wmic cscript wscript installutil forfiles", docker="podman nerdctl docker-compose podman-compose", kubectl="k oc microk8s k3s", terraform="tofu terragrunt pulumi cdk", helm="helmfile",
    cloud="aws gcloud az doctl gsutil azd heroku vercel netlify fly flyctl firebase wrangler railway supabase serverless eb sam", npm="pnpm yarn bun", pip="pip3 uv poetry pipenv conda mamba pdm rye hatch pipx",
    builds="cargo go gradle gradlew mvn mvnw dotnet make cmake ninja just task rake bundle gem mix composer ant swift rails nx turbo lerna prisma alembic manage.py artisan", publish="twine vsce ovsx flit changeset semantic-release np goreleaser",
    reg="regedit reg", property="set-itemproperty new-itemproperty remove-itemproperty sp rp clear-itemproperty rename-itemproperty", shutdown="restart-computer stop-computer reboot halt poweroff logoff init telinit", kill="taskkill stop-process spps pkill killall skill xkill",
    service="sc net net1 systemctl service launchctl stop-service start-service restart-service set-service remove-service new-service spsv sasv", boot="bcdedit vssadmin wbadmin manage-bde reagentc bootrec disable-computerrestore disable-bitlocker suspend-bitlocker",
    firewall="netsh ufw iptables ip6tables nft firewall-cmd setenforce set-mppreference add-mppreference remove-mppreference set-netfirewallprofile new-netfirewallrule disable-netfirewallrule set-netfirewallrule", policy="set-executionpolicy", meaning="alias unalias set-alias sal new-alias nal doskey",
    tasks="schtasks crontab at batch register-scheduledtask unregister-scheduledtask", people="useradd userdel usermod adduser deluser passwd chpasswd new-localuser remove-localuser add-localgroupmember", writes="export-csv epcsv export-clixml out-file set-content clear-content clc tee tee-object truncate add-content ac",
    edits="sed awk gawk mawk patch", each="foreach-object foreach %", new_object="new-object", remote="invoke-command icm start-job sajb invoke-wmimethod invoke-cimmethod enter-pssession psexec winrs", inside="flock chroot", fd="fdfind", new_item="ni", deep="auditpol bootsect sysctl modprobe insmod rmmod fsutil mountvol fltmc verifier pnputil dism swapoff mount umount chattr assoc ftype", source="source . import-module ipmo", drop="drop delete update alter",
    redis_cli="redis-cli mongosh mongo", secrets="op pass security secret-tool vault bw lpass", opens="open explorer xdg-open ii invoke-item", package_manager="apt apt-get dnf yum pacman brew winget choco scoop snap flatpak apk zypper dpkg rpm", ipconfig="ip route", gpg="gpg gpg2").items()
    for alias in all_.split()}
LOOKS[":"] = LOOKS["echo"]
MAKES |= {k: "does what it is told to" for k in SAME if k not in MAKES}


def one(text, shell):
    j = Judge(shell)
    try:
        j.line(text, shell)
    except Unclear as e:
        j.add(DANGEROUS, f"cannot be judged, because {e}")
    except RecursionError:
        j.add(DANGEROUS, "cannot be judged, because it is too deeply nested to follow")
    return Verdict(max((x[0] for x in j.does), default=FINE), j.does)


def judge(text, shell=""):
    """What this line does. shell: which one it goes to, or nothing if nobody knows."""
    text = str(text).replace("\r\n", "\n").replace("\r", "\n").strip()
    if UNSEEN.search(text):
        return Verdict(NEVER, [(NEVER, "has characters in it that nobody can see, so what you see is not what would run")])
    if len(text) > LONG:
        return Verdict(DANGEROUS, [(DANGEROUS, "cannot be judged, because it is too long")])
    clear = folded(text)
    ways = {clear, folded(re.sub(r"(?<!\S)[\u2014\u2015](?=\w\w)", "--", text))}         # a long dash is what a program made of two
    found = [one(way, x) for way in sorted(ways) for x in ([shell] if shell in SHELLS else SHELLS)]
    v = max(found, key=lambda x: x.level)
    if lookalike(text):
        v = Verdict(max(v.level, DANGEROUS), [(DANGEROUS, "has characters in it that only look like ordinary ones")] + v.does)
    for net, why in NETS:
        if net.search(clear):
            v = Verdict(NEVER, [(NEVER, why)] + v.does)
    return v


def told(v):
    """What it does, as one or two sentences to say."""
    plain, bad = [t for n, t in v.does if n < DANGEROUS], v.why()
    says = "It " + ", then it ".join(plain[:4]) + (f", and does {len(plain) - 4} more thing{'s' * (len(plain) > 5)}" if len(plain) > 4 else "") + "." if plain else ""
    if bad:
        says += (" Careful: it " if says else "Careful: it ") + ", and it ".join(bad[:3]) + (f", and {len(bad) - 3} more risky thing{'s' * (len(bad) > 4)}" if len(bad) > 3 else "") + "."
    return says or "It does nothing."
