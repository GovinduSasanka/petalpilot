import os
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

if sys.platform != "darwin":
    raise unittest.SkipTest("Mac controls require macOS")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import mac


class MacCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = mac.QApplication.instance() or mac.QApplication([])

    def setUp(self):
        self.petal = mac.Petal()
        self.petal.session = threading.Event()
        self.addCleanup(self.petal.stop)
        self.addCleanup(self.petal.timer.stop)

    def test_routing(self):
        self.assertEqual(mac.parse("Open Safari."), ("open", "Safari"))
        self.assertEqual(mac.parse("Open a new tab!"), ("shortcut", "open a new tab"))
        self.assertEqual(mac.parse("Type Hello."), ("type", "Hello."))
        self.assertEqual(mac.parse("Please move my mouse right 200."), ("move", (200, 0)))
        self.assertEqual(mac.parse("Point to Search"), ("target", "search"))
        self.assertEqual(mac.parse("Scroll down a little"), ("scroll", (0, 112)))
        for words in ["don't open Safari", "open terminal", "type a\nb", "type ", "do not click"]:
            self.assertIsNone(mac.parse(words))

    @patch("mac.subprocess.run")
    def test_cancel(self, launch):
        token = self.petal.session
        self.petal.command("stop listening")
        self.petal.hear(token, "words", "Open Notes")
        launch.assert_not_called()

    @patch("mac.post")
    def test_events(self, post):
        mac.keyboard(*mac.parse("type café"))
        mac.keyboard(*mac.parse("new tab"))
        mac.click((50, 50), "double click")
        self.assertEqual(post.call_count, 8)

    @patch("mac.post")
    @patch("mac.point", return_value=(100, 150))
    def test_glide(self, point, post):
        self.petal.glide(300, 350)
        with patch("mac.time.monotonic", return_value=self.petal.motion[3]+1):
            self.petal.step()
        self.assertEqual(self.petal.previous, (300, 350))
        post.assert_called_once()

    @patch("mac.post")
    @patch("mac.point", side_effect=[(100, 150), (180, 170)])
    def test_interrupt(self, point, post):
        self.petal.glide(300, 350)
        self.petal.step()
        self.assertIsNone(self.petal.motion)
        post.assert_not_called()

    @patch("mac.post")
    def test_scroll(self, post):
        self.petal.scroll((0, 450))
        start = self.petal.motion[3]
        for n in range(1, 31):
            with patch("mac.time.monotonic", return_value=start+n/50):
                self.petal.step()
        deltas = [mac.Q.CGEventGetIntegerValueField(call.args[0],
                  mac.Q.kCGScrollWheelEventPointDeltaAxis1) for call in post.call_args_list]
        self.assertGreater(len(deltas), 10)
        self.assertEqual(sum(deltas), -450)

    @patch("mac.AX.AXIsProcessTrusted", return_value=True)
    @patch("mac.post")
    def test_grid(self, post, trusted):
        self.petal.command("show grid")
        self.petal.command("five")
        self.assertEqual(self.petal.overlay.depth, 1)
        self.assertEqual(self.petal.motion[0], "move")
        self.petal.stop()
        self.assertIsNone(self.petal.overlay.zone)
        post.assert_not_called()
