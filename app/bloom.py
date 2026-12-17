from PySide6.QtCore import *
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from pathlib import Path
import math, time


class Bloom(QWidget):
    def __init__(self, bar):
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.b = bar
        self.setWindowTitle("PetalPilot • Bloom")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(92, 68)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.atlas = QPixmap(str(Path(__file__).with_name("bloom.png")))
        self.phase = 0.0
        self.val = 0.0
        self.hot = False
        self.down = None
        self.dragged = False
        self.notice = ""
        self.until = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(80)
        self.move(QApplication.primaryScreen().geometry().center().x() - 46, 0)
        self.show()
        self.slide = QPropertyAnimation(self, b"pos")
        self.slide.setDuration(240)
        self.slide.setStartValue(self.pos() - QPoint(0, 70))
        self.slide.setEndValue(self.pos())
        ease = QEasingCurve(QEasingCurve.BezierSpline)
        ease.addCubicBezierSegment(QPointF(0.23, 1), QPointF(0.32, 1), QPointF(1, 1))
        self.slide.setEasingCurve(ease)
        if bar.motion:
            self.slide.start()

    def flash(self, text, seconds=3):
        self.notice = text
        self.until = time.monotonic() + seconds
        self.update()

    def advance(self):
        b = self.b
        active = b.meter.live and b.voice
        desired = min(1, b.meter.level * 1.55) if active else 0.0
        self.val += (desired - self.val) * (0.62 if desired > self.val else 0.23)
        self.reduce = not b.motion or b.speed.currentIndex() == 2
        interval = (
            33
            if (self.val > 0.03 or b.busy or self.hot) and not self.reduce
            else 80
            if b.h
            else 180
        )
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)
        self.phase = (
            self.phase
            + interval
            * (0.036 if b.busy else 0.006 + 0.023 * self.val if b.h else 0.002)
        ) % 48
        self.update()

    def enterEvent(self, e):
        self.hot = True

    def leaveEvent(self, e):
        self.hot = False

    def mousePressEvent(self, e):
        self.down = e.globalPosition().toPoint() - self.pos()
        self.dragged = False

    def mouseMoveEvent(self, e):
        if self.down is not None:
            p = e.globalPosition().toPoint() - self.down
            if self.dragged or (p - self.pos()).manhattanLength() > 4:
                self.dragged = True
                self.move(p)
                self.b.center()

    def mouseReleaseEvent(self, e):
        self.down = None
        if self.dragged:
            return
        if self.b.h and e.position().y() > 44 and e.position().x() > 61:
            self.b.stop()
        else:
            self.b.expand()

    def paintEvent(self, e):
        b = self.b
        red = not b.motion or b.speed.currentIndex() == 2
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setPen(QPen(QColor(255, 255, 255, 90), 0.65))
        p.setBrush(QColor(49, 21, 41, 229))
        p.drawRoundedRect(QRectF(5, 42, 82, 23), 11.5, 11.5)
        color = "#ffb678" if b.pending else "#ffd3e2" if b.voice else "#fff6fa"
        label = (
            "Menu"
            if self.hot and not b.h
            else "PetalPilot"
            if not b.h
            else "Acting"
            if b.pending
            else "Thinking"
            if b.busy
            else self.notice
            if time.monotonic() < self.until
            else {
                "Hearing you": "Listening",
                "Transcribing": "Decoding",
                "Starting mic…": "Starting",
                "Watching": "Mic off",
            }.get(b.state.text(), b.state.text())
        )
        p.setFont(QFont("Segoe UI", 8, QFont.DemiBold))
        p.setPen(QColor(color))
        p.drawText(QRectF(7, 42, 59 if b.h else 78, 23), Qt.AlignCenter, label)
        if b.h:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(74, 53.5), 7, 7)
            p.setBrush(QColor("#4c1c36"))
            p.drawRoundedRect(QRectF(71.4, 50.9, 5.2, 5.2), 1, 1)
        lev = 0 if red else self.val
        sz = 48 + 5 * lev + (2 if self.hot and not red else 0)
        cy = 22.8
        glow = QRadialGradient(46, cy, 29)
        glow.setColorAt(0, QColor(255, 87, 132, 145))
        glow.setColorAt(1, QColor(255, 134, 96, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(46, cy), 29, 29)
        idx = (
            0
            if red
            else int(self.phase)
            + 48 * (2 if lev > 0.58 else 1 if lev > 0.17 or b.busy else 0)
        )
        p.drawPixmap(
            QRectF(46 - sz / 2, cy - sz / 2, sz, sz),
            self.atlas,
            QRectF((idx % 12) * 96, (idx // 12) * 96, 96, 96),
        )
        p.translate(46, cy)
        p.rotate(0 if red else 7 * math.sin(self.phase * 0.131))
        path = QPainterPath()
        path.moveTo(-6, -4)
        path.quadTo(-6.5, -7, -3.8, -6)
        path.lineTo(6.5, -2.2)
        path.quadTo(9, -0.8, 6, 1)
        path.lineTo(2, 2)
        path.lineTo(0.7, 6)
        path.quadTo(-0.5, 8.4, -2.4, 6)
        path.closeSubpath()
        p.setBrush(QColor("#421b34"))
        p.setPen(QPen(QColor(237, 253, 255, 135), 0.6))
        p.drawPath(path)
