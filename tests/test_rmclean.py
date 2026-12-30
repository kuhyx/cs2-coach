"""coach.rmclean: two clean sprays on one setting put the button to shoot on the app's one line."""
from __future__ import annotations

import pytest
from test_rmladder import SPRAY, row

from coach import rmclean as C
from coach import rmladder as R
from coach import rmnow as N
from coach import rmstall as S

PLAN = {"drills": [SPRAY]}
M4S = {"m4a1": 60, "m4a1_silencer": 60}  # both through: the AK's rungs are the ones to do
SHOT = {"t": 0.0, "of": 0}  # coach.rmladder.board: a short click the map did not log, a button of its board


def spray(bt: int | None, hit: int = 30, gun: str | None = "ak47", **more: object) -> dict:
    return row(gun, bt, hit, 30) | {"hold_s": 3.0} | more


def said(rs: list[dict], ak: int = 12) -> str:
    """The app's line after these rows, the AK starting with ak rungs cleared."""
    return N.live({"drill": "spray", "evidence": {"log": R.walk(rs, M4S | {"ak47": ak})}}, PLAN)["rung"]


@pytest.mark.parametrize(("ak", "want"), [
    (12, "Clean: shoot impacts off."), (13, "Clean: shoot dot 2."), (14, "Clean: shoot dot 1."),
    (15, "Clean: shoot mode 2."), (16, "Clean: shoot mode 1."), (17, "Clean: set 75%."),
])
def test_two_clean_sprays_name_the_button_to_the_next_rung(ak: int, want: str) -> None:
    assert said([spray(50)], ak) == R.label(ak + 1).replace("AK-47", "AK").replace("% ", "%: ") + "."  # one: its rung
    assert said([spray(50)] * 2, ak) == want
    assert said([spray(50)] * 9, ak) == want


def test_every_button_is_in_the_line_of_the_rung_it_leads_to() -> None:
    for step, b in enumerate(C.BUTTON[1:], 1):
        assert b.removeprefix("shoot ") in R.STEPS[step]
        assert b.removeprefix("shoot ") not in R.STEPS[step - 1]


def test_misses_taps_on_the_target_and_unread_sprays_between_do_not_matter() -> None:
    between = [spray(50, 28), row("ak47", None, 3, 3) | {"off": 0}, spray(None), spray(50, gun=None)]
    assert said([spray(50), *between, spray(50, off=0), spray(50, 20)]) == "Clean: shoot impacts off."
    assert said([spray(50), *between]) == "AK 50%: mode 3, dot 3, impacts off."  # an unread one is no second


@pytest.mark.parametrize("shot", [[SHOT], [row("ak47", None, 0, 1)], [spray(50, 28, off=1)]])
def test_a_shot_at_the_board_brings_the_rung_line_back(shot: list[dict]) -> None:
    rs = [spray(50), spray(50)]
    assert said(rs + shot) == "AK 50%: mode 3, dot 3, impacts off."
    assert said(rs + shot + [spray(50)]) == "AK 50%: mode 3, dot 2."  # the clean one after it clears
    assert said(rs + shot + [spray(50)] * 2) == "Clean: shoot dot 2."


def test_a_click_the_counter_did_not_confirm_brings_it_back() -> None:
    """20 Dec 19:06:45: his click ended it, but SESS showed no shot at the board with the next spray."""
    wins, hs = [(0.0, 99.0)], [(1.0, 4.0), (5.0, 8.0), (10.0, 10.1), (12.0, 15.0)]
    rs = [spray(50, t=4.0, off=0), spray(50, t=8.0, off=0)]
    assert said(R.board(hs[:3], rs, wins)) == "AK 50%: mode 3, dot 3, impacts off."
    assert said(R.board(hs, [*rs, spray(50, 28, t=15.0, off=0)], wins)) == "Clean: shoot impacts off."


def test_another_bullet_time_or_gun_starts_the_count_again() -> None:
    assert said([spray(25), spray(50), spray(25)]) == "AK 50%: mode 3, dot 3, impacts off."
    assert said([spray(50), spray(50, gun="m4a1"), spray(50)]) == "AK 50%: mode 3, dot 3, impacts off."
    other = [spray(50)] * 2 + [spray(50, gun="m4a1")] * 2
    assert said(other) == "AK 50%: mode 3, dot 3, impacts off."  # it names the gun


def test_only_ever_up_in_bullet_time() -> None:
    assert said([spray(25)] * 2) == "Clean: set 50%."
    assert said([spray(50, 28), spray(100), spray(100)]) == "AK 50%: mode 3, dot 3, impacts on."  # above the rung: no way down
    assert said([spray(50)] * 2, 0) == "AK 10%: mode 3, dot 3, impacts on."


def test_nothing_to_leave_on_a_first_step_not_cleared_or_a_finished_ladder() -> None:
    assert C.leave([spray(50)] * 2, "ak47", {"ak47": 12}) is None
    full = dict.fromkeys(("ak47", "m4a1", "m4a1_silencer"), R.PER)
    w = R.walk([spray(100)] * 3, full)
    assert (w["leave"], C.line(w), C.line({})) == (None, None, None)
    assert N.live({"drill": "spray", "evidence": {"log": w}}, PLAN)["rung"] == "Cleared."


def test_stuck_comes_first_and_two_clean_ones_where_it_sent_him_lead_back() -> None:
    rs = [spray(50)] * 2 + [spray(50, 28)] * S.STALL
    assert R.walk(rs, M4S | {"ak47": 12})["leave"] == "shoot impacts off"
    assert said(rs) == "Stuck: 25%"
    assert said([*rs, spray(25)]) == "AK 50%: mode 3, dot 3, impacts off."
    assert said([*rs, spray(25), spray(25)]) == "Clean: set 50%."
