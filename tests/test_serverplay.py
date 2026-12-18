"""A complete server drill session short of its minutes credits only its active ones (review 1797597201)."""
from __future__ import annotations

import unittest

import test_practice_peeks  # its fixtures; a module import, so its tests are not collected twice here

from coach import history
from coach import practice as P
from coach.serverplay import short


def test_short_credits_its_active_minutes_and_leaves_the_rest_open() -> None:
    assert short({"active_min": 5, "need_min": 69}) == {"credited_min": 5, "open_min": 64}
    assert short({"active_min": 4, "need_min": 55.2}) == {"credited_min": 4, "open_min": 51.2}
    assert short({"active_min": 20, "need_min": 20}) == {}
    assert short({"active_min": 22, "need_min": 20.0}) == {}


def test_history_keeps_them() -> None:
    assert {"credited_min", "open_min"} <= set(history.KEEP)


class ShortPeeksTest(unittest.TestCase):
    """The peeks session cleared every spot with minutes left: complete on its own gate only."""

    session = test_practice_peeks.ReplayPeeksTest.session
    results = test_practice_peeks.ReplayPeeksTest.results
    SERVER_T = test_practice_peeks.ReplayPeeksTest.SERVER_T
    CONSOLE_T = test_practice_peeks.ReplayPeeksTest.CONSOLE_T

    def setUp(self) -> None:
        test_practice_peeks.ReplayPeeksTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def test_complete_before_its_minutes_credits_only_the_active_ones(self) -> None:
        self.session("peeks", "de_dust2", "casual", 3, 3)
        a = P._load_active()
        a["minutes"] = 20
        P._save_active(a)
        self.results(6, complete=True)
        ev = P.evidence(P._load_active())
        assert ev["ok_time"] and ev["verified"]
        assert ev["need_min"] == 20 and ev["credited_min"] == ev["active_min"] < 20
        assert ev["open_min"] == 20 - ev["active_min"]

    def test_complete_with_its_minutes_in_has_nothing_open(self) -> None:
        self.session("peeks", "de_dust2", "casual", 3, 3)
        a = P._load_active()
        a["minutes"] = 1
        P._save_active(a)
        self.results(6, complete=True)
        ev = P.evidence(P._load_active())
        assert ev["verified"] and "open_min" not in ev and "credited_min" not in ev
