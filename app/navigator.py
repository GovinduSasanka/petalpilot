"""Read Chrome's visible Windows accessibility controls. No browser data files or remote debugging."""

import re, os, time, subprocess, threading, ctypes, win32gui as g, win32api as api, win32process
from pathlib import Path
from urllib.parse import quote_plus
from stream import app_path
from desktop import valid, pid
import comtypes, comtypes.client as cc

A = cc.GetModule("UIAutomationCore.dll")


def program(h):
    try:
        process = api.OpenProcess(0x1000, False, pid(h))
        try:
            name = ctypes.create_unicode_buffer(4096)
            length = ctypes.c_uint(len(name))
            if ctypes.windll.kernel32.QueryFullProcessImageNameW(
                int(process), 0, name, ctypes.byref(length)
            ):
                return Path(name.value).name.lower()
        finally:
            process.Close()
    except Exception:
        pass
    return ""


def windows(exe="chrome.exe"):
    out = []

    def add(h, _):
        if (
            valid(h)
            and not g.GetWindow(h, 4)
            and g.GetWindowText(h)
            and (exe != "chrome.exe" or g.GetClassName(h) == "Chrome_WidgetWin_1")
            and program(h) == exe
        ):
            out.append(h)

    g.EnumWindows(add, None)
    return out


def area(h):
    return api.GetMonitorInfo(api.MonitorFromWindow(h, 2))["Work"]


def move(h, box, side=""):
    x, y, r, b = box
    if side == "left":
        r = (x + r) // 2
    if side == "right":
        x = (x + r) // 2
    if ctypes.windll.user32.IsZoomed(h):
        g.ShowWindow(h, 9)
    g.SetWindowPos(h, 0, x, y, r - x, b - y, 0x40)


def show(h):
    if not valid(h):
        raise ValueError("Target no longer open.")
    if h != g.GetForegroundWindow():
        try:
            g.SetForegroundWindow(h)
        except Exception:
            pass


def hot(h, *keys):
    show(h)
    if h != g.GetForegroundWindow() or any(
        api.GetAsyncKeyState(k) < 0 for k in (16, 17, 18, 91, 92)
    ):
        raise ValueError("Bring the target to the front and release modifier keys.")
    try:
        for k in keys:
            api.keybd_event(k, 0, 0, 0)
    finally:
        for k in reversed(keys):
            api.keybd_event(k, 0, 2, 0)


def number(text):
    nums = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
    for n, t in enumerate(nums, 1):
        if re.search(
            r"\b("
            + t
            + "|"
            + str(n)
            + r"(?:st|nd|rd|th)?|"
            + ("one two three four five six seven eight nine ten".split()[n - 1])
            + ("|" + "forth" if n == 4 else "")
            + r")\b",
            text,
        ):
            return n
    return None


