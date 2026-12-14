# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
from __future__ import annotations

from cs2_guard._constants import (
    FOCUS_GRACE_S,
    IDLE_GRACE_S,
    LAUNCH_GRACE_S,
    MATCH_LAUNCH_GRACE_S,
    NO_CS2_GRACE_S,
    OFF_MAP_GRACE_S,
    SCORE_GRACE_S,
)
from cs2_guard._play import Back, Watch, judge


def live(*, cs2=True, on_map=False, active=0, stage="run", drill="strafe") -> dict:
    return {"drill": drill, "stage": stage,
            "evidence": {"cs2": cs2, "on_map": on_map, "active_min": active}}


def test_no_session_is_done() -> None:
    w = Watch(pressed=0)
    assert judge(w, None, 1, focused=True) is Back.DONE


def test_loading_is_allowed_until_the_launch_grace() -> None:
    w = Watch(pressed=0)
    assert judge(w, live(cs2=False), LAUNCH_GRACE_S - 1, focused=None) is Back.PLAY
    assert judge(w, live(cs2=False), LAUNCH_GRACE_S + 1, focused=None) is Back.RELOCK
    assert w.why == "the map was not reached"


def test_a_match_may_queue_longer() -> None:
    w = Watch(pressed=0)
    assert judge(w, live(drill="match"), LAUNCH_GRACE_S + 1, focused=True) is Back.PLAY
    assert judge(w, live(drill="match"), MATCH_LAUNCH_GRACE_S + 1, focused=True) is Back.RELOCK


def test_playing_keeps_it_open() -> None:
    w = Watch(pressed=0)
    t = 30.0
    for minute in range(30):
        assert judge(w, live(on_map=True, active=minute), t, focused=True) is Back.PLAY
        t += 60


def test_idle_on_the_map_relocks() -> None:
    w = Watch(pressed=0)
    judge(w, live(on_map=True, active=3), 10, focused=True)
    assert judge(w, live(on_map=True, active=3), 10 + IDLE_GRACE_S - 1, focused=True) is Back.PLAY
    assert judge(w, live(on_map=True, active=3), 11 + IDLE_GRACE_S, focused=True) is Back.RELOCK


def test_alt_tab_relocks() -> None:
    w = Watch(pressed=0)
    judge(w, live(on_map=True, active=1), 10, focused=True)
    assert judge(w, live(on_map=True, active=2), 60, focused=False) is Back.PLAY
    assert judge(w, live(on_map=True, active=3), 11 + FOCUS_GRACE_S, focused=False) is Back.RELOCK
    assert w.why == "CS2 not in front"


def test_unknown_focus_is_not_held_against_him() -> None:
    w = Watch(pressed=0)
    for i in range(10):
        assert judge(w, live(on_map=True, active=i), 10 + i * 60, focused=None) is Back.PLAY


def test_cs2_closed_relocks_after_its_grace() -> None:
    w = Watch(pressed=0)
    judge(w, live(on_map=True, active=1), 10, focused=True)
    assert judge(w, live(cs2=False), 20 + NO_CS2_GRACE_S - 15, focused=None) is Back.PLAY
    assert judge(w, live(cs2=False), 20 + NO_CS2_GRACE_S, focused=None) is Back.RELOCK


def test_leaving_the_map_relocks() -> None:
    w = Watch(pressed=0)
    judge(w, live(on_map=True, active=1), 10, focused=True)
    assert judge(w, live(on_map=False), 11 + OFF_MAP_GRACE_S, focused=True) is Back.RELOCK


def test_the_typed_result_gets_its_grace() -> None:
    w = Watch(pressed=0)
    assert judge(w, live(stage="score"), 100, focused=False) is Back.PLAY
    assert judge(w, live(stage="score"), 101 + SCORE_GRACE_S, focused=False) is Back.RELOCK


def test_the_next_drill_starts_with_fresh_graces() -> None:
    w = Watch(pressed=0)
    judge(w, live(on_map=True, active=10), 600, focused=True)
    t = 600 + IDLE_GRACE_S + 10  # the coach switched maps; the new session counts from 0
    assert judge(w, live(on_map=False, drill="spray"), t, focused=True) is Back.PLAY
    assert judge(w, live(on_map=True, active=0, drill="spray"), t + 30, focused=True) is Back.PLAY
    assert judge(w, live(on_map=True, active=1, drill="spray"), t + 90, focused=True) is Back.PLAY


def test_cs2_restarting_before_the_map_is_covered_by_the_launch_grace() -> None:
    w = Watch(pressed=0)
    judge(w, live(), 5, focused=None)
    assert judge(w, live(cs2=False), 5 + NO_CS2_GRACE_S + 30, focused=None) is Back.PLAY
    assert judge(w, live(cs2=False), LAUNCH_GRACE_S + 1, focused=None) is Back.RELOCK
