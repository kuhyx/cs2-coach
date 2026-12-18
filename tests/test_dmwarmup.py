"""coach.dmwarmup: after a DM that broke the rule on moving first shots, the flow again before the
next one, and each DM line says which flow warmed it up (review 1797522104, idea 4)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from coach import dmwarmup as W
from coach import gui_data as G
from coach import history, leadin, review
from coach import practice as P

DAY = date.today().isoformat()
MOVING_BAD = {"what": W.MOVING_CHECK, "value": 40.9, "limit": 15.0, "ok": False}


def dm(kept: bool | None, ended: float = 1000.0, checks: list | None = None, day: str = DAY, **ev: object) -> dict:
    rules = {"kept": kept, "checks": [MOVING_BAD] if checks is None else checks}
    return {"drill": "dm", "date": day, "started": ended - 600, "ended": ended, "evidence": {"rules": rules} | ev}


def flow(score: float | None, ended: float, day: str = DAY, verified: bool = True) -> dict:
    return {"drill": "flow", "date": day, "ended": ended, "evidence": {"verified": verified, "score": score}}


def test_no_flow_again_without_a_dm_broken_on_moving_shots() -> None:
    assert not W.again([], DAY)
    assert not W.again([dm(None)], DAY)  # a DM never judged (off the map)
    assert not W.again([dm(True)], DAY)
    other = [{"what": "bursts past 5 bullets (%)", "ok": False}, {"what": W.MOVING_CHECK, "ok": True}]
    assert not W.again([dm(False, checks=other)], DAY)  # broken, but not on moving first shots
    assert not W.again([dm(False), dm(True, 2000)], DAY)  # the last one counts


def test_the_flow_again_after_a_broken_dm_until_a_clean_one_or_one_since() -> None:
    assert W.again([dm(False), dm(None, 3000)], DAY)  # a queue drop after it is not judged
    assert W.again([flow(60, 500), dm(False)], DAY)  # the morning's flow, 60 % clean: before the DM
    assert W.again([flow(90, 1100, day="2026-01-01"), dm(False)], DAY)  # another day's clean flow
    assert W.again([flow(90, 1100, verified=False), dm(False)], DAY)  # never verified
    assert not W.again([flow(70, 500), dm(False)], DAY)  # 70 % clean that day: DM opens
    assert not W.again([dm(False), flow(40, 1100)], DAY)  # offered and played: DM is never locked


def test_pairing_is_the_flow_just_before() -> None:
    h = [flow(80, 100), flow(55, 400), flow(None, 2000)]
    assert W.pairing(h, 520) == {"tap_pct": 55, "min_before": 2.0}
    assert W.pairing(h, 400 + W.WARM_MIN * 60 + 1) is None  # too long before
    assert W.pairing(h, 50) is None  # every flow after it
    assert W.pairing(h, None) is None


def test_compare_with_and_without_the_warm_up() -> None:
    assert W.compare([dm(False, moving=1)]) == []  # no DM recorded its warm-up yet

    def rec(moving: float | None, warm: dict | None) -> dict:
        return {"drill": "dm", "evidence": {"rules": {"moving_pct": moving}, "warmup": warm}}
    h = [rec(40.0, None), rec(30.0, None), rec(20.0, {"tap_pct": 75.0}), rec(None, None), rec(30.0, {"clean_pct": 65.0})]  # an old row: clean_pct
    assert W.compare(h) == ["moving first shots after a flow warm-up 25.0 % (2 sessions), the flow 70 % clean taps; "
                            "without 35.0 % (2 sessions)"]
    assert W.compare([rec(20.0, {"tap_pct": None})]) == ["moving first shots after a flow warm-up 20.0 % (1 sessions); without none yet"]


def test_history_records_a_dms_warm_up(tmp_path: Path) -> None:
    history.HISTORY.parent.mkdir(parents=True, exist_ok=True)
    history.HISTORY.write_text(json.dumps(flow(72.5, 1000.0)) + "\n")
    a = tmp_path / "active.json"
    a.write_text(json.dumps({"drill": "dm", "date": DAY, "started": 1090.0, "mode": "deathmatch", "server": None, "minutes": 85}))
    history.record(a, "logged", lambda a: {"verified": True})
    history.record(a, "dropped", lambda a: 1 / 0)  # type: ignore[arg-type,return-value]  # no evidence: no warm-up
    assert history.load()[1]["evidence"] == {"verified": True, "warmup": {"tap_pct": 72.5, "min_before": 1.5}}
    assert history.load()[2]["evidence"] is None


def test_the_review_compares_them() -> None:
    d = {"id": "dm", "name": "Rule DM", "target": 25, "higher": True}
    h = [{"drill": "dm", "date": DAY, "why": "logged", "evidence": {"rules": {"kept": False, "moving_pct": 34.2, "checks": []},
                                                                    "warmup": {"tap_pct": 80.0, "min_before": 2.0}}}]
    facts, _ = review.drill(d, h, [])
    assert "moving first shots after a flow warm-up 34.2 % (1 sessions), the flow 80 % clean taps; without none yet" in facts


@pytest.fixture
def sunday(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Sunday's DM, its flow already played that plan day."""
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")
    (tmp_path / "tracker.json").write_text(json.dumps({"sessions": [
        {"drill": "flow", "date": DAY, "for": "2026-12-20", "verified": True}]}))
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (60, day))


def test_dm_start_runs_the_flow_again_after_a_broken_dm(sunday: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(history, "load", lambda: [flow(50, 500), dm(False)])
    lead, mins, ahead, then = leadin.pick(P._drill, "dm", "2026-12-20", None)
    assert (lead["id"], mins, ahead, then) == ("flow", W.AGAIN_MIN, "2026-12-20", ["dm", "2026-12-20", 60 - W.AGAIN_MIN])
    assert leadin.pick(P._drill, *then)[:2] == (P._drill("dm"), 57)  # then DM, no flow before its part


def test_dm_start_goes_straight_to_dm_otherwise(sunday: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(history, "load", lambda: [flow(75, 500), dm(False)])
    assert leadin.pick(P._drill, "dm", "2026-12-20", None) == (P._drill("dm"), 60, "2026-12-20", None)
    monkeypatch.setattr(history, "load", lambda: [dm(False)])
    assert leadin.pick(P._drill, "strafe", "2026-12-20", None)[0] == P._drill("strafe")  # only DM's lead-in comes again