def parse(t):
    t = re.sub(r"\s+", " ", t.lower()).strip()
    if t in (
        "reopen tab",
        "reopen the last tab",
        "reopen the closed tab",
        "restore last tab",
        "reopen that tab",
        "reopen the tab",
        "open the tab once again",
    ):
        return "reopen", None
    if t in (
        "close this tab",
        "close current tab",
        "close the current tab",
        "close this chrome tab",
    ):
        return "close", None
    if t in (
        "go back",
        "go back in chrome",
        "back in chrome",
        "go forward",
        "go forward in chrome",
    ):
        return "history", 39 if "forward" in t else 37
    if re.search(
        r"\b(?:dont|do not|never|delete|remove|rename|sign out|close|pay|purchase|send|post|upload|share)\b",
        t,
    ):
        return
    if t in (
        "stop recording in obs",
        "stop the recording in obs",
        "obs stop recording",
    ):
        return "obs", None
    search = re.fullmatch(
        r"(?:please |can you |could you )?(?:search|look up|find)(?: on)? (google|youtube) for (.{1,150})",
        t,
    )
    if search:
        return "url", (
            "https://www.google.com/search?q="
            if search[1] == "google"
            else "https://www.youtube.com/results?search_query="
        ) + quote_plus(search[2])
    jump = re.fullmatch(
        r"(?:go back to|switch to|go to|open the) (?:the )?(.{2,42}) tab", t
    )
    if (
        jump
        and jump[1] not in ("new", "current", "next", "previous")
        and not number(jump[1])
    ):
        return "named", jump[1].replace("exactly draw", "excalidraw")
    if (
        re.search(r"\bprofiles?\b", t)
        and number(t)
        and re.search(
            r"\b(?:use|choose|select|pick|click|open|profile number|go|switch|launch|fourth profile|4th profile)\b",
            t,
        )
    ):
        return "profile", number(t)
    if (
        "chrome" in t
        and re.search(r"\b(left|right)\b", t)
        and re.search(r"\b(vs code|vscode|visual studio code)\b", t)
    ):
        return "split", "right" if re.search(
            r"(chrome.{0,25}left|left.{0,25}chrome)", t
        ) else "left"
    if (
        re.search(r"\b(?:open|launch|start)\b", t)
        and re.search(r"\b(?:vs code|vscode|visual studio code)\b", t)
        and not re.search("project|build|create", t)
    ):
        return "code", None
    if (
        re.search(
            r"\b(?:read|describe|whats|what is|what do you see|tell me|show me|list)\b",
            t,
        )
        and re.search(r"\b(?:tabs?|page|chrome|profiles?)\b", t)
        and not re.search(r"chart|video|price|search for", t)
    ):
        return "read", None
    if re.search(r"\b(?:go to|open|launch|visit|navigate to|take me to)\b", t):
        for name, url in [
            ("excalidraw", "https://excalidraw.com/"),
            ("exactly draw", "https://excalidraw.com/"),
            ("google flights", "https://www.google.com/travel/flights"),
            ("youtube", "https://www.youtube.com/"),
            ("tradingview", "https://www.tradingview.com/"),
            ("trading view", "https://www.tradingview.com/"),
            ("google maps", "https://maps.google.com/"),
            ("twitter", "https://x.com/"),
        ]:
            if name in t and not re.search(
                r"\b(search|find|play|draw a|check|look up|chart|from)\b", t
            ):
                return "url", url
    if (
        re.search(r"\b(?:switch|go|choose|click|select)\b", t)
        and "tab" in t
        and number(t)
        and number(t) < 9
    ):
        return "tab", number(t)
    if (
        re.search(r"\b(?:open|create|start|give me|make)\b.*\bnew tab\b", t)
        and not re.search("and |go to|search|visit|find|play", t)
        or t == "new tab"
    ):
        return "new", None
    if (
        re.search(r"\bchrome\b", t)
        and re.search(r"\b(?:open|launch|start|bring up|switch to)\b", t)
        and not re.search("search|go to|visit|and then|website|tab", t)
    ):
        return "chrome", None
    if "maximize" in t and ("chrome" in t or "window" in t) and "font" not in t:
        return "max", None
    if re.search(
        r"\b(?:zoom in|zoom out|increase the font size|decrease the font size|reset zoom)\b",
        t,
    ):
        return (
            "zoom",
            48 if "reset" in t else 189 if "out" in t or "decrease" in t else 187,
        )
    if (
        re.search(r"\b(?:hide|toggle|minimize|collapse)\b.*\b(?:side bar|sidebar)\b", t)
        and "code" in t
    ):
        return "sidebar", None


def elements(root, condition, max_n=60):
    arr = root.FindAll(4, condition)
    for i in range(min(arr.Length, max_n)):
        e = arr.GetElement(i)
        if not e.CurrentIsOffscreen:
            yield e


def match(ui, root, key, value):
    return list(elements(root, ui.CreatePropertyCondition(key, value)))


def cards(ui, root):
    a = match(ui, root, 30011, "profileCardButton")
    return sorted(
        a,
        key=lambda e: (e.CurrentBoundingRectangle.top, e.CurrentBoundingRectangle.left),
    )


def describe(ui, root):
    items = cards(ui, root)
    if items:
        return "Chrome profiles in display order\n" + "\n".join(
            str(i + 1) + ". " + e.CurrentName for i, e in enumerate(items)
        )
    docs = match(ui, root, 30011, "RootWebArea")
    if not docs:
        return root.CurrentName
    doc = max(
        docs,
        key=lambda e: (
            (e.CurrentBoundingRectangle.right - e.CurrentBoundingRectangle.left)
            * (e.CurrentBoundingRectangle.bottom - e.CurrentBoundingRectangle.top)
        ),
    )
    out = [doc.CurrentName or root.CurrentName]
    for e in elements(doc, ui.CreateTrueCondition(), 90):
        if (
            e.CurrentControlType not in (50000, 50003, 50005, 50020, 50030)
            or e.CurrentIsPassword
        ):
            continue
        name = e.CurrentName.strip()
        if name and not name.startswith("More actions") and name not in out:
            out.append(name[:210])
        if len(out) > 18:
            break
    return "\n".join(out)[:1500]


