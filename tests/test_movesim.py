"""coach.movesim: his ground speed replayed from his keys."""
from __future__ import annotations

from coach.movesim import MOVING, TOP, Speed


def run(events, at):
    s = Speed()
    for e in events:
        s.feed(*e)
    return s.speed(at)


def test_a_held_key_builds_speed_to_the_top_in_a_quarter_second() -> None:
    assert run([(0, "k+", "w")], 0) == 0
    assert 20 < run([(0, "k+", "w")], 60) < MOVING < run([(0, "k+", "w")], 250) < TOP
    assert abs(run([(0, "k+", "d")], 2000) - TOP) < 1


def test_diagonal_and_opposite_keys() -> None:
    assert abs(run([(0, "k+", "w"), (0, "k+", "d")], 2000) - TOP) < 1
    assert run([(0, "k+", "w"), (0, "k+", "s")], 2000) == 0


def test_friction_stops_him_and_a_counter_strafe_faster() -> None:
    held = [(0, "k+", "a"), (1000, "k-", "a")]
    assert run(held, 1100) > MOVING > run(held, 1300) > 0
    assert run(held, 3000) == 0
    assert run(held + [(1000, "k+", "d")], 1100) < run(held, 1100)


def test_shift_ctrl_and_the_air() -> None:
    assert abs(run([(0, "k+", "Shift_L"), (0, "k+", "w")], 3000) - 0.52 * TOP) < 1
    assert 20 < run([(0, "k+", "Control_L"), (0, "k+", "w")], 2400) < MOVING  # crouched: slow, friction takes most of it
    in_air = run([(0, "k+", "space"), (10, "k+", "w")], 600)
    assert in_air <= 31  # a key in the air only reaches 30 u/s
    assert run([(0, "k+", "w"), (1000, "k+", "space"), (1010, "k-", "w")], 1400) > 200  # no friction in the air


def test_a_faster_gun_and_a_dead_player() -> None:
    def top(gun_top, stop):
        s = Speed()
        s.top = gun_top
        s.feed(0, "k+", "w")
        if stop:
            s.speed(500)
            s.dead = True
        return s.speed(1500)
    assert abs(top(250.0, False) - 250) < 1 and abs(top(TOP, False) - TOP) < 1
    assert top(TOP, True) < 5  # dead after half a second: keys held, no speed
