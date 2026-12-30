"""coach.dmmaps (review 1797531901, idea 0): every DM map scored on its own, rules["maps"], and
the weekly block's maps by live minutes, rules["weekly"]."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import dmdrill, dmlives, dmmaps, history

A = {"drill": "dm", "mode": "deathmatch"}


def s(t: float, kills: int | None, phase: str = "live", mp: str = "de_dust2", hs: int = 0) -> dict:
    return {"t": t, "map": mp, "mode": "deathmatch", "phase": phase, "me": True, "kills": kills, "rhs": hs,
            "gun": "weapon_ak47"}


def test_split_joins_a_short_gap_and_breaks_on_a_map_change() -> None:
    ss = [s(0, 0), s(100, 5), s(102, 5), s(200, 9), s(205, 9, "gameover"), s(220, 0), s(300, 4)]
    assert dmmaps.split(ss, [(0, 100), (102, 205), (220, 300)]) == [[(0, 100), (102, 205)], [(220, 300)]]
    other = [s(0, 0), s(100, 5), s(110, 5, mp="de_mirage"), s(200, 6, mp="de_mirage")]
    assert dmmaps.split(other, [(0, 100), (110, 200)]) == [[(0, 100)], [(110, 200)]]
    back = [s(0, 0), s(100, 5), s(110, 1), s(200, 6)]  # a new server: his kills counter went back
    assert dmmaps.split(back, [(0, 100), (110, 200)]) == [[(0, 100)], [(110, 200)]]
    blind = [s(0, None), s(100, None), s(110, None), s(200, None)]  # no kills counter: one map
    assert dmmaps.split(blind, [(0, 100), (110, 200)]) == [[(0, 100), (110, 200)]]
    assert dmmaps.split([], [(0, 100), (110, 200)]) == [[(0, 100), (110, 200)]]
    assert dmmaps.split([], []) == []


def test_first_shot_shares() -> None:
    shots = [(1, "moving"), (2, "counter"), (3, "release"), (4, "still")]
    assert dmmaps.first(shots) == {"first_shots": 4, "moving_pct": 25.0, "release_pct": 25.0,
                                   "counter_of_moving_stops_pct": 33.3}
    assert dmmaps.first([]) == {"first_shots": 0, "moving_pct": None, "release_pct": None,
                                "counter_of_moving_stops_pct": None}


def judge(ss: list[dict], wins: list, shots: list, tmp: Path, monkeypatch: pytest.MonkeyPatch,
          a: dict = A, rule: str = "tap", local: int = 0) -> dict:
    (tmp / "dm.json").write_text(json.dumps({"guns": ["weapon_ak47"], "rule": rule}))

    def window(logs: list, w: list, samples: list, out: list, stop_at: dict, moved_at: dict, dead: list | None = None) -> dict:
        out += shots
        return dmmaps.first(shots)
    monkeypatch.setattr(dmdrill.dmshots, "first", window)
    monkeypatch.setattr(dmdrill, "local_games", lambda w, d: local)
    return dmdrill.judge(a, ss, [Path("x.csv.gz")], [], wins, 900, tmp, tmp)["rules"]


def test_halves_cut_at_half_the_time_played() -> None:
    def walked(*wins: tuple) -> dmlives.Walk:
        return dmlives.Walk([], [], list(wins))

    def got(shots: list, *wins: tuple) -> list | None:
        h = dmmaps.halves(shots, walked(*wins))
        return h and [(p["s"], p["first_shots"], p["moving_pct"], p["counter_of_moving_stops_pct"]) for p in h]
    shots = [(10, "counter"), (399, "moving"), (400, "release"), (650, "counter")]
    # 600 s played, 100 s away: 5 min played end at 400
    assert got(shots, (0, 200), (300, 700)) == [(300, 2, 50.0, 50.0), (300, 2, 0.0, 50.0)]
    assert got(shots, (0, 800)) == [(300, 1, 0.0, 100.0), (500, 3, 33.3, 33.3)]  # never later than 5 min
    assert got(shots, (0, 20)) is None and got([], (0, 179)) is None  # under 3 min
    assert got(shots, (0, 180)) == [(90, 1, 0.0, 100.0), (90, 3, 33.3, 33.3)]  # a later shot: the second's


TWO = [s(0, 0), s(300, 10, hs=6), s(305, 10, "gameover"), s(320, 0), s(600, 8, hs=2)]


def test_each_map_judged_on_its_own(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shots = [(float(t), "moving" if t < 245 else "counter") for t in range(240, 300)]  # map 1: 5 of 60 moving
    shots += [(float(t), "moving" if t < 570 else "counter") for t in range(540, 600)]  # map 2: 30 of 60
    r = judge(TWO, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch)
    m1, m2 = r["maps"]
    assert (m1["start"], m1["end"], m1["min"], m1["kills"], m1["counted"], m1["hs"]) == (0, 305, 5.1, 10, 10, 6)
    assert (m1["moving_pct"], m1["counter_of_moving_stops_pct"], m1["release_pct"], m1["kept"]) == (8.3, 91.7, 0.0, True)
    assert (m2["kills"], m2["counted"], m2["moving_pct"], m2["kept"]) == (8, 8, 50.0, False)
    assert "weekly" not in r  # no plan day: not the weekly block
    line = dmdrill.report(r)
    assert "; maps kept 1/2: 8/50 % moving; map 1 by halves (" in line
    assert line.endswith("; steps kept AK 1/2 (≤ 25/15 %)")  # coach.dmstep
    hs = judge(TWO, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch, rule="hs")
    assert dmmaps.line(hs).startswith("; maps kept 1/2: 60/25 % hs; map 1 by halves (")
    assert [len(x) for x in hs["lives"]] == [len(dmlives.FIELDS)] * 2  # one life a map, out of "maps"
    assert all("lives" not in m for m in hs["maps"])


def test_unjudged_and_offline_maps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    quiet = [s(0, 0), s(300, 0), s(305, 0, "gameover"), s(320, 0), s(600, 0)]
    r = judge(quiet, [(0, 305), (320, 600)], [], tmp_path, monkeypatch)
    assert [m["kept"] for m in r["maps"]] == [None, None]
    assert dmmaps.line(r) == "; not judged: 0 kills on maps 1, 2"  # coach.dmnokill
    assert dmmaps.line({"rule": "hs", "maps": [{"kills": 0, "hs": 0, "min": 1}] * 2}) == "; not judged: 0 kills on maps 1, 2"
    assert dmmaps.line({"rule": "hs", "maps": [{"hs": 0, "min": 1}] * 2}) == "; maps kept 0/2: -/- % hs"
    off = judge(TWO, [(0, 305), (320, 600)], [], tmp_path, monkeypatch, local=1)
    assert [m["kept"] for m in off["maps"]] == [False, False]
    one = judge(TWO[:3], [(0, 305)], [], tmp_path, monkeypatch)
    assert len(one["maps"]) == 1 and dmmaps.line(one).startswith("; map 1 by halves (")  # one map: no more than its halves


def _drills(tmp: Path, monkeypatch: pytest.MonkeyPatch, weekly: dict | None) -> None:
    f = tmp / "drills.json"
    f.write_text(json.dumps({"drills": [{"id": "flow"}, {"id": "dm"} | ({"weekly": weekly} if weekly else {})]}))
    monkeypatch.setattr(dmmaps, "DRILLS", f)


def test_weekly_block_counts_live_minutes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _drills(tmp_path, monkeypatch, {"weekday": 6, "minutes": 90})
    sunday = A | {"for": "2026-12-20", "date": "2026-12-17", "started": 1000}
    earlier = [{"drill": "dm", "for": "2026-12-20", "started": 10, "evidence": {"rules": {"maps": [
        {"min": 10.4, "kept": True}, {"min": 10.5, "kept": False}, {"min": 3.0, "kept": True}]}}},
        {"drill": "dm", "date": "2026-12-20", "started": 20, "evidence": {"rules": {}}},
        {"drill": "dm", "date": "2026-12-20", "started": 30},
        {"drill": "dm", "for": "2026-12-13", "started": 40, "evidence": {"rules": {"maps": [{"min": 10, "kept": True}]}}},
        {"drill": "strafe", "date": "2026-12-20", "started": 50},
        {"drill": "dm", "for": "2026-12-20", "started": 2000, "evidence": {"rules": {"maps": [{"min": 10, "kept": True}]}}}]
    history.HISTORY.write_text("".join(json.dumps(h) + "\n" for h in earlier))
    maps = [{"min": 8.9, "kept": True}, {"min": 8.9, "kept": None}, {"min": 0.9, "kept": True}]
    assert dmmaps.weekly(sunday, maps) == {"of": 9, "played": 4, "judged": 4, "kept": 3}  # 41.7 min; 0.9: none
    assert dmmaps.line({"weekly": {"of": 9, "played": 4, "kept": 0}}) == "; weekly: 4 of 9 maps played, 0 kept"
    assert dmmaps.weekly(A | {"date": "2026-12-20", "started": 1500}, []) == {"of": 9, "played": 2, "judged": 3, "kept": 2}
    assert dmmaps.weekly(A | {"date": "2026-12-19"}, maps) is None  # Saturday: no block
    assert dmmaps.weekly(A, maps) is None
    r = judge(TWO, [(0, 305), (320, 600)], [], tmp_path, monkeypatch, a=sunday)
    assert r["weekly"] == {"of": 9, "played": 3, "judged": 3, "kept": 2}  # 23.9 + 9.8 live min; its two: moving unjudged
    assert dmdrill.report(r).endswith("; weekly: 3 of 9 maps played, 2 of 3 judged maps kept")


def test_blocks_of_ten_live_minutes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review 1798639088: joined with 8:52 left, then played on; a row kept twice counts once."""
    assert dmmaps.blocks([{"min": 8.9}, {"min": 3.5}]) == 1
    assert dmmaps.blocks([{"min": 10.1}] * 3 + [{"min": 9.7}]) == 4  # 40.0 exactly
    assert dmmaps.blocks([{"min": 0.9}] * 20 + [{}]) == 0
    _drills(tmp_path, monkeypatch, {"weekday": 6, "minutes": 90})
    row = {"drill": "dm", "date": "2026-12-20", "started": 10, "evidence": {"rules": {"maps": [{"min": 8.9}]}}}
    history.HISTORY.write_text((json.dumps(row) + "\n") * 2)
    live = A | {"date": "2026-12-20", "started": 20}
    assert dmmaps.weekly(live, [{"min": 3.5}])["played"] == 1
    assert dmmaps.weekly(live | {"started": 10}, [{"min": 8.9}])["played"] == 0  # its own row: not again


