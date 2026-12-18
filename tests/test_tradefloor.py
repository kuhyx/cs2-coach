"""coach.tradefloor: the trade gate's per-spot floor, held in traded_pct so every gate check sees it."""
from __future__ import annotations

from coach import drillplan, review, today, tradedrill, tradefloor


def rep(spot: int | None, traded: bool, label: str | None = None, stage: int = 1) -> dict:
    out = {"t": 100.0, "spot": spot, "result": "traded" if traded else "lost", "traded": traded, "stage": stage}
    return out | ({"label": label} if label else {})


def spot(n: int, won: int, of: int, label: str | None = None) -> list[dict]:
    return [rep(n, i < won, label) for i in range(of)]


def trade() -> dict:
    return next(d for d in drillplan.read()["drills"] if d["id"] == "trade")


END = {"t": 200.0, "event": "complete", "cleared": 3, "spots": 3}


def test_spots_with_4_reps_under_34_pct_in_spot_order() -> None:
    top = [*spot(7, 1, 4, "Mate down at Short Stairs"), *spot(2, 6, 20, "Mate down at Bombsite A"),
           *spot(3, 2, 6, "Mate down at Under A"), *spot(4, 0, 3, "Mate down at Long A"),
           *spot(10, 1, 4), *spot(None, 0, 4)]
    assert tradefloor.under(top) == ["Bombsite A 6/20", "Under A 2/6", "Short Stairs 1/4", "spot 10 1/4",
                                     "spot None 0/4"]
    assert tradefloor.under(spot(1, 2, 6)) == ["spot 1 2/6"]    # 33.3 %
    assert tradefloor.under(spot(1, 5, 13)) == []    # 38.5 %
    assert tradefloor.under(spot(1, 1, 3)) == []    # under 4 reps: no floor yet
    assert tradefloor.under(spot(1, 1, 4)) == ["spot 1 1/4"]
    assert tradefloor.under([]) == []


def test_held_under_the_gate_only_when_it_would_pass() -> None:
    low = spot(2, 1, 4, "Mate down at Bombsite A")
    assert tradefloor.gate(75.0, low) == {"traded_pct": tradefloor.CAP, "held_from": 75.0, "under_floor": ["Bombsite A 1/4"]}
    assert tradefloor.gate(46.5, low) == {"traded_pct": 46.5, "under_floor": ["Bombsite A 1/4"]}
    assert tradefloor.gate(None, low) == {"traded_pct": None, "under_floor": ["Bombsite A 1/4"]}
    assert tradefloor.gate(90.0, spot(2, 4, 4)) == {"traded_pct": 90.0, "under_floor": []}


def test_score_counts_a_spot_as_traded_pct_counts_it() -> None:
    # 18/24 full-speed = 75 %, but spot 2 went 1/6; its slow reps (stage 0) count in neither
    rs = [*spot(1, 9, 9), *spot(3, 8, 9), *spot(2, 1, 6, "Mate down at Bombsite A"),
          *[rep(2, True, stage=0)] * 5, END]
    g = tradedrill.score(rs)
    assert (g["traded_pct"], g["held_from"], g["under_floor"]) == (tradefloor.CAP, 75.0, ["Bombsite A 1/6"])
    g = tradedrill.score([*spot(1, 9, 9), *spot(2, 3, 6), END])
    assert (g["traded_pct"], g["under_floor"]) == (80.0, []) and "held_from" not in g


def test_the_held_value_fails_the_plans_gate_everywhere() -> None:
    d = trade()
    assert "34 % on every spot with 4+" in d["gate"] and d["metric"] == "traded_pct"
    assert today.passes(d, d["target"]) and not today.passes(d, tradefloor.CAP)
    held = {"drill": "trade", "value": tradefloor.CAP, "date": "2026-12-19"}
    ok = [{"drill": "trade", "value": 80.0, "date": f"2026-12-{n}"} for n in (18, 20, 21)]
    assert not today.gate_passed(d, [ok[0], held, ok[1]], 3) and today.gate_passed(d, ok, 3)


def test_the_coach_report_names_the_spots_under_the_floor() -> None:
    held = [*spot(1, 9, 9), *spot(3, 8, 9), *spot(2, 1, 6, "Mate down at Bombsite A"), END]
    low = [*spot(1, 2, 9), *spot(3, 2, 9, "Mate down at Under A"), END]
    h = [{"drill": "trade", "date": "2026-12-18", "rows": held}, {"drill": "trade", "date": "2026-12-19", "rows": low},
         {"drill": "trade", "date": "2026-12-20", "rows": spot(1, 4, 4) + [END]}, {"drill": "trade", "date": "2026-12-21"}]
    facts, _ = review.drill(trade(), h, [])
    assert "2026-12-18: spots under 34 % (4+ full-speed reps): Bombsite A 1/6, traded 75.0 % held at 59.9" in facts
    assert "2026-12-19: spots under 34 % (4+ full-speed reps): spot 1 2/9, Under A 2/9" in facts
    assert not [f for f in facts if f.startswith(("2026-12-20", "2026-12-21"))]
    assert tradefloor.line({}) is None
