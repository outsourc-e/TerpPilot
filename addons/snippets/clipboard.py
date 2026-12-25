"""Windows' clipboard, borrowed for a moment: the code goes on it, the editor takes it, and what he had copied comes back.

Pictures, files and formatted text are kept as well, and so is the mark with which a password manager says that nobody should look.
Only a drawing in Windows' old metafile form is lost when it lies beside something else that can be kept, such as its picture. What is on it is only carried from here to there: nothing here reads it, logs it or gives it to anybody.
"""
import ctypes as c
import time
from ctypes import wintypes as w

u, k = c.WinDLL("user32"), c.WinDLL("kernel32")
P = c.c_void_p
for f, takes, gives in ((u.OpenClipboard, [P], w.BOOL), (u.CloseClipboard, [], w.BOOL), (u.EmptyClipboard, [], w.BOOL), (u.EnumClipboardFormats, [w.UINT], w.UINT), (u.GetClipboardData, [w.UINT], P), (u.SetClipboardData, [w.UINT, P], P),
                        (u.RegisterClipboardFormatW, [w.LPCWSTR], w.UINT), (u.DestroyWindow, [P], w.BOOL), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t),
                        (k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalFree, [P], P), (u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, P, P, P, P], P)):
    f.argtypes, f.restype = takes, gives
TEXT, DIB, MOST = 13, 8, 64 << 20
HANDLES = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E}         # pictures and palettes that are no memory. Windows makes a bitmap (2) again from its other form
SHY = u.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")        # so that no clipboard history keeps the code that only passes through
OLE = {u.RegisterClipboardFormatW(x) for x in ("DataObject", "Ole Private Data")}        # say which running program to ask. After this it is not asked any more


FILE = u.RegisterClipboardFormatW("FileContents")
# How a password manager says "do not keep this". Some say it with the name alone and no data, and without it the password would land in the history when it is put back
MARKS = {SHY, *(u.RegisterClipboardFormatW(x) for x in ("CanIncludeInClipboardHistory", "CanUploadToCloudClipboard", "Clipboard Viewer Ignore"))}


class Held:
    """The clipboard, open. Windows wants a window as its owner; this one is never seen."""

    def __enter__(self):
        self.me = u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, -3, None, None, None)
        for _ in range(50):
            if u.OpenClipboard(self.me):
                return self
            time.sleep(.01)
        u.DestroyWindow(self.me)
        raise RuntimeError("another program is holding the clipboard, so I put nothing in")

    def __exit__(self, *_):
        u.CloseClipboard()
        u.DestroyWindow(self.me)


def everything():
    """All that is on it, as [(format, bytes)]. Raises when it could not be given back."""
    out, kind, size, lost, files = [], 0, 0, False, False
    while kind := u.EnumClipboardFormats(kind):
        if kind in HANDLES or 0x300 <= kind <= 0x3FF:
            lost = True
            continue
        h = kind not in OLE and u.GetClipboardData(kind)
        p = h and k.GlobalLock(h)
        if not p:
            if kind in MARKS:
                out.append((kind, bytes(4)))
            lost, files = True, files or kind == FILE
            continue
        try:
            n = k.GlobalSize(h)
            size += n
            if size > MOST:
                raise RuntimeError("what you copied is too big to keep while I put the code in, so I put nothing in")
            out.append((kind, c.string_at(p, n)))
        finally:
            k.GlobalUnlock(h)
    if lost and all(kind in MARKS for kind, _ in out) or files and not any(kind == 15 for kind, _ in out):        # an attachment out of a mail has only its name here. A file from a folder is there by its path (15)
        raise RuntimeError("what you copied is something I could not give back, so I put nothing in")
    return out


def fill(them):
    u.EmptyClipboard()
    for kind, raw in them:
        h = k.GlobalAlloc(2, max(len(raw), 1))
        p = h and k.GlobalLock(h)
        if not p:
            return False
        c.memmove(p, raw, len(raw))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(kind, h):
            k.GlobalFree(h)
            return False
    return True


class Lent:
    """with Lent(text): the text is on the clipboard. Afterwards what was there is back, unless somebody has copied something else by then."""

    def __init__(self, text):
        self.lost = False                       # what he had copied could not be put back
        self.raw = text.replace("\n", "\r\n").encode("utf-16-le") + b"\0\0"

    def __enter__(self):
        with Held():
            self.had = everything()
            ok = fill([(SHY, bytes(4)), (TEXT, self.raw)])
            if not ok:
                fill(self.had)
        if not ok:
            raise RuntimeError("Windows did not take the code onto the clipboard, so I put nothing in")
        return self

    def __exit__(self, *_):
        for _ in range(4):                      # a clipboard history may be reading it just now
            try:
                with Held():
                    try:
                        now = everything()
                    except RuntimeError:        # something else lies there by now
                        return
                    if any(kind == TEXT and raw[:len(self.raw)] == self.raw for kind, raw in now):       # still ours
                        self.lost = not fill(self.had)
                    return
            except RuntimeError:
                pass
        self.lost = True
