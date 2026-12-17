"""PetalPilot's non-activating Mac notch and local voice controls."""
import math
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

import AppKit as NS
import AVFoundation as AV
from collections import deque
import ApplicationServices as AX
import objc
import Quartz as Q
from PySide6.QtCore import Qt, Signal, QTimer, QRectF, QPointF
from PySide6.QtGui import (QPainter, QPixmap, QPainterPath, QColor, QPen, QFont,
                           QRadialGradient, QCursor)
from PySide6.QtWidgets import QApplication, QWidget, QMenu
import voice

APPS = {s.lower(): s for s in (
    "Safari", "Finder", "Notes", "Messages", "Mail", "Calendar", "Photos",
    "Music", "Maps", "Calculator", "Reminders", "System Settings", "Spotify",
    "Slack", "FaceTime", "Google Chrome", "Firefox", "TextEdit", "Preview",
    "Visual Studio Code", "Codex", "ChatGPT", "Pages", "Numbers", "Keynote",
    "WhatsApp", "Discord", "Zoom", "App Store", "Brave Browser")}
APPS.update(chrome="Google Chrome", settings="System Settings", vscode="Visual Studio Code")
KEYS = {"new tab": 17, "open a new tab": 17, "open new tab": 17, "zoom in": 24,
        "zoom out": 27, "reset zoom": 29, "undo": 6, "copy": 8, "paste": 9,
        "select all": 0, "go back": 33, "go forward": 30, "refresh": 15,
        "reload": 15, "find": 3, "new window": 45, "switch apps": 48,
        "next tab": 30, "previous tab": 33, "address bar": 37}
DIRECTIONS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
POSITIONS = {"center": (.5, .5), "middle": (.5, .5), "top left": (.15, .15),
             "top right": (.85, .15), "bottom left": (.15, .85),
             "bottom right": (.85, .85), "top": (.5, .15), "bottom": (.5, .85)}
NUMBERS = "one two three four five six seven eight nine".split()


def parse(words):
    if not words.isprintable():
        return None
    words = re.sub(r"^(?:hey petal ?pilot[, ]+|please[, ]+|can you |could you )+",
                   "", words.strip(), flags=re.I)
    text = re.fullmatch(r"(?:type|write|dictate)[:,]? +(.{1,500})", words, re.I)
    if text:
        return "type", text[1]
    p = re.sub(r",? please$", "", words.lower().rstrip(".!?"))
    if p in ("stop", "stop listening", "go to sleep", "pause listening"):
        return "stop", None
    if p in KEYS:
        return "shortcut", p
    if p in ("show grid", "show the grid", "grid", "mouse grid", "hide grid", "cancel grid"):
        return "grid", not p.startswith(("hide", "cancel"))
    m = re.fullmatch(r"(?:grid |number |select )?([1-9]|" + "|".join(NUMBERS) + ")", p)
    if m:
        n = m[1]
        return "cell", int(n)-1 if n.isdigit() else NUMBERS.index(n)
    m = re.fullmatch(r"(?:open|launch|start|switch to) (.+)", p)
    if m and m[1] in APPS:
        return "open", APPS[m[1]]
    if p in ("click", "click here", "click there", "left click", "double click",
             "double-click", "right click", "right-click"):
        return "click", p.replace("-", " ")
    p = re.sub(r"^(?:move|put) (?:the |my )?(?:mouse|cursor|pointer) ", "move ", p)
    m = re.fullmatch(r"(?:move |go )(?:to )?(?:the )?(.+?)(?: corner)?", p)
    if m and m[1] in POSITIONS:
        return "position", POSITIONS[m[1]]
    m = re.fullmatch(r"(move|scroll)(?: the page)? (up|down|left|right)(?: (a little|a bit|more|a lot|\d{1,4})(?: pixels)?)?", p)
    if m:
        distance = m[3] or ""
        scale = 0.25 if distance in ("a little", "a bit") else 2 if distance in ("more", "a lot") else 1
        amount = min(1800, int(distance)) if distance.isdigit() else scale * (450 if m[1] == "scroll" else 180)
        return m[1], tuple(int(d * amount) for d in DIRECTIONS[m[2]])
    if p in ("scroll", "scroll the page", "page down"):
        return "scroll", (0, 450)
    if p == "page up":
        return "scroll", (0, -450)
    target = re.fullmatch(r"(?:point to|move to|hover over) (?:the )?(.{1,70})", p)
    if target:
        return "target", target[1]
    if p in ("scroll to the top", "scroll to top", "scroll to bottom", "scroll to the bottom"):
        return "key", 115 if p.endswith("top") else 119
    if p in ("press escape", "press space", "press tab", "press enter", "press return"):
        return "key", {"escape": 53, "space": 49, "tab": 48, "enter": 36, "return": 36}[p.split()[1]]
    return None


