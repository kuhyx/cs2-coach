"""coach.nadetest.picture_checks: the self-test's checks on NadeDrill's Picture.cs (a counted
miss's picture, a counted throw too soon taken back)."""
from __future__ import annotations

import unittest

from coach import nadetest


class PictureChecks(unittest.TestCase):
    def test_picture_checks(self) -> None:
        miss = {"label": "A", "first": True, "shown": False, "suspect": False, "landed": False}
        nxt = {"label": "A", "first": False, "landed": True, "pictured": 0.0}
        fast = {"label": "B", "first": True, "shown": False, "landed": True, "secs": 1.25, "rushed": [0.5]}
        shown = {**miss, "shown": True}   # not counted: no picture after it
        good = [fast, miss, nxt, shown, {**nxt, "pictured": None}]
        def ok(rows: list[dict]) -> list[bool]:
            return [x for _, x in nadetest.picture_checks(rows)]
        self.assertEqual(ok(good), [True, True])
        self.assertEqual(ok([]), [False, False])
        self.assertEqual(ok([fast, miss, {**nxt, "pictured": None}]), [False, True])   # no picture
        self.assertEqual(ok([fast, miss, {**nxt, "pictured": 10.4}]), [True, True])   # the bot turned, put back
        self.assertEqual(ok([fast, miss, {**nxt, "pictured": [0.0, 0.0]}]), [False, True])   # not degrees
        self.assertEqual(ok([*good, {**nxt, "pictured": 0.0}]), [False, True])   # one with no miss before it
        self.assertEqual(ok([{**miss, "suspect": True}, nxt]), [False, False])   # a suspect's miss: not counted
        near = {**miss, "help_level": "fade"}   # a near miss: the aim only next, no picture (coach.nadehelp)
        self.assertEqual(ok([fast, miss, nxt, near, {**nxt, "pictured": None}]), [True, True])
        self.assertEqual(ok([fast, miss, nxt, near, nxt]), [False, True])
        # taken back: only a counted first throw, thrown again past THINK_S, every one taken back under it
        self.assertEqual(ok([{**fast, "first": False}, miss, nxt]), [True, False])
        self.assertEqual(ok([{**fast, "shown": True}, miss, nxt]), [True, False])
        self.assertEqual(ok([{**fast, "secs": 0.6}, miss, nxt]), [True, False])
        self.assertEqual(ok([{**fast, "rushed": [0.5, 0.9]}, miss, nxt]), [True, False])


if __name__ == "__main__":
    unittest.main()
