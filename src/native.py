"""Small read-only Win32 helpers the driver does not cover."""
import base64
import contextlib
import ctypes as c
import functools
import io
import itertools
import os
import sys
import threading
import time
from ctypes import wintypes as w

u, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32", use_last_error=True)
PROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]
u.EnumChildWindows.argtypes = [w.HWND, PROC, w.LPARAM]
u.GetForegroundWindow.restype = w.HWND
for f in (u.SetForegroundWindow, u.IsWindow, u.GetWindowThreadProcessId):
    f.argtypes = [w.HWND] + ([c.POINTER(w.DWORD)] if f is u.GetWindowThreadProcessId else [])
u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
CB_GETCOUNT, CB_GETLBTEXT, CB_GETLBTEXTLEN = 0x146, 0x148, 0x149


LOOKS, PRESSES, TOLD = threading.Lock(), {}, {}
HANDS = (16, 17, 18, 91, 92, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)          # shift, ctrl, alt and the Windows key, on either side
FED = {}                        # window: when it last took a key that was handed over to it. Whoever posts something there takes it out, because what is handed over overtakes that
JOINED = threading.RLock()      # while a browser shares its keyboard with one of our threads. A second one would press its keys with the ctrl of the first


def single(do):
    """One of these at a time."""
    @functools.wraps(do)
    def alone(*a, **more):
        with JOINED:
            return do(*a, **more)
    return alone


def as_held(state):
    """This state of a keyboard, with shift, ctrl, alt and the Windows key as his own hands have them now."""
    for k in HANDS:
        state[k] = 0x80 if u.GetAsyncKeyState(k) & 0x8000 else 0
    return state


def since(key, who, ask=None):
    """Is this key down (0x8000), and was it pressed since `who` asked last (1)? Windows says "since" only to the first who asks, whoever that is, so everybody here asks through this."""
    with LOOKS:
        state, before = (ask or u.GetAsyncKeyState)(key), PRESSES.get(key, 0)
        PRESSES[key] = count = before + (state & 1)
        new = count != TOLD.get((who, key), before)
        TOLD[who, key] = count
    return state & 0x8000 | new


def send(hwnd, message, a=0, b=0):
    out = c.c_size_t()
    if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, 60, c.byref(out)):
        return -1
    return c.c_int(out.value & 0xFFFFFFFF).value


def covered(hwnd):
    """Is another window over a good part of this one? Not counted: what always stays on top, what the mouse goes through, and what Windows keeps but does not show."""
    r, over, seen = w.RECT(), [], [False]
    if not u.GetWindowRect(hwnd, c.byref(r)) or u.IsIconic(w.HWND(hwnd)) or not u.IsWindowVisible(w.HWND(hwnd)):
        return True
    size = max(1, (r.right - r.left) * (r.bottom - r.top))

    def visit(h, _):                            # from the front to the back
        if h == hwnd:
            seen[0] = True
            return False
        q, hidden = w.RECT(), w.DWORD()
        if u.IsWindowVisible(w.HWND(h)) and not u.IsIconic(w.HWND(h)) and not u.GetWindowLongW(w.HWND(h), -20) & 0x28 and u.GetWindowRect(h, c.byref(q)):
            c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(h), 14, c.byref(hidden), 4)
            part = max(0, min(r.right, q.right) - max(r.left, q.left)) * max(0, min(r.bottom, q.bottom) - max(r.top, q.top))
            if not hidden.value and part > .15 * size:
                over.append(h)
                return False
        return True
    u.EnumWindows(PROC(visit), 0)
    return bool(over) or not seen[0]


def uncover(hwnd):
    """Windows did not let this window come to the front. Lift it over the others without the keyboard, and say whether he can see it now."""
    end = time.perf_counter() + .6
    if u.IsIconic(w.HWND(hwnd)):
        u.ShowWindowAsync(w.HWND(hwnd), 9)
    while covered(hwnd):
        if time.perf_counter() > end:
            return False
        if not u.IsIconic(w.HWND(hwnd)) and not u.GetWindowLongW(w.HWND(hwnd), -20) & 8:
            for where in (-1, -2):              # on top of all, and then an ordinary window again
                u.SetWindowPos(w.HWND(hwnd), w.HWND(where), 0, 0, 0, 0, 0x4013)
        time.sleep(.04)
    return True


