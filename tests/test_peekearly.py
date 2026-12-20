"""The first bullet from 400 u and a shot before the head showed (review 1797710777): coach.peekearly, its line and the plugin's text."""
import re
from pathlib import Path

from coach import peekearly as E, peekfirstoff, peekrecent, review

PLUGIN = Path(__file__).resolve().parent.parent / "plugins/PeekReplay"
CS = (PLUGIN / "PeekReplay.Early.cs").read_text()


def row(early=None, sight=10.5, shot=10.37, **kw):
    return {"result": "lost", "label": "4", "sight_gt": sight, "shot_gt": shot, "early_s": early} | kw


def test_constants_and_text_match_the_plugin() -> None:
    for name, val in (("FirstOffMid", E.MID_U), ("EarlyMinS", E.MIN_S), ("EarlyMaxS", E.MAX_S)):
        assert float(re.search(name + r" = ([\d.]+)f", CS).group(1)) == val
    assert E.MID_U < peekfirstoff.LONG_U
    for word in E.WORDS:
        assert f'"{word}"' in CS or word == "spray_miss"
    assert "SprayMiss" in CS and "SHOT {e:0.00} s BEFORE HE SHOWED: wait for the head" in CS
    assert "FirstOffFrom()" in (PLUGIN / "PeekReplay.FirstOff.cs").read_text()
    assert "EarlyTold(result)" in (PLUGIN / "PeekReplay.Away.cs").read_text()
    assert "EarlyRow()" in (PLUGIN / "PeekReplay.Sight.cs").read_text()


def test_early_s() -> None:
    assert E.early_s(10.5, 10.37) == 0.13
    assert E.early_s(10.5, 10.5) is None and E.early_s(10.5, 10.48) is None  # the same tick's order
    assert E.early_s(10.5, 10.6) is None  # after the sight
    assert E.early_s(12.0, 10.5) is None  # fired at something else
    assert E.early_s(11.5, 10.5) == 1.0
    assert E.early_s(None, 10.5) is None and E.early_s(10.5, None) is None and E.early_s(True, 1.0) is None


def test_told() -> None:
    assert E.told(0.13, "lost", 0) == "SHOT 0.13 s BEFORE HE SHOWED: wait for the head"
    assert E.told(0.2, "spray_miss", 0) == "SHOT 0.20 s BEFORE HE SHOWED: wait for the head"
    assert E.told(0.2, "timeout_missed", 0) is not None
    assert E.told(0.13, "lost", 1) is None and E.told(0.13, "won", 0) is None and E.told(None, "lost", 0) is None


def test_checks() -> None:
    ok = lambda rows: E.checks(rows)[0][1]
    assert ok([row(0.13), row(None, sight=10.5, shot=10.6), row(None, sight=None), row(None, shot=None)])
    assert not ok([])
    assert not ok([row(None)])  # logged null with an early shot
    assert not ok([row(0.4)])  # not the rows' gap
    assert not ok([row(0.13, sight=10.5, shot=10.6)])  # a number with a late shot
    assert not ok([{"result": "lost"}])  # no key
    assert not ok([row(0.13), row("x", sight=10.5, shot=10.4)])
    assert ok([row(0.13, sight=10.5, shot=10.37)])  # the rep's 3 places against the 2


def test_recent_wires_it_in() -> None:
    assert E.LOGGED in [n for n, _ in peekrecent.checks([])]


def test_line() -> None:
    assert E.line([]) == ""
    rows = [row(0.13, first_avg=[7.0, -9.0, 4]), row(None, first_avg=[7.04, -9.04, 5], label="4"),
            row(0.2, label="6", first_avg=[1.0, 1.0, 3]), row(None, label="7", first_avg=[9.0, 9.0, 1]),
            row(None, label=None, first_avg=[-5.0, 4.0, 2]), row(0.1, result="timeout_afk"),
            {"t": 1}, row(None, label="8", first_avg=[1, "x", 3]), row(None, label="9", first_avg=None)]
    assert E.line(rows) == ("first bullet, mean per spot: 4 7 u HIGH, 9 u RIGHT (5 reps), ? 5 u LOW, 4 u LEFT (2 reps); "
                            "shot before the head showed: 4 x1, 6 x1")
    assert E.line([row(0.1, first_avg=None)]) == "shot before the head showed: 4 x1"
    assert E.line([row(None, first_avg=[8.0, 0.0, 3])]) == "first bullet, mean per spot: 4 8 u HIGH, 0 u LEFT (3 reps)"


def test_review_fact() -> None:
    rows = [row(0.13, first_avg=[7.0, -9.0, 4])]
    h = [{"drill": "peeks", "date": "2026-12-20", "rows": rows}]
    facts, _ = review.drill({"id": "peeks", "name": "Peeks"}, h, [])
    assert f"2026-12-20: {E.line(rows)}" in facts
