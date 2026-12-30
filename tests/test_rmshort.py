"""coach.rmshort: a magazine that keeps failing is shortened to 24 bullets, then 26, then whole again."""
from __future__ import annotations

import pytest
from test_rmladder import SPRAY, row

from coach import rmladder as R
from coach import rmnow as N
from coach import rmshort as S

PLAN = {"drills": [SPRAY]}
RUNG = "AK 50%: mode 3, dot 3, impacts on."


def spray(of: int = 30, hit: int | None = None, gun: str = "ak47", bt: int = 50, mag: int = 30) -> dict:
    """A spray of the ladder's gun at its bullet time; clean only if whole, as coach.rmladder.rows."""
    hit = of if hit is None else hit
    return row(gun, bt, hit, of) | {"hold_s": 6.0, "clean": hit >= of >= mag}


def walk(rs: list[dict], ak: int = 12, m4: int = 18, m4s: int = 18) -> dict:   # M4s through 50%: the AK is due
    return R.walk(rs, {"ak47": ak, "m4a1": m4, "m4a1_silencer": m4s})


def said(rs: list[dict], ak: int = 12) -> str:
    return N.live({"drill": "spray", "evidence": {"log": walk(rs, ak)}}, PLAN)["rung"]


def fail(n: int = 10) -> list[dict]:
    return [spray(hit=28) for _ in range(n)]


def test_ten_full_magazines_with_fewer_than_five_clean_ask_for_24() -> None:
    assert said(fail(9)) == RUNG
    assert said(fail()) == "24 bullets."
    four = [spray()] * 4 + fail(6)  # the first clean one clears the rung: the next has the same bullet time
    assert said(four).startswith("24 bullets")
    five = [spray()] * 5 + fail(5)
    assert walk(five)["ask"] is None
    assert walk([*five, spray(hit=28)])["ask"] == 24  # the last ten: one clean one has dropped out


def test_three_clean_in_a_row_go_to_26_and_three_more_bring_the_rung_back() -> None:
    ok24, ok26 = spray(24), spray(26)
    miss = spray(24, 23)
    other = [spray(28), spray(), spray(24, gun="m4a1"), spray(24, bt=100), spray()]  # none says a thing
    assert walk([*fail(), ok24, ok24, miss, ok24, ok24])["ask"] == 24
    assert walk([*fail(), ok24, *other, ok24, ok24])["ask"] == 26
    up = [*fail(), ok24, ok24, ok24]
    assert said([*up, ok26, ok26]) == "26 bullets."
    assert walk([*up, ok24, ok24, ok24])["ask"] == 26
    done = [dict(x) for x in [*up, ok26, spray(26, 27), ok26]]  # the map counts a hit too many now and then
    assert said(done) == RUNG
    assert walk([*done, *fail(9)])["ask"] is None  # ten new magazines before it asks again
    assert walk([*done, *fail(10)])["ask"] == 24


def test_asked_sprays_are_on_the_ladder_and_clear_nothing() -> None:
    rs = [*fail(), spray(24), spray(24, 20)]
    w = walk(rs)
    assert (w["cleared"], w["ask"]) == (0, 24)
    assert [bool(x.get("asked")) for x in rs] == [False] * 10 + [True] * 2
    assert all(x["ladder"] for x in rs)


def test_a_missed_shorter_one_adds_nothing_to_stuck_and_a_clean_one_ends_it() -> None:
    some = [*fail(), *[spray(24, 20)] * 20]  # only full magazines count (coach.rmstall)
    assert (walk(some)["stuck"], said(some)) == (None, "24 bullets.")
    none = fail(15)
    assert (walk(none)["stuck"]["bt"], said(none)) == (25, "Stuck: 25%")
    back = [*none, spray(24)]
    assert (walk(back)["stuck"], said(back)) == (None, "24 bullets.")


@pytest.mark.parametrize("change", [{"gun": "m4a1"}, {"bt": 75}])
def test_only_full_magazines_of_the_ladders_gun_and_bullet_time_count(change: dict) -> None:
    assert walk([*fail(9), spray(hit=28, **change), spray(29, 20)])["ask"] is None


def test_the_next_bullet_time_starts_over_and_another_gun_gets_the_rungs_line() -> None:
    assert walk([*fail(), spray()], ak=17)["ask"] is None  # that clear was the last rung at 50 %
    assert walk([*fail(), spray(24, gun="m4a1")])["ask"] is None
    assert walk([*fail(), spray(24, gun="m4a1"), spray(24)])["ask"] == 24
    assert walk([*fail(), spray(24, bt=25)])["ask"] is None  # nor with another bullet time than the rung's


def test_the_m4a1_s_holds_twenty_so_its_lengths_are_14_and_16() -> None:
    quiet = {"gun": "m4a1_silencer", "mag": 20}
    rs = [spray(20, 18, **quiet) for _ in range(10)]
    assert walk(rs, ak=60, m4=60, m4s=12)["ask"] == 14
    assert walk(rs + [spray(14, **quiet)] * 3, ak=60, m4=60, m4s=12)["ask"] == 16


def test_no_line_before_the_first_spray_or_with_the_ladder_done() -> None:
    assert S.line({}) is None
    assert walk([])["ask"] is None
    assert walk(fail(), ak=60, m4=60, m4s=60)["ask"] is None
