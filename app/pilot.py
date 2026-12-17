import sys, os, time, math, re, threading, traceback
from PySide6.QtCore import *
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from desktop import *
import navigator as nav
import studio
from bloom import Bloom
from stream import Stream, display_point, local_app, launch
from brain import Brain
from voice import Whisper, listen


def worker(f):
    threading.Thread(target=f, daemon=True).start()


def motion():
    flag = c.c_int(1)
    u.SystemParametersInfoW(0x1042, 0, c.byref(flag), 0)
    return bool(flag.value)


def curve(x):
    return 1 - (1 - x) ** 4


class Halo(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(100, 100)
        self.phase = 0

    def mark(self, pt, phase):
        self.phase = phase
        if not self.isVisible():
            self.show()
        g.SetWindowPos(
            int(self.winId()),
            -1,
            pt[0] - round(50 * self.devicePixelRatio()),
            pt[1] - round(50 * self.devicePixelRatio()),
            0,
            0,
            17,
        )
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(50, 50)
        grad = QRadialGradient(0, 0, 31)
        grad.setColorAt(0, QColor(255, 56, 101, 140))
        grad.setColorAt(1, QColor(35, 90, 255, 0))
        p.setBrush(grad)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(), 31, 31)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 71, 110, round(255 * (1 - self.phase))), 2.6))
        r = 15 + 25 * self.phase
        p.drawEllipse(QPointF(), r, r)
        p.setBrush(QColor("#ee3970"))
        p.setPen(QPen(Qt.white, 1.6))
        p.drawPolygon(
            QPolygonF([QPointF(0, 0), QPointF(8, 23), QPointF(12, 14), QPointF(22, 10)])
        )


