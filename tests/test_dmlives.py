"""coach.dmlives (review 1798640852): every life logged, and the kills, deaths, headshot % and median
life of each half of a map."""
from __future__ import annotations

from coach import dmlives, dmmaps

A = {"drill": "dm", "mode": "deathmatch"}


def s(t: float, kills: int, hs: int, deaths: int, me: bool = True) -> dict:
    out = {"t": t, "map": "de_dust2", "mode": "deathmatch", "phase": "live", "me": me}
    return out | ({"kills": kills, "rhs": hs, "deaths": deaths, "hp": 100} if me else {})


# Deaths at 40 (the killer cam, respawn 45), 100 (no death screen) and 130 (while away).
SS = [s(0, 0, 0, 0), s(20, 2, 1, 0), s(40, 0, 0, 0, me=False), s(45, 2, 1, 1), s(100, 3, 1, 2),
      s(130, 3, 1, 3), s(170, 4, 2, 3)]
DEAD = [(40.0, 45.0)]
WINS = [(0.0, 120.0), (140.0, 200.0)]


def test_lives_run_from_a_respawn_to_his_death() -> None:
    w = dmlives.walk(A, SS, DEAD, WINS)
    assert w.lives == [(0.0, 40.0, True), (45.0, 100.0, True), (100.0, 200.0, False)]  # 130: outside
    assert w.kills == [(20, 2, 1), (100, 1, 0), (170, 1, 1)]
    shots = [(10.0, "counter"), (50.0, "moving"), (60.0, "moving"), (150.0, "still")]
    # start, played seconds, kills, headshot kills, counter, release, still, moving; a kill in the
    # post of his death (100) is the ended life's
    assert dmlives.entries(w, shots) == [[0, 40, 2, 1, 1, 0, 0, 0], [45, 55, 1, 0, 0, 0, 0, 2],
                                         [100, 80, 1, 1, 0, 0, 1, 0]]


def test_a_map_begun_dead_and_ended_dead() -> None:
    ss = [s(10, 0, 0, 0), s(50, 0, 0, 1)]
    w = dmlives.walk(A, ss, [(0.0, 10.0), (50.0, 60.0)], [(0.0, 60.0)])
    assert w.lives == [(10.0, 50.0, True)]  # no life of no length after the last death
    assert dmlives.entries(dmlives.Walk([], [], [(0.0, 1.0)]), []) == []


def test_a_half_counts_its_kills_deaths_and_median_life() -> None:
    w = dmlives.walk(A, SS, DEAD, WINS)
    one, two = dmmaps.halves([(10.0, "counter"), (150.0, "moving")], w)  # 180 s played: cut at 90
    assert (one["s"], one["kills"], one["deaths"], one["hs_pct"], one["life_s"]) == (90, 2, 1, 50, 40.0)
    assert (two["s"], two["kills"], two["deaths"], two["hs_pct"], two["life_s"]) == (90, 2, 1, 50, 55.0)
    assert dmlives.text([one, two]) == (
        "(1:30 + 1:30): kills 2 then 2, deaths 1 then 1, headshots 50 % then 50 %, median life "
        "40 s then 55 s, counter-strafed 100 % then 0 %, moving 0 % then 100 %")
    none = dmlives.numbers(w, 190.0, float("inf"))
    assert (none["kills"], none["deaths"], none["hs_pct"], none["life_s"]) == (0, 0, None, None)
