"""The peeks e2e's two checks that failed on a right drill (ship of 1797770120-1, 2026-12-22)."""
from pathlib import Path

from coach import peektest

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "PeekReplay"


def _ok(n: int, dist: float, prev: float | None) -> bool:
    row = {"result": "spray_miss", "won": False, "counted": False, "my_hits": 0, "shots": n,
           "killer_bullets": n, "dist": dist, "dist_prev": prev}
    return dict(peektest.sprays([row]))[peektest.SPRAYED]


def test_a_spray_ends_at_its_distance_s_count() -> None:
    assert _ok(5, 950, 950) and _ok(8, 700, 700)
    assert not _ok(5, 700, 700) and not _ok(4, 950, 950) and not _ok(9, 950, 700)


def test_one_that_crossed_900_u_ends_on_the_first_bullet_past_it() -> None:
    assert _ok(6, 942, 890)  # the failed run's row: 6 bullets at 942 u
    assert not _ok(6, 942, 930) and not _ok(6, 942, None)  # it should have ended a bullet before


def test_only_the_staged_burst_rep_ends_its_case() -> None:
    assert "_testBursted |= _testBurst;" in (PLUGIN / "PeekReplay.Burst.cs").read_text()
