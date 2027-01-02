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


def test_an_old_hinted_win_counts_like_any_other() -> None:
    rs = [rep(i, True, True, hint=i < 3) for i in range(10)]
    g = peekburst.score(rs)
    assert (g["head_first_won"], g["head_first_won_pct"]) == (10, 100.0) and "hint_wins" not in g
    assert "hint" not in peekwon.line(g)
