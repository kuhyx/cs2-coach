"""coach.peekfloor: the peek gate's per-spot floor, held in head_first_won_pct so every gate check sees it."""
from __future__ import annotations

import json
from pathlib import Path

from coach import peekburst, peekfloor, peekwon, review, weekhours


def rep(spot: int | None, won: bool, label: str | None = None, **kw: object) -> dict:
    out = {"t": 100.0, "session": "s1", "spot": spot, "result": "won" if won else "lost", "won": won, "head_first": won}
    return out | ({"label": label} if label else {}) | kw


def spot(n: int | None, won: int, of: int, label: str | None = None, **kw: object) -> list[dict]:
    return [rep(n, i < won, label, **kw) for i in range(of)]


END = {"t": 200.0, "session": "s1", "event": "complete", "cleared": 3, "spots": 3}
W = peekwon.head_first_won


def test_spots_with_4_reps_under_34_pct_in_spot_order() -> None:
    top = [*spot(7, 1, 4, "TRamp"), *spot(2, 6, 20, "Underpass"), *spot(3, 2, 6, "Short"), *spot(4, 0, 3, "Long"),
           *spot(10, 1, 4), *spot(None, 0, 4, "Cat"), *spot(None, 0, 4)]
    assert peekfloor.under(top, W) == ["Underpass 6/20", "Short 2/6", "TRamp 1/4", "spot 10 1/4", "Cat 0/4"]
    assert peekfloor.under(spot(1, 2, 6, "A"), W) == ["A 2/6"]    # 33.3 %
    assert peekfloor.under(spot(1, 5, 13, "A"), W) == []    # 38.5 %
    assert peekfloor.under(spot(1, 1, 3, "A"), W) == []    # under 4 reps: no floor yet
    assert peekfloor.under(spot(1, 1, 4, "A"), W) == ["A 1/4"]
    assert peekfloor.under([], W) == []


def test_a_win_is_the_metrics_own_rule() -> None:
    # head hit but dead, and a head-first win on the move: not wins, so 4 reps at 0 wins
    rs = [rep(1, False, "A", head_first=True)] * 2 + [rep(1, True, "A", moving=True)] * 2
    assert peekfloor.under(rs, W) == ["A 0/4"]
    assert peekfloor.under(rs, lambda r: True) == []


def test_held_under_the_gate_only_when_it_would_pass() -> None:
    low = spot(2, 1, 4, "Underpass")
    held = {"head_first_won_pct": peekfloor.CAP, "held_from": 75.0, "under_floor": ["Underpass 1/4"]}
    assert peekfloor.gate(75.0, low, W) == held
    assert peekfloor.gate(46.5, low, W) == {"head_first_won_pct": 46.5, "under_floor": ["Underpass 1/4"]}
    assert peekfloor.gate(None, low, W) == {"head_first_won_pct": None, "under_floor": ["Underpass 1/4"]}
    assert peekfloor.gate(90.0, spot(2, 4, 4, "A"), W) == {"head_first_won_pct": 90.0, "under_floor": []}


def test_score_holds_the_gate_value_from_the_counted_reps() -> None:
    # 18 of 24 head-first wins = 75 %, but TRamp 1 of 6; its low-stage reps count in neither
    rs = [*spot(1, 9, 9, "Mid"), *spot(3, 8, 9, "B"), *spot(2, 1, 6, "TRamp"), *spot(2, 0, 5, "TRamp", stage=0), END]
    g = peekburst.score(rs)
    assert (g["head_first_won_pct"], g["held_from"], g["under_floor"]) == (peekfloor.CAP, 75.0, ["TRamp 1/6"])
    g = peekburst.score([*spot(1, 9, 9, "Mid"), *spot(2, 3, 6, "B"), END])
    assert (g["head_first_won_pct"], g["under_floor"]) == (80.0, []) and "held_from" not in g


def test_rows_with_no_spot_have_no_floor() -> None:
    g = peekburst.score([*spot(None, 9, 9), *spot(None, 0, 6), END])
    assert g["under_floor"] == [] and g["head_first_won_pct"] == 60.0


def test_the_held_value_fails_the_gate_everywhere() -> None:
    d = json.loads((Path(__file__).parent.parent / "drills" / "drill" / "peeks.json").read_text())
    assert "34 % on every spot with 4+" in d["gate"] and d["target"] == peekwon.TARGET
    assert peekfloor.CAP < d["target"]
    ok = {"drill": "peeks", "metric": d["metric"], "target": d["target"], "higher": True, "id": "peeks"}
    day = {"drill": "peeks", "date": "2026-12-18"}
    assert not weekhours.gate_passed(ok, [day | {"value": peekfloor.CAP}] * 3, 3)
    assert weekhours.gate_passed(ok, [day | {"value": 60.0}] * 3, 3)


def test_the_coach_report_names_the_spots_under_the_floor() -> None:
    held = [*spot(1, 9, 9, "Mid"), *spot(3, 8, 9, "B"), *spot(2, 1, 6, "Underpass"), END]
    low = [*spot(1, 2, 9, "Mid"), *spot(3, 2, 9, "TRamp"), END]
    h = [{"drill": "peeks", "date": "2026-12-18", "rows": held}, {"drill": "peeks", "date": "2026-12-19", "rows": low},
         {"drill": "peeks", "date": "2026-12-20", "rows": spot(1, 4, 4, "Mid") + [END]}, {"drill": "peeks", "date": "2026-12-21"}]
    facts, _ = review.drill({"id": "peeks", "name": "Peeks"}, h, [])
    assert "2026-12-18: spots under 34 % head-first wins (4+ reps): Underpass 1/6, head-first wins 75 % held at 54.9" in facts
    assert "2026-12-19: spots under 34 % head-first wins (4+ reps): Mid 2/9, TRamp 2/9" in facts
    assert not [f for f in facts if f.startswith(("2026-12-20", "2026-12-21")) and "spots under" in f]
    assert peekfloor.line({}) is None