def above(a, b):
    """Is window a nearer the front than window b?"""
    for _ in range(2000):
        b = u.GetWindow(w.HWND(b), 3)
        if not b or b == a:
            return bool(b)
    return False


def options(hwnd, rows):
    """Options of each native drop-down, read without opening it. Other kinds are left out."""
    boxes = {i: e["frame"] for i, e in rows.items() if e["role"] == "ComboBox" and e.get("frame")}
    found = {}
    if not boxes:
        return found

    def visit(child, _):
        name = c.create_unicode_buffer(128)
        u.GetClassNameW(child, name, 128)
        if "COMBOBOX" in name.value.upper():
            r = w.RECT()
            u.GetWindowRect(child, c.byref(r))
            for i, f in boxes.items():
                if abs(r.left - f["x"]) < 4 and abs(r.top - f["y"]) < 4 and abs(r.right - r.left - f["w"]) < 6:
                    found[i] = [text(child, n) for n in range(min(max(send(child, CB_GETCOUNT), 0), 300))]
        return True

    def text(child, n):
        size = send(child, CB_GETLBTEXTLEN, n)
        if not 0 <= size < 400:
            return ""
        buffer = c.create_unicode_buffer(size + 2)
        send(child, CB_GETLBTEXT, n, c.addressof(buffer))
        return buffer.value

    u.EnumChildWindows(hwnd, PROC(visit), 0)
    return found


def table(hwnd):
    """How many rows the longest classic table in this window has."""
    found = [0]

    def visit(child, _):
        name = c.create_unicode_buffer(128)
        u.GetClassNameW(child, name, 128)
        if "SYSLISTVIEW32" in name.value.upper() and u.IsWindowVisible(w.HWND(child)):
            found.append(send(child, 0x1004))
        return True
    u.EnumChildWindows(hwnd, PROC(visit), 0)
    return max(found)


u.GetDpiForWindow.argtypes = [w.HWND]
u.MonitorFromWindow.argtypes, u.MonitorFromWindow.restype = [w.HWND, w.DWORD], w.HMONITOR


def stretch(hwnd):
    """How much Windows enlarges an app that ignores display scaling. 1.0 for apps that handle it themselves."""
    x, y = w.UINT(), w.UINT()
    c.windll.shcore.GetDpiForMonitor(w.HMONITOR(u.MonitorFromWindow(hwnd, 2)), 0, c.byref(x), c.byref(y))
    own = u.GetDpiForWindow(hwnd)               # nothing for a window that is gone
    return max(1.0, x.value / own) if own == 96 else 1.0


def zoom(hwnd):
    """How much bigger than at 100% this window is on the screen, also one that Windows blows up because it cannot do that itself."""
    return stretch(hwnd) * (u.GetDpiForWindow(hwnd) or 96) / 96


def photo(hands, at, most=1500):
    """The whole window for a brain that sees, base64, or nothing. An app that ignores display scaling is captured small, in the corner of an
    empty picture: that part is cut off, because the brain gives places as parts of the picture and would point far beside what it means."""
    k = stretch(at["window_id"])
    r = hands.call("get_window_state", **at, include_accessibility_tree=False, max_image_dimension=round(most * k))
    if not r["ok"] or not r.get("image") or k < 1.01:
        return r["ok"] and r.get("image") or None
    from PIL import Image
    image, out = Image.open(io.BytesIO(base64.b64decode(r["image"]))).convert("RGB"), io.BytesIO()
    wide, high = round(image.width / k), round(image.height / k)
    if image.width < wide + 8 or not image.crop((wide + 4, 0, image.width, image.height)).getcolors(1):
        return r["image"]                       # the rest is not empty, so it did fill all of it
    image.crop((0, 0, wide, high)).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def inside(hwnd):
    """The inside of a window on the screen, without its title bar and frame: left, top, right, bottom."""
    r, p = w.RECT(), w.POINT(0, 0)
    u.GetClientRect(w.HWND(hwnd), c.byref(r))
    u.ClientToScreen(w.HWND(hwnd), c.byref(p))
    return p.x, p.y, p.x + r.right, p.y + r.bottom


def untouched():
    """Seconds since somebody last used the keyboard or the mouse."""
    last = (c.c_uint * 2)(8, 0)
    return ((c.windll.kernel32.GetTickCount() - last[1]) & 0xFFFFFFFF) / 1000 if u.GetLastInputInfo(last) else 99.0


