"""coach.recording: video and demo of every practice session (no real server: conftest fences it)."""
from __future__ import annotations

import os
import time
from pathlib import Path
from unittest import mock

import pandas as pd
import pytest

from coach import recording as R


def test_start_and_stop_the_video(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(R.video, "_systemctl", calls.append)
    R.start()
    R.stop()
    assert calls == ["start", "stop"]


def test_collect_moves_finished_demos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    csgo = tmp_path / "csgo"
    csgo.mkdir()
    old = time.time() - 100
    for name in ("cs2coach_a", "cs2coach_fresh", "cs2test_a", "match", "cs2coach_peekreplay_20261217_155743"):
        (csgo / f"{name}.dem").write_text(name)
        if name != "cs2coach_fresh":
            os.utime(csgo / f"{name}.dem", (old, old))
    monkeypatch.setattr(R, "_csgo", lambda: csgo)
    assert R.collect(server_up=True) == []  # GOTV may still write
    moved = R.collect()
    assert [m.name for m in moved] == ["cs2coach_a.dem", "cs2coach_peeks_20261217_155743.dem"]  # the drill's id
    assert (R.DRILL_DEMOS / "cs2coach_a.dem").read_text() == "cs2coach_a"
    assert sorted(f.name for f in csgo.iterdir()) == ["cs2coach_fresh.dem", "cs2test_a.dem", "match.dem"]


def test_kept_only_with_a_rep(tmp_path: Path) -> None:
    dem = tmp_path / "cs2coach_peekreplay_20261217_155415.dem"
    dem.write_text("x")
    assert R.kept({"rows": [{"spot": 1}]}, dem) == dem
    assert R.kept({"rows": [], "evidence": {"shots": 2}}, dem) == dem
    assert R.kept({"rows": [], "evidence": {"shots": 0}}, dem) is None and not dem.exists()
    assert R.kept({}, dem) is None  # already gone


def test_collect_without_a_server() -> None:
    assert R.collect() == []


def test_csgo_is_the_drill_servers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    monkeypatch.setattr(R.serverdrills, "server_home", lambda: tmp_path)
    assert R._csgo() is None  # not installed
    csgo = tmp_path / "cs2-server" / "game" / "csgo"
    csgo.mkdir(parents=True)
    assert R._csgo() == csgo


def test_readable_unless_demoparser_fails(tmp_path: Path) -> None:
    demo = tmp_path / "cs2test_spraydrill_1.dem"
    with mock.patch("demoparser2.DemoParser") as parser:
        assert R.readable(demo)
        parser.assert_called_once_with(str(demo))
        parser.return_value.parse_event.assert_called_once_with("weapon_fire")
        parser.return_value.parse_event.side_effect = Exception("EntityNotFound")
        assert not R.readable(demo)
        parser.return_value.parse_event.side_effect = KeyboardInterrupt
        with pytest.raises(KeyboardInterrupt):  # Ctrl-C still stops the run
            R.readable(demo)
    demo.write_bytes(b"demo")
    assert not R.readable(demo)  # a header at most: demoparser2 panics, still False


def _events(frozen: list[bool], clock: int) -> list[tuple[str, pd.DataFrame]]:
    """Events with the game rules, newest first (one_round sorts them), the clock `clock` at the
    last one; one without them (fire_bullets) and one before the rules exist (NaN)."""
    n = len(frozen)
    rules = pd.DataFrame({"tick": range(n, 0, -1), "is_freeze_period": frozen[::-1],
                          R.ROUND_TIME: [clock] + [115] * (n - 1)})
    early = pd.DataFrame({"tick": [0], "is_freeze_period": [None], R.ROUND_TIME: [float("nan")]})
    return [("player_spawn", rules), ("fire_bullets", pd.DataFrame({"tick": [1]})), ("hltv_versioninfo", early)]


@pytest.mark.parametrize(("events", "frozen", "clock", "ok"), [
    (["round_prestart", "round_freeze_end"], [True, False, False], R.ROUND_S, True),
    (["round_prestart"], [False, False], R.ROUND_S, True),
    (["round_prestart"], [True, False, False], 115, False),        # review 1797511349: 1:55, then 0:00
    (["round_prestart", "round_end"], [False, False], R.ROUND_S, False),
    (["round_prestart"], [True, False, True], R.ROUND_S, False),   # a new round's freeze time
    (["round_prestart"], [True, True], R.ROUND_S, False),          # never went live
])
def test_one_round(tmp_path: Path, events: list[str], frozen: list[bool], clock: int, ok: bool) -> None:
    with mock.patch("demoparser2.DemoParser") as parser:
        parser.return_value.list_game_events.return_value = [*events, "server_cvar"]
        parser.return_value.parse_events.return_value = _events(frozen, clock)
        assert R.one_round(tmp_path / "a.dem") is ok
    asked = [] if "round_end" in events else [mock.call(events, other=["is_freeze_period", R.ROUND_TIME])]
    assert parser.return_value.parse_events.call_args_list == asked


def test_one_round_unless_demoparser_fails(tmp_path: Path) -> None:
    with mock.patch("demoparser2.DemoParser") as parser:
        parser.return_value.parse_events.return_value = []  # no events with the rules: pd.concat fails
        assert not R.one_round(tmp_path / "a.dem")
        parser.return_value.list_game_events.side_effect = KeyboardInterrupt
        with pytest.raises(KeyboardInterrupt):
            R.one_round(tmp_path / "a.dem")
    assert not R.one_round(tmp_path / "missing.dem")