def test_no_weekly_without_its_plan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sunday = A | {"date": "2026-12-20"}
    _drills(tmp_path, monkeypatch, None)
    assert dmmaps.weekly(sunday, []) is None
    monkeypatch.setattr(dmmaps, "DRILLS", tmp_path / "none.json")
    assert dmmaps.weekly(sunday, []) is None
    assert dmmaps._weekly_dm() is None


def test_the_real_plan_has_the_sunday_block() -> None:
    assert dmmaps._weekly_dm() == (6, None)  # Sunday, no minutes of its own: the weekend share


def test_a_weekly_dm_without_minutes_takes_the_days_share(monkeypatch: pytest.MonkeyPatch) -> None:
    """kuhy 2026-12-21: the weekend cap is the day's share of the week's hours, no number of its own."""
    from datetime import date
    monkeypatch.setattr(dmmaps.today, "day_minutes", lambda *_a: 120)
    monkeypatch.setattr("coach.gui_data.load_tracker", lambda: {"sessions": []})
    assert dmmaps._day_minutes(date(2026, 12, 27)) == 120
    monkeypatch.setattr(dmmaps.today, "day_minutes", lambda *_a: None)  # no hours: the drill's own minutes
    assert dmmaps._day_minutes(date(2026, 12, 27)) > 0
    monkeypatch.setattr(dmmaps, "DRILLS", Path("/nonexistent/drills.json"))
    assert dmmaps._day_minutes(date(2026, 12, 27)) == 0


