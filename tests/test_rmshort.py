"""coach.rmshort: each gun's spray length is kept, asked from the session's start and moved by 2."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_rmladder import SPRAY, row

from coach import rmgun as G
from coach import rmladder as R
from coach import rmnow as N
from coach import rmshort as S

PLAN = {"drills": [SPRAY]}
RUNG = "AK 50%: mode 3, dot 3, impacts on."


def spray(of: int = 30, hit: int | None = None, gun: str = "ak47", bt: int = 50, mag: int = 30) -> dict:
    """A spray of the ladder's gun at its bullet time; clean only if whole, as coach.rmladder.rows."""
    hit = of if hit is None else hit
    return row(gun, bt, hit, of) | {"hold_s": 6.0, "clean": hit >= of >= mag}


def ok(of: int, n: int = 3) -> list[dict]:
    return [spray(of) for _ in range(n)]


def miss(of: int = 30, n: int = 5) -> list[dict]:
    return [spray(of, of - 2) for _ in range(n)]


def walk(rs: list[dict], length: int | None = None, ak: int = 12, m4: int = 18, m4s: int = 18) -> dict:
    """M4s through 50%: the AK is due."""
    ptr = {"ak47": ak, "m4a1": m4, "m4a1_silencer": m4s}
    return R.walk(rs, ptr, length={"ak47": length} if length else None)


def said(rs: list[dict], length: int | None = None) -> str:
    return N.live({"drill": "spray", "evidence": {"log": walk(rs, length) | {"real": {"open": False}}}}, PLAN)["rung"]  # opening past


def test_five_missed_in_a_row_take_two_bullets_off() -> None:
    assert said(miss(n=4)) == RUNG
    assert said(miss()) == "AK 50%: 28 bullets."
    assert walk([*miss(n=4), spray(), *miss(n=4)])["ask"] is None  # not in a row
    assert walk([*miss(), *miss(28)])["ask"] == 26
    assert walk([*miss(), *miss(20)])["ask"] == 28  # another length says nothing
    assert walk(miss(6), length=6)["ask"] == 6      # never a button's worth of bullets


def test_three_clean_in_a_row_add_two_up_to_the_magazine() -> None:
    other = [spray(10), spray(29), spray(24, gun="m4a1"), spray(24, bt=100)]  # none says a thing
    assert walk([*ok(24, 2), spray(24, 23), *ok(24, 2)], 24)["ask"] == 24
    assert walk([spray(24), *other, *ok(24, 2)], 24)["ask"] == 26
    assert said([*ok(26), *ok(28)], 26) == RUNG
    assert walk([*ok(28), *ok(14)], 28)["length"] == {"ak47": 30}  # the whole one is proven: nothing shortens it
    assert walk([*ok(28), *miss()], 28)["ask"] == 28               # only five misses do
    assert walk([spray(28), spray(28), spray(28, 29)], 28)["length"] == {"ak47": 30}  # the map counts a hit too many


def test_his_own_clean_run_sets_the_length_if_longer_or_none_is_kept() -> None:
    assert walk(ok(14))["ask"] == 14
    assert walk([*ok(14), *ok(14)])["ask"] == 16
    assert walk([*ok(20), *ok(14)])["ask"] == 20
    assert walk(ok(22), 16)["ask"] == 22
    assert walk(ok(8), 16)["ask"] == 16
    assert walk(ok(5))["ask"] is None


def test_asked_sprays_are_on_the_ladder_and_clear_nothing() -> None:
    rs = [spray(24), spray(24, 20), spray(22)]
    w = walk(rs, 24)
    assert (w["cleared"], w["ask"]) == (0, 24)
    assert [bool(x.get("asked")) for x in rs] == [True, True, False]
    assert w["length_from"] == {"ak47": 24}


def test_a_missed_shorter_one_adds_nothing_to_stuck_and_a_clean_one_ends_it() -> None:
    some = [*miss(n=4), *miss(24, 20)]  # only full magazines count (coach.rmstall)
    assert walk(some)["stuck"] is None
    none = miss(n=15)
    assert (walk(none)["stuck"]["bt"], said(none)) == (25, "Stuck: 25%")
    assert walk([*none, spray(26)])["stuck"] is None


@pytest.mark.parametrize("change", [{"gun": "m4a1"}, {"bt": 75}])
def test_only_the_ladders_gun_and_bullet_time_count(change: dict) -> None:
    assert walk([*miss(n=4), spray(hit=28, **change)])["length"] == {}


def test_another_gun_or_bullet_time_in_hand_gets_the_rungs_line() -> None:
    w = walk([spray(24, gun="m4a1")], 24)
    assert (w["ask"], w["length"]) == (None, {"ak47": 24})
    assert walk([spray(24, bt=25)], 24)["ask"] is None


def test_a_new_rung_starts_at_the_full_magazine() -> None:
    w = walk([spray()], 24)  # a clean full one clears the rung
    assert (w["cleared"], w["ask"], w["length"]) == (1, None, {})
    assert walk([spray(), *miss()], 24)["ask"] == 28


def test_the_m4a1_s_holds_twenty() -> None:
    quiet = {"gun": "m4a1_silencer", "mag": 20}
    rs = [spray(20, 18, **quiet) for _ in range(5)]
    assert walk(rs, ak=60, m4=60, m4s=12)["ask"] == 18
    assert walk(rs + [spray(18, **quiet) for _ in range(3)], ak=60, m4=60, m4s=12)["ask"] is None


def test_no_length_with_the_ladder_done() -> None:
    assert S.line({}) is None
    assert walk(miss(), ak=60, m4=60, m4s=60)["ask"] is None


def test_the_length_is_saved_and_opens_the_next_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(G, "PTR", tmp_path / "spray_ladder.json")
    assert G.lengths() == {}
    G.save(SPRAY, {"log": walk(ok(20))})
    assert json.loads(G.PTR.read_text())["weapon_ak47"]["length"] == 20
    assert "length" not in json.loads(G.PTR.read_text())["weapon_m4a1"]
    assert G.lengths() == {"ak47": 20}
    assert N.live({"drill": "spray"}, PLAN)["rung"] == "3 sprays at 100%."  # coach.rmreal comes first
    assert G.how({"drills": [dict(SPRAY)]})["drills"][0]["how"] == "AK 50%: 20 bullets."
