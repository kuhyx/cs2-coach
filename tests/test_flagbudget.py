"""coach.flagbudget: the week's flags sized to its review time, each match's share of them, and
matchflags.pick taking that many (the leak first, the kinds he reads wrong before the ones he reads right)."""
from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

import pytest

from coach import flagbudget as B
from coach import gui_data, matchflags
from tests.test_matchflags import PLAN as DRILLS_PLAN
from tests.test_matchflags import m

PLAN = {"start_date": "2026-12-15", "games_h_until_gates": 1, "pass_streak": 3,
        "cycle_weeks": [{"name": "Drill week", "drills_h": 6.58333, "games_h": 3, "review_h": 0.41667},
                        {"name": "Drill week", "drills_h": 6.58333, "games_h": 3, "review_h": 0.41667},
                        {"name": "Game week", "drills_h": 2.58333, "games_h": 7, "review_h": 0.41667}],
        "drills": [{"id": "peeks", "target": 50, "higher": True}]}
HIS = [117, 117, 130, 94, 84, 67, 143, 89, 89, 114, 96, 87, 59, 44, 42, 36, 70, 44, 45, 69, 58]  # 1694 s
DRILL_WEEK, GAME_WEEK = date(2026, 12, 16), date(2026, 12, 30)  # plan weeks 0 and 2


def test_mean_and_week() -> None:
    reviews = [{"seconds": s} for s in HIS]
    assert B.mean_s(reviews) == pytest.approx(1694 / 21)
    assert B.mean_s(reviews[:9] + [{"seconds": None}, {"seconds": 0}, {}]) == B.MEAN_S  # 9 with a time: too few
    assert B.per_week(PLAN, DRILL_WEEK, reviews) == 18  # 1500 s / 80.7 s
    assert B.per_week(PLAN, DRILL_WEEK, []) == 18  # 1500 s / 80 s
    assert B.per_week(PLAN | {"cycle_weeks": [{"name": "x"}]}, DRILL_WEEK, []) == 0


def test_shares() -> None:
    assert B.expected(1) == 1.5 and B.expected(7) == 10.5
    assert B.share(18, B.expected(1)) == 12  # a drill week before the gates: 1 h of games
    assert B.share(18, B.expected(3)) == 4  # a drill week after them
    assert B.share(18, B.expected(7)) == 2  # a game week: 1.7 a match, 2 at least
    assert B.share(18, 0) == matchflags.FLAGS  # no games asked: a match he plays anyway
    # a game week's 10 matches: 2 each until the budget is spent
    got, used = [], 0
    for _ in range(10):
        got.append(B.for_match(18, 2, used))
        used += got[-1]
    assert got == [2] * 9 + [0]
    assert [B.for_match(18, 12, u) for u in (0, 7, 14, 18, 20)] == [7, 7, 4, 0, 0]


