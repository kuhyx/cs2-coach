"""coach.dmdead (idea 1797840367-3): a click while he is dead is no first shot, in the session's
score (coach.inputs via dmdrill.judge), its review line, the session review and the live strip."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import dmdead, dmdrill, dmlast
from coach import inputs as IN
from coach import sessionreview as S
from tests.test_ctl_inputs import log
from tests.test_sessionreview import env  # noqa: F401  (a fixture: no real history or demos)

A = {"drill": "dm", "mode": "deathmatch"}


def s(t: float, hp: int | None = 100, me: bool = True, deaths: int | None = 0, phase: str = "live") -> dict:
    return {"t": t, "map": "de_dust2", "mode": "deathmatch", "phase": phase, "me": me, "hp": hp, "deaths": deaths,
            "kills": 0, "gun": "weapon_ak47"}


def test_spans_from_health_0_or_the_killer_cam_to_the_respawn() -> None:
    ss = [s(0), s(10, 0, deaths=1), s(11, 0), s(12, 90, me=False), s(14, 100, deaths=1),  # health 0, then his killer
          s(20), s(21, 70, me=False), s(22, 60, me=False), s(24, 100, deaths=2),  # only the killer cam, deaths rose
          s(30, 80, me=False), s(31, 100, deaths=2),  # someone else's post, no death: alive
          s(40, None), s(41, 0, me=False), s(42, 0, deaths=3), s(45, 100, deaths=3)]  # the cam first, then his 0
    assert dmdead.spans(A, ss) == [(10, 14), (21, 24), (41, 45)]
    assert dmdead.spans(A, [s(0, deaths=None), s(5, 70, me=False), s(9, deaths=None)]) == []  # no counter: unknown
    off = [s(0), s(5, 0), s(8, 0, phase="gameover"), s(9), s(10, 0)]  # the map's end closes it; the last runs on
    assert dmdead.spans(A, off) == [(5, 8), (10, 10 + dmdead.SAMPLE_GAP)]
    assert dmdead.spans(A, []) == []


def test_keep_of_and_line() -> None:
    k = dmdead.keep([(10.123, 14.0)], {"dead_clicks": 3})
    assert k == {"dead_clicks": 3, "dead_t": [[10.12, 14.0]]}
    assert dmdead.keep([], {}) == {"dead_clicks": 0, "dead_t": []}
    assert dmdead.of({"evidence": {"rules": k}}) == [(10.12, 14.0)]
    assert dmdead.of({"evidence": {"rules": {}}}) is None and dmdead.of({}) is None
    assert dmdead.line(k) == "; 3 clicks while dead, not first shots"
    assert dmdead.line({"dead_clicks": 0}) == dmdead.line({}) == ""
    late = {"late_t": [[1000, "fired"], [2000, "unknown"], [3000, "fired"]]}
    assert dmdead.line(late) == "; late clicks: 2 fired / 0 dry / 1 unknown"


CLICKS = ["0,b+,1,,", "2000,k+,a,,", "2600,b+,1,,", "3000,k-,a,,", "4000,b+,1,,", "6000,b+,1,,"]  # t 1000 .. 1006


def test_a_click_after_a_death_is_dropped() -> None:
    p = log(CLICKS)
    r = IN.analyze_log(p, [(1000, 1010)], skip=[], dead=[(1003.5, 1005.0)])  # 4000: dead
    assert (r["first_shots"], r["dead_clicks"], r["counts"]["still"]) == (3, 1, 2)
    assert IN.analyze_log(p, [(1000, 1010)], skip=[])["dead_clicks"] == 0
    assert IN.analyze_log(p, [(1000, 1010)], skip=[], dead=[(1006.0, 1007.0)])["dead_clicks"] == 1  # from its post on
    assert IN.analyze_log(p, [(1000, 1010)], skip=[], dead=[(1003.0, 1006.0)])["dead_clicks"] == 1  # the respawn is alive
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        w = IN.analyze_log_window([p], [(1000, 1010)], dead=[(1003.5, 1005.0)])
        assert (w["first_shots"], w["dead_clicks"]) == (3, 1)
        assert "dead_clicks" not in IN.analyze_log_window([p], [(1000, 1010)])  # not a DM: no count


def test_judge_drops_it_and_the_review_line_says_so(tmp_path: Path) -> None:
    p = log(CLICKS)
    (tmp_path / "dm.json").write_text(json.dumps({"rule": "tap", "guns": ["weapon_ak47"]}))
    ss = [s(1000) | {"ammo": 30}, s(1002.8) | {"ammo": 29},  # the shot 0.9 s before the death post fired (coach.dmlate)
          s(1003.5, 0, deaths=1), s(1004.5, 90, me=False), s(1005, 100, deaths=1), s(1010) | {"kills": 1}]
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmdrill.judge(A | {"started": 999.0}, ss, [p], [], [(1000, 1010)], 600.0, tmp_path, tmp_path)["rules"]
    assert (r["first_shots"], r["dead_clicks"], r["dead_t"]) == (3, 1, [[1003.5, 1005.0]])
    assert r["moving_n"] == 1 and r["last_shots"]["n"] == 3
    assert "; 1 clicks while dead, not first shots" in dmdrill.report(r)


def test_the_session_review_drops_the_same_clicks(env: Path) -> None:  # noqa: F811
    rec = {"drill": "dm", "started": 1000.0, "ended": 1010.0, "evidence": {"wins": [[1000, 1010]],
                                                                        "rules": {"dead_t": [[1003.5, 1005.0]]}}}
    rec["evidence"]["guns_t"] = [[1000.0, "weapon_ak47"]]
    with mock.patch.object(S, "_logs", return_value=[Path("x")]), \
            mock.patch.object(S.dmshots, "first", return_value={}) as an:
        assert S.brief(rec, [])["first_shots"] is None  # the score's speed replay (coach.dmshots), none here
    ss = [{"t": 1000.0, "me": True, "gun": "weapon_ak47"}, {"t": 1003.5}, {"t": 1005.0}]
    assert an.call_args[0][2:] == (ss, [], {}, {}, [(1003.5, 1005.0)], ([], None))


def test_the_strip_drops_a_click_while_dead() -> None:
    live = dmlast.Live()
    live.context("weapon_ak47", 100)
    assert live.feed(1000, "b+", "1") is not None
    live.context("weapon_ak47", 0)  # dead
    assert live.feed(2000, "b+", "1") is None
    live.context("weapon_ak47", 100)  # respawned
    assert live.feed(3000, "b+", "1") is not None
    assert [t for t, _ in live.shots] == [1000, 3000]


def test_a_map_of_no_kill_keeps_the_count(tmp_path: Path) -> None:
    p = log(CLICKS)
    (tmp_path / "dm.json").write_text(json.dumps({"rule": "tap", "guns": ["weapon_ak47"]}))
    ss = [s(1000), s(1003.5, 0, deaths=1), s(1005, 100, deaths=1), s(1006) | {"kills": 1},
          s(1006.5) | {"map": "de_mirage"}, s(1010) | {"map": "de_mirage"}]  # map 2: no kill, not judged
    with mock.patch.object(IN, "no_shot_windows", return_value=[]):
        r = dmdrill.judge(A | {"started": 999.0}, ss, [p], [], [(1000, 1006), (1006.5, 1010)], 600.0, tmp_path, tmp_path)["rules"]
    assert r["dead_clicks"] == 1 and len(r["maps"]) == 2