def attribute(element, key):
    error, result = AX.AXUIElementCopyAttributeValue(element, key, None)
    return None if error else result


def locate(pid, name, token):
    """Look for one exact, visible Accessibility label. Never click on a guess."""
    app = AX.AXUIElementCreateApplication(pid)
    AX.AXUIElementSetMessagingTimeout(app, .15)
    window = attribute(app, "AXFocusedWindow")
    if window is None:
        return None
    queue = deque([window])
    found = set()
    deadline = time.monotonic()+2
    for _ in range(600):
        if not queue:
            break
        if token.is_set() or time.monotonic() > deadline:
            return None
        node = queue.popleft()
        for key in ("AXTitle", "AXDescription"):
            label = attribute(node, key)
            if isinstance(label, str) and label.strip().lower() == name:
                pos, size = attribute(node, "AXPosition"), attribute(node, "AXSize")
                if pos and size:
                    ok, pt = AX.AXValueGetValue(pos, AX.kAXValueCGPointType, None)
                    valid, dims = AX.AXValueGetValue(size, AX.kAXValueCGSizeType, None)
                    if ok and valid and dims.width > 0 and dims.height > 0:
                        found.add((round(pt.x+dims.width/2), round(pt.y+dims.height/2)))
                break
        queue.extend(attribute(node, "AXChildren") or [])
    if not queue and len(found) == 1:
        return found.pop()


def post(event):
    Q.CGEventPost(Q.kCGHIDEventTap, event)