@pytest.fixture
def his(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """His tracker (his 21 review times), the plan, and a demos and a matches folder."""
    drills = tmp_path / "drills.json"
    drills.write_text(json.dumps(PLAN))
    monkeypatch.setattr(gui_data, "DRILLS", drills)
    gui_data.save_tracker({"sessions": [], "reviews": [{"seconds": s} for s in HIS]})
    (tmp_path / "demos").mkdir()
    (tmp_path / "matches").mkdir()

    def match(stem: str, when: str, flags: int | None = None) -> Path:
        dem = tmp_path / "demos" / f"{stem}.dem"
        dem.write_bytes(b"")
        t = datetime.fromisoformat(when).timestamp()
        os.utime(dem, (t, t))
        if flags is not None:
            (tmp_path / "matches" / f"{stem}.json").write_text(json.dumps({"flagged_rounds": [{}] * flags}))
        return dem
    return match, tmp_path / "matches"


def test_drill_week(his) -> None:
    match, folder = his
    match("last_sunday", "2026-12-13 22:00", 7)  # the week before: not this week's
    match("monday", "2026-12-14 22:00", 7)
    match("tuesday", "2026-12-15 21:00", 7)
    (folder / "broken.json").write_text("{bad")  # no demo, no flags: counts none
    new = match("wednesday", "2026-12-16 21:00")
    assert B.budget(new, folder) == {"n": 4, "week": 18, "share": 12, "left": 4, "mean_s": 80.7}
    assert B.budget(match("thursday", "2026-12-17 21:00"), folder)["n"] == 4  # wednesday not analyzed yet
    (folder / "wednesday.json").write_text(json.dumps({"flagged_rounds": [{}] * 4}))
    assert B.budget(match("friday", "2026-12-18 21:00"), folder)["n"] == 0  # the week's 18 are spent
    # analyzed again: the earlier matches hold what they hold, a later one does not count
    assert B.budget(match("monday", "2026-12-14 22:00"), folder)["n"] == 7
    assert B.budget(match("tuesday", "2026-12-15 21:00"), folder)["n"] == 7  # holds 7, gets 7 again
    assert B.budget(folder.parent / "demos" / "wednesday.dem", folder)["n"] == 4
    # once the gates pass, a drill week asks 3 h of games: 4 a match
    gui_data.save_tracker({"sessions": [{"drill": "peeks", "date": f"2026-12-1{i}", "value": 60} for i in (1, 2, 3)],
                           "reviews": [{"seconds": s} for s in HIS]})
    assert B.budget(match("next_monday", "2026-12-21 21:00"), folder)["share"] == 4


def test_game_week(his) -> None:
    match, folder = his
    gui_data.save_tracker({"sessions": [{"drill": "peeks", "date": f"2026-12-1{i}", "value": 60} for i in (1, 2, 3)]})
    got = []
    for day in range(28, 31):  # three matches a day, Monday to Wednesday
        for h in (18, 19, 20):
            stem = f"d{day}h{h}"
            b = B.budget(match(stem, f"2026-12-{day} {h}:00"), folder)
            (folder / f"{stem}.json").write_text(json.dumps({"flagged_rounds": [{}] * b["n"]}))
            got.append(b["n"])
    assert got == [2] * 9  # 18 / 10.5 matches
    assert B.budget(match("thursday", "2026-12-31 20:00"), folder) | {"mean_s": 0} == \
        {"n": 0, "week": 18, "share": 2, "left": 0, "mean_s": 0}
    assert B.budget(folder.parent / "demos" / "none.dem", folder)["week"] >= 0  # no demo: played now


def pick(ms: list[dict], n: int) -> list[tuple[int, str, bool]]:
    flags = matchflags.pick(ms, [], DRILLS_PLAN, date(2026, 12, 19), n=n)[0]
    return [(f["death_tick"], f["kind"], f["leak"]) for f in flags]


def test_pick_n() -> None:
    ms = [m(1000 * i, "utility", score=i) for i in range(1, 6)] + [m(10_000, "moving"), m(11_000, "moving")]
    ms += [m(12_000, "trade"), m(13_000, "caught"), m(14_000, "save"), m(15_000, "save")]
    # 2 of the leak, then what he reads wrong (save twice, caught; by tick), the rest (trade), right (moving)
    assert pick(ms, 7) == [(4000, "utility", True), (5000, "utility", True), (13_000, "caught", False),
                           (14_000, "save", False), (15_000, "save", False), (12_000, "trade", False),
                           (10_000, "moving", False)]
    assert pick(ms, 2) == [(5000, "utility", True), (14_000, "save", False)]  # a game week: 1 and 1
    assert pick(ms, 1) == [(5000, "utility", True)]
    assert pick(ms, 0) == []
    assert matchflags.pick(ms, [], DRILLS_PLAN, date(2026, 12, 19), n=0)[1]["kind"] == "utility"  # the leak stays
    assert pick([m(1, "alone"), m(2, "alone"), m(3, "alone"), m(4, "moving")], 4) == [
        (1, "alone", True), (2, "alone", True), (3, "alone", True), (4, "moving", False)]  # topped up with the leak
