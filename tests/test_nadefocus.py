"""The smokes stay on one map until it is mastered (coach.nadefocus, review 1798458821)."""
from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from unittest import mock

import pytest

from coach import drillplan, launch, nadedrill, nadefocus, nadefresh, nadeplan, refill, serverdrills

MAPS = ["de_mirage", "de_dust2", "de_inferno"]


def lineup(i: int, **k: object) -> dict:
    return {"label": f"L{i}", "nade": "smokegrenade", "source": "book", "side": "CT", "land": [i * 1000.0, 0.0, 0.0],
            "radius": 90, "how": "throw", "move": "standing", "pos": [0.0, 0.0, 0.0], "ang": [0.0, 0.0]} | k


def learnt(label: str, calls: int = 2) -> list[dict]:
    """Its rows: 2 learn lands, 2 aims, `calls` calls landed on the first throw."""
    stages = ["learn"] * 2 + ["aim"] * 2 + ["call"] * calls
    return [{"label": label, "stage": st, "landed": True, "first": st != "learn", "t": float(t)} for t, st in enumerate(stages)]


BOOK = [lineup(i) for i in range(4)] + [lineup(9, nade="flashbang")]
OFF = [{"label": "L3", "stage": "aim", "landed": False, "first": True, "t": 9.0, "why": "", "dist": 150.0, "land": [3150.0, 0.0, 0.0]}] * 2


def test_the_line_counts_the_lineups_begun() -> None:
    rows = learnt("L0") + learnt("L1", calls=1)
    assert nadefocus.tally(BOOK, rows) == (1, 2)   # L2 and L3 never thrown
    assert nadefocus.line("de_dust2", BOOK, rows) == "Dust2: 1 of 2 mastered"
    assert nadefocus.line("de_dust2", BOOK, []) == "Dust2: 0 of 0 mastered"


def test_a_suspect_target_does_not_hold_the_map_back() -> None:
    assert nadefocus.tally(BOOK, learnt("L0") + OFF) == (1, 1)


@pytest.fixture
def his(tmp_path: Path) -> Iterator[dict[str, list[dict]]]:
    """Spot files for MAPS and his rows per map (empty: nothing thrown there)."""
    for m in MAPS:
        (tmp_path / f"nades_{m}.json").write_text(json.dumps(BOOK))
    rows: dict[str, list[dict]] = {}
    sd = replace(serverdrills.DRILLS["smokes"], maps=lambda ms: [m for m in ms if (tmp_path / f"nades_{m}.json").exists()])
    with mock.patch.object(nadedrill, "spot_file", lambda mp, folder=None: tmp_path / f"nades_{mp}.json"), \
            mock.patch.object(nadeplan, "past_rows", lambda mp: rows.get(mp, [])), \
            mock.patch.dict(serverdrills.DRILLS, {"smokes": sd}):
        yield rows


def test_the_focus_moves_on_once_its_map_is_mastered(his: dict[str, list[dict]]) -> None:
    def now(focus: str = "de_dust2", maps: list[str] = MAPS) -> str | None:
        return nadefocus.now("smokes", focus, maps)
    assert now() == "de_dust2"   # nothing begun there: not mastered
    his["de_dust2"] = learnt("L0") + learnt("L1", calls=1)
    assert now() == "de_dust2"
    his["de_dust2"] = learnt("L0") + learnt("L1") + learnt("L9", calls=0)   # the flash is another drill's
    assert now() == "de_inferno"
    his["de_inferno"] = learnt("L0")
    assert now() == "de_mirage"   # round the list
    his["de_mirage"] = learnt("L2")
    assert now() is None
    his["de_mirage"] = []
    assert now("de_nuke") == "de_mirage"   # not one of its maps: from the first
    assert now(maps=["de_dust2"]) is None and now(maps=[]) is None


def test_no_spot_file_is_not_mastered(his: dict[str, list[dict]]) -> None:
    his["de_nuke"] = learnt("L0")
    assert not nadefocus.mastered("smokes", "de_nuke")
    assert nadefocus.mastered("nades", "de_dust2") is False   # every kind, nothing thrown


