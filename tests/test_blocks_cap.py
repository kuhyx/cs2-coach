"""No drill loads the same map twice in a day to split its minutes (kuhy, 2027-01-01: "it should not artificially
split it"), the match and spray ("whole": kuhy, 2026-12-30) are never cut, Rule DM's blocks are its maps."""
from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path
from unittest import mock

import pytest

from coach import blocks, drillplan, leadin
from coach import gui_data as G
from coach import practice as P
from coach.paths import ROOT

DAY = "2026-12-26"
DRILLS = {d["id"]: d for d in drillplan.read()["drills"]}


def play(d: dict, full: int, maps: list[str]) -> list[tuple[int, list[int] | None]]:
    """A day of `full` minutes of `d`, session after session, each on the next of `maps`."""
    got, left = [], full
    with mock.patch.object(blocks.plan, "today", return_value={"items": [{"drill": d["id"], "full": full}]}), \
            mock.patch.object(blocks, "maps", return_value=maps):
        while left > 0:
            with mock.patch.object(blocks.history, "played_maps", return_value=maps[:len(got)]):
                got.append(blocks.cut(d, left, None))
            left -= got[-1][0]
    return got


def test_spray_is_one_session_for_the_whole_day() -> None:
    """kuhy, 2026-12-30: "just let me play them for 80 minutes", no map reload between blocks."""
    assert [k for k, d in DRILLS.items() if d.get("whole")] == ["spray"]
    assert play(DRILLS["spray"], 80, ["a", "b"]) == [(80, None)]


@pytest.mark.parametrize("drill_id", sorted(k for k, d in DRILLS.items() if not d.get("whole") and k != "dm"))
@pytest.mark.parametrize("n_maps", [0, 1, 2, 3])
def test_no_drill_plays_a_map_twice_in_a_day(drill_id: str, n_maps: int) -> None:
    for full in range(1, 241):
        got = play(DRILLS[drill_id], full, ["a", "b", "c"][:n_maps])
        n = min(math.ceil(full / min(DRILLS[drill_id].get("block") or 15, 15)), max(n_maps, 1))
        if drill_id in blocks.EVEN:
            n = min(max(1, full // 15), max(n_maps, 1))
        assert sum(m for m, _ in got) == full
        assert [b for _, b in got] == ([None] if n == 1 else [[i, n] for i in range(1, n + 1)]), full


def test_rule_dm_keeps_its_blocks_they_end_with_valves_maps() -> None:
    assert [m for m, _ in play(DRILLS["dm"], 90, [])] == [10] * 9
    assert [b for _, b in play(DRILLS["dm"], 30, [])] == [[1, 3], [2, 3], [3, 3]]


def test_a_match_cannot_be_split() -> None:
    assert blocks.cut(P.MATCH, P.MATCH["minutes"], None) == (20, None)


def test_the_public_browser_build_has_the_same_cap() -> None:
    dart = (ROOT / "app" / "lib" / "site" / "site_coach.dart").read_text()
    assert re.search(rf"const siteSessionMax = {blocks.BLOCK_MIN};", dart)
    assert "min(int0(drill['minutes']), siteSessionMax)" in dart


# ---- a lead-in that is half the day (Trade, then Peeks)

PEEKS = {"id": "peeks", "minutes": 10, "lead_in": "trade", "lead_share": 0.5}
TRADE = {"id": "trade", "minutes": 10}


def trade_pick(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, left: int, *played: dict, rows: tuple = ()) -> tuple:
    monkeypatch.setattr(leadin.history, "load", lambda: list(rows))
    tracker = tmp_path / "tracker.json"
    tracker.write_text(json.dumps({"sessions": [
        {"drill": "trade", "date": DAY, "verified": True, "evidence": e} for e in played]}))
    monkeypatch.setattr(G, "DATA", tracker)
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (left, DAY))
    d, mins, _, then = leadin.pick({"peeks": PEEKS, "trade": TRADE}.__getitem__, "peeks", DAY, None)
    return d["id"], mins, then


def test_half_the_day_stays_the_lead_ins_over_its_blocks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert trade_pick(tmp_path, monkeypatch, 130) == ("trade", 65, ["peeks", DAY, 65])
    assert trade_pick(tmp_path, monkeypatch, 117, {"active_min": 13}) == ("trade", 52, ["peeks", DAY, 65])
    assert trade_pick(tmp_path, monkeypatch, 65, *[{"active_min": 13}] * 5) == ("peeks", 65, None)
    assert trade_pick(tmp_path, monkeypatch, 117, {}) == ("peeks", 117, None)  # minutes unknown: played


def test_a_lead_in_skipped_stays_skipped_once_the_drill_began(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """kuhy, 2027-01-01: "skip" on Trade, then Peeks: a new start is Peeks, not the rest of Trade."""
    def pick(**k: object) -> str:
        row = {"drill": "peeks", "date": "2026-12-25", "for": DAY, "evidence": {"active_min": 4}} | k
        return trade_pick(tmp_path, monkeypatch, 117, {"active_min": 13}, rows=(row,))[0]
    assert pick() == "peeks"
    assert pick(evidence={"active_min": 0}) == pick(evidence=None) == "trade"  # never got in
    assert pick(**{"for": "2026-12-27"}) == pick(drill="trade") == "trade"


def test_a_block_of_the_lead_in_leads_back_to_the_pick() -> None:
    assert leadin.then_after(["peeks", DAY, 65], 65, 13) == ["peeks", DAY]
    assert leadin.then_after(["peeks", DAY, 65], 13, 13) == ["peeks", DAY, 65]  # its last: the drill's part
    assert leadin.then_after(None, 65, 13) is None


def test_trade_is_one_session_on_its_one_map(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lead = (DRILLS["trade"], 65, None, ["peeks", None, 65])
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")
    monkeypatch.setattr(P, "DATA", tmp_path)
    monkeypatch.setattr(P, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(P, "SAMPLES", tmp_path / "samples.jsonl")
    with mock.patch.object(P.leadin, "pick", return_value=lead), \
            mock.patch.object(P, "_target", return_value=dict.fromkeys(("map", "id", "mode", "modes", "exec", "cmd"))), \
            mock.patch.object(blocks, "maps", return_value=["de_dust2"]), \
            mock.patch.object(P, "_launch", return_value="steam"), mock.patch.object(P.recording, "start"), \
            mock.patch.object(P.history, "resume", return_value={}), \
            mock.patch.object(P.refill, "more", return_value=False):
        P.start("peeks")
    a = json.loads((tmp_path / "active.json").read_text())
    assert (a["minutes"], a["block"], a["then"]) == (65, None, ["peeks", None, 65])


def test_a_session_already_running_keeps_its_minutes() -> None:
    a = {"drill": "smokes", "minutes": 25, "started": 0.0, "date": date.today().isoformat()}
    with mock.patch.object(P, "_samples", return_value=[]), mock.patch.object(P, "_input_logs", return_value=[]):
        assert P.evidence(a, now=60.0)["need_min"] == 25
