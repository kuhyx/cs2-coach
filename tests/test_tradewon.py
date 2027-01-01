"""The trade drill's win: its row, what it makes of the block, and the plugin's gate as the coach's."""
import json
import re
from pathlib import Path

import pytest

from coach import gui_data as G
from coach import history, leadin, serverdrills, serverplay, tradefloor, tradewon
from coach.paths import ROOT

WON = {"event": "won", "lap": 3, "pct": 85, "active_min": 7.8}
DAY = "2027-01-02"
PAIR = {"peeks": {"id": "peeks", "minutes": 10, "lead_in": "trade", "lead_share": 0.5},
        "trade": {"id": "trade", "minutes": 10}}


def _ev() -> dict:
    return {"need_min": 15, "active_min": 8, "inputs": True, "seen_map": True, "ok_shots": True,
            "ok_time": False, "verified": False}


def test_score() -> None:
    assert tradewon.score([WON]) == {"goal_met": True, "won_pct": 85}
    assert tradewon.score([{"result": "traded"}]) == {"goal_met": False, "won_pct": None}


def test_checks() -> None:
    assert tradewon.checks([WON, {"event": "timeup"}]) == [(tradewon.CHECK, True)]
    assert tradewon.checks([{"event": "timeup"}]) == [(tradewon.CHECK, False)]
    assert tradewon.checks([{"event": "timeup"}, WON]) == [(tradewon.CHECK, False)]


def test_a_won_block_is_done_on_its_played_minutes() -> None:
    ev = _ev()
    serverplay.met(ev, [{"result": "traded"}, WON], {"complete": False, "goal_met": True}, False)
    assert (ev["verified"], ev["credited_min"], ev["open_min"]) == (True, 8, 7)


def test_not_won_or_not_played_stays_short() -> None:
    for rows, g, ev in (([{"result": "traded"}], {"complete": False}, _ev()),
                        ([WON], {"complete": False, "goal_met": True}, _ev() | {"active_min": 0}),
                        ([{"result": "traded"}], {"complete": True}, _ev())):
        serverplay.met(ev, rows, g, True)  # the last: a clock drill's "complete" outside a self-test
        assert not ev["verified"]


def test_plugin_gate_is_the_coachs() -> None:
    src = (ROOT / "plugins" / "TradeDrill" / "Model.Won.cs").read_text()
    got = dict(re.findall(r"(GatePct|FloorPct|FloorReps) = (\d+)", src))
    gate = json.loads((ROOT / "drills" / "drill" / "trade.json").read_text())
    assert int(got["GatePct"]) == gate["target"]
    assert (int(got["FloorPct"]), int(got["FloorReps"])) == (tradefloor.FLOOR_PCT, tradefloor.FLOOR_REPS)


def _next_start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, why: str, row: dict) -> tuple:
    """Trade, the first half of an 80' day, stopped at 8' (`why`) after the plugin wrote `row`: the next Start."""
    rows = serverdrills.folder("trade") / "results.jsonl"
    rows.parent.mkdir(parents=True)
    rows.write_text(json.dumps(row | {"session": "s1"}))
    active = tmp_path / "active.json"
    active.write_text(json.dumps({"drill": "trade", "date": DAY, "server": "s1", "then": ["peeks", DAY, 40]}))
    ev = {"active_min": 8, "countable": True, "verified": why == "logged"}
    history.record(active, why, lambda _: ev)
    tracker = tmp_path / "tracker.json"
    logged = [{"drill": "trade", "date": DAY, "verified": True, "evidence": ev}] if why == "logged" else []
    tracker.write_text(json.dumps({"sessions": logged}))
    monkeypatch.setattr(G, "DATA", tracker)
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (72, DAY))  # the day's 80, less the 8 played
    d, mins, _, then = leadin.pick(PAIR.__getitem__, "peeks", DAY, None)
    return d["id"], mins, then


@pytest.mark.parametrize("why", ["logged", "partial", "dropped"])  # Finish or leaving the map, short, Abort
def test_a_won_trade_block_is_not_asked_again(why: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The next Start is Peeks with every minute left, those Trade did not play included: none forgiven."""
    assert _next_start(tmp_path, monkeypatch, why, WON) == ("peeks", 72, None)


@pytest.mark.parametrize(("why", "rest"), [("logged", 32), ("partial", 36), ("dropped", 36)])
def test_a_trade_block_not_won_is_still_asked(why: str, rest: int, tmp_path: Path,
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    got = _next_start(tmp_path, monkeypatch, why, {"result": "traded"})
    assert got == ("trade", rest, ["peeks", DAY, 72 - rest])
