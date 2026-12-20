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
    assert {x["preview"] for x in got} == {"jumpthrows"}   # not unlocked yet: the HUD says so (Preview.cs)
    got = nadenospare.ahead(STAND + JUMP + CROUCH, THROWN, pick)
    assert [x["label"] for x in got] == ["L20"] and got[0]["preview"] == "crouch throws"   # crouch first, the next technique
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
    assert "why" not in got["plan"] and got["previews"] == [] and got["more_maps"] is False and got["plan"]["previews"] == 0
    nxt, none = body(tmp_path, STAND, more_maps=True), body(tmp_path, STAND)
    assert nxt["spares"] == [] and nxt["spares_why"] == nxt["plan"]["why"] == "next_map" and nxt["plan"]["spares"] == 0
    assert none["spares_why"] == none["plan"]["why"] == none["plan"]["spares_why"] == "no_spares" and nxt["more_maps"]
    assert none["plan"]["left"] == {"book": 4, "thrown": 4, "in_session": 4, "never_thrown": 0, "held_back": 0}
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


def test_previews_wait_behind_the_spares(tmp_path: Path) -> None:
    """Spares of the unlocked technique first; the next technique's wait as previews for dead laps."""
    book = [lineup(i) for i in range(20)] + CROUCH + [lineup(40 + i, how="jumpthrow") for i in range(3)]
    got = body(tmp_path, book)
    assert [x["label"] for x in got["spares"]][:2] == ["L7", "L8"] and not got["spares"][0].get("preview")
    assert [x["label"] for x in got["previews"]] == ["L20"] and got["previews"][0]["preview"] == "crouch throws"
    assert [x["label"] for x in got["spares"]] == ["L7", "L8", "L9", "L10"]   # L11 on is left over: not a preview
    assert got["plan"]["previews"] == 1 and "spares_why" not in got


def test_what_is_left_of_the_book() -> None:
    held = lineup(30, move="crouching") | {"label": "L30"}
    ss = STAND + CROUCH + [held]
    with mock.patch.object(nadespare, "spares", lambda *a, **k: [CROUCH[0]]):   # the other is held back
        got = nadenospare.left(ss, THROWN, [STAND[0]])
    assert got == {"book": 6, "thrown": 4, "in_session": 1, "never_thrown": 2, "held_back": 1}


def test_dead_laps_row() -> None:
    lap, ok = {"event": "lap"}, {"label": "A", "landed": True, "retest": True, "view": "blind"}
    dead = {"event": "spares", "n": 0, "why": "dead_laps", "laps": 2}
    assert nadenospare.dead_ok([lap, ok])   # no dead_laps row
    assert nadenospare.dead_ok([ok, lap, ok, lap, ok, ok, dead])   # the last 2 laps landed as retests
    assert not nadenospare.dead_ok([lap, ok, dead])   # one lap only
    assert not nadenospare.dead_ok([lap, ok, lap, ok | {"landed": False}, dead])
    assert not nadenospare.dead_ok([lap, ok, lap, ok | {"retest": False}, dead])   # a counted rep
    assert not nadenospare.dead_ok([lap, ok, lap, ok | {"view": "call"}, dead])   # a call
    assert not nadenospare.dead_ok([lap, dead | {"laps": 0}])
    assert nadenospare.checks([ok, lap, ok, dead | {"laps": 1}])[1][1]
