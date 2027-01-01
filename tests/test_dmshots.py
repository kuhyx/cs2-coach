"""Rule deathmatch: the score's first shots from the strip's speed replay (coach.dmshots, review 1797840757)."""
from __future__ import annotations

import gzip
from pathlib import Path
from unittest import mock

from coach import dmlast, dmshots
from coach import inputs as IN

# 100.0 + ms: a run on A then a 100 ms release (still sliding), mouse motion, a counter-strafe, W+A held,
# a still shot; one more outside the window and one inside a no-shot drill's window
LINES = ["0,k+,a,,", "300,k-,a,,", "350,m,3,4,", "400,b+,1,,", "450,b-,1,,",
         "3000,k+,a,,", "3300,k-,a,,", "3310,k+,d,,", "3380,k-,d,,", "3450,b+,1,,",
         "5000,k+,w,,", "5010,k+,a,,", "5400,b+,1,,", "5500,k-,a,,", "5510,k-,w,,",
         "7000,b+,1,,", "8000,b+,1,,", "20000,b+,1,,"]


def log(tmp: Path, lines: list[str] = LINES) -> Path:
    p = tmp / "in.csv.gz"
    with gzip.open(p, "wt") as f:
        f.write("# anchor unix=100.000 xtime=0\n" + "".join(ln + "\n" for ln in lines))
    return p


def test_first_names_shots_by_the_replayed_speed(tmp_path: Path) -> None:
    shots: list = []
    stops: dict = {}
    moved: dict = {}
    with mock.patch.object(IN, "no_shot_windows", return_value=[(107.9, 108.1)]):
        r = dmshots.first([log(tmp_path)], [(100.0, 110.0)], [], shots, stops, moved)
    assert shots == [(100.4, "moving"), (103.45, "counter"), (105.4, "moving"), (107.0, "still")]
    assert moved == {100.4: "ad", 105.4: "ad"}  # W+A held: A/D, it needs the strafe's counter-tap too
    assert stops == {100.4: 100, 103.45: 70}  # a release still sliding keeps its stop ms
    speeds = r.pop("speed_t")
    assert [t for t, _, _ in speeds] == [t for t, _ in shots] and {top for _, _, top in speeds} == {73}  # no gun: the AK's
    assert speeds[0][1] > 73 >= speeds[1][1]  # the slide is over it, the counter-strafe under
    assert r == {"first_shots": 4, "still_pct": 25.0, "moving_pct": 50.0, "counter_pct": 25.0, "release_pct": 0.0,
                 "counter_of_moving_stops_pct": 33.3, "moving_ws_pct": 0.0, "moving_ad_pct": 50.0,
                 "moving_held": 1, "moving_early": 1,  # 105.4 with W+A down; 100.4 a release still sliding
                 "early_counter": 0, "early_counter_ms": None, "early_release": 1, "early_release_ms": 100,
                 "early_counter_speed": None, "early_release_speed": speeds[0][1], "early_limit": 73,
                 "early_step": 0, "early_step_ms": None,
                 "early_t": [(100.4, "after letting go")],
                 "dead_clicks": 0, "follow_ups": 0, "follow_moving_pct": None, "median_stop_to_shot_ms": 85.0, "median_counter_stop_ms": 70, "median_release_stop_ms": 100}


def test_first_counts_an_early_click_out_of_a_step(tmp_path: Path) -> None:
    r = dmshots.first([log(tmp_path, ["0,k+,a,,", "140,k-,a,,", "160,b+,1,,"])], [(100.0, 110.0)], [], [], {}, {})
    assert (r["early_release"], r["early_step"], r["early_step_ms"]) == (1, 1, 160)