class keep_focus:
    """Menus can only open in the active window. Hand the keyboard back straight after, and record how long it was away."""

    def __init__(self, target, bring):
        self.target, self.bring, self.ms, self.back = target, bring, 0.0, True

    def __enter__(self):
        self.before, self.start = u.GetForegroundWindow(), time.perf_counter()
        return self

    def __exit__(self, *_):
        end = time.perf_counter() + .08         # activation can arrive late
        while u.GetForegroundWindow() == self.before and time.perf_counter() < end:
            time.sleep(.005)
        # The bar he just typed in may still have been in front. It wants no keyboard any more (that mark), and nobody could type in anything if it got it back.
        if self.before and u.GetForegroundWindow() != self.before and u.IsWindow(self.before) and not c.windll.user32.GetWindowLongW(w.HWND(self.before), -20) & 0x08000000:
            pid = w.DWORD()
            u.GetWindowThreadProcessId(self.before, c.byref(pid))
            for _ in range(3):                  # Windows may refuse this process, so the driver does it
                self.bring(pid=pid.value, window_id=self.before)
                time.sleep(.02)
                self.back = u.GetForegroundWindow() == self.before
                if self.back:
                    break
            self.ms = 1000 * (time.perf_counter() - self.start)
        return False


def program(command):
    """The program in a command that has its full path and no quotes, as many Start menu entries say it: C:\\Program Files\\... has a space in it.
    What comes after it is for the program. A file without an ending, such as "Program", is none. Where two could be meant, neither is started."""
    if not os.path.isabs(command) or os.path.isdir(command):
        return command if os.path.isabs(command) else None
    found = [at for at in (command[:i] for i in [i for i, x in enumerate(command) if x == " "] + [len(command)]) if os.path.splitext(at)[1] and os.path.isfile(at)]
    on = command.find("\\", len(found[0])) if found else -1
    if len(found) > 1 or on > 0 and os.path.isdir(command[:on]):            # "Suite.exe" beside a folder "Suite.exe Tools"
        raise OSError("its path could mean two programs")
    return found[0] if found else None


def launch(command):
    """Start an installed app from its Start menu entry, the way a click on it would."""
    shell = c.windll.shell32
    if command.lower().startswith(("https://", "http://")) and (os.environ.get("TERPPILOT_LAB") or os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0]))) == "lab"):
        raise OSError(f"a test wanted to open {command[:80]} in the browser of whoever uses this PC. Give its Desktop an opener of its own")
    if command.lower().startswith(("shell:", "https://", "http://")):
        exe, rest = command, None
    elif exe := program(command):
        rest = command[len(exe):].strip() or None
    elif " " in command and os.path.isabs(command):         # Windows would try what stands before the first space, and that is something else
        raise OSError("that program is not on this PC any more")
    else:
        n = c.c_int()
        shell.CommandLineToArgvW.restype = c.POINTER(w.LPWSTR)
        parts = shell.CommandLineToArgvW(w.LPCWSTR(command), c.byref(n))
        exe = parts[0]
        after = command[len(exe) + 2:] if command.startswith('"') else command[len(exe):]
        rest = after.strip() or None
    shell.ShellExecuteW.restype = c.c_ssize_t
    code = shell.ShellExecuteW(None, "open", exe, rest, None, 1)
    if code <= 32:
        raise OSError(f"Windows could not start it (code {code})")


def kind(window_id):
    """The window's class name, which says what sort of window it is."""
    name = c.create_unicode_buffer(256)
    c.windll.user32.GetClassNameW(w.HWND(window_id), name, 256)
    return name.value


def titles():
    """Every window with a title that can be seen, in front first, as (window, process, title)."""
    out = []

    def visit(h, _):
        name, pid = c.create_unicode_buffer(300), w.DWORD()
        if u.IsWindowVisible(w.HWND(h)) and u.GetWindowTextW(w.HWND(h), name, 300):
            u.GetWindowThreadProcessId(h, c.byref(pid))
            out.append((h, pid.value, name.value))
        return True
    u.EnumWindows(PROC(visit), 0)
    return out


def shape(window_id):
    """Where a window is, and whether it is small or kept out of sight, as those on another desktop and those that are only just coming up are."""
    r, hidden = w.RECT(), w.DWORD()
    u.GetWindowRect(w.HWND(window_id), c.byref(r))
    c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(window_id), 14, c.byref(hidden), 4)
    return r.left, r.top, r.right, r.bottom, bool(u.IsIconic(w.HWND(window_id))), hidden.value


