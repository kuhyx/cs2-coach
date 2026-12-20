"""No spare lineups: the next technique's, else the next map, else end once all landed at call
(coach.nadenospare, NadeDrill NoSpare.cs, review 1797758181)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import nadefresh, nadenospare, nadeplan, nadespare, serverdrills
from tests.test_nadespare import lineup

STAND = [lineup(i) for i in range(4)]
JUMP = [lineup(10 + i, how="jumpthrow") for i in range(3)]   # technique 2: no crouch lineup on the map
CROUCH = [lineup(20, move="crouching")]
THROWN = [{"label": x["label"], "t": 1.0, "landed": True} for x in STAND]   # all under way, at "learn"


def test_the_next_technique_with_lineups() -> None:
    pick = nadeplan.plan(STAND + JUMP, THROWN)
    assert nadespare.spares(STAND + JUMP, THROWN, pick) == []   # jumpthrows are locked
    got = nadenospare.ahead(STAND + JUMP, THROWN, pick)
    assert [x["label"] for x in got] == ["L10", "L11", "L12"] and all(x["plan"] == "spare" for x in got)
    got = nadenospare.ahead(STAND + JUMP + CROUCH, THROWN, pick)
    assert [x["label"] for x in got] == ["L20"]   # crouch first, the next technique
    assert nadenospare.ahead(STAND, THROWN, pick) == []


def test_why() -> None:
    assert nadenospare.why([{}], True) is None
    assert nadenospare.why([], True) == nadenospare.NEXT_MAP == "next_map"
    assert nadenospare.why([], False) == nadenospare.NONE == "no_spares"


def body(tmp_path: Path, book: list[dict], **k: object) -> dict:
    (tmp_path / "nades_de_dust2.json").write_text(json.dumps(book))
    with mock.patch.object(nadeplan, "past_rows", lambda mp: THROWN), \
            mock.patch.object(nadefresh, "stale", lambda mp, f=None: False):
        return nadefresh.of("flashes")("de_dust2", folder=tmp_path, **k)


def test_session_says_why(tmp_path: Path) -> None:
    got = body(tmp_path, STAND + JUMP)
    assert [x["label"] for x in got["spares"]] == ["L10", "L11", "L12"] and "spares_why" not in got
    assert "why" not in got["plan"]
    nxt, none = body(tmp_path, STAND, more_maps=True), body(tmp_path, STAND)
    assert nxt["spares"] == [] and nxt["spares_why"] == nxt["plan"]["why"] == "next_map" and nxt["plan"]["spares"] == 0
    assert none["spares_why"] == none["plan"]["why"] == "no_spares"
    staged = nadefresh.session("de_dust2", folder=tmp_path, every=True, fill_laps=1)
    assert staged["spares_why"] == "no_spares"   # the self-test runs NoSpare.cs's check


def test_lineup_drills_go_on_to_the_next_map() -> None:
    assert all(serverdrills.DRILLS[k].refill for k in ("flashes", "smokes", "mollies"))


def test_checks() -> None:
    call = {"label": "A", "stage": "call", "landed": True}
    end = {"event": "spares", "n": 0, "why": "no_spares"}
    assert nadenospare.checks([{"label": "A", "stage": "aim", "landed": True}])[0][1]
    assert nadenospare.checks([call, end])[0][1]
    assert not nadenospare.checks([call | {"shown": True}, end])[0][1]
    assert not nadenospare.checks([call, {"label": "B", "landed": False}, end])[0][1]
