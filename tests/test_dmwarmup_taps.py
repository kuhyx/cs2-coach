"""coach.dmwarmup on real taps (review 1797611987, idea 4): the flow that opens DM is judged on its
score (clean taps over the stops in sync, a late tap is none) and its sync %, not the raw clean %;
the line the flow-first start sends shows both numbers."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from coach import dmblock, history, leadin
from coach import dmwarmup as W
from coach import practice as P
from coach import gui_data as G

DAY = date.today().isoformat()
MOVING_BAD = {"what": W.MOVING_CHECK, "value": 40.9, "limit": 15.0, "ok": False}


def dm(kept: bool | None) -> dict:
    return {"drill": "dm", "date": DAY, "started": 400.0, "ended": 1000.0,
            "evidence": {"rules": {"kept": kept, "checks": [MOVING_BAD]}}}


def flow(score: float | None, ended: float) -> dict:
    return {"drill": "flow", "date": DAY, "ended": ended, "evidence": {"verified": True, "score": score}}


@pytest.fixture
def sunday(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Sunday's DM, its flow already played that plan day."""
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")
    (tmp_path / "tracker.json").write_text(json.dumps({"sessions": [
        {"drill": "flow", "date": DAY, "for": "2026-12-20", "verified": True}]}))
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (60, day))


def real(score: float | None, ended: float, sync: float | None, raw: float | None = None) -> dict:
    r = flow(score, ended)
    r["evidence"] |= {"sync_pct": sync, "clean_pct": raw}
    return r


def test_a_flow_opens_dm_on_real_taps_and_sync_not_on_raw_clean() -> None:
    assert W.again([real(2.5, 500, 100.0, 61.7), dm(False)], DAY)  # 61.7 % raw, 1 real tap
    assert W.again([real(2.5, 500, 100.0, 95.0), dm(False)], DAY)  # even 95 % raw
    assert not W.again([real(75.0, 500, 80.0, 40.0), dm(False)], DAY)  # real taps and in sync: opens
    assert W.again([real(75.0, 500, 49.9), dm(False)], DAY)  # out of sync: does not
    assert not W.again([real(75.0, 500, W.MIN_SYNC), dm(False)], DAY)
    assert not W.again([flow(75.0, 500), dm(False)], DAY)  # a row from before has no sync_pct


def test_the_line_shows_real_taps_and_raw() -> None:
    h = [real(2.5, 500, 100.0, 61.7), real(1.0, 400, 100.0, 30.0)]
    assert W.say(h, DAY) == "flow today: 2.5 % real taps (61.7 % raw): 3 more minutes of flow first"
    assert W.say([flow(None, 500)], DAY) == "flow today: 0 % real taps: 3 more minutes of flow first"
    assert W.say([], DAY) == "no flow counted today: 3 more minutes of flow first"
    assert W.say([real(2.5, 500, 100.0, 61.7)], "2026-01-01").startswith("no flow counted")


def test_the_start_sends_it(sunday: None, monkeypatch: pytest.MonkeyPatch) -> None:
    told: list[tuple[str, str]] = []
    monkeypatch.setattr(dmblock, "_send", lambda head, body: told.append((head, body)))
    monkeypatch.setattr(history, "load", lambda: [real(2.5, 500, 100.0, 61.7), dm(False)])
    assert leadin.pick(P._drill, "dm", "2026-12-20", None)[0]["id"] == "flow"
    assert told == [("DM: flow first", "flow today: 2.5 % real taps (61.7 % raw): 3 more minutes of flow first")]
    told.clear()
    monkeypatch.setattr(history, "load", lambda: [real(80.0, 500, 100.0, 82.0), dm(False)])
    assert leadin.pick(P._drill, "dm", "2026-12-20", None)[0]["id"] == "dm" and told == []


def test_a_flows_history_row_keeps_raw_clean_and_sync(tmp_path: Path) -> None:
    history.HISTORY.parent.mkdir(parents=True, exist_ok=True)
    history.HISTORY.write_text("")
    a = tmp_path / "active.json"
    a.write_text(json.dumps({"drill": "flow", "date": DAY, "started": 1.0, "server": None, "minutes": 5}))
    log = {"clean_pct": 61.7, "sync_pct": 100.0, "tap_pct": 2.5, "stops": 107}
    history.record(a, "logged", lambda a: {"verified": True, "score": 2.5, "log": log})
    history.record(a, "dropped", lambda a: 1 / 0)  # type: ignore[arg-type,return-value]
    rows = history.load()
    assert rows[0]["evidence"] == {"verified": True, "score": 2.5, "clean_pct": 61.7, "sync_pct": 100.0}
    assert rows[1]["evidence"] is None
    assert W.facts(None) == {"clean_pct": None, "sync_pct": None}