def test_of_a_drill_with_a_focus_only(his: dict[str, list[dict]]) -> None:
    drills = {d["id"]: d for d in drillplan.read()["drills"]}
    assert drills["smokes"]["launch"]["focus"] == "de_dust2"
    assert nadefocus.of(drills["smokes"]) == "de_dust2"
    assert nadefocus.of(drills["flashes"]) is None and nadefocus.of({"id": "dm"}) is None
    his["de_dust2"] = learnt("L0")
    assert nadefocus.of(drills["smokes"]) == "de_inferno"


def test_the_pick_is_the_focus_then_the_rotation(his: dict[str, list[dict]]) -> None:
    with mock.patch.object(launch, "_sessions_of", return_value=[{"map": "de_dust2"}] * 5):
        assert launch._pick(MAPS, "smokes", "map", "de_dust2") == "de_dust2"
        assert launch._pick(MAPS, "smokes", "map") == "de_mirage"
        his.update({m: learnt("L0") for m in MAPS})
        assert launch._pick(MAPS, "smokes", "map", "de_dust2") == "de_mirage"


def test_the_server_and_the_console_version_load_the_focus(his: dict[str, list[dict]]) -> None:
    d = next(d for d in drillplan.read()["drills"] if d["id"] == "smokes")
    with mock.patch.object(launch, "_sessions_of", return_value=[{"map": "de_dust2"}] * 5), \
            mock.patch.object(launch.peekserver, "usable", return_value=True), \
            mock.patch.object(launch.peekserver, "connect_cmd", return_value="connect x"), \
            mock.patch.object(launch.plugindeployed, "ok", return_value=True), \
            mock.patch.object(launch, "cfg_ready", return_value=True):
        on, off = launch.target(d), launch.target(d, server=False)
    assert (on["map"], on["server"]) == ("de_dust2", "smokes")
    assert off["map"] == "de_dust2" and off["cmd"].endswith("map de_dust2")


def test_minutes_left_and_the_next_block_stay_on_the_map(his: dict[str, list[dict]]) -> None:
    d = next(d for d in drillplan.read()["drills"] if d["id"] == "smokes")
    a = {"drill": "smokes", "date": "2026-12-28", "for": None, "server": "s1", "map": "de_dust2"}
    with mock.patch.object(refill.catchup, "minutes", return_value=40), \
            mock.patch.object(refill.history, "cleared_maps", return_value=["de_dust2"]):
        assert refill.again(a, {"log": {"complete": True}}, lambda _: d) == ["smokes", None, 40, []]
        assert refill.again(a | {"block": [1, 4]}, {"log": {}}, lambda _: d) == ["smokes", None, 40, []]
        assert not refill.more(d, "de_dust2", "2026-12-28")   # the plugin fills from this map, no "next_map" end
        his.update({m: learnt("L0") for m in MAPS})
        assert refill.again(a, {"log": {"complete": True}}, lambda _: d) == ["smokes", None, 40, ["de_dust2"]]
        assert refill.more(d, "de_dust2", "2026-12-28")
    with mock.patch.object(refill.catchup, "minutes", return_value=0):
        assert refill.again(a, {"log": {"complete": True}}, lambda _: d) is None


def test_a_session_and_its_review_have_the_line(his: dict[str, list[dict]], tmp_path: Path) -> None:
    his["de_dust2"] = learnt("L0") + learnt("L1", calls=1)
    with mock.patch.object(nadefresh, "stale", return_value=False):
        body = nadefresh.session("de_dust2", folder=tmp_path, only=("smokegrenade",))
        staged = nadefresh.session("de_dust2", folder=tmp_path, every=True, fill_laps=1)
    assert body["mastered"] == body["plan"]["mastered"] == "Dust2: 1 of 2 mastered"
    assert staged["mastered"] == nadefocus.STAGED


def test_checks() -> None:
    row = {"event": "mastered", "line": nadefocus.STAGED}
    assert nadefocus.checks([{"label": "A"}, row])[0][1]
    assert not nadefocus.checks([row, row])[0][1]   # said again after the reload
    assert not nadefocus.checks([{"label": "A"}])[0][1]