def free(window_id, box, tall=.6):
    """A spot in this part of a window over which no other window lies, because a page gives the turn of a wheel to what can be seen there: a video that floats
    over it, a note, the pill. If it is covered all over, or nothing is known, the usual one."""
    spots = [(round(box[0] + x * (box[2] - box[0])), round(box[1] + y * (box[3] - box[1]))) for x, y in ((.5, tall), (.5, .3), (.5, .85), (.3, .6), (.7, .6), (.15, .5), (.85, .5))]
    more = ((round(box[0] + (i + .5) / 20 * (box[2] - box[0])), round(box[1] + (j + .5) / 20 * (box[3] - box[1]))) for i in range(20) for j in range(20))        # of most of it only a strip can show
    return next((p for p in itertools.chain(spots, more) if at(*p) == window_id), spots[0])


def at(x, y):
    """The window that can be seen at this spot of the screen."""
    u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
    return u.GetAncestor(w.HWND(u.WindowFromPoint(w.POINT(x, y)) or 0), 2)


def under_mouse(window_id):
    """Where the mouse is, in screen pixels, when it is over this window. Otherwise nothing."""
    p = w.POINT()
    if not u.GetPhysicalCursorPos(c.byref(p)):
        return None
    u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
    top = u.GetAncestor(w.HWND(u.WindowFromPoint(p) or 0), 2)
    return (p.x, p.y) if top == window_id else None


def locked():
    """Is the lock screen up? What is on the desktop goes on behind it, but nobody sees it."""
    t, p, n = c.WinDLL("wtsapi32"), c.c_void_p(), w.DWORD()
    t.WTSQuerySessionInformationW.argtypes, t.WTSFreeMemory.argtypes = [w.HANDLE, w.DWORD, c.c_int, c.c_void_p, c.c_void_p], [c.c_void_p]
    if not t.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, c.byref(p), c.byref(n)):
        return False
    try:
        return n.value >= 20 and c.cast(p, c.POINTER(c.c_int32))[4] == 0            # level, (nothing), session, state, flags: 0 locked, 1 not
    finally:
        t.WTSFreeMemory(p)


CALL = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
u.DefWindowProcW.restype, u.DefWindowProcW.argtypes = c.c_ssize_t, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.CreateWindowExW.restype, u.CreateWindowExW.argtypes = w.HWND, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [c.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]
plainly = CALL(lambda h, message, a, b: u.DefWindowProcW(h, message, a, b))         # kept for good: Windows calls it as long as the class is there


