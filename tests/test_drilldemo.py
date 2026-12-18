"""coach.drilldemo: a drill session's demo by its drill's name, read rep by rep (no real demo)."""
from __future__ import annotations

import os
import time
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

from coach import drilldemo as D
from coach import recording

T0 = time.mktime(time.strptime("20261217_155745", D.STAMP))
REC = {"drill": "peeks", "started": T0, "ended": T0 + 260, "rows": [{"spot": 1}]}
ME = "76561198009649542"


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(recording, "DRILL_DEMOS", tmp_path / "demos")
    monkeypatch.setattr(recording, "_csgo", lambda: tmp_path / "csgo")
    (tmp_path / "csgo").mkdir()
    return tmp_path


def test_names_carry_the_drill_id() -> None:
    assert D.drill_of("peekreplay") == "peeks" and D.drill_of("nope") is None
    assert D.renamed("cs2coach_peekreplay_20261217_155743.dem") == "cs2coach_peeks_20261217_155743.dem"
    assert D.renamed("cs2coach_strafeflow_20261217_165516.dem") == "cs2coach_flow_20261217_165516.dem"
    assert D.renamed("cs2coach_odd_20261217_165516.dem") == "cs2coach_odd_20261217_165516.dem"
    for same in ("cs2coach_x.dem", "cs2test_peekreplay_20261217_155743.dem"):
        assert D.renamed(same) == same


def test_find_takes_the_drills_own_demo_not_the_newest_name(env: Path) -> None:
    """Review 1797519465: the xhair demo sorted last by name and was taken for the peeks session."""
    assert D.find(REC) is None
    (env / "demos").mkdir()
    for n in ("cs2coach_peekreplay_20261217_155743.dem", "cs2coach_xhairreplay_20261217_155648.dem",
              "cs2coach_peeks_bad.dem", "cs2coach_peeks_20261217_120000.dem"):
        (env / "demos" / n).touch()
    assert D.find(REC).name == "cs2coach_peekreplay_20261217_155743.dem"
    (env / "demos" / "cs2coach_peeks_20261217_155800.dem").touch()
    assert D.find(REC).name == "cs2coach_peeks_20261217_155800.dem"  # the newest by time stamp
    assert D.find(REC | {"drill": "dm"}) is None  # a DM session has no drill demo (review 1797522104 got spray's)


def test_find_takes_a_finished_demo_left_on_a_running_server(env: Path) -> None:
    done, fresh = env / "csgo" / "cs2coach_peekreplay_20261217_155743.dem", env / "csgo" / "cs2coach_peekreplay_20261217_160000.dem"
    done.write_text("demo")
    fresh.touch()
    os.utime(done, (T0, T0))
    assert D.find(REC, now=T0 + 600).read_text() == "demo"
    assert not done.exists() and (env / "demos" / "cs2coach_peeks_20261217_155743.dem").exists()
    assert fresh.exists()  # still being written: left there


def test_find_without_a_server_folder(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recording, "_csgo", lambda: None)
    assert D.find(REC) is None


FIRES = pd.DataFrame({"game_time": [44.0, 45.8, 46.0, 60.0], "user_steamid": [ME, ME, "1", ME],
                      "weapon": ["weapon_knife", "weapon_p250", "weapon_ak47", "weapon_p250"],
                      "user_velocity_X": [0.0, 30.0, 0.0, None], "user_velocity_Y": [0.0, 40.0, 0.0, None]})
VIEW = pd.DataFrame({"game_time": [45.0, 45.5], "X": [0.0, 0.0], "Y": [0.0, 0.0], "Z": [0.0, 0.0], "pitch": [0.0, 0.0],
                     "yaw": [0.0, 90.0], "steamid": [int(ME), int(ME)]})


def parser(fires: object = FIRES, view: object = VIEW) -> mock.MagicMock:
    p = mock.MagicMock()
    p.return_value.parse_event.return_value = fires
    p.return_value.parse_ticks.return_value = view
    return p


def test_reps_from_the_demo(tmp_path: Path) -> None:
    rows = [{"spot": 1, "lap": 1, "result": "won", "rep_gt": 45.0, "secs": 2.0, "sight_gt": 45.5, "sight_at": [0.0, 100.0, 0.0]},
            {"spot": 2, "result": "timeout_unseen", "rep_gt": 59.0, "secs": 3.0},
            {"spot": 3, "result": "lost", "rep_gt": 70.0, "secs": 1.0, "sight_gt": 70.5, "sight_at": [1.0, 1.0, 1.0]},
            {"spot": 4, "result": "won"}, {"event": "timeup"}]
    assert D.reps(None, rows) is None and D.reps(tmp_path / "d.dem", [{"spot": 1}]) is None
    with mock.patch("demoparser2.DemoParser", parser()):
        out = D.reps(tmp_path / "d.dem", rows, ME)
    assert out == [
        {"spot": 1, "lap": 1, "result": "won", "sight_to_shot_s": 0.3, "sight_deg": 0.0, "shot_speed": 50.0},
        {"spot": 2, "lap": None, "result": "timeout_unseen", "sight_to_shot_s": None, "sight_deg": None, "shot_speed": None},
        {"spot": 3, "lap": None, "result": "lost", "sight_to_shot_s": None, "sight_deg": 57.2, "shot_speed": None}]
    with mock.patch("demoparser2.DemoParser", parser([], pd.DataFrame())), mock.patch("coach.ingest.steamid64", return_value=ME):
        assert D.reps(tmp_path / "d.dem", rows[:1]) == [  # a demo with no shot and no tick of his
            {"spot": 1, "lap": 1, "result": "won", "sight_to_shot_s": None, "sight_deg": None, "shot_speed": None}]
    with mock.patch("demoparser2.DemoParser", side_effect=RuntimeError("EntityNotFound")):
        assert D.reps(tmp_path / "d.dem", rows) is None
    with mock.patch("demoparser2.DemoParser", side_effect=KeyboardInterrupt), pytest.raises(KeyboardInterrupt):
        D.reps(tmp_path / "d.dem", rows)


def test_num() -> None:
    assert (D._num("1.5"), D._num(None), D._num(float("nan"))) == (1.5, None, None)
