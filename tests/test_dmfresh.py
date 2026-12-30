"""The one strip lives on into the next DM and begins it clean (coach.dmwatch.fresh, review 1798640852)."""
from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from coach import dmlast, dmlate, dmwatch
from tests.test_dmstrip import dmstrip

A, B = 1000.0, 2000.0


def post(path: Path, t: float, deaths: int) -> Path:
    path.write_text(json.dumps({"t": t, "me": True, "hp": 100, "map": "de_dust2", "mode": "deathmatch",
                                "map_phase": "live", "activity": "playing", "kills": 0, "deaths": deaths}))
    return path


def click(st: dict, live: dmlast.Live, watch: dmlate.Watch, t: int) -> None:
    dmstrip.heard(st, live, watch, (t, "b+", "1"))


@pytest.fixture
def strip() -> tuple:
    """A strip after a session of 5 first shots, a move key still down."""
    st: dict = {"on": True, "started": A, "text": None, "seed": "Waiting for your first shots"}
    live, watch = dmlast.Live(), dmlate.Watch()
    dmstrip.heard(st, live, watch, (500, "k+", "w"))
    for t in range(1000, 6000, 1000):
        click(st, live, watch, t)
    assert st["text"].endswith("5/5") and len(watch.pending) == 5
    return st, live, watch


def test_the_next_session_counts_from_its_own_first_shot(strip: tuple) -> None:
    st, live, watch = strip
    st["started"] = B  # no off-map poll between: the click itself finds the new session
    click(st, live, watch, 7000)
    assert st["text"].endswith("1/1") and len(live.shots) == 1 and len(watch.pending) == 1
    assert set(live.speed) == {7000} and "w" in live.down  # his key is still held
    assert dmwatch.facts(B)["strip_shots"] == 1


def test_the_old_line_goes_without_a_click(strip: tuple, tmp_path: Path) -> None:
    st, live, watch = strip
    for n in range(dmstrip.dmslump.AT + 1):
        dmstrip.late(st, live, watch, post(tmp_path / "p", 10.0 + n, n))
    assert dmstrip.line(st).startswith(("SLUMP", st["text"]))
    st["started"] = None  # between the two, a missed poll, a session being scored
    dmstrip.late(st, live, watch, tmp_path / "none")
    assert st["text"] and len(live.shots) == 5
    st["started"] = A  # the same session back
    dmstrip.late(st, live, watch, tmp_path / "none")
    assert len(live.shots) == 5 and "shot_at" in st
    st["started"] = B
    dmstrip.late(st, live, watch, tmp_path / "none")
    assert dmstrip.line(st) == st["seed"] and not live.shots and live.last is None
    assert "slump" not in st and "shot_at" not in st and not watch.pending


def test_a_first_session_keeps_the_run_counted_before_the_first_poll(tmp_path: Path) -> None:
    st: dict = {"on": False, "text": None}
    live, watch = dmlast.Live(), dmlate.Watch()
    for n in range(dmstrip.dmslump.AT + 1):
        dmstrip.late(st, live, watch, post(tmp_path / "p", 10.0 + n, n))
    st["started"] = A
    dmstrip.late(st, live, watch, tmp_path / "none")
    assert dmstrip.line(st) == f"SLUMP {dmstrip.dmslump.AT}"


def test_follow_names_the_session_before_clicks_count(monkeypatch: pytest.MonkeyPatch) -> None:
    """A click between the two writes must not be taken as the last session's."""
    order: list = []

    class Seen(dict):
        def __setitem__(self, k, v) -> None:
            order.append(k)
            super().__setitem__(k, v)

    stop = threading.Event()

    def poll() -> dict:
        stop.set()
        return {"drill": "dm", "started": B, "evidence": {"on_map": True}}

    monkeypatch.setattr(dmstrip, "poll", poll)
    monkeypatch.setattr(dmstrip, "POLL_MS", 0)
    dmstrip.follow(Seen(misses=0), stop)
    assert order.index("started") < order.index("on")
