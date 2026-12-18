"""coach.gamecredit: Valve's match list pays the lock's game minutes; a "match" it never had is voided.

The key and ledger are temp files (conftest), the fetch state too (matchfetch.STATE)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from coach import gamecredit as G
from coach import ledger as L
from coach import matchfetch as M

T = datetime(2026, 12, 15, 21, 5).timestamp()  # a Valve matchtime


@pytest.fixture(autouse=True)
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    key = tmp_path / "hmac.key"
    key.write_bytes(b"k\n")
    monkeypatch.setattr(L, "KEY_FILE", key)
    monkeypatch.setattr(G, "MATCHES", tmp_path / "matches")
    (tmp_path / "matches").mkdir()
    return tmp_path


def report(stem: str, minutes: object) -> None:
    (G.MATCHES / f"{stem}.json").write_text(json.dumps({"minutes": minutes}))


def live(start: float, minutes: int, end: float | None = None, day: str = "2026-12-15") -> None:
    """A live match session's rows (its first and one top-up), as coach.ledger.credit writes them."""
    base = f"drill:{day}:match:{int(start)}"
    for eid, m in ((base, 1), (f"{base}:{minutes}", minutes - 1)):
        L.add(eid, "credit", day, {"drill": "match", "active_min": m, "started_at": int(start),
                                   "ended_at": int(end or start + minutes * 60)})


def state(valve: dict, seen: dict | None = None) -> None:
    M.save_state({"valve": valve} | ({"valve_seen": seen} if seen else {}))


def rows() -> list[dict]:
    return L.signed()


def test_a_match_the_coach_never_saw_pays_its_minutes() -> None:
    report("003_res", 33)
    report("other", "x")
    (G.MATCHES / "broken_003_res.json").write_text("{")
    (G.MATCHES / "list_003_res.json").write_text("[]")
    state({"1": {"matchid": "1", "time": T, "demo": "003_res"}, "2": {"matchid": "2", "time": T + 9e3, "demo": "nope"},
           "0": {"matchid": "0", "time": T - 9e5, "demo": "003_res"}})  # before FROM
    assert G.settle() == {"credited": {"1": 33}, "voided": []}
    (r,) = rows()
    assert (r["entry_id"], r["day"], r["kind"], r["amount"]) == ("valve:1", "2026-12-15", "credit", 1)
    assert (r["detail"]["active_min"], r["detail"]["drill"], r["detail"]["valve"]) == (33, "match", "1")
    assert G.settle() == {"credited": {}, "voided": []}  # once
    assert G.report_minutes("") is None
    assert G.report_minutes("_res") == 33 and G.report_minutes("list_") is None  # a broken or odd report: skipped


def test_live_minutes_count_and_only_the_rest_is_credited() -> None:
    report("match730_003_res_411", 35)  # the in-game download's longer name
    live(T - 600, 20)  # a ▶ session started in the queue, overlapping the match
    state({"1": {"matchid": "1", "time": T, "demo": "003_res"}})
    assert G.settle()["credited"] == {"1": 15}
    live(T + 3600 * 5, 5)
    assert G.settle()["credited"] == {}


def test_fully_paid_live_or_running_session_adds_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    report("a", 20)
    live(T, 25)
    state({"1": {"matchid": "1", "time": T, "demo": "a"}})
    assert G.settle()["credited"] == {}
    report("b", 30)
    state({"2": {"matchid": "2", "time": T + 9e3, "demo": "b"}})
    M.ACTIVE.write_text(json.dumps({"drill": "match", "started": T + 9e3}))
    assert G.settle()["credited"] == {}  # it may still pay it live
    M.ACTIVE.write_text(json.dumps({"drill": "strafe", "started": T}))
    assert G.settle()["credited"] == {"2": 30}
    M.ACTIVE.write_text("{")
    assert G._running_start() is None


def test_a_live_match_valve_never_had_is_voided() -> None:
    live(T, 30)  # a demo or a bot game that looked ranked
    live(T + 4 * 3600, 20)  # the real one
    report("r", 22)
    valve = {"9": {"matchid": "9", "time": T + 4 * 3600 + 60, "demo": "r"}}
    state(valve)
    assert G.settle() == {"credited": {"9": 2}, "voided": []}  # no list of his seen yet: nothing judged
    state(valve, {"at": T + 30 * 60 + 60, "oldest": 0})
    assert G.settle()["voided"] == []  # the list came too soon after it ended (GC lag)
    state(valve, {"at": T + 9e3, "oldest": T + 60})
    assert G.settle()["voided"] == []  # the list does not reach back to it
    state(valve, {"at": T + 9e3, "oldest": 0})
    assert G.settle() == {"credited": {}, "voided": ["drill:2026-12-15:match:" + str(int(T))]}
    void = [r for r in rows() if r["kind"] == "void"]
    assert [(r["day"], r["amount"], r["detail"]["active_min"]) for r in void] == [("2026-12-15", 0, 30)]
    assert G.settle()["voided"] == []  # once
    assert G.sessions(rows())["drill:2026-12-15:match:" + str(int(T))]["void"]


def test_old_days_and_other_rows_are_left_alone() -> None:
    live(T - 9e5, 10, day="2026-12-04")  # before the plan weeks
    L.add("drill:2026-12-15:strafe:1", "credit", "2026-12-15", {"drill": "strafe", "active_min": 9})
    L.add("odd", "credit", "2026-12-15", {"drill": "match", "active_min": 3})
    state({}, {"at": T + 9e5, "oldest": 0})
    assert G.settle() == {"credited": {}, "voided": []}


def test_no_key_writes_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    report("a", 20)
    state({"1": {"matchid": "1", "time": T, "demo": "a"}})
    monkeypatch.setattr(L, "KEY_FILE", tmp_path / "none")
    G.main()
    assert json.loads(capsys.readouterr().out) == {"credited": {}, "voided": []}
    assert L.signed() == []
