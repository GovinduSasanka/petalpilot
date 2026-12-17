import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform != "darwin":
    raise unittest.SkipTest("Mac panel requires macOS")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import mac


class MacCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = mac.QApplication.instance() or mac.QApplication([])

    def test_routing(self):
        self.assertEqual(mac.parse("Open Safari."), ("open", "Safari"))
        self.assertEqual(mac.parse("Open a new tab!"), ("shortcut", 17))
        self.assertEqual(mac.parse("Type Hello."), ("type", "Hello."))
        for words in ["don't open Safari", "open terminal", "type a\nb", "type "]:
            self.assertIsNone(mac.parse(words))

    @patch("mac.execute")
    def test_practice(self, execute):
        panel = mac.Panel()
        panel.route("Open Chrome")
        panel.route("Type hello")
        self.assertEqual(panel.notes.toPlainText(), "hello")
        execute.assert_not_called()

    @patch("mac.execute")
    @patch("mac.QTimer.singleShot")
    def test_cancel(self, schedule, execute):
        panel = mac.Panel()
        panel.desktop.setChecked(True)
        panel.route("zoom in")
        token = panel.session
        panel.cancel()
        schedule.call_args.args[1]()
        panel.handle(token, "words", "Open Notes")
        execute.assert_not_called()

    @patch("mac.Q.CGEventPost")
    @patch("mac.AXIsProcessTrusted", return_value=True)
    def test_events(self, trusted, post):
        mac.execute(mac.parse("type café"))
        mac.execute(mac.parse("new tab"))
        self.assertEqual(post.call_count, 4)