def test_gun_and_health_from_gsi(tmp_path: Path) -> None:
    p = log(tmp_path, LINES[:5])
    slow = [{"t": 99.0, "me": True, "gun": "weapon_negev", "hp": 100}]  # 150 u/s: 34 % is 51
    fast = dmshots.replay([p], [(100.0, 110.0)], [{"t": 99.0, "me": True, "gun": "weapon_usp_silencer", "hp": 100}])
    assert fast.sim.top == 240 and fast.shots == [(100400, "moving")]
    usp = {"t": 99.0, "me": True, "gun": "weapon_usp_silencer", "hp": 100}
    other = dmshots.replay([p], [(100.0, 110.0)], [usp, {"t": 99.5, "me": False, "gun": "weapon_negev"}])
    assert other.sim.top == 240 and not other.sim.dead  # a post about someone else keeps his own gun
    live = dmshots.replay([p], [(100.0, 110.0)], [{"t": 99.0, "me": True, "gun": "weapon_ak47", "hp": 100}], [(99.0, 200.0)])
    assert live.sim.dead and live.shots == [] and live.gone == [100400]  # dead (coach.dmdead spans): no first shot
    assert dmshots.replay([p], [(100.0, 110.0)], slow).sim.top == 150


def test_first_counts_his_clicks_while_dead(tmp_path: Path) -> None:
    ss = [{"t": t, "me": True, "gun": "weapon_ak47", "hp": 100} for t in (99.0, 102.0, 106.0)]  # dead from 102 to 106
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmshots.first([log(tmp_path)], [(100.0, 110.0)], ss, [], {}, {}, [(102.0, 106.0)])
    assert (r["first_shots"], r["dead_clicks"]) == (3, 2)  # the counter-strafe and the W+A shot, dead


def test_the_session_review_replays_the_record(tmp_path: Path) -> None:
    rec = {"evidence": {"guns_t": [[99.0, "weapon_ak47"]], "rules": {"dead_t": [[102.0, 106.0]]}}}
    firsts: list = []
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmshots.of(rec, [log(tmp_path)], [(100.0, 110.0)], firsts)
        assert dmshots.of({}, [log(tmp_path)], [(200.0, 210.0)]) is None  # no first shot
    assert r is not None and (r["first_shots"], r["dead_clicks"], r["moving_pct"]) == (3, 2, 33.3)
    assert [t for t, _ in firsts] == [100.4, 107.0, 108.0]


def test_a_medi_shot_click_is_no_first_or_follow_up_shot(tmp_path: Path) -> None:
    lines = ["0,k+,w,,", "1000,b+,1,,", "1200,b+,1,,", "3000,b+,1,,", "3200,b+,1,,"]
    samples = [{"t": 100.0, "me": True, "gun": "weapon_healthshot"}, {"t": 102.0, "me": True, "gun": "weapon_ak47"}]
    shots: list = []
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmshots.first([log(tmp_path, lines)], [(100.0, 110.0)], samples, shots, {}, {})
    assert shots == [(103.0, "moving")]
    assert r["first_shots"] == 1 and r["follow_ups"] == 1 and r["dead_clicks"] == 0
    held = [{"t": 100.0, "me": True, "gun": "weapon_knife"}]  # dead, whatever he held is a dead click
    live = dmshots.replay([log(tmp_path, lines)], [(100.0, 110.0)], held, [(100.0, 110.0)])
    assert live.shots == [] and len(live.gone) == 2


def test_nothing_to_judge(tmp_path: Path) -> None:
    assert dmshots.first([], [(0, 1)], [], [], {}, {}) == {}
    assert dmshots.first([log(tmp_path)], [], [], [], {}, {}) == {}
    assert dmshots.first([log(tmp_path)], [(200.0, 210.0)], [], [], {}, {}) == {}  # no first shot inside
    still = dmshots.first([log(tmp_path, ["7000,b+,1,,"])], [(100.0, 110.0)], [], [], {}, {})
    assert still["counter_of_moving_stops_pct"] is None and still["still_pct"] == 100.0


def test_strip_names_a_diagonal_a_d() -> None:
    live = dmlast.Live()
    for t, kind, code in [(0, "k+", "a"), (10, "k+", "w"), (400, "b+", "1")]:
        live.feed(t, kind, code)
    assert live.moved == {400: "ad"}


def test_each_shots_limit_is_its_guns(tmp_path: Path) -> None:
    samples = [{"t": 99.0, "me": True, "gun": "weapon_m4a1_silencer"}, {"t": 106.0, "me": True, "gun": "weapon_ak47"}]
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmshots.first([log(tmp_path)], [(100.0, 110.0)], samples, [], {}, {})
    assert [top for _, _, top in r["speed_t"]] == [76, 76, 76, 73, 73]
    assert r["early_limit"] == 76