class Meter(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(42, 32)
        self.level = 0
        self.busy = False
        self.live = False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = time.monotonic() * 7
        for i in range(7):
            v = (
                (0.5 + 0.5 * math.sin(i * 0.82 - t))
                if self.busy
                else self.level * abs(math.cos(t + i * 1.7))
            )
            r = (
                2 + (1 - abs(i - 3) / 4) * (6 + 6 * v)
                if self.live or self.busy
                else (2, 5, 8, 4, 10, 6, 2)[i]
            )
            p.setPen(
                QPen(
                    QColor.fromHsv((328 + i * 7) % 360, 178, 243),
                    3.3,
                    Qt.SolidLine,
                    Qt.RoundCap,
                )
            )
            p.drawLine(QPointF(i * 5 + 5, 16 - r), QPointF(i * 5 + 5, 16 + r))


class Bar(QWidget):
    signal = Signal(str, object)

    def __init__(self):
        super().__init__(None, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setWindowTitle("PetalPilot")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.signal.connect(self.receive, Qt.QueuedConnection)
        self.motion = motion()
        self.session = 0
        self.seq = 0
        self.h = 0
        self.pad = None
        self.image = None
        self.reading = False
        self.pending = None
        self.flight = None
        self.pulse = 0
        self.brain = Brain()
        self.asr = None
        self.voice = None
        self.halo = Halo()
        self.stream = None
        self.active = 0
        self.icon = None
        self.caption = ""
        self.requestOwner = 0
        self.ownWin = 0
        self.micloading = False
        self.busy = False
        self.lastesc = False
        self.esc = 0
        self.n = 0
        self.lastframe = 0
        self.ref = None
        self.ready = False
        self.navstop = threading.Event()
        self.localbusy = False
        self.queue = []
        self.lastzoom = None
        self.project = ""
        self.maker = None
        self.version = 0
        self.setStyleSheet("""
  QWidget { font: 10pt 'Segoe UI'; color:#331c30; }
  QFrame#body {background:#fff9f6;border:1px solid #f4c8cb;border-radius:24px}
  QPushButton {background:#f6e6e5; border:0; border-radius:14px; padding:6px 12px; font-weight:600}
  QPushButton:hover {background:#ffd8db}
  QPushButton:pressed {background:#f7c2ce}
  QPushButton:disabled {color:#967788}
  QPushButton#main {color:white;background:#d22b60}
  QPushButton#main:hover {background:#ff769b}
  QPushButton:checked {background:#442339;color:#ffcad4}
  QComboBox,QLineEdit {background:#fffefe; border:1px solid #ecd5d7; border-radius:12px; padding:8px 10px;selection-background-color:#db325f}
  QComboBox::drop-down {border:0;width:18px}
  QComboBox QAbstractItemView {background:#392438;color:white;selection-background-color:#b22a59}
  QCheckBox {font-size:9pt;color:#553444}
  """)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSizeConstraint(QLayout.SetFixedSize)
        body = QFrame()
        body.setObjectName("body")
        box.addWidget(body)
        stack = QVBoxLayout(body)
        stack.setContentsMargins(17, 14, 17, 13)
        stack.setSpacing(9)

        def row(parent):
            r = QHBoxLayout()
            r.setSpacing(7)
            parent.addLayout(r)
            return r

        def btn(r, t, click, main=False):
            b = QPushButton(t)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(31)
            b.clicked.connect(lambda: click())
            r.addWidget(b)
            if main:
                b.setObjectName("main")
            return b

        top = row(stack)
        self.meter = Meter()
        top.addWidget(self.meter)
        self.state = QLabel("PetalPilot")
        self.state.setMinimumWidth(110)
        self.state.setStyleSheet("font-weight:600;font-size:13pt")
        top.addWidget(self.state, 1)
        self.mic = btn(top, "Mic off", self.toggle)
        self.mic.setCheckable(True)
        self.mic.setEnabled(False)
        self.end = btn(top, "Stop", self.stop)
        self.end.hide()
        self.end.setStyleSheet("color:#992740;background:#ffdee3")
        self.fold = btn(top, "⌃", self.expand)
        self.fold.setFixedWidth(36)
        self.quit = btn(top, "×", self.close)
        self.quit.setFixedWidth(34)
        self.panel = QWidget()
        self.panel.setFixedWidth(482)
        stack.addWidget(self.panel)
        v = QVBoxLayout(self.panel)
        v.setContentsMargins(6, 0, 6, 6)
        v.setSpacing(10)
        self.account = QLabel("Connecting to ChatGPT…")
        self.account.setStyleSheet("color:#965269;font-size:9pt")
        v.addWidget(self.account)
        self.setup = QWidget()
        v.addWidget(self.setup)
        sv = QVBoxLayout(self.setup)
        sv.setContentsMargins(0, 0, 0, 0)
        r = row(sv)
        self.pick = QComboBox()
        self.pick.setToolTip("Select a window to share")
        self.pick.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        r.addWidget(self.pick, 1)
        btn(r, "Refresh", self.windows)
        btn(r, "Practice", self.practice)
        r = row(sv)
        self.use = QCheckBox("Listen on start")
        self.use.setChecked(True)
        r.addWidget(self.use)
        self.cloud = QCheckBox("Use ChatGPT")
        r.addWidget(self.cloud)
        self.cloud.toggled.connect(self.accountline)
        r.addStretch()
        btn(r, "Start session", self.start, True)
        self.note = QLabel(
            "Choose one window. Speech is transcribed locally. Requests and window snapshots go to ChatGPT through Codex."
        )
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color:#795063;font-size:9pt")
        sv.addWidget(self.note)
        self.live = QWidget()
        v.addWidget(self.live)
        lv = QVBoxLayout(self.live)
        lv.setSpacing(9)
        lv.setContentsMargins(0, 0, 0, 0)
        self.heard = QLabel("")
        self.heard.setTextFormat(Qt.PlainText)
        self.heard.setStyleSheet("color:#c2265a")
        self.heard.setWordWrap(True)
        self.heard.setMaximumHeight(54)
        lv.addWidget(self.heard)
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        self.out.setStyleSheet("background:transparent;border:none;")
        self.out.setFixedHeight(64)
        lv.addWidget(self.out)
        r = row(lv)
        self.field = QLineEdit()
        self.field.setPlaceholderText("Speak naturally or type a request…")
        self.field.returnPressed.connect(self.submit)
        self.field.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        r.addWidget(self.field, 1)
        self.ask = btn(r, "Ask", self.submit, True)
        self.field.setMinimumWidth(100)
        self.no = btn(r, "Cancel", self.cancel)
        self.no.hide()
        r = row(lv)
        self.more = QCheckBox("Follow through")
        self.more.setChecked(True)
        r.addWidget(self.more)
        r.addStretch()
        self.speed = QComboBox()
        self.speed.addItems(["Smooth cursor", "Fast cursor", "Reduced motion"])
        self.speed.setCurrentIndex(1)
        r.addWidget(self.speed)
        self.live.hide()
        self.ownWin = int(self.winId())
        self.icon = Bloom(self)
        self.icon.setToolTip("Click for options")
        self.windows()
        self.center()
        self.fade = QPropertyAnimation(self, b"windowOpacity")
        self.fade.setDuration(150)
        self.fade.setStartValue(0.15)
        self.fade.setEndValue(1.0)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.note.setText(
            "Clicks, typing and keys run automatically. Double Esc stops the session. ChatGPT receives your requests and frames from the selected display or window."
        )
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(160)
        self.hot = u.RegisterHotKey(int(self.winId()), 41, 0x4003, 120)
        self.accountline()

    def nativeEvent(self, t, msg):
        from ctypes.wintypes import MSG

        if MSG.from_address(int(msg)).message == 786:
            self.stop()
            return True, 0
        return super().nativeEvent(t, msg)

    def boot(self):
        b = self.brain

        def init():
            try:
                b.start()
                self.signal.emit("connected", b)
            except Exception as e:
                self.signal.emit("failed", (b, str(e)))

        worker(init)

    def loadvoice(self):
        try:
            self.asr = Whisper()
            self.signal.emit("loaded", None)
        except Exception as e:
            self.signal.emit("asrerror", str(e))

    def center(self):
        self.layout().activate()
        self.adjustSize()
        if not self.icon:
            return
        mid = self.icon.geometry().center()
        screen = QApplication.screenAt(mid) or QApplication.primaryScreen()
        r = screen.availableGeometry()
        y = self.icon.geometry().bottom() + 5
        if y + self.height() > r.bottom():
            y = self.icon.y() - self.height() - 5
        self.move(
            max(r.left(), min(r.right() - self.width(), mid.x() - self.width() // 2)),
            max(r.top(), y),
        )

    def expand(self):
        if self.isVisible():
            self.hide()
        else:
            self.reveal()

    def reveal(self):
        if self.isVisible():
            return
        self.center()
        self.show()
        self.raise_()
        self.activateWindow()
        self.center()
        if self.motion and self.speed.currentIndex() != 2:
            self.fade.start()

    def windows(self):
        self.pick.clear()
        self.displays = {}
        for i, (handle, _, rect) in enumerate(api.EnumDisplayMonitors()):
            self.displays[-i - 1] = (int(handle), rect)
            self.pick.addItem(
                "Live desktop  ·  Display " + str(i + 1) + "  +  taskbar", -i - 1
            )

        def add(h, x):
            if (
                valid(h)
                and h
                not in (self.ownWin, int(self.icon.winId()), int(self.halo.winId()))
                and g.GetWindowText(h)
                and not g.GetWindow(h, 4)
                and g.GetWindowText(h) != "Program Manager"
            ):
                self.pick.addItem(g.GetWindowText(h)[:90], h)

        g.EnumWindows(add, None)

    def practice(self):
        if not self.pad:
            self.pad = QWidget(None, Qt.WindowStaysOnTopHint | Qt.Window)
            self.pad.setWindowTitle("Practice • PetalPilot")
            self.pad.setStyleSheet(
                'font:13pt "Segoe UI";background:#f2f6ff;color:#18203b'
            )
            v = QVBoxLayout(self.pad)
            v.setContentsMargins(30, 24, 30, 30)
            v.setSpacing(18)
            v.addWidget(QLabel("Practice notes"))
            self.paper = QTextEdit()
            self.paper.setStyleSheet(
                "background:white;border:1px solid #a8bad6;border-radius:8px"
            )
            v.addWidget(self.paper)
            self.blue = QPushButton("Turn green")
            self.blue.setStyleSheet(
                "background:#1264ec;color:white;border-radius:16px;padding:16px;"
            )
            self.blue.clicked.connect(self.success)
            v.addWidget(self.blue)
            self.pad.setGeometry(55, 325, 500, 310)
        self.pad.show()
        self.pad.raise_()
        self.windows()
        self.pick.setCurrentIndex(self.pick.findData(int(self.pad.winId())))
        self.note.setText(
            "Say “Type hello” or use ChatGPT to click the blue button. Actions run immediately. Press Esc twice to stop."
        )

    def success(self):
        self.blue.setText("Success")
        self.blue.setStyleSheet(
            "background:#007859;color:white;border-radius:16px;padding:16px"
        )

    def accountline(self):
        cloud = self.cloud.isChecked()
        mode = (
            (
                "ChatGPT"
                if self.ready
                else "Connecting…"
                if self.h
                else "ChatGPT via Codex"
            )
            if cloud
            else "Local commands"
        )
        self.account.setText(
            "●   "
            + mode
            + "    ·    "
            + (self.caption[:34] if self.h else "Choose your workspace")
        )
        self.note.setText(
            (
                "ChatGPT receives requests and selected screen images for visual tasks."
                if cloud
                else "Speech stays on this PC. Enable ChatGPT for visual tasks."
            )
            + " Actions run immediately. Press Esc twice to stop."
        )

    def start(self):
        h = self.pick.currentData()
        if not h or h > 0 and not valid(h):
            self.note.setText("Refresh and select an open window.")
            return
        self.h = h
        self.owner = pid(h) if h > 0 else 0
        self.session += 1
        self.image = None
        self.lastframe = 0
        self.caption = self.pick.currentText()
        self.timer.start(32)
        self.icon.notice = ""
        self.icon.until = 0
        self.active = 0
        if self.cloud.isChecked():
            self.boot()
        if h < 0:
            self.mon, self.bounds = self.displays[h]
            self.stream = Stream(self.mon, self.bounds)
            self.videoid = 0
        self.setup.hide()
        self.live.show()
        self.end.show()
        self.mic.setEnabled(True)
        self.heard.setText("")
        self.out.setPlainText("Ask me about this window. Press Esc twice to stop.")
        self.center()
        self.accountline()
        if self.use.isChecked():
            self.mic.setChecked(True)
            self.toggle()
        else:
            self.state.setText("Watching")
        self.hide()
        if h > 0:
            if self.pad and h == int(self.pad.winId()):
                self.pad.raise_()
                self.pad.activateWindow()
            else:
                nav.show(h)

    def toggle(self):
        if self.voice:
            self.voice.set()
            self.voice = None
        if self.mic.isChecked() and self.h:
            self.mic.setText("Mute")
            self.state.setText("Starting mic…")
            if not self.asr:
                if not self.micloading:
                    self.micloading = True
                    worker(self.loadvoice)
                return
            self.voice = ev = threading.Event()

            def event(k, v):
                self.signal.emit("audio", (ev, k, v))

            def run():
                try:
                    listen(self.asr, ev, event)
                except Exception as e:
                    event("error", str(e))

            worker(run)
        else:
            self.mic.setText("Mic off")
            self.meter.live = False
            self.meter.level = 0
            self.meter.update()
            self.state.setText("Watching" if self.h else "PetalPilot")

    def cancel(self):
        self.navstop.set()
        self.localbusy = False
        self.queue.clear()
        self.seq += 1
        self.pending = None
        self.ref = None
        self.busy = False
        self.flight = None
        self.pulse = 0
        self.halo.hide()
        self.no.hide()
        self.ask.show()
        self.meter.busy = False
        self.timer.setInterval(32 if self.h else 160)
        self.icon.until = 0
        self.icon.setToolTip("Click for options")
        self.state.setText("Listening" if self.voice else "Watching")
        self.out.setPlainText("Cancelled.")

    def stop(self):
        if not self.h:
            return
        self.timer.start(160)
        if self.stream:
            self.stream.close()
            self.stream = None
        self.project = ""
        self.version += 1
        if self.maker:
            worker(self.maker.close)
            self.maker = None
        self.lastzoom = None
        self.h = 0
        self.session += 1
        self.cancel()
        self.mic.setChecked(False)
        self.toggle()
        self.mic.setEnabled(False)
        self.end.hide()
        self.live.hide()
        self.setup.show()
        self.image = None
        self.field.clear()
        self.heard.clear()
        self.hide()
        self.ready = False
        old = self.brain
        worker(old.close)
        self.brain = Brain()
        self.asr = None
        self.accountline()
        self.windows()
        self.icon.setToolTip("Click for options")

    def closeEvent(self, e):
        if self.voice:
            self.voice.set()
        if self.stream:
            self.stream.close()
        self.icon.close()
        self.timer.stop()
        self.halo.close()
        u.UnregisterHotKey(int(self.winId()), 41)
        if self.pad:
            self.pad.close()
        if self.maker:
            self.maker.close()
        self.brain.close()
        QApplication.quit()

    def receive(self, k, v):
        if k == "connected" and v is self.brain:
            self.ready = True
            self.accountline()
        elif k == "failed" and v[0] is self.brain:
            self.account.setText(v[1][:65])
        elif k == "loaded":
            self.micloading = False
            if not self.h:
                self.asr = None
            self.accountline()
            if self.h and self.mic.isChecked() and not self.voice:
                self.toggle()
        elif k == "asrerror":
            self.micloading = False
            self.mic.setChecked(False)
            self.toggle()
            self.fail("Voice unavailable. " + v[:100])
        elif k == "audio":
            ev, event, value = v
            if ev != self.voice or not self.h:
                return
            if event == "level":
                self.meter.level = value
            if event == "error":
                self.mic.setChecked(False)
                self.toggle()
                self.fail("Check microphone input. " + value)
            if event == "words":
                self.command(value)
            if event in ("ready", "talk", "decode"):
                self.meter.live = True
                if not self.busy and not self.pending:
                    self.state.setText(
                        dict(
                            ready="Listening", talk="Hearing you", decode="Transcribing"
                        )[event]
                    )
        elif k == "project" and v[0] == self.version and self.h:
            _, kind, result = v
            self.maker = None
            if isinstance(result, Exception):
                self.fail(str(result))
                return
            try:
                path = studio.save(result, kind)
                self.project = result
                studio.preview(path, kind == "app")
                self.icon.flash("Created")
                self.out.setPlainText("Saved " + str(path))
            except Exception as e:
                self.fail(str(e))
        elif k == "mark" and v[0] == self.seq and self.h:
            self.lastpoint = v[1:]
            self.pulse = time.monotonic()
        elif k == "native" and v[0] == self.seq and self.h:
            self.localbusy = False
            self.busy = False
            self.meter.busy = False
            self.no.hide()
            if isinstance(v[1], Exception):
                self.fail(str(v[1]))
                return
            label, msg = v[1]
            self.out.setPlainText(msg)
            self.state.setText("Listening" if self.voice else "Watching")
            self.icon.flash(label, 7)
            self.icon.setToolTip(msg[:480])
            if label == "Reply":
                self.out.setFixedHeight(142)
                self.reveal()
            if self.queue:
                item = self.queue.pop(0)
                rest = self.queue[:]
                self.command(item)
                self.queue.extend(rest)
        elif k == "frame":
            self.reading = False
            if v[0] == self.session and self.h:
                self.image = v[1]
                self.frameat = time.monotonic()
                if self.image is None:
                    self.out.setPlainText(
                        "Can't read that window. Choose a different one."
                    )
        elif k == "reply" and v[0] == self.seq and self.h:
            self.busy = False
            self.meter.busy = False
            try:
                if isinstance(v[1], Exception):
                    raise v[1]
                self.propose(v[1], v[2])
            except Exception as e:
                self.fail(str(e))

    def fail(self, why):
        self.cancel()
        self.reveal()
        self.out.setPlainText(why or "Please try again.")

    def tick(self):
        now = time.monotonic()
        if self.isVisible() and (self.meter.live or self.busy):
            self.meter.update()
        if not self.h:
            return
        try:
            if self.stream:
                self.video()
                if self.stream.fail:
                    err = self.stream.fail
                    self.stop()
                    self.note.setText(err)
                    self.reveal()
                    return
            elif not valid(self.h) or pid(self.h) != self.owner:
                self.stop()
                return
            esc = api.GetAsyncKeyState(27) < 0
            if esc and not self.lastesc:
                if now - self.esc < 1:
                    self.stop()
                    return
                self.esc = now
            self.lastesc = esc
            if not self.stream and not self.reading and now - self.lastframe > 0.24:
                self.reading = True
                self.lastframe = now
                h = self.h
                sid = self.session

                def fetch():
                    try:
                        im = grab(h)
                    except Exception:
                        im = None
                    self.signal.emit("frame", (sid, im))

                worker(fetch)
            if self.flight:
                self.glide(now)
            elif self.pulse:
                f = (now - self.pulse) / 0.24
                if f >= 1:
                    self.pulse = 0
                    self.halo.hide()
                else:
                    self.halo.mark(self.lastpoint, f)
            if (
                self.pending
                and not self.flight
                and self.pending["action"] == "click"
                and self.halo.isVisible()
                and math.dist(api.GetCursorPos(), self.lastpoint) > 5
            ):
                self.halo.hide()
            if self.pending and now > self.deadline:
                self.fail("Action timed out. Please retry.")
        except Exception as e:
            self.fail(str(e))

    def video(self):
        current = self.stream.current
        if (
            current
            and self.videoid != current[0]
            and (time.monotonic() - self.lastframe > 0.12 or self.pending)
        ):
            self.videoid = current[0]
            self.lastframe = time.monotonic()
            self.frameat, self.image = self.stream.latest()
        if self.image is not None:
            self.frameat = time.monotonic()
        h = g.GetForegroundWindow()
        if h and h not in (self.ownWin, int(self.icon.winId()), int(self.halo.winId())):
            if int(api.MonitorFromWindow(h, 2)) == self.mon:
                self.active = h
            else:
                self.active = 0

    def targetpoint(self, s):
        return display_point(self.bounds, s) if self.stream else point(self.h, s)

    def submit(self):
        s = self.field.text().strip()
        self.field.clear()
        if s:
            self.command(s)

    def native(self, task):
        self.hide()
        self.busy = True
        self.localbusy = True
        self.no.show()
        self.meter.busy = True
        self.state.setText("Working")
        self.navstop = ev = threading.Event()
        idx = self.seq
        h = self.h
        mon = self.mon if self.stream else int(api.MonitorFromWindow(h, 2))
        active = self.active if self.stream else h

        def execute():
            try:
                result = nav.navigate(
                    task,
                    mon,
                    h,
                    active,
                    ev,
                    lambda x, y: self.signal.emit("mark", (idx, x, y)),
                )
            except Exception as e:
                result = e
            if not ev.is_set():
                self.signal.emit("native", (idx, result))

        worker(execute)

    def command(self, s):
        if not self.h:
            return
        low = re.sub(r"[^\w ]", "", s.lower()).strip()
        if low in ("stop", "stop listening", "stop session", "pilot stop"):
            self.stop()
            return
        if low in (
            "cancel",
            "cancel that",
            "never mind",
            "nevermind",
            "pause",
            "wait",
            "stop that",
            "cancel project",
        ):
            self.version += 1
            if self.maker:
                worker(self.maker.close)
                self.maker = None
            self.cancel()
            return
        if self.localbusy and not re.search(r"\b(instead|actually|cancel|stop)\b", low):
            if len(self.queue) < 3:
                self.queue.append(s)
            return
        self.cancel()
        self.out.setFixedHeight(64)
        self.heard.setText(s[:160])
        self.n = 0
        self.completed = []
        self.request = s
        self.icon.until = 0
        self.icon.setToolTip("Click for options")
        self.guided = False
        kind = studio.intent(low) if self.cloud.isChecked() else None
        if kind:
            if self.maker:
                self.out.setPlainText(
                    "Project still generating. Say cancel project to interrupt."
                )
                self.reveal()
                return
            self.maker = engine = Brain()
            self.version += 1
            version = self.version
            prior = self.project
            cancel = threading.Event()
            self.icon.flash("Creating", 9)
            self.out.setPlainText(
                "Building your local preview. Other commands are still available."
            )

            def build():
                try:
                    result = studio.make(kind, s, prior, cancel, engine)
                except Exception as e:
                    result = e
                finally:
                    engine.close()
                self.signal.emit("project", (version, kind, result))

            worker(build)
            return
        task = nav.parse(low)
        if (
            not task
            and self.lastzoom
            and low
            in (
                "a little more",
                "more",
                "again",
                "a bit more",
                "a little less",
                "a bit less",
            )
        ):
            task = ("zoom", 376 - self.lastzoom if "less" in low else self.lastzoom)
        self.lastzoom = task[1] if task and task[0] == "zoom" else None
        if task:
            self.native(task)
            return
        name = local_app(low)
        if name:
            try:
                launch(name)
                self.hide()
                self.icon.flash("Opened")
                self.out.setPlainText("Launched " + name + ".")
            except Exception as e:
                self.fail(str(e))
            return
        if self.stream and low in (
            "open start",
            "open start menu",
            "show taskbar",
            "open the start menu",
            "show the taskbar",
        ):
            if not any(api.GetAsyncKeyState(k) < 0 for k in (16, 17, 18, 91, 92)):
                self.hide()
                vk = 91 if "start" in low else 84
                if vk == 84:
                    api.keybd_event(91, 0, 0, 0)
                api.keybd_event(vk, 0, 0, 0)
                api.keybd_event(vk, 0, 2, 0)
                if vk == 84:
                    api.keybd_event(91, 0, 2, 0)
                self.icon.flash("Opened")
            return
        self.hide()
        if self.stream:
            self.video()
        if self.stream and low in (
            "scroll down",
            "scroll up",
            "please scroll down",
            "please scroll up",
        ):
            px, py = api.GetCursorPos()
            l, t, r, b = self.bounds
            if (
                l <= px < r
                and t <= py < b
                and g.GetAncestor(g.WindowFromPoint((px, py)), 2)
                != int(self.icon.winId())
                and not any(
                    api.GetAsyncKeyState(k) < 0 for k in (1, 2, 16, 17, 18, 91, 92)
                )
            ):
                api.mouse_event(2048, 0, 0, 360 if low.endswith("up") else -360)
                self.icon.flash("Scrolled")
                self.out.setPlainText("Scrolled at cursor.")
                return
        if self.image is None:
            if self.stream and self.stream.fail:
                return self.fail(self.stream.fail)
            return self.fail("Waiting for the first frame. Please repeat.")
        if low in (
            "scroll down",
            "scroll up",
            "please scroll down",
            "please scroll up",
        ):
            self.propose(
                dict(action="scroll", x=500, y=500, text=low.split()[-1], reason=s),
                self.image,
            )
            return
        if low in ("move left", "move right", "move up", "move down"):
            if self.stream:
                lft, top, r, bot = self.bounds
                px, py = api.GetCursorPos()
                x, y, w, l = px - lft, py - top, r - lft, bot - top
            else:
                x, y = g.ScreenToClient(self.h, api.GetCursorPos())
                _, _, w, l = g.GetClientRect(self.h)
            if not (0 <= x < w and 0 <= y < l):
                x = w / 2
                y = l / 2
            x += 55 * (("right" in low) - ("left" in low))
            y += 55 * (("down" in low) - ("up" in low))
            self.propose(
                dict(
                    action="move",
                    x=max(1, min(999, round(1000 * x / w))),
                    y=max(1, min(999, round(1000 * y / l))),
                    text="",
                    reason=s,
                ),
                self.image,
            )
            return
        if low.startswith("press ") and low[6:] in keys:
            self.requestOwner = self.active
            return self.propose(dict(action="key", text=low[6:], reason=s), self.image)
        literal = re.fullmatch(r"(?i)type (.{1,500})", s)
        if literal and literal[1].isprintable() and not self.cloud.isChecked():
            self.requestOwner = self.active
            return self.propose(
                dict(action="type", text=literal[1], reason=s), self.image
            )
        if not self.cloud.isChecked():
            return self.fail(
                "Local mode supports apps, Chrome, scrolling, “Type …” and “Press …”. Stop and enable Use ChatGPT for visual requests."
            )
        self.guided = True
        self.think(s)

    def think(self, s):
        if not self.h or self.image is None or time.monotonic() - self.frameat > 1:
            return self.fail("Waiting for a current frame.")
        self.busy = True
        self.meter.busy = True
        self.no.show()
        self.state.setText("Thinking…")
        self.out.setPlainText("Checking the selected window…")
        b = self.brain
        im = self.image
        i = self.seq
        self.requestOwner = self.active
        if self.stream:
            s = (
                "The image is the entire selected Windows display. Use visible apps, taskbar and system controls. Ignore PetalPilot overlay. "
                + s
            )

        def query():
            try:
                r = b.ask(s, im)
            except Exception as e:
                r = e
            self.signal.emit("reply", (i, r, im))

        worker(query)

    def propose(self, s, im):
        check(s)
        a = s["action"]
        self.no.hide()
        if a == "answer":
            self.state.setText("Listening" if self.voice else "Watching")
            self.out.setPlainText(s["reason"])
            self.icon.flash("Done" if self.n else "Reply", 8)
            self.icon.setToolTip(s["reason"][:400])
            self.out.setFixedHeight(130)
            if not self.n:
                self.reveal()
            return
        self.hide()
        self.pending = s
        self.ref = im
        self.no.show()
        self.deadline = time.monotonic() + 3
        self.out.setPlainText(
            (a.upper() + "   " + s["text"] + "\n" if a in ("type", "key") else "")
            + s["reason"]
        )
        if a in ("move", "click", "scroll"):
            if a == "scroll":
                s.update(x=500, y=500)
            self.fly()
        else:
            self.focus()

    def fly(self):
        if self.image is None or not similar(self.ref, self.image, self.pending):
            return self.fail("Window changed. Please repeat.")
        dest = self.targetpoint(self.pending)
        origin = api.GetCursorPos()
        duration = (
            (0.28, 0.15, 0.001)[self.speed.currentIndex()] if self.motion else 0.001
        )
        self.timer.start(16)
        self.flight = (time.monotonic(), origin, dest, duration)
        self.lastpoint = origin
        self.state.setText("Pointing")

    def glide(self, now):
        start, src, dest, duration = self.flight
        if math.dist(api.GetCursorPos(), self.lastpoint) > 5:
            return self.fail("You took control.")
        if self.targetpoint(self.pending) != dest:
            return self.fail("The window moved.")
        f = min(1.0, (now - start) / duration)
        k = (1 - math.cos(math.pi * f)) / 2
        pt = tuple(round(a + (b - a) * k) for a, b in zip(src, dest))
        api.SetCursorPos(pt)
        self.lastpoint = pt
        self.halo.mark(pt, 0)
        if f >= 1:
            self.flight = None
            self.timer.start(32)
            if self.pending["action"] == "move":
                self.finish()
            else:
                self.focus()

    def focus(self):
        self.halo.hide()
        self.state.setText("Acting")
        try:
            if self.stream:
                self.recipient = self.requestOwner
                if self.pending["action"] in ("scroll", "click"):
                    self.recipient = g.GetAncestor(
                        g.WindowFromPoint(api.GetCursorPos()), 2
                    )
                    if not self.recipient or self.recipient in (
                        self.ownWin,
                        int(self.icon.winId()),
                    ):
                        return self.fail("Target covered. Move PetalPilot aside.")
                elif (
                    not self.recipient
                    or self.active != self.recipient
                    or not valid(self.recipient)
                ):
                    return self.fail("Focus changed. Ask again.")
                if (
                    self.pending["action"] in ("key", "type")
                    and g.GetForegroundWindow() != self.recipient
                ):
                    g.SetForegroundWindow(self.recipient)
            else:
                self.recipient = self.h
                if (
                    self.pending["action"] in ("type", "key")
                    or g.GetAncestor(g.WindowFromPoint(api.GetCursorPos()), 2) != self.h
                ):
                    nav.show(self.h)
        except Exception:
            return self.fail("Bring the selected window forward and try again.")
        i = self.seq
        QTimer.singleShot(
            100, lambda: self.perform() if self.seq == i and self.pending else None
        )

    def perform(self):
        try:
            s = self.pending
            if self.stream:
                self.video()
            if (
                (not self.stream and (not valid(self.h) or pid(self.h) != self.owner))
                or self.image is None
                or time.monotonic() - self.frameat > 0.8
                or not similar(self.ref, self.image, s)
            ):
                return self.fail("Screen changed. Ask again.")
            if (
                s["action"] in ("click", "scroll")
                and self.targetpoint(s) != api.GetCursorPos()
            ):
                return self.fail("Pointer moved. Nothing clicked.")
            if s["action"] in ("scroll", "click"):
                if g.GetAncestor(
                    g.WindowFromPoint(api.GetCursorPos()), 2
                ) != self.recipient or any(
                    api.GetAsyncKeyState(k) < 0 for k in (1, 2, 16, 17, 18, 91, 92)
                ):
                    return self.fail("Focus changed. Please retry.")
                if s["action"] == "click":
                    api.mouse_event(2, 0, 0, 0)
                    api.mouse_event(4, 0, 0, 0)
                else:
                    api.mouse_event(2048, 0, 0, 360 if s["text"] == "up" else -360)
            else:
                act(self.recipient if self.stream else self.h, s)
            self.finish()
        except Exception as e:
            self.fail(str(e))

    def finish(self):
        a = self.pending["action"]
        self.completed.append(
            a + " " + self.pending["text"]
            if a in ("type", "key")
            else a + " " + self.pending["reason"][:90]
        )
        self.n += 1
        self.pending = None
        self.ref = None
        self.ask.show()
        self.no.hide()
        self.icon.setToolTip("Click for options")
        if a in ("click", "move", "scroll"):
            self.pulse = time.monotonic()
        self.icon.flash("Done", 1.2)
        self.state.setText("Listening" if self.voice else "Watching")
        self.out.setPlainText(
            dict(
                click="Clicked",
                move="Pointed to target",
                scroll="Scrolled",
                type="Typed",
                key="Key pressed",
            )[a]
            + "."
        )
        if self.guided and self.more.isChecked() and a != "move" and self.n < 6:
            i = self.seq
            self.no.show()
            QTimer.singleShot(
                360 if self.stream else 540,
                lambda: (
                    self.think(
                        "Completed steps: "
                        + str(self.completed)
                        + ". Check the latest image. Do not repeat completed steps. Continue until the request is satisfied. Original request: "
                        + self.request
                    )
                    if i == self.seq
                    else None
                ),
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    bar = Bar()
    sys.exit(app.exec())