def codepath():
    for base in [
        Path(os.environ["LOCALAPPDATA"]) / "Programs",
        Path(os.environ["ProgramFiles"]),
    ]:
        path = base / "Microsoft VS Code" / "Code.exe"
        if path.is_file():
            return str(path)
    raise ValueError("VS Code not found.")


def navigate(task, monitor, window, active, cancel, notify):
    comtypes.CoInitialize()
    try:
        return perform(task, monitor, window, active, cancel, notify)
    finally:
        comtypes.CoUninitialize()


def perform(task, monitor, window, active, cancel, notify):
    action, arg = task

    def guard():
        if cancel.is_set():
            raise InterruptedError()

    def wait(fn, limit=4):
        end = time.monotonic() + limit
        while True:
            guard()
            v = fn()
            if v:
                return v
            if time.monotonic() > end:
                raise ValueError(
                    "No matching visible control. Open the correct Chrome window and try again."
                )
            time.sleep(0.06)

    def candidates(exe="chrome.exe"):
        arr = windows(exe)
        if window > 0:
            return [h for h in arr if h == window]
        return [h for h in arr if int(api.MonitorFromWindow(h, 2)) == monitor]

    guard()
    work = api.GetMonitorInfo(
        api.MonitorFromWindow(window, 2)
        if window > 0
        else next(h for h, _, _ in api.EnumDisplayMonitors() if int(h) == monitor)
    )["Work"]
    if action in ("chrome", "code"):
        exe = "chrome.exe" if action == "chrome" else "code.exe"
        before = set(windows(exe))
        path = app_path("chrome") if action == "chrome" else codepath()
        if not path:
            raise ValueError("Chrome not installed.")
        subprocess.Popen([str(path)] + (["--new-window"] if action == "chrome" else []))

        def getwin():
            found = windows(exe)
            return next((h for h in found if h not in before), None) or next(
                (h for h in found if h == g.GetForegroundWindow()), None
            )

        h = wait(getwin, 7)
        guard()
        if area(h) != work:
            move(h, work)
        return "Opened", g.GetWindowText(h)
    if action == "split":
        if window > 0:
            raise ValueError("Choose Live desktop to use two apps.")
        chrome = candidates()
        code = candidates("code.exe")
        if not chrome or not code:
            raise ValueError("Open both Chrome and VS Code on this display first.")
        move(code[0], work, arg)
        move(chrome[0], work, "right" if arg == "left" else "left")
        return "Split", "Placed Chrome and VS Code side by side."
    if action == "obs":
        h = wait(lambda: candidates("obs64.exe"), 0.6)[0]
        ui = cc.CreateObject(A.CUIAutomation, interface=A.IUIAutomation)
        buttons = match(ui, ui.ElementFromHandle(h), 30005, "Stop Recording")
        if len(buttons) != 1 or buttons[0].CurrentControlType != 50000:
            raise ValueError("No active OBS recording control found.")
        guard()
        buttons[0].GetCurrentPattern(10000).QueryInterface(
            A.IUIAutomationInvokePattern
        ).Invoke()
        return "OBS", "Requested Stop Recording. Check OBS for any final confirmation."
    if action == "sidebar":
        h = wait(lambda: candidates("code.exe"), 0.4)[0]
        hot(h, 17, 66)
        return "Sidebar", "Toggled the VS Code sidebar."
    if (
        action in ("zoom", "max")
        and active
        and active in candidates("code.exe") + candidates()
    ):
        h = active
    else:
        h = wait(candidates, 0.7)[0]
    if action == "zoom":
        hot(h, 17, arg)
        return "Zoom", "Adjusted zoom."
    if action == "max":
        g.ShowWindow(h, 3)
        return "Maximized", "Maximized the window."
    ui = cc.CreateObject(A.CUIAutomation, interface=A.IUIAutomation)
    root = ui.ElementFromHandle(h)
    if action == "named":
        tabs = [
            e for e in match(ui, root, 30003, 50019) if arg in e.CurrentName.lower()
        ]
        if len(tabs) != 1:
            raise ValueError("No unique matching tab. Try a tab number.")
        guard()
        tabs[0].GetCurrentPattern(10010).QueryInterface(
            A.IUIAutomationSelectionItemPattern
        ).Select()
        return "Switched", g.GetWindowText(h)
    if action in ("close", "reopen", "history"):
        if action == "close":
            if len(match(ui, root, 30003, 50019)) < 2:
                raise ValueError("Only one tab is visible. I left the window open.")
            hot(h, 17, 87)
        elif action == "reopen":
            hot(h, 17, 16, 84)
        else:
            hot(h, 18, arg)
        return "Done", "Chrome navigation requested."
    if action == "read":
        return "Reply", describe(ui, root)
    if action == "profile":

        def picker():
            for w in candidates():
                if g.GetWindowText(w) != "Google Chrome" and w != h:
                    continue
                opts = cards(ui, ui.ElementFromHandle(w))
                if opts:
                    return w, opts

        h, opts = wait(picker, 1.6)
        if arg > len(opts):
            raise ValueError(
                "Only "
                + str(len(opts))
                + " profile cards are visible. No selection was made."
            )
        item = opts[arg - 1]
        rect = item.CurrentBoundingRectangle
        name = item.CurrentName
        browser = pid(h)
        if not item.CurrentIsEnabled or item.CurrentAutomationId != "profileCardButton":
            raise ValueError("That profile is unavailable.")
        notify((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
        guard()
        if not valid(h) or pid(h) != browser:
            raise ValueError("Picker changed.")
        item.GetCurrentPattern(10000).QueryInterface(
            A.IUIAutomationInvokePattern
        ).Invoke()

        def opened():
            for w in windows():
                if pid(w) != browser or w == h:
                    continue
                if (
                    w != g.GetForegroundWindow()
                    and int(api.MonitorFromWindow(w, 2)) != monitor
                ):
                    continue
                r = ui.ElementFromHandle(w)
                if (
                    name.lower().startswith("open ")
                    and name.lower().endswith(" profile")
                    and name[5:-8].casefold()
                    not in [
                        a.CurrentName.casefold()
                        for a in match(ui, r, 30012, "AvatarToolbarButton")
                    ]
                ):
                    continue
                if match(ui, r, 30011, "RootWebArea"):
                    return w, r

        w, r = wait(opened, 6)
        if window < 0 and area(w) != work:
            move(w, work)
        return "Selected", "Profile " + str(arg) + " opened. " + describe(ui, r)
    if action == "url":
        if window > 0:
            raise ValueError("Choose Live desktop to open websites across windows.")
        show(h)
        if h != g.GetForegroundWindow() or cards(ui, root):
            raise ValueError("Select a profile and bring Chrome forward first.")
        hot(h, 17, 84)
        time.sleep(0.18)
        guard()
        if (
            g.GetForegroundWindow() != h
            or ui.GetFocusedElement().CurrentClassName != "OmniboxViewViews"
        ):
            raise ValueError("Address bar did not receive focus.")
        from desktop import act

        act(h, dict(action="type", text=arg))
        if ui.GetFocusedElement().CurrentClassName != "OmniboxViewViews":
            raise ValueError("Address bar changed.")
        hot(h, 13)
        return "Opened", "Navigated to " + arg
    if action == "new":
        count = len(match(ui, root, 30003, 50019))
        buttons = [
            e
            for e in match(ui, root, 30012, "TabStripControlButton")
            if e.CurrentName.lower().startswith("new tab")
        ]
        guard()
        if buttons:
            buttons[0].GetCurrentPattern(10000).QueryInterface(
                A.IUIAutomationInvokePattern
            ).Invoke()
        elif not cards(ui, root):
            hot(h, 17, 84)
        else:
            raise ValueError("Choose a Chrome profile first.")
        wait(
            lambda: (
                len(match(ui, root, 30003, 50019)) > count
                and "new tab" in g.GetWindowText(h).lower()
            ),
            2,
        )
        time.sleep(0.18)
        return "New tab", describe(ui, ui.ElementFromHandle(h))
    if action == "tab":
        hot(h, 17, 48 + arg)
        return "Tab " + str(arg), "Switched tabs."
    raise ValueError("Unknown action.")