class Class(c.Structure):
    _fields_ = [("style", w.UINT), ("does", CALL), ("more", c.c_int), ("extra", c.c_int), ("of", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("back", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


@contextlib.contextmanager
def lit():
    """A browser stops drawing and describing its page as soon as other windows cover it, and then nothing can be done in there. It goes on while Windows shows
    its small previews of all windows, which it knows by a window of this name. So one is there for as long as this lasts: a single point that nobody can see or
    press. Nothing of his is moved or brought up, and if it does not work, all is as before."""
    up, over = threading.Event(), threading.Event()

    def stand():
        name = "TaskListThumbnailWnd"
        u.RegisterClassW(c.byref(Class(does=plainly, name=name)))        # from the second time on it is there already
        h = u.CreateWindowExW(0x080800A0, name, "", 0x80000000, 0, 0, 1, 1, None, None, None, None)        # never active, not in the taskbar, clicks go through it
        u.SetLayeredWindowAttributes(w.HWND(h), 0, 0, 2)
        u.ShowWindow(w.HWND(h), 4)
        up.set()
        message, told = w.MSG(), time.perf_counter()
        while not over.wait(.03):               # a window that does not answer would hold up others
            if time.perf_counter() > told + .25:                    # a browser that was minimised listens only from then on
                told = time.perf_counter()
                u.NotifyWinEvent(0x8002, w.HWND(h), 0, 0)
            while u.PeekMessageW(c.byref(message), None, 0, 0, 1):
                u.DispatchMessageW(c.byref(message))
        u.ShowWindow(w.HWND(h), 0)
        u.DestroyWindow(w.HWND(h))
    threading.Thread(target=stand, daemon=True).start()
    up.wait(1)
    try:
        yield
    finally:
        over.set()


def ahead():
    """This program goes before the heavy work in the background: "stop" has to get through on a PC where every core is busy. What it starts runs as usual."""
    k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = w.HANDLE, [w.HANDLE, w.DWORD]
    return bool(k.SetPriorityClass(k.GetCurrentProcess(), 0x8000))


# ---- message boxes, and pressing a button without waiting for what it starts
u.IsWindowEnabled.argtypes = u.IsWindowVisible.argtypes = u.GetParent.argtypes = u.GetDlgCtrlID.argtypes = [w.HWND]
u.GetParent.restype = w.HWND
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]


def title(hwnd):
    name = c.create_unicode_buffer(300)
    u.GetWindowTextW(w.HWND(hwnd), name, 300)
    return name.value


def home(hwnd):
    """The window that this one belongs to, as a dialog belongs to its program."""
    return c.WINFUNCTYPE(w.HWND, w.HWND, w.UINT)(("GetWindow", u))(hwnd, 4)


def popups(hwnd):
    """The windows that wait for an answer in front of this one, which cannot be used until then."""
    if u.IsWindowEnabled(hwnd):
        return []
    found = []
    u.EnumWindows(PROC(lambda h, _: (home(h) == hwnd and u.IsWindowVisible(h) and u.IsWindowEnabled(h) and found.append(h)) or True), 0)
    return found


def parts(hwnd):
    """The controls of a window that are windows themselves, as (window, class, place)."""
    kids, out = [], []
    u.EnumChildWindows(hwnd, PROC(lambda h, _: (u.IsWindowVisible(h) and kids.append(h)) or True), 0)
    for h in kids:
        r = w.RECT()
        u.GetWindowRect(h, c.byref(r))
        out.append((h, kind(h).upper(), (r.left, r.top, r.right, r.bottom)))
    return out


def words(hwnd):
    """What is written on a control."""
    text = c.create_unicode_buffer(600)
    u.SendMessageTimeoutW(hwnd, 0xD, 600, c.addressof(text), 2, 60, c.byref(c.c_size_t()))
    return " ".join(text.value.split())


def message(hwnd):
    """What a message box says, and the names of its buttons."""
    said, buttons = [], []
    for h, k, _ in parts(hwnd)[:60]:
        if "STATIC" in k or "BUTTON" in k:
            (said if "STATIC" in k else buttons).append(words(h) if "STATIC" in k else words(h).replace("&", ""))
    return " ".join(" ".join(said).split())[:400], [b for b in buttons if b]


def says(hwnd):
    """Is this a box that only says something, or a window he opened to fill something in?"""
    fills = any(x in k for _, k, _ in parts(hwnd) for x in ("EDIT", "COMBO", "LIST", "TREE", "TAB"))
    return not fills and bool(kind(hwnd) == "#32770" or message(hwnd)[0])


def press(hwnd, row, wait=True):
    """Press a normal button by telling it so. Asked through accessibility instead, a button that opens a message box answers only once that is closed, and
    until then (4 seconds) nothing in the program can be read. Says whether this was such a button and it took the message."""
    f = row.get("frame")
    if row.get("role") != "Button" or not f:
        return False
    hits = [(h, k) for top in [hwnd] * bool(u.IsWindowEnabled(hwnd)) + popups(hwnd) for h, k, r in parts(top) if "BUTTON" in k and
            abs(r[0] - f["x"]) < 3 and abs(r[1] - f["y"]) < 3 and abs(r[2] - r[0] - f["w"]) < 4 and abs(r[3] - r[1] - f["h"]) < 4]
    if len(hits) != 1 or not u.IsWindowEnabled(hits[0][0]):
        return False
    h, k = hits[0]
    if words(h).replace("&", "") != " ".join((row.get("label") or "").split()):        # another button can stand there by now, and nobody said yes to that one
        return False
    # An old style button: what it would tell its window itself, which also works while that is not the active one.
    if not (u.PostMessageW(u.GetParent(h), 0x111, u.GetDlgCtrlID(h) & 0xFFFF, h) if k == "BUTTON" else u.PostMessageW(h, 0xF5, 0, 0)):
        return False
    for _ in range(3 * wait):                   # until the program has dealt with it, or waits in a message box. Such a question overtakes a press that still lies in the queue, so not just once
        time.sleep(.01)
        u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 2000, c.byref(c.c_size_t()))
    return True