def keyboard(kind, value):
    code = KEYS[value] if kind == "shortcut" else value if kind == "key" else 0
    for down in (True, False):
        event = Q.CGEventCreateKeyboardEvent(None, code, down)
        if kind == "type":
            Q.CGEventKeyboardSetUnicodeString(event, len(value.encode("utf-16-le")) // 2, value)
        if kind == "shortcut":
            flags = Q.kCGEventFlagMaskCommand
            if value in ("previous tab", "next tab"):
                flags |= Q.kCGEventFlagMaskShift
            Q.CGEventSetFlags(event, flags)
        post(event)


def click(point, style):
    right = style == "right click"
    for count in range(1, 3 if style == "double click" else 2):
        for kind in ((3, 4) if right else (1, 2)):
            event = Q.CGEventCreateMouseEvent(None, kind, point, int(right))
            Q.CGEventSetIntegerValueField(event, Q.kCGMouseEventClickState, count)
            post(event)


def point():
    here = QCursor.pos()
    return here.x(), here.y()


def surface(widget, level):
    widget.setAttribute(Qt.WA_TranslucentBackground)
    widget.setAttribute(Qt.WA_ShowWithoutActivating)
    if QApplication.platformName() == "cocoa":
        view = objc.objc_object(c_void_p=int(widget.winId()))
        window = view.window()
        window.setHasShadow_(False)
        window.setHidesOnDeactivate_(False)
        window.setLevel_(level)
        window.setCollectionBehavior_(NS.NSWindowCollectionBehaviorCanJoinAllSpaces |
                                      NS.NSWindowCollectionBehaviorFullScreenAuxiliary |
                                      NS.NSWindowCollectionBehaviorStationary)
        return window


FLAGS = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus


class Overlay(QWidget):
    """Click-through targeting grid and moving pointer highlight."""
    def __init__(self):
        super().__init__(None, FLAGS | Qt.WindowTransparentForInput)
        self.native = surface(self, NS.NSStatusWindowLevel + 1)
        self.zone = None
        self.ring = None
        self.depth = 0

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(-self.x(), -self.y())
        if self.zone:
            x, y, w, h = self.zone
            p.setFont(QFont("Helvetica Neue", 13, QFont.Bold))
            for i in range(9):
                box = QRectF(x+i%3*w/3, y+i//3*h/3, w/3, h/3)
                p.setPen(QPen(QColor("#ff93b1"), 1))
                p.setBrush(QColor(45, 14, 35, 35))
                p.drawRect(box)
                p.setBrush(QColor("#361429"))
                p.drawEllipse(box.center(), 13, 13)
                p.setPen(Qt.white)
                p.drawText(box, Qt.AlignCenter, str(i+1))
        if self.ring:
            p.setPen(QPen(QColor("#ff709e"), 2.5))
            p.setBrush(QColor(255, 120, 157, 45))
            p.drawEllipse(QPointF(*self.ring), 19, 19)
        p.end()

    def refresh(self):
        if self.zone or self.ring:
            self.show()
            self.update()
        else:
            self.hide()


class Petal(QWidget):
    received = Signal(object, str, object)

    def __init__(self):
        super().__init__(None, FLAGS)
        self.setWindowTitle("PetalPilot")
        self.setCursor(Qt.PointingHandCursor)
        self.native = surface(self, NS.NSStatusWindowLevel + 2)
        self.overlay = Overlay()
        root = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        self.atlas = QPixmap(str(root / "bloom.png"))
        self.session = self.model = self.motion = None
        self.lock = threading.Lock()
        self.level = self.energy = self.phase = self.until = 0
        self.hot = self.busy = False
        self.label = ""
        self.received.connect(self.hear)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)
        self.anim = QTimer(self)
        self.anim.setTimerType(Qt.PreciseTimer)
        self.anim.setInterval(16)
        self.anim.timeout.connect(self.step)
        self.anchor(78)
        QApplication.instance().screenAdded.connect(self.reposition)
        QApplication.instance().screenRemoved.connect(self.reposition)
        QApplication.primaryScreen().geometryChanged.connect(self.reposition)

    def reposition(self, *_):
        QTimer.singleShot(250, lambda: self.anchor(self.width()))

    def anchor(self, width):
        screen = QApplication.primaryScreen()
        geom = screen.geometry()
        self.resize(width, 47)
        self.move(geom.center().x()+1-width//2, geom.top()+max(0, screen.availableGeometry().top()-geom.top()-1))
        if self.native:
            screen = NS.NSScreen.screens()[0]
            frame = screen.frame()
            inset = screen.safeAreaInsets().top
            y = frame.origin.y + frame.size.height - (inset-1 if inset else 0)
            self.native.setFrameTopLeftPoint_((frame.origin.x+(frame.size.width-width)/2, y))

    def enterEvent(self, e):
        self.hot = True

    def leaveEvent(self, e):
        self.hot = False

    def say(self, text, seconds=2):
        self.label, self.until = text, time.monotonic()+seconds
        self.tick()

    def tick(self):
        live = bool(self.session)
        if live and Q.CGEventSourceKeyState(Q.kCGEventSourceStateCombinedSessionState, 53):
            self.stop()
            return
        if time.monotonic() > self.until:
            self.label = ""
        self.energy += (self.level-self.energy)*.32
        self.phase = (self.phase + (.78 if self.busy else .22 + .49*self.energy if live else .11)) % 48
        target = min(360, 96+self.fontMetrics().horizontalAdvance(self.label)) if self.label else 145 if live else 92 if self.hot else 78
        width = self.width()
        if target != width:
            self.anchor(width + round((target-width)*.24) if abs(target-width)>4 else target)
        self.timer.setInterval(33 if live or self.hot or target != width else 80)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w = self.width()
        path = QPainterPath()
        path.moveTo(0, 0)
        path.cubicTo(13, 0, 7, 17, 15, 30)
        path.quadTo(21, 42, 37, 42)
        path.lineTo(w-37, 42)
        path.quadTo(w-21, 42, w-15, 30)
        path.cubicTo(w-7, 17, w-13, 0, w, 0)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#050405"))
        p.drawPath(path)
        p.setClipPath(path)
        t = self.phase * math.pi/24
        x = min(w/2, 39)
        y = 20 + .8*math.sin(t)
        size = 39 + 1.5*math.sin(t) + 2*self.energy + self.hot
        glow = QRadialGradient(x, y, 29)
        glow.setColorAt(0, QColor(255, 59, 114, 150))
        glow.setColorAt(1, QColor(255, 70, 117, 0))
        p.setBrush(glow)
        p.drawEllipse(QPointF(x, y), 29, 29)
        i = int(self.phase) + 48*(2 if self.energy>.55 else 1 if self.busy or self.energy>.1 else 0)
        p.drawPixmap(QRectF(x-size/2, y-size/2, size, size), self.atlas,
                     QRectF(i%12*96, i//12*96, 96, 96))
        p.save()
        p.translate(x, y)
        p.rotate(8*math.sin(t))
        logo = QPainterPath()
        logo.moveTo(-5, -5)
        logo.lineTo(6, -1)
        logo.lineTo(1.5, 1)
        logo.lineTo(-1, 6)
        logo.closeSubpath()
        p.setBrush(QColor("#36132f"))
        p.setPen(QPen(QColor("#fff1ed"), .65))
        p.drawPath(logo)
        p.restore()
        if self.label and w > 90:
            p.setFont(QFont("Helvetica Neue", 12, QFont.Medium))
            p.setPen(QColor("#fff2f6"))
            p.drawText(QRectF(63, 0, w-85, 38), Qt.AlignVCenter,
                       p.fontMetrics().elidedText(self.label, Qt.ElideRight, w-86))
        elif self.session and w > 100:
            for n in range(9):
                height = 4 + (3+20*self.energy)*(0.5+0.5*math.sin(3*t+n*.92))
                p.setBrush(QColor.fromHsv((333+n*4)%360, 130, 255))
                p.drawRoundedRect(QRectF(69+n*5.5, 19-height/2, 3.2, height), 1.6, 1.6)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.menu()
        elif event.button() == Qt.LeftButton:
            if self.session:
                self.stop()
            else:
                self.start()

    def menu(self):
        self.stop("")
        menu = QMenu()
        menu.addAction("Start listening", self.start)
        examples = menu.addMenu("Voice commands")
        for line in ("Open Safari", "Scroll down", "Move right 200", "Show grid → five → click",
                     "Double click", "Right click", "Type hello", "New tab", "Zoom in", "Stop listening"):
            examples.addAction(line).setEnabled(False)
        menu.addSeparator()
        menu.addAction("Allow Accessibility…", lambda: self.settings("Accessibility"))
        menu.addAction("Microphone settings…", lambda: self.settings("Microphone"))
        menu.addAction("Quit PetalPilot", QApplication.quit)
        menu.exec(QCursor.pos())

    def settings(self, name):
        subprocess.Popen(["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_"+name])

    def stop(self, message="Mic off"):
        if self.session:
            self.session.set()
        self.session = self.motion = None
        self.anim.stop()
        self.overlay.zone = self.overlay.ring = None
        self.overlay.refresh()
        self.busy = False
        self.level = 0
        self.say(message, 1.4)

    def start(self):
        if self.session:
            return
        self.session = token = threading.Event()
        status = AV.AVCaptureDevice.authorizationStatusForMediaType_(AV.AVMediaTypeAudio)
        if status == AV.AVAuthorizationStatusNotDetermined:
            self.say("Allow microphone access", 15)
            # AVFoundation calls this void block on a TCC worker thread.
            # Poll the permission on the GUI thread to keep Qt out of the callback.
            def completed(granted):
                return None
            AV.AVCaptureDevice.requestAccessForMediaType_completionHandler_(
                AV.AVMediaTypeAudio, completed)
            self.check_permission(token)
        else:
            self.hear(token, "permission", status == AV.AVAuthorizationStatusAuthorized)

    def check_permission(self, token):
        if token is not self.session:
            return
        status = AV.AVCaptureDevice.authorizationStatusForMediaType_(AV.AVMediaTypeAudio)
        if status == AV.AVAuthorizationStatusNotDetermined:
            QTimer.singleShot(300, lambda: self.check_permission(token))
        else:
            self.hear(token, "permission", status == AV.AVAuthorizationStatusAuthorized)

    def begin(self, token):
        self.say("Starting mic…", 12)
        threading.Thread(target=self.listen, args=(token,), daemon=True).start()

    def listen(self, token):
        def report(kind, value):
            if not token.is_set():
                self.received.emit(token, kind, value)
        try:
            with self.lock:
                if not token.is_set() and self.model is None:
                    self.model = voice.Whisper()
                if not token.is_set():
                    voice.listen(self.model, token, report, sensitive=True)
        except Exception as exc:
            report("error", str(exc))

    def hear(self, token, kind, value):
        if token is not self.session:
            return
        if kind == "permission":
            if value:
                self.begin(token)
            else:
                self.stop("")
                self.say("Enable PetalPilot in Microphone", 6)
                self.settings("Microphone")
        elif kind == "found":
            pid, pos = value
            if (pos and not self.motion and QApplication.screenAt(QPointF(*pos).toPoint())
                    and NS.NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier() == pid):
                self.glide(*pos)
            else:
                self.say("Try “show grid”")
        elif kind == "level":
            self.level = min(1, math.sqrt(value)*1.6)
        elif kind == "error":
            self.stop("")
            self.say("Check microphone · Right-click", 6)
        elif kind == "ready":
            self.busy = False
            if self.label == "Starting mic…":
                self.say("Listening", 1)
        elif kind == "talk":
            self.say("", 0)
        elif kind == "decode":
            self.busy = True
        elif kind == "words":
            self.command(value)

    def command(self, words):
        action = parse(words)
        if not action:
            self.say("Heard “" + words[:36] + "”")
            return
        kind, value = action
        if kind == "stop":
            self.stop()
            return
        if kind == "open":
            try:
                subprocess.run(["/usr/bin/open", "-a", value], check=True, timeout=3)
                self.say(value)
            except (OSError, subprocess.SubprocessError):
                self.say("Couldn’t open " + value)
            return
        if kind == "cell" and not self.overlay.zone:
            return
        if not AX.AXIsProcessTrusted():
            self.stop("")
            self.say("Allow Accessibility, then tap again", 8)
            AX.AXIsProcessTrustedWithOptions({AX.kAXTrustedCheckOptionPrompt: True})
            self.settings("Accessibility")
            return
        if self.motion:
            return
        if kind == "target":
            pid = NS.NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()
            token = self.session
            def search():
                try:
                    pos = locate(pid, value, token)
                except Exception:
                    pos = None
                if not token.is_set():
                    self.received.emit(token, "found", (pid, pos))
            self.say("Finding " + value)
            threading.Thread(target=search, daemon=True).start()
            return
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        rect = screen.availableGeometry()
        if not self.overlay.zone:
            self.overlay.setGeometry(screen.geometry())
        x, y = point()
        if kind == "grid":
            self.overlay.zone = rect.getRect() if value else None
            self.overlay.depth = 0
            self.overlay.refresh()
            self.say("Say a number" if value else "", 1)
            return
        if kind == "cell":
            a, b, width, height = self.overlay.zone
            width /= 3
            height /= 3
            a += value%3*width
            b += value//3*height
            self.overlay.depth += 1
            self.overlay.zone = (a,b,width,height) if self.overlay.depth<3 else None
            self.glide(round(a+width/2), round(b+height/2))
            return
        self.overlay.zone = None
        self.overlay.refresh()
        if kind == "scroll":
            if self.geometry().contains(x,y):
                center = rect.center()
                self.glide(center.x(), center.y(), value)
            else:
                self.scroll(value)
        elif kind in ("move", "position"):
            if kind == "position":
                x, y = rect.x()+rect.width()*value[0], rect.y()+rect.height()*value[1]
            else:
                x, y = x+value[0], y+value[1]
            self.glide(round(max(rect.left(), min(rect.right(), x))),
                       round(max(rect.top(), min(rect.bottom(), y))))
        elif kind == "click":
            if self.geometry().contains(x, y):
                self.say("Try “move to center”")
                return
            click((x,y), value)
            self.flash((x,y))
        else:
            keyboard(kind, value)
        self.say("Typing" if kind == "type" else words[:32], 1.1)

    def flash(self, pos):
        self.overlay.ring = pos
        self.overlay.refresh()
        QTimer.singleShot(220, self.fade)

    def fade(self):
        if not self.motion:
            self.overlay.ring = None
            self.overlay.refresh()

    def glide(self, x, y, follow=None):
        origin = point()
        duration = min(.85, .28+math.dist(origin, (x,y))/1900)
        self.motion = ("move", origin, (x,y), time.monotonic(), duration, follow)
        self.previous = origin
        self.anim.start()

    def scroll(self, delta):
        self.motion = ("scroll", point(), delta, time.monotonic(), .58, None)
        self.previous = (0,0)
        self.anim.start()

    def step(self):
        if not self.motion:
            return
        kind, origin, goal, start, duration, follow = self.motion
        t = min(1, (time.monotonic()-start)/duration)
        ease = t*t*(3-2*t)
        if kind == "move":
            if math.dist(point(), self.previous)>14:
                self.stop("Movement interrupted")
                return
            pos = tuple(round(a+(b-a)*ease) for a,b in zip(origin, goal))
            post(Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, pos, 0))
            self.overlay.ring = self.previous = pos
            self.overlay.refresh()
        else:
            pos = tuple(round(v*ease) for v in goal)
            dx, dy = (a-b for a,b in zip(pos, self.previous))
            if dx or dy:
                post(Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitPixel, 2, -dy, -dx))
            self.previous = pos
        if t >= 1:
            self.anim.stop()
            self.motion = None
            self.fade()
            if follow:
                self.scroll(follow)


if __name__ == "__main__":
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    petal = Petal()
    if "--request-access" in sys.argv:
        print("Accessibility", AX.AXIsProcessTrustedWithOptions({AX.kAXTrustedCheckOptionPrompt: True}))
        QTimer.singleShot(1500, app.quit)
        sys.exit(app.exec())
    if "--self-test" in sys.argv:
        import sounddevice
        import numpy as np
        model = voice.Whisper()
        model.hear(np.zeros(16000, dtype="f"), 16000)
        assert not petal.atlas.isNull()
        print("Mic authorization", AV.AVCaptureDevice.authorizationStatusForMediaType_(AV.AVMediaTypeAudio))
        print("Accessibility", AX.AXIsProcessTrusted())
        assert parse("scroll down") == ("scroll", (0, 450))
        assert Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitPixel, 2, -10, 0)
        print("PetalPilot self-test passed")
        sys.exit(0)
    petal.show()
    petal.anchor(78)
    app.aboutToQuit.connect(lambda: petal.stop(""))
    app.exec()
