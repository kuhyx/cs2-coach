"""The peek drill's gate metric: head-first WINS, not head-first hits (coach.peekwon, review 1797710335)."""
from __future__ import annotations

import json
from pathlib import Path

from coach import peekburst, peekwon, review, serverdrills, weekhours
from coach.peekreplay import WON_MOVING


def rep(t: float, won: bool, head: bool | None, result: str | None = None, **kw: object) -> dict:
    return {"t": t, "session": "s1", "result": result or ("won" if won else "lost"), "won": won, "head_first": head} | kw


# The review's session: head-first hits, 6 of them deaths.
SESSION = ([rep(i, True, True) for i in range(5)] + [rep(10 + i, False, True) for i in range(5)]
           + [rep(20 + i, False, None, "timeout_noshot") for i in range(10)])


def test_a_head_hit_he_died_after_is_a_head_first_hit_not_a_win() -> None:
    g = peekburst.score(SESSION)
    assert (g["head_first"], g["head_first_pct"]) == (10, 50.0)
    assert (g["head_first_won"], g["head_first_won_pct"]) == (5, 25.0)


def test_the_rule_per_rep() -> None:
    assert peekwon.head_first_won(rep(1, True, True))
    assert not peekwon.head_first_won(rep(1, False, True))  # died after the head hit
    assert not peekwon.head_first_won(rep(1, True, False))  # body first
    assert not peekwon.head_first_won(rep(1, True, None))
    assert not peekwon.head_first_won(rep(1, True, True, moving=True))
    assert not peekwon.head_first_won(rep(1, True, True, WON_MOVING))


def test_only_top_stage_reps_inside_the_windows_and_no_away() -> None:
    rs = [rep(i, True, True) for i in range(10)]
    rs += [rep(11, True, True, stage=0), rep(12, True, True, "timeout_afk"), rep(500, True, True)]
    assert peekburst.score(rs, [(0.0, 20.0)])["head_first_won"] == 10
    g = peekburst.score(rs)
    assert (g["head_first_won"], g["head_first_won_pct"]) == (11, 100.0)  # 11 top reps, the low one and the AFK left out


def test_not_scored_before_enough_reps_unless_the_session_ended() -> None:
    rs = [rep(i, True, True) for i in range(3)]
    assert peekburst.score(rs)["head_first_won_pct"] is None
    end = {"t": 9, "session": "s1", "event": "timeup", "cleared": 0, "spots": 1}
    assert peekburst.score([*rs, end])["head_first_won_pct"] == 100.0


def test_too_many_moving_first_shots_hold_it_under_the_gate() -> None:
    def shot(t: float, moving: bool) -> dict:
        return rep(t, True, not moving, moving=moving, speed=120.0 if moving else 5.0, limit=73.1, stop="moving" if moving else "counter")
    rs = [shot(i, False) for i in range(9)] + [shot(9, True), shot(10, True)]
    g = peekburst.score(rs)
    assert g["moving_pct"] > 10 and g["head_first_won_pct"] == peekwon.CAP < peekwon.TARGET
    assert peekburst.score(rs[:10])["head_first_won_pct"] == 90.0  # 1 of 10 moving: within the gate


def test_the_drill_gates_on_it_with_target_55() -> None:
    d = json.loads((Path(__file__).parent.parent / "drills" / "drill" / "peeks.json").read_text())
    assert (d["metric"], d["target"], d["higher"]) == ("head_first_won_pct", peekwon.TARGET, True)
    assert serverdrills.DRILLS["peeks"].score is peekburst.score
    ok = {"drill": "peeks", "metric": d["metric"], "target": d["target"], "higher": True}
    assert not weekhours.gate_passed(ok | {"id": "peeks"}, [{"drill": "peeks", "date": "2026-12-18", "value": 54.9}] * 3, 3)
    assert weekhours.gate_passed(ok | {"id": "peeks"}, [{"drill": "peeks", "date": "2026-12-18", "value": 55.0}] * 3, 3)


def test_the_report_line_says_both_numbers() -> None:
    assert peekwon.line(peekburst.score(SESSION)) == "head first 50 %, head-first wins 25 % (the gate: 55 %)"
    assert peekwon.line(peekburst.score(SESSION[:3])) is None
    assert peekwon.line({}) is None
    h = [{"drill": "peeks", "date": "2026-12-18", "rows": SESSION}, {"drill": "peeks", "date": "2026-12-19"}]
    facts, _ = review.drill({"id": "peeks", "name": "Peeks"}, h, [])
    assert "2026-12-18: head first 50 %, head-first wins 25 % (the gate: 55 %)" in facts
    assert not [f for f in facts if f.startswith("2026-12-19")]


def test_a_hint_win_stays_in_the_denominator_and_never_counts() -> None:
    """Review 1797710777: 19 of 26 head-first wins, 3 of them with the marks on, is 16 of 26, not 73 %."""
    rs = [rep(i, True, True, spot=1, label="A") for i in range(8)] + [rep(10 + i, True, True, spot=2, label="B", hint=i < 3) for i in range(8)]
    rs += [rep(20 + i, False, True, spot=1, label="A", hint=False) for i in range(4)]
    g = peekburst.score(rs)
    assert (g["head_first"], g["head_first_pct"]) == (17, 85.0)  # the 4 lost head hits count there; the 3 hint wins do not (20 reps)
    assert (g["head_first_won"], g["head_first_won_pct"], g["hint_wins"]) == (13, 65.0, 3)
    assert not peekwon.head_first_won(rep(1, True, True, hint=True))
    assert peekwon.head_first_won(rep(1, True, True, hint=False)) and peekwon.head_first_won(rep(1, True, True, hint=None))
    assert not peekwon.clean_won(rep(1, True, True, WON_MOVING, hint=True)) and peekwon.clean_won(rep(1, True, True, hint=True))


def test_the_hint_wins_are_the_difference_to_the_old_percentage() -> None:
    rs = [rep(i, True, True, spot=i % 2, label="S", hint=i < 3) for i in range(8)] + [rep(10 + i, False, True, spot=i % 2, label="S") for i in range(2)]
    g = peekburst.score(rs)
    assert (g["head_first_won"], g["hint_wins"], g["head_first_won_pct"]) == (5, 3, 50.0)  # 8 of 10 before the marks were taken off


def test_a_hint_win_moves_the_per_spot_floor_too() -> None:
    """Spot B won 3 of 6 with the marks off, 3 of 6 more with them on: 3/6, not 6/6, and under 34 % at 1/6."""
    rs = [rep(i, True, True, spot=1, label="A") for i in range(12)]
    rs += [rep(20 + i, True, True, spot=2, label="B", hint=i >= 1) for i in range(6)]
    g = peekburst.score(rs)
    assert g["under_floor"] == ["B 1/6"]
    assert g["head_first_won_pct"] == peekwon.CAP and g["held_from"] == 72.2
    assert peekburst.score([r | {"hint": False} for r in rs])["under_floor"] == []


def test_the_report_line_names_the_hint_wins_on_their_own() -> None:
    rs = [rep(i, True, True, hint=i < 3) for i in range(10)]
    assert peekwon.line(peekburst.score(rs)) == "head first 70 %, head-first wins 70 % (the gate: 55 %); 3 hint wins, not counted"
    one = [rep(i, True, True, hint=i < 1) for i in range(10)]
    assert peekwon.line(peekburst.score(one)).endswith("; 1 hint win, not counted")
    assert "hint" not in peekwon.line(peekburst.score(SESSION))
