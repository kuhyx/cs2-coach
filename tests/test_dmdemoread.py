"""coach.dmdemoread: each DM map's POV demo read into rules["maps"] after the session (a fake
demoparser2, the demos in temp folders: conftest)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

from coach import dmdemo, dmdemoread as R, history, recording, sessionreview

ME, EN, EN2 = "76561198009649542", "76561199000000001", "76561199000000002"
T0 = time.mktime(time.strptime("20261218_160000", "%Y%m%d_%H%M%S"))


def fire(tick: int, gt: float, who: str = ME, weapon: str = "weapon_ak47", vx: float = 100.0) -> dict:
    return {"tick": tick, "game_time": gt, "user_steamid": who, "weapon": weapon, "user_X": 0.0, "user_Y": 0.0,
            "user_Z": 0.0, "user_pitch": 0.0, "user_yaw": 0.0, "user_velocity_X": vx, "user_velocity_Y": 0.0}


FIRES = [fire(100, 10.0), fire(110, 10.15), fire(105, 10.1, EN), fire(300, 13.125, vx=10.0),
         fire(400, 15.0, weapon="weapon_knife")]
DEATHS = [{"tick": 350, "game_time": 14.0, "user_steamid": ME, "attacker_steamid": EN},
          {"tick": 150, "game_time": 11.0, "user_steamid": EN2, "attacker_steamid": ME}]
KEYS = [{"tick": t, "game_time": g, "LEFT": l, "RIGHT": False} for t, g, l in ((95, 9.5, True), (90, 9.0, False), (98, 9.8, False))]


def at(tick: int, who: str, x: float, y: float, z: float, alive: bool = True, seen: list | None = None) -> dict:
    return {"tick": tick, "steamid": who, "X": x, "Y": y, "Z": z, "is_alive": alive, "approximate_spotted_by": seen or []}


POS = [at(100, ME, 0, 0, 0), at(100, EN, 1000, 0, 0, seen=[int(ME)]), at(100, EN2, 1000, 10, -50),
       at(100, "7", 1000, 0, 0, alive=False), at(100, "8", 0, 1000, 0), at(300, EN, 1000, 0, 1000 * 0.0874887)]


def parser(fires: list = FIRES, deaths: list = DEATHS) -> mock.MagicMock:
    p = mock.MagicMock()
    p.return_value.parse_event.side_effect = lambda ev, **kw: pd.DataFrame(fires if ev == "weapon_fire" else deaths)
    p.return_value.parse_ticks.side_effect = lambda props, **kw: pd.DataFrame(KEYS if props[0] == "LEFT" else POS)
    return p


def test_first_shots_read() -> None:
    with mock.patch("demoparser2.DemoParser", parser()):
        got = R.read(Path("d.dem"), ME)
    assert got == {"start": 9.0, "kills": [11.0], "shots": [
        {"gt": 10.0, "speed": 100, "moving": True, "ad_ms": 200, "pitch_err": 0.0, "died": False},
        {"gt": 13.125, "speed": 10, "moving": False, "ad_ms": 3325, "pitch_err": 5.0, "died": True}]}
    with mock.patch("demoparser2.DemoParser", parser([fire(1, 1.0, EN)], [])):
        assert R.read(Path("d.dem"), ME) == {"start": 1.0, "kills": [], "shots": []}  # no shot of his
    with mock.patch("demoparser2.DemoParser", side_effect=RuntimeError("EntityNotFound")):
        assert R.read(Path("d.dem"), ME) is None
    with mock.patch("demoparser2.DemoParser", side_effect=KeyboardInterrupt), pytest.raises(KeyboardInterrupt):
        R.read(Path("d.dem"), ME)


def test_no_enemy_near_his_crosshair() -> None:
    assert R.pitch_err(fire(1, 1.0), [at(1, "8", 0, 1000, 0)], ME) is None


def test_offset_onto_his_kills() -> None:
    got = {"start": 9.0, "kills": [11.0, 50.0]}
    assert R.offset(100.0, got, [102.5]) == 91.5  # 50 s: no GSI kill near it
    assert R.offset(100.0, got, []) == 91.0


def demo(folder: Path, t: float, old: bool = True) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"cs2coach_dm_{time.strftime('%Y%m%d_%H%M%S', time.localtime(t))}.dem"
    f.write_bytes(b"x")
    if old:
        os.utime(f, (time.time() - 60, time.time() - 60))
    return f


def rec(**kw: object) -> dict:
    ev = {"wins": [[T0 + 10, T0 + 690]], "kills_t": [T0 + 14.5],
          "rules": {"maps": [{"start": T0 + 10, "end": T0 + 690}, {"start": T0 + 900, "end": T0 + 1000}]}}
    return {"drill": "dm", "started": T0, "ended": T0 + 1000, "evidence": ev} | kw


def test_collect_waits_and_moves(tmp_path: Path) -> None:
    src = tmp_path / "csgo"
    with mock.patch.object(dmdemo, "folder", return_value=src):
        fresh = demo(src, T0 + 12, old=False)
        demo(src, T0 - 500)  # another session's
        assert R.collect(rec(), 0) == []  # still written to: left there
        clock = [time.time()]
        got = R.collect(rec(), 60, now=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + 25))
    assert got == [(T0 + 12, recording.DRILL_DEMOS / fresh.name)] and not fresh.exists()


def test_attach_each_map(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dmdemo, "folder", lambda: tmp_path / "csgo")
    demo(tmp_path / "csgo", T0 + 12)
    demo(recording.DRILL_DEMOS, T0 + 13)  # moved earlier: read too
    demo(recording.DRILL_DEMOS, T0 + 800)  # between maps: no map's
    r = rec()
    history.HISTORY.write_text("{\n" + json.dumps({"drill": "dm", "started": 1}) + "\n" + json.dumps(r) + "\n")

    def replay(events):  # the strip's first shot at f1, from the key log's events
        assert events == ["ev"]
        return [(T0 + 12 + 1.5, "release")]
    with mock.patch("demoparser2.DemoParser", parser()), mock.patch("coach.ingest.steamid64", return_value=ME), \
            mock.patch("coach.dmlast.replay", replay), mock.patch("coach.inputs.input_events", return_value=["ev"]):
        assert R.attach(r, []) == 2
    d = r["evidence"]["rules"]["maps"][0]["demo"]
    assert d["files"] == [f"cs2coach_dm_{time.strftime('%Y%m%d_%H%M%S', time.localtime(T0 + t))}.dem" for t in (12, 13)]
    assert {k: d[k] for k in ("first_shots", "moving_pct", "release_moving", "pitch_err_med", "deaths", "wall_deaths")} \
        == {"first_shots": 4, "moving_pct": 50.0, "release_moving": [2, 2], "pitch_err_med": 2.5, "deaths": 2, "wall_deaths": 2}
    assert d["strip_off"] == [2, 0, 2]  # both key-log shots are releases (✓ at the strip's speed): the demo had both moving
    assert d["shots"][0] == [round(T0 + 13.5, 2), 100, True, 200, 0.0, False, "release"]
    assert "demo" not in r["evidence"]["rules"]["maps"][1]
    assert history.load()[-1]["evidence"]["rules"]["maps"][0]["demo"] == d  # his history line has it


def test_attach_nothing(tmp_path: Path) -> None:
    assert R.attach({"drill": "peeks"}, []) == 0
    assert R.attach(rec(evidence={}), []) == 0
    assert R.attach(rec(), []) == 0  # no demo
    demo(recording.DRILL_DEMOS, T0 + 12)
    with mock.patch("demoparser2.DemoParser", side_effect=RuntimeError), mock.patch("coach.ingest.steamid64", return_value=ME):
        assert R.attach(rec(), []) == 0  # unreadable
    with mock.patch("demoparser2.DemoParser", parser([], [])), mock.patch("coach.ingest.steamid64", return_value=ME):
        r = rec()
        assert R.attach(r, []) == 1  # no history line to write: still in the review's session
    assert r["evidence"]["rules"]["maps"][0]["demo"]["moving_pct"] is None
    assert history.rewrite(r) is False


def test_the_review_attaches_it(tmp_path: Path) -> None:
    with mock.patch.object(R, "attach") as att, mock.patch.object(sessionreview, "ask", return_value=None):
        sessionreview.review({"drill": "dm", "started": T0, "ended": T0 + 100, "date": "2026-12-18"})
    assert att.call_args.args[0]["started"] == T0


def test_strip_off_counts_the_strips_marks_the_speed_contradicts() -> None:
    row = lambda key, moving: {"t": 0, "speed": 0, "ad_ms": None, "key": key, "moving": moving, "pitch_err": None, "died": False}  # noqa: E731
    rows = [row("still", True), row("counter", False), row("moving", False), row("moving", True), row("release", True), row(None, True)]
    assert R.summary([], rows)["strip_off"] == [2, 1, 5]
