"""Local, one-command-at-a-time Mac preview."""
from pathlib import Path
import sys
import re
import subprocess
import threading

import Quartz as Q
from ApplicationServices import AXIsProcessTrusted
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget, QCheckBox, QProgressBar,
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
    words = re.sub(r"^(?:hey petal[ ]?pilot[, ]+|please[, ]+|can you |could you )+", "", words, flags=re.I)
    phrase = words.lower().rstrip(".!?")
    phrase = re.sub(r",? please$", "", phrase)
    phrase = re.sub(r"^(?:launch|start) ", "open ", phrase)
    phrase = phrase.replace("open google chrome", "open chrome")
    phrase = phrase.replace("open new tab", "new tab")
    if phrase in APPS:
        return "open", APPS[phrase]
    if phrase in KEYS:
        return "shortcut", KEYS[phrase]
    match = re.fullmatch(r"(?:type|write|dictate)[:,]? +(.{1,500})", words, re.I)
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
        self.setWindowTitle("PetalPilot")
        self.setWindowFlag(Qt.WindowStaysOnTopHint)
        self.setStyleSheet("""
            QWidget {background:#fff8f3;color:#382237;font-size:15px;font-family:"Helvetica Neue"}
            QCheckBox {font-weight:bold;padding:6px}
            QCheckBox::indicator {width:16px;height:16px;border:2px solid #905775;border-radius:8px}
            QCheckBox::indicator:checked {background:#d82362;border-color:#d82362}
            QProgressBar {border:0;background:#f6dedf;border-radius:4px}
            QProgressBar::chunk {background:#ec4676;border-radius:4px}
            QPushButton:hover {background:#682655}
            QLineEdit,QPlainTextEdit {background:white;border:1px solid #e3c9ce;
                border-radius:10px;padding:10px}
            QPushButton {background:#492440;color:white;font-weight:bold;
                border-radius:16px;padding:12px}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(12)
        flower = QLabel()
        icon = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1] / "docs"
        flower.setPixmap(QPixmap(str(icon / "icon.png")).scaled(
            64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(flower, alignment=Qt.AlignCenter)
        self.desktop = QCheckBox("Enable Mac control")
        self.meter = QProgressBar()
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(8)
        self.heard = QLabel()
        self.heard.setWordWrap(True)
        self.heard.setTextFormat(Qt.PlainText)
        self.heard.setStyleSheet("color:#9d2b56;font-weight:bold")
        self.heard.hide()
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
        for widget in (self.desktop, self.notes, self.entry, self.heard, self.status, self.meter, self.button):
            layout.addWidget(widget)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timeout)
        self.received.connect(self.handle)
        self.mode(False)
        self.setFixedWidth(420)

    def mode(self, live):
        self.cancel()
        self.notes.setVisible(not live)
        self.status.setText("Open Safari · New tab · Zoom in · Type hello\n"
                            + ("Switch to the target within 3 seconds. Nearby voices can act."
                               if live else "Practice only · Enable Mac control to run commands."))

    def timeout(self):
        self.cancel()
        self.status.setText("No clear command. Check System Settings → Privacy & Security → Microphone and Sound → Input.")

    def cancel(self):
        self.meter.setValue(0)
        self.timer.stop()
        if self.session:
            self.session.set()
        self.session = None
        self.button.setText("Listen once")
        self.status.setText("Stopped")

    def submit(self):
        words = self.entry.text()
        self.heard.hide()
        self.entry.clear()
        self.cancel()
        self.route(words)

    def route(self, words):
        action = parse(words)
        if not action:
            if not self.desktop.isChecked() and words.strip():
                self.notes.insertPlainText(words + " ")
                self.status.setText("Added to practice notes. Say “Type hello” for dictation.")
            else:
                self.status.setText("No action taken. Try “Open Safari” or “Type hello”.")
        elif not self.desktop.isChecked():
            if action[0] == "type":
                self.notes.insertPlainText(action[1])
            self.status.setText("Practice only · Enable Mac control to run commands.")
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
        self.heard.hide()
        self.status.setText("Preparing local speech…")
        self.timer.start(30000)
        threading.Thread(target=self.listen, args=(token,), daemon=True).start()

    def listen(self, token):
        def report(kind, data):
            if not token.is_set():
                self.received.emit(token, kind, str(data) if data is not None else "")
                if kind == "words":
                    token.set()
        try:
            with self.audio_lock:
                if token.is_set():
                    return
                if self.model is None:
                    self.model = voice.Whisper()
                if not token.is_set():
                    voice.listen(self.model, token, report, sensitive=True)
        except Exception as error:
            report("error", str(error))

    def handle(self, token, kind, data):
        if token is not self.session:
            return
        if kind == "level":
            self.meter.setValue(min(100, int(float(data)**0.5 * 145)))
            return
        if kind == "words":
            self.heard.setText("Heard “" + data + "”")
            self.heard.show()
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
    if "--self-test" in sys.argv:
        import sounddevice
        import numpy as np
        model = voice.Whisper()
        model.hear(np.zeros(16000, dtype="f"), 16000)
        window.route("Type hello")
        assert window.notes.toPlainText() == "hello"
        print("PetalPilot self-test passed")
        sys.exit(0)
    window.show()
    app.exec()
