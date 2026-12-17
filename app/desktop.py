import ctypes as c, win32gui as g, win32api as api, win32process, win32ui, time
from PIL import Image, ImageChops, ImageStat

u = c.windll.user32


def valid(h):
    return bool(
        h
        and g.IsWindow(h)
        and g.IsWindowVisible(h)
        and not g.IsIconic(h)
        and g.GetClientRect(h)[2] > 60
    )


def pid(h):
    return win32process.GetWindowThreadProcessId(h)[1]


def grab(h):
    _, _, w, l = g.GetClientRect(h)
    if w * l > 26000000 or min(w, l) < 32:
        raise ValueError("Choose a restored window")
    dc = g.GetDC(h)
    src = win32ui.CreateDCFromHandle(dc)
    dest = src.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(src, w, l)
    prev = dest.SelectObject(bmp)
    try:
        if not u.PrintWindow(h, dest.GetSafeHdc(), 3):
            raise ValueError("No frame")
        pic = Image.frombuffer(
            "RGB", (w, l), bmp.GetBitmapBits(True), "raw", "BGRX", 0, 1
        )
        pic.thumbnail((1440, 1100), Image.Resampling.BILINEAR)
        return pic
    finally:
        dest.SelectObject(prev)
        dest.DeleteDC()
        src.DeleteDC()
        g.ReleaseDC(h, dc)
        g.DeleteObject(bmp.GetHandle())


def point(h, s):
    _, _, w, l = g.GetClientRect(h)
    return g.ClientToScreen(
        h, (min(w - 1, round(w * s["x"] / 1000)), min(l - 1, round(l * s["y"] / 1000)))
    )


def similar(p, q, s):
    if p.size != q.size:
        return False
    diff = ImageChops.difference(p.convert("L"), q.convert("L"))
    if ImageStat.Stat(diff.resize((96, 64))).mean[0] > 12:
        return False
    if s["action"] == "click":
        x = int(s["x"] * p.width / 1000)
        y = int(s["y"] * p.height / 1000)
        if ImageStat.Stat(diff.crop((x - 18, y - 18, x + 18, y + 18))).mean[0] > 32:
            return False
    return True


keys = {
    "tab": 9,
    "enter": 13,
    "escape": 27,
    "backspace": 8,
    "left": 37,
    "up": 38,
    "right": 39,
    "down": 40,
    "home": 36,
    "end": 35,
    "page up": 33,
    "page down": 34,
}


def check(s):
    a = s["action"]
    t = s["text"]
    if (
        a not in ("answer", "click", "move", "type", "scroll", "key")
        or (a == "key" and t not in keys)
        or (a == "scroll" and t not in ["up", "down"])
        or (a == "type" and (not 0 < len(t) <= 500 or not t.isprintable()))
    ):
        raise ValueError("Please give a simpler instruction.")
    if a in ("click", "move") and not all(
        isinstance(s[k], int) and 0 <= s[k] <= 1000 for k in ("x", "y")
    ):
        raise ValueError("No visible target")


class Input(c.Structure):
    _fields_ = [
        ("kind", c.c_ulong),
        ("pad", c.c_ulong),
        ("vk", c.c_ushort),
        ("scan", c.c_ushort),
        ("flags", c.c_ulong),
        ("rest", c.c_byte * 24),
    ]


def act(h, s):
    check(s)
    if g.GetForegroundWindow() != h or any(
        api.GetAsyncKeyState(k) < 0 for k in [16, 17, 18, 91, 92, 1, 2]
    ):
        raise ValueError("Check focus and release the mouse or modifier keys.")
    a = s["action"]
    t = s["text"]
    if a in ("click", "scroll"):
        if g.GetAncestor(g.WindowFromPoint(api.GetCursorPos()), 2) != h:
            raise ValueError("Target covered. Move the bar or expose the window.")
        if a == "click":
            api.mouse_event(2, 0, 0, 0)
            api.mouse_event(4, 0, 0, 0)
        else:
            api.mouse_event(2048, 0, 0, 360 if t == "up" else -360)
    if a in ("type", "key"):
        raw = t.encode("utf-16-le") if a == "type" else b"\0\0"
        arr = (Input * len(raw))()
        for i in range(0, len(raw), 2):
            for j in (0, 1):
                arr[i + j] = Input(
                    1,
                    0,
                    keys[t] if a == "key" else 0,
                    int.from_bytes(raw[i : i + 2], "little"),
                    (4 if a == "type" else 0) + 2 * j,
                )
        if u.SendInput(len(arr), arr, 40) != len(arr):
            raise ValueError("Windows declined input")
