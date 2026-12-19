# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
from __future__ import annotations

from cs2_guard._constants import NO_CS2_GRACE_S
from cs2_guard._play import Back, Watch
from cs2_guard._strip import _LOST, _State, content, step, visible


def state() -> _State:
    return _State(Watch(pressed=0, drill="strafe"), {"strafe": "Counter-strafe taps"})


def on_map(**ev: object) -> dict:
    return {"drill": "strafe", "stage": "run", "evidence": {"cs2": True, "on_map": True, **ev}}


def test_hidden_over_the_game_shown_off_it() -> None:
    s = state()
    s.answers.put((on_map(active_min=1), True))
    assert step(s, 10) is Back.PLAY and not visible(s)
    s.answers.put((on_map(active_min=1), False))
    step(s, 20)
    assert visible(s) and "not in front" in content(s, 5, 40).lines[1]


def test_a_hint_keeps_it_up_over_the_game() -> None:
    s = state()
    s.answers.put((on_map() | {"hint": "Spray past 5 bullets: tap or burst"}, True))
    step(s, 10)
    assert visible(s) and content(s, 5, 40).lines[1] == "Spray past 5 bullets: tap or burst"


def test_content_names_the_drill_and_the_day() -> None:
    s = state()
    s.answers.put(({"drill": "strafe", "stage": "run", "evidence": {"active_min": 3, "need_min": 8}}, None))
    step(s, 1)
    text = content(s, 12, 40)
    assert text.title == "CS2 · Counter-strafe taps"
    assert text.lines[0] == "12/40 min today" and text.lines[2] == "active 3/8 min"


def test_a_silent_coach_relocks_after_the_grace() -> None:
    s = state()
    s.answers.put((_LOST, None))
    assert step(s, 1) is Back.PLAY
    s.answers.put((_LOST, None))
    assert step(s, 2 + NO_CS2_GRACE_S) is Back.RELOCK


def test_a_block_of_a_long_day_says_which() -> None:
    s = state()
    live = {"drill": "strafe", "stage": "run", "block": [1, 4], "evidence": {"active_min": 3, "need_min": 20}}
    s.answers.put((live, None))
    step(s, 1)
    assert content(s, 12, 80).lines[2] == "block 1/4 · active 3/20 min"


def test_content_says_the_games_owed_when_only_they_hold_the_lock() -> None:
    s = state()
    assert content(s, 24, 130, (0, 30)).lines[0] == "Games 0/30 min: play a ranked match"
