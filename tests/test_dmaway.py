"""coach.dmaway (review 1798637763): time CS2 was not the window in front is not DM time."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from coach import cs2ctl, dmaway, dmblock, dmdrill, dmshots, dmstripstart, drillframes, reviewframes

FRONT = dmaway.front  # the real one: conftest stubs it for every test
A = {"drill": "dm", "started": 1000.0, "stage": "run"}


def test_stretches_from_the_looks() -> None:
    assert dmaway.spans(1000.0, 1.0) == []
    dmaway.note(1000.0, True, 1001.0)  # in CS2 all along: nothing kept
    assert not dmaway.STATE.exists()
    for t, front in ((1002.0, False), (1004.0, False), (1003.0, False), (1006.0, True), (1007.0, True)):
        dmaway.note(1000.0, front, t)
    assert dmaway.spans(1000.0, 1008.0) == [(1002.0, 1004.0)]  # closed at the last look away
    dmaway.note(1000.0, False, 1100.0)
    dmaway.note(1000.0, False, 1110.0)
    assert dmaway.spans(1000.0, 1112.0)[-1] == (1100.0, 1112.0)  # still open at the session's end
    assert dmaway.spans(1000.0, 1200.0)[-1] == (1100.0, 1110.0)  # nothing looked since: no further
    dmaway.note(1000.0, False, 1200.0)  # nor is what was between known to be away
    assert dmaway.spans(1000.0, 1200.0)[-2:] == [(1100.0, 1110.0), (1200.0, 1200.0)]
    assert dmaway.spans(2000.0, 1200.0) == []  # another session
    dmaway.note(2000.0, False, 1300.0)
    assert dmaway.spans(2000.0, 1300.0) == [(1300.0, 1300.0)] and dmaway.spans(1000.0, 1300.0) == []


def test_cut_and_apply() -> None:
    wins = [(0.0, 100.0), (200.0, 300.0)]
    away = [(10.0, 20.0), (90.0, 210.0), (250.0, 250.0), (400.0, 500.0)]
    assert dmaway.cut(wins, away) == [(0.0, 10.0), (20.0, 90.0), (210.0, 250.0), (250.0, 300.0)]
    clicks = [(5.0, "b+", "1"), (15.0, "b+", "1")]
    on, left, mine = dmaway.apply(away, 200.0, wins, clicks)
    assert on == 170.0 and left == dmaway.cut(wins, away) and mine == [clicks[0]]
    assert dmaway.apply([], 200.0, wins, clicks) == (200.0, wins, clicks)  # an older session: as before
    assert dmaway.keep([], [(1.0, 2.0)]) == {}
    assert dmaway.keep([(10.001, 20.0)], [(15.0, 18.0), (30.0, 33.0)]) == {"away_t": [[10.0, 20.0]], "away_deaths": [15.0]}
    rec = {"evidence": {"rules": {"away_t": [[10.0, 20.0]]}}}
    assert dmaway.of(rec) == [(10.0, 20.0)] and dmaway.of({}) == []


def test_recorded_once_his_minutes_are_in(monkeypatch) -> None:
    monkeypatch.setattr(dmaway, "front", lambda: False)
    assert dmblock.watch(A, {"seen_map": True, "ok_time": True}, 1500.0) is None
    assert dmblock.watch(A | {"stage": "score"}, {}, 1501.0) is None
    assert dmaway.spans(1000.0, 1500.0) == [(1500.0, 1500.0)]


def test_judge_cuts_the_stretch_out_of_minutes_clicks_and_score(monkeypatch, tmp_path) -> None:
    seen: dict = {}

    def first(logs, wins, samples, *a):
        seen["wins"] = wins
        return {}
    monkeypatch.setattr(dmshots, "first", first)
    samples = [{"t": float(t), "me": True, "map": "de_dust2", "mode": "deathmatch", "hp": 100, "kills": 0,
                "gun": "weapon_ak47"} for t in range(1000, 1601, 2)]
    clicks = [(1050.0, "b+", "1"), (1050.1, "b-", "1"), (1150.0, "b+", "1"), (1150.1, "b-", "1")]
    args = (A, samples, [], clicks, [(1000.0, 1600.0)], 600.0, tmp_path, tmp_path)
    before = dmdrill.judge(*args)["rules"]
    assert "away_t" not in before and before["presses"] == 2 and before["maps"][0]["min"] == 10.0
    for t in (1100.0, 1112.0, 1124.0, 1136.0, 1148.0, 1160.0):
        dmaway.note(1000.0, False, t)
    dmaway.note(1000.0, True, 1161.0)
    r = dmdrill.judge(*args)["rules"]
    assert r["away_t"] == [[1100.0, 1160.0]] and seen["wins"] == [(1000.0, 1100.0), (1160.0, 1600.0)]
    assert r["presses"] == 1 and r["maps"][0]["min"] == 9.0 and len(r["maps"]) == 1


def test_the_review_replay_and_stills_cut_the_same(monkeypatch, tmp_path) -> None:
    seen: dict = {}
    monkeypatch.setattr(dmshots, "first", lambda logs, wins, *a, **k: seen.update(wins=wins) or {})
    rec = {"drill": "dm", "evidence": {"deaths_t": [15.0, 40.0], "rules": {"away_t": [[10.0, 20.0]]}}}
    assert dmshots.of(rec, [], [(0.0, 30.0)]) is None and seen["wins"] == [(0.0, 10.0), (20.0, 30.0)]
    assert drillframes.plan(rec, [])["away"] == [(10.0, 20.0)] and "away" not in drillframes.plan({}, [])

    monkeypatch.setattr(reviewframes, "video_start", lambda mkv, dur: 0.0)
    monkeypatch.setattr(reviewframes, "grab", lambda mkv, t, f: True)
    monkeypatch.setattr(reviewframes.framewhite, "clear", lambda mkv, m, f, grab: m)
    got = reviewframes.frames(tmp_path / "v.mkv", tmp_path / "out", 60.0, deaths=[15.0, 40.0], n=4,
                              away=[(10.0, 20.0)])
    assert [f["u"] for f in got if f["at"] == "his death"] == [40.0]
    assert not [f for f in got if 10.0 <= f["u"] <= 20.0]  # nor a spread one


def test_front(monkeypatch: pytest.MonkeyPatch) -> None:
    out = ["123\n"]

    def run(cmd: list, **kw: object) -> subprocess.CompletedProcess:
        if isinstance(out[0], Exception):
            raise out[0]
        return subprocess.CompletedProcess(cmd, 0, out[0], "")
    monkeypatch.setattr(dmaway.subprocess, "run", run)
    monkeypatch.setattr(cs2ctl, "cs2_window", lambda visible=True: "123")
    assert FRONT()
    out[0] = "456\n"
    assert not FRONT()
    out[0] = ""  # the query failed: unknown, neither away nor a hidden strip
    assert FRONT()
    out[0] = "456\n"
    monkeypatch.setattr(cs2ctl, "cs2_window", lambda visible=True: None if visible else "123")
    assert not FRONT()  # CS2 on a workspace not shown: away
    out[0] = "123\n"
    assert FRONT()
    monkeypatch.setattr(cs2ctl, "cs2_window", lambda visible=True: None)
    assert FRONT()  # no CS2 window found: unknown
    out[0] = OSError("no xdotool")
    assert FRONT()  # unknown: no nudge


def test_the_strips_interpreter_can_import_it() -> None:
    """dmstripstart.PYTHON is the system Python, without the venv's packages: the strip crashed at startup
    once it imported coach.dmblock (history, so demoparser2)."""
    code = ("import sys; sys.path.insert(0, '.'); import tools.dmstrip; "
            "bad = [m for m in ('demoparser2', 'numpy', 'pandas', 'coach.history') if m in sys.modules]; "
            "sys.exit(f'heavy: {bad}' if bad else 0)")
    try:
        subprocess.run([dmstripstart.PYTHON, "-c", "import tkinter, Xlib"], check=True, capture_output=True, timeout=60)
    except subprocess.CalledProcessError:
        pytest.skip("no display packages for the strip's interpreter")
    done = subprocess.run([dmstripstart.PYTHON, "-c", code], cwd=Path(__file__).resolve().parent.parent,
                          capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
