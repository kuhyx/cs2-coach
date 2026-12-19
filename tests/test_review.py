"""coach.review: the practice review over the session history and the logged scores."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from coach import history, review

STRAFE = {"id": "strafe", "name": "Strafe", "metric": "moving_pct", "target": 10, "higher": False,
          "minutes": 10, "min_shots": 30}
DM = {"id": "dm", "name": "DM", "metric": "kills_10min", "target": 25, "higher": True, "minutes": 10, "min_shots": 30}
TODAY = date(2026, 12, 15)


def _h(drill: str = "strafe", why: str = "dropped", day: str = "2026-12-15", rows: list | None = None, **ev: object) -> dict:
    return {"drill": drill, "why": why, "date": day, "evidence": ev or None, "rows": rows or []}


def test_reps_counts_shares_and_the_weakest_spot() -> None:
    rows = [{"result": "won", "moving": False, "head": True, "label": "A"},
            {"result": "moving", "moving": True, "head": None, "label": "A"},
            {"result": "lost", "moving": None, "label": "B"}, {"result": "won", "label": "B"},
            {"result": "won", "label": "C"}, {"result": "won", "label": "C"}, {"event": "timeup"}]
    r = review.reps(rows)
    assert r["n"] == 6 and r["results"] == {"won": 4, "moving": 1, "lost": 1}
    assert (r["moving_pct"], r["head_pct"]) == (50.0, 100.0)
    assert r["worst"] == {"label": "B", "failed": 1, "of": 2}
    assert review.reps([{"result": "won"}]) == {"n": 1, "results": {"won": 1}}
    s = review.reps([{"result": "won", "stop": "counter", "label": "D"}, {"result": "parked", "stop": None, "label": "D"},
                     {"result": "timeout_alive", "stop": "still", "label": "D"}])
    assert s["counter_pct"] == 50.0 and s["worst"] == {"label": "D", "failed": 2, "of": 3}
    afk = review.reps([{"result": "won", "label": "E"}, {"result": "timeout_afk", "label": "E"}, {"result": "won", "label": "E"}])
    assert "worst" not in afk and afk["results"]["timeout_afk"] == 1  # a menu or AFK is no fail
    b = review.reps([{"result": "won", "moving_shots": 0}, {"result": "won_moving_followup", "moving_shots": 2}, {"result": "won"}])
    assert b["burst_moving_pct"] == 50.0 and "burst_moving_pct" not in review.reps([{"result": "won"}])
    assert review.reps([{"result": "won_moving_followup", "label": "F"}, {"result": "won", "label": "F"}])["worst"]["failed"] == 1
    assert review.reps([{"result": "won", "stop": "release"}, {"result": "won", "stop": "counter"}])["release_pct"] == 50.0


@pytest.mark.parametrize(("lack", "says"), [
    ("ok_time", "Shorten the block"), ("ok_shots", "Lower min_shots"), ("seen_map", "launch problem")])
def test_unverified_sessions_say_what_they_lacked(lack: str, says: str) -> None:
    h = [_h(**{lack: False, "active_min": 3}), _h(**{lack: False}), _h(why="logged", verified=True)]
    facts, plan = review.drill(STRAFE, h, [])
    assert "2 ended before they verified" in facts[1] and says in plan[0]


def test_unverified_with_nothing_known() -> None:
    facts, plan = review.drill(STRAFE, [_h(), _h(why="stale")], [])
    assert facts[1].endswith("short of nothing known") and plan == []


def test_no_show_streak() -> None:
    h = [_h("dm", "logged", on_map_min=9.0), _h("dm", "no_queue", on_map_min=0.0), _h("dm", "no_queue", on_map_min=0.0)]
    assert review.no_shows(h) == 2 and review.no_shows(h[:2]) == 1 and review.no_shows([]) == 0
    facts, plan = review.drill(DM, h, [])
    assert "2 starts in a row never reached the map" in facts[1] and plan[0].endswith("(queue PLAY > Deathmatch)")
    facts, plan = review.drill(STRAFE, [_h(on_map_min=0.0), _h(on_map_min=0.0)], [])
    assert plan[0].endswith("not more tries")


def test_scores_streak_flat_and_progress() -> None:
    _, plan = review.drill(DM, [], [20, 26, 27, 30])
    assert "Maintenance" in plan[0]
    facts, plan = review.drill(STRAFE, [], [20, 18, 22, 25, 20, 30])
    assert "first 20" in facts[0] and "no gain in 6" in plan[0]
    _, plan = review.drill(DM, [], [10, 11, 12, 20, 21, 22])
    assert plan == []
    facts, _ = review.drill({**DM, "target": None}, [], [5])
    assert facts == []


def test_gap_is_relative_and_zero_at_target() -> None:
    assert review._gap(5, 0, True) == 0.0 and review._gap(30, 25, True) == 0.0 and review._gap(20, 10, False) == 1.0


def test_build_whole_review() -> None:
    plan = {"drills": [STRAFE, DM, {"id": "x", "name": "Never", "target": 1}]}
    rows = [{"result": "moving", "moving": True, "label": "A"}] * 3 + [{"result": "won", "moving": False, "label": "A"}]
    hist = [_h(why="logged", verified=True, rows=rows), _h("dm", day="2026-11-01")]
    tracker = {"sessions": [{"drill": "strafe", "value": 30.0, "date": "2026-12-15"}, {"drill": "dm", "value": None}]}
    matches = [{"moving_first_shots_pct": 40}, {"other": 1}]
    text = review.build(plan, tracker, hist, matches, TODAY)
    assert "## Strafe" in text and "weakest spot: A (3/4 failed)" in text
    assert "75.0% in the strafe drill, 40% in your last 1 matches" in text
    assert "Furthest from target: Strafe" in text and "Not practised in 7 days: DM, Never" in text
    assert "under pressure" not in text
    clean = [_h(why="logged", verified=True, rows=[{"result": "won", "moving": False}])]
    text = review.build({"drills": [STRAFE]}, {"sessions": [{"drill": "strafe", "value": 5}]}, clean, matches, TODAY)
    assert "under pressure" in text and "None: keep the plan" not in text
    text = review.build({"drills": [DM]}, {"sessions": [{"drill": "dm", "value": 30, "date": "2026-12-15"}]}, [], [], TODAY)
    assert "Not enough yet" in text and "- None: keep the plan" in text
    assert review.build({}, {}, [], [])


def test_main_writes_the_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from coach import gui_data
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "a.json").write_text(json.dumps({"moving_first_shots_pct": 20}))
    monkeypatch.setattr(review, "MATCHES", tmp_path / "m")
    monkeypatch.setattr(review, "REPORTS", tmp_path / "r")
    monkeypatch.setattr(gui_data, "plan", lambda: {"drills": [STRAFE]})
    monkeypatch.setattr(gui_data, "load_tracker", lambda: {"sessions": []})
    history.HISTORY.write_text(json.dumps(_h()) + "\n")
    review.main()
    out = Path(capsys.readouterr().out.strip())
    assert out.parent == tmp_path / "r" and "## Strafe" in out.read_text()
    monkeypatch.setattr(review, "MATCHES", tmp_path / "none")
    review.main()


def test_official_deathmatch_reports_the_rule_per_session() -> None:
    check = {"what": "bursts past 5 bullets (%)", "value": 20.0, "limit": 10.0, "higher": False}
    info = {"what": "counter-strafed stops (%)", "value": 13.5, "limit": 30.0, "higher": True, "ok": False, "info": True}
    kept = {"rule": "tap", "kills": 30, "counted": 28, "kept": True, "checks": [check | {"value": 5.0, "ok": True}, info]}
    broke = kept | {"kept": False, "checks": [check | {"ok": False}, info]}  # info: never the rule he breaks
    h = [_h("dm", why="logged", day="2026-12-14", rules=kept), _h("dm", why="logged", rules=broke), _h("dm")]
    facts, plan = review.drill(DM, h, [])
    assert "rules kept in 1 of the last 2 sessions" in facts
    assert ("2026-12-15: rule tap, 28/30 kills counted: bursts past 5 bullets (%) 20.0 (BROKE, <= 10.0); "
            "counter-strafed stops (%) 13.5 (info, target >= 30.0)") in facts
    assert plan == ["DM: the rule you break most is bursts past 5 bullets (%) (1 of 2 sessions). Slow down for it"]
    facts, plan = review.drill(DM, h[:1], [])
    assert plan == [] and "rules kept in 1 of the last 1 sessions" in facts