def test_a_stray_short_map_is_left_out() -> None:
    """A few seconds cut off by a vote or warmup (49e903a counted them as a map of their own)."""
    maps = [{"min": 10.4, "moving_pct": 31, "kept": True}, {"min": 0.1, "moving_pct": None, "kept": None},
            {"min": 10.5, "moving_pct": 28, "kept": False}]
    assert dmmaps.line({"maps": maps}) == "; maps kept 1/2: 31/28 % moving"
    assert dmmaps.line({"maps": maps[:2]}) == ""  # one map left: the session's line says it all


@pytest.mark.parametrize(("moving_ok", "other_ok", "local", "kept"), [
    (None, True, False, None), (None, False, False, False), (True, True, False, True), (None, True, True, False)])
def test_a_map_with_unjudged_moving_is_no_pass(moving_ok: bool | None, other_ok: bool, local: bool,
                                               kept: bool | None) -> None:
    checks = [{"what": "guns", "ok": other_ok}, {"what": dmdrill.MOVING_CHECK, "ok": moving_ok}]
    [m] = dmmaps.score(A, [], [], [], [(0.0, 200.0)], lambda *_: (checks, 8, 8), local, [])
    assert m["kept"] is kept


def test_an_unjudged_map_is_named_and_counts_neither_way() -> None:
    ok = {"min": 8.9, "kills": 31, "moving_pct": 39, "first_shots": 100, "kept": False}
    thin = {"min": 3.5, "kills": 11, "moving_pct": 23.1, "first_shots": 39, "kept": None}
    none = {"min": 3.0, "kills": 0, "kept": None}
    assert dmmaps.line({"maps": [ok, thin, none]}) == (
        "; maps kept 0/1: 39 % moving; map 2 not judged (39 first shots); not judged: 0 kills on map 3")
    assert dmmaps.line({"maps": [thin, thin]}) == (
        "; map 1 not judged (39 first shots); map 2 not judged (39 first shots)")
