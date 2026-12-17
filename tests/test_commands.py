"""Command routing checks without starting a microphone or driving the desktop."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from navigator import parse
from desktop import check


class Routing(unittest.TestCase):
    def test_chrome_walkthrough(self):
        self.assertEqual(parse("choose the fourth profile"), ("profile", 4))
        self.assertEqual(parse("open a new tab"), ("new", None))
        self.assertEqual(parse("read the new tab"), ("read", None))

    def test_negative_request(self):
        self.assertIsNone(parse("do not select the fourth profile"))

    def test_bounds(self):
        for step in [
            dict(action="click", x=1001, y=0, text=""),
            dict(action="type", text="one\ntwo"),
            dict(action="key", text="win"),
            dict(action="shell", text="anything"),
        ]:
            with self.assertRaises(ValueError):
                check(step)

