"""coach.nadetest.picture_checks: the self-test's checks on NadeDrill's Picture.cs (a counted
miss's picture)."""
from __future__ import annotations

import unittest

from coach import nadetest


class PictureChecks(unittest.TestCase):
    def test_picture_checks(self) -> None:
        miss = {"label": "A", "first": True, "shown": False, "suspect": False, "landed": False}
        nxt = {"label": "A", "first": False, "landed": True, "pictured": 0.0}
        fast = {"label": "B", "first": True, "shown": False, "landed": True}
        shown = {**miss, "shown": True}   # not counted: no picture after it
        good = [fast, miss, nxt, shown, {**nxt, "pictured": None}]
        def ok(rows: list[dict]) -> list[bool]:
            return [x for _, x in nadetest.picture_checks(rows)]
        self.assertEqual(ok(good), [True])
        self.assertEqual(ok([]), [False])
        self.assertEqual(ok([fast, miss, {**nxt, "pictured": None}]), [False])   # no picture
        self.assertEqual(ok([fast, miss, {**nxt, "pictured": 10.4}]), [True])   # the bot turned, put back
        self.assertEqual(ok([fast, miss, {**nxt, "pictured": [0.0, 0.0]}]), [False])   # not degrees
        self.assertEqual(ok([*good, {**nxt, "pictured": 0.0}]), [False])   # one with no miss before it
        self.assertEqual(ok([{**miss, "suspect": True}, nxt]), [False])   # a suspect's miss: not counted
        near = {**miss, "help_level": "fade"}   # a near miss: the aim only next, no picture (coach.nadehelp)
        self.assertEqual(ok([fast, miss, nxt, near, {**nxt, "pictured": None}]), [True])
        self.assertEqual(ok([fast, miss, nxt, near, nxt]), [False])


if __name__ == "__main__":
    unittest.main()
