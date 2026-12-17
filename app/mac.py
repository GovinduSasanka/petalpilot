"""Local, one-command-at-a-time Mac preview."""
from pathlib import Path
import re
import subprocess
import threading

import Quartz as Q
from ApplicationServices import AXIsProcessTrusted
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget, QCheckBox,
)
import voice

APPS = {"open safari": "Safari", "open chrome": "Google Chrome",
        "open notes": "Notes", "open finder": "Finder"}
# Virtual key codes for T, =, -, 0 and Z with Command held.
KEYS = {"new tab": 17, "open a new tab": 17, "zoom in": 24,
        "zoom out": 27, "reset zoom": 29, "undo": 6}


def parse(words):
    if not words.isprintable():
        return None
    words = words.strip()
    phrase = words.lower().rstrip(".!?")
    if phrase in APPS:
        return "open", APPS[phrase]
    if phrase in KEYS:
        return "shortcut", KEYS[phrase]
    match = re.fullmatch(r"type +(.{1,500})", words, re.I)
    if match:
        return "type", match[1]
    return None


def execute(action):
    kind, value = action
    if kind == "open":
        subprocess.run(["/usr/bin/open", "-a", value], check=True)
        return
    if not AXIsProcessTrusted():
        raise PermissionError("Allow Accessibility for the launcher in System Settings, then reopen.")
    for down in (True, False):
        event = Q.CGEventCreateKeyboardEvent(None, value if kind == "shortcut" else 0, down)
        if kind == "type":
            Q.CGEventKeyboardSetUnicodeString(event, len(value.encode("utf-16-le")) // 2, value)
        else:
            Q.CGEventSetFlags(event, Q.kCGEventFlagMaskCommand)
        Q.CGEventPost(Q.kCGHIDEventTap, event)


class Panel(QWidget):
    received = Signal(object, str, str)

    def __init__(self):
        super().__init__()
        self.model = self.session = None
        self.audio_lock = threading.Lock()
        self.setWindowTitle("PetalPilot · Mac preview")
        self.setWindowFlag(Qt.WindowStaysOnTopHint)
        self.setStyleSheet("""
            QWidget {background:#fff6ef;color:#382237;font-size:15px}
            QLineEdit,QPlainTextEdit {background:white;border:1px solid #e3c9ce;
                border-radius:10px;padding:10px}
            QPushButton {background:#492440;color:white;font-weight:bold;
                border-radius:16px;padding:12px}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(12)
        flower = QLabel()
        flower.setPixmap(QPixmap(str(Path(__file__).with_name("bloom.png"))).scaled(
            64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(flower, alignment=Qt.AlignCenter)
        self.desktop = QCheckBox("Control the active app")
        self.desktop.toggled.connect(self.mode)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Practice notes · Try “Type hello”")
        self.notes.setMaximumHeight(100)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Enter a command and press Return")
        self.entry.returnPressed.connect(self.submit)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.button = QPushButton("Listen once")
        self.button.clicked.connect(self.toggle)
        for widget in (self.desktop, self.notes, self.entry, self.status, self.button):
            layout.addWidget(widget)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.cancel)
        self.received.connect(self.handle)
        self.mode(False)
        self.resize(400, 400)

    def mode(self, live):
        self.cancel()
        self.notes.setVisible(not live)
        self.status.setText("Open Safari · New tab · Zoom in · Type hello\n"
                            + ("Switch to the target within 3 seconds. Nearby voices can act."
                               if live else "Practice stays inside this window."))

    def cancel(self):
        self.timer.stop()
        if self.session:
            self.session.set()
        self.session = None
        self.button.setText("Listen once")
        self.status.setText("Stopped")

    def submit(self):
        words = self.entry.text()
        self.entry.clear()
        self.cancel()
        self.route(words)

    def route(self, words):
        action = parse(words)
        if not action:
            self.status.setText("Command not recognized. Try “Open Safari”.")
        elif not self.desktop.isChecked():
            if action[0] == "type":
                self.notes.insertPlainText(action[1])
            self.status.setText("Practice · " + words)
        elif action[0] == "open":
            self.perform(action)
        else:
            self.session = token = threading.Event()
            self.button.setText("Cancel")
            self.status.setText(words + " · Switch to the target app within 3 seconds.")
            QTimer.singleShot(3000, lambda: self.perform(action) if self.session is token else None)

    def perform(self, action):
        self.cancel()
        if action[0] != "open" and self.isActiveWindow():
            self.status.setText("Cancelled · No other app selected.")
            return
        try:
            execute(action)
            self.status.setText("Sent · " + action[0])
        except Exception as error:
            self.status.setText(str(error))

    def toggle(self):
        if self.session:
            self.cancel()
            return
        self.session = token = threading.Event()
        self.button.setText("Stop listening")
        self.status.setText("Preparing local speech…")
        self.timer.start(30000)
        threading.Thread(target=self.listen, args=(token,), daemon=True).start()

    def listen(self, token):
        def report(kind, data):
            if kind != "level" and not token.is_set():
                self.received.emit(token, kind, data or "")
                if kind == "words":
                    token.set()
        try:
            with self.audio_lock:
                if token.is_set():
                    return
                if self.model is None:
                    self.model = voice.Whisper()
                if not token.is_set():
                    voice.listen(self.model, token, report)
        except Exception as error:
            report("error", str(error))

    def handle(self, token, kind, data):
        if token is not self.session:
            return
        if kind == "words":
            self.cancel()
            self.route(data)
        elif kind == "error":
            self.cancel()
            self.status.setText("Check microphone access and setup. " + data)
        else:
            self.status.setText({"ready": "Listening…", "talk": "Hearing you…",
                                 "decode": "Transcribing…"}.get(kind, kind))

    def closeEvent(self, event):
        self.cancel()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication([])
    window = Panel()
    window.show()
    app.exec()
