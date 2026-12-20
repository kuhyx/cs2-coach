"""The peek drill's information-only counter-strafe check (idea 1797684756-4): the score, its check and the review line."""
from __future__ import annotations

from coach import peekburst, peekcounter, peekcounterreview, peekreplay, review


def rep(t: int, stop: str, won: bool = True) -> dict:
    return {"t": t, "session": "s1", "label": "A", "result": "won" if won else "lost", "won": won, "head_first": won,
            "speed": 40.0, "limit": 73.1, "moving": stop == "moving", "stop": stop, "stop_ms": 150, "moving_shots": 0}


def rows(counter: int, release: int, moving: int, still: int = 0) -> list[dict]:
    kinds = ["counter"] * counter + ["release"] * release + ["moving"] * moving + ["still"] * still
    return [rep(i, k) for i, k in enumerate(kinds)]


def test_share_of_stops_from_movement_without_still() -> None:
    g = peekburst.score(rows(3, 5, 2, still=10))
    assert g["counter_of_moving_stops_pct"] == 30.0
    assert g["checks"] == [{"what": peekcounter.CHECK, "value": 30.0, "limit": 30.0, "higher": True, "ok": True, "info": True}]


def test_under_the_limit_is_broken_but_never_holds_the_gate() -> None:
    held, plain = peekburst.score(rows(2, 5, 1, still=2)), peekreplay.score(rows(2, 5, 1, still=2))
    c = held["checks"][0]
    assert (held["counter_of_moving_stops_pct"], c["ok"], c["info"]) == (25.0, False, True)
    assert held["head_first_pct"] == plain["head_first_pct"] == 90.0  # information only: the score is untouched
    assert held["moving_pct"] == plain["moving_pct"] == 10.0


def test_unmeasured_without_stops_from_movement() -> None:
    g = peekburst.score(rows(0, 0, 0, still=12))
    assert g["counter_of_moving_stops_pct"] is None and g["checks"][0]["ok"] is None
    assert peekcounter.line(g) is None
    assert peekcounter.of({})["counter_of_moving_stops_pct"] is None


def test_the_end_report_line_shows_head_first_moving_and_counter() -> None:
    low = peekcounter.line(peekburst.score(rows(2, 5, 1, still=2)))
    assert low == "head first 90.0 %, moving 10.0 %, counter-strafes 25.0 % of stops from movement (info, 30.0 % wanted)"
    assert peekcounter.line(peekburst.score(rows(3, 4, 1, still=2))).endswith("37.5 % of stops from movement (info, kept)")


def test_the_review_says_it_per_session() -> None:
    h = [{"drill": "peeks", "why": "logged", "date": "2026-12-20", "evidence": None, "rows": rows(2, 5, 1, still=2)}]
    facts, _ = review.drill({"id": "peeks", "name": "Peeks", "target": 60, "higher": True}, h, [])
    assert "2026-12-20: head first 90.0 %, moving 10.0 %, counter-strafes 25.0 % of stops from movement (info, 30.0 % wanted)" in facts
    assert peekcounterreview.facts([h[0] | {"drill": "strafe"}]) == []
