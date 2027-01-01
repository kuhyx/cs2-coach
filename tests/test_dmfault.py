"""coach.dmfault: the strip names the dominant fault of his last 20 DM first shots, and changes it
only once another one leads by 3 (review 1797584299)."""
from __future__ import annotations

from unittest import mock

from coach import dmfault as F
from coach import dmhint, dmvideo
from coach.dmlast import HOW

LET_GO, TAPPED = HOW["release"], HOW["counter"]  # what an early click came after


def seq(*runs: tuple[str, int]) -> tuple[list[tuple[float, str]], dict[float, str]]:
    """First shots in time order from (label, count) runs; "ad"/"ws" are moving ones on that key."""
    shots, moved, t = [], {}, 0.0
    for label, n in runs:
        for _ in range(n):
            t += 1.0
            shots.append((t, "moving" if label in ("ad", "ws") else label))
            if label in ("ad", "ws"):
                moved[t] = label
    return shots, moved


def test_needs_twenty_first_shots() -> None:
    assert F.find(*seq(("release", 19))) is None
    assert F.find(*seq(("still", 20))) == {"fault": "release", "fault_n": 0}  # none: ties go to release


def test_the_largest_bad_class() -> None:
    assert F.find(*seq(("still", 6), ("release", 9), ("ad", 3), ("ws", 2))) == {"fault": "release", "fault_n": 9}
    assert F.find(*seq(("ws", 5), ("ad", 4), ("counter", 11))) == {"fault": "ws", "fault_n": 5}
    shots, _ = seq(("ad", 6), ("still", 14))
    assert F.find(shots) == {"fault": "ad", "fault_n": 6}  # a moving one's key unknown: A/D


def test_changes_only_on_a_lead_of_three() -> None:
    shots, moved = seq(("still", 10), ("release", 6), ("ad", 9))
    seen = [F.find(shots[:i], moved) for i in range(20, len(shots) + 1)]
    assert seen[0] == {"fault": "release", "fault_n": 6}  # release 6, ad 4
    assert seen[3] == {"fault": "release", "fault_n": 6}  # ad 7 leads by 1 only: no flicker
    assert seen[4] == {"fault": "release", "fault_n": 6}  # ad 8: by 2
    assert seen[5] == {"fault": "ad", "fault_n": 9}  # ad 9: by 3


def test_a_named_fault_too_few_to_show_gives_way_at_once() -> None:
    shots, moved = seq(("release", 3), ("still", 17), ("ws", 4))
    assert F.find(shots, moved) == {"fault": "ws", "fault_n": 4}  # release 3 was never on the strip


def test_cue() -> None:
    assert F.cue(None) is None
    assert F.cue({"fault": "release", "fault_n": 3}) is None  # 15 %: not over it
    assert F.cue({"fault": "release", "fault_n": 9}) == "Counter 9/20: A↔D"
    assert F.cue({"fault": "ad", "fault_n": 4}) == "Strafing 4/20"
    assert F.cue({"fault": "ws", "fault_n": 5}) == "Walking 5/20: S"
    assert F.cue({"moving_pct": 40.0}) is None  # a look from before the fault
    assert not F.shown({"fault": "other", "fault_n": 9})


def test_on_the_strip_it_replaces_lines() -> None:
    """On the map: the fault, else the map's target line; no session moving line nor "STOP" line."""
    recent = {"n": 20, "moving_pct": 25.0, "counter_pct": 5.0, "fault": "release", "fault_n": 7}
    rules = {"rule": "tap", "first_shots": 40, "moving_pct": 34.0, "moving_n": 14, "recent": recent,
             "maps": [{"moving_pct": 31.0, "first_shots": 12, "min": 3, "target": 25}]}
    a = {"drill": "dm", "started": 0.0}
    with mock.patch.object(dmvideo, "look", return_value=None):
        assert dmhint.hint(a, {"seen_map": True, "on_map": True, "rules": rules}, now=10.0) \
            == "Counter 7/20: A↔D"  # one sentence: the fault first
        assert dmhint.hint({"drill": "dm", "started": 1.0}, {"seen_map": True, "on_map": True, "rules": rules | {"recent": None}}, now=15.0) \
            == "Moving: 31 % (≤ 25 %)"  # no fault: the map's target
        assert dmhint.hint(a, {"seen_map": True, "rules": rules}, now=20.0) \
            == "Counter 7/20: A↔D"  # no map line


def test_early_clicks_are_cued_when_most_of_the_moving_ones_are() -> None:
    shots, moved = seq(("still", 12), ("ad", 8))
    ad = [u for u, c in shots if c == "moving"]
    most = F.find(shots, moved, {u: LET_GO for u in ad[:5]})
    assert most == {"fault": "ad", "fault_n": 8, "early": 5, "early_how": "release"}
    assert F.cue(most) == "Tap A↔D 5/20"
    half = F.find(shots, moved, {u: LET_GO for u in ad[:4]})
    assert half == {"fault": "ad", "fault_n": 8}  # a tie: held
    assert F.cue(half) == "Strafing 8/20"


def test_the_early_cue_says_what_to_do() -> None:
    def cued(key: str, taps: int, let_go: int) -> str | None:
        shots, moved = seq(("still", 14), (key, 6))
        return F.cue(F.find(shots, moved, dict(zip(moved, [TAPPED] * taps + [LET_GO] * let_go))))

    assert cued("ad", 1, 4) == "Tap A↔D 5/20"  # the count: every early one, however he stopped
    assert cued("ws", 1, 4) == "Tap S 5/20"  # walking, S is the key that stops him
    assert cued("ad", 4, 1) == cued("ws", 4, 1) == "Wait 5/20"
    assert cued("ad", 3, 3) == "Tap A↔D 6/20"  # a tie: letting go
    assert cued("ad", 1, 1) == "Strafing 6/20"  # most have a key held


def test_a_look_from_before_the_kinds_keeps_the_faults_own_words() -> None:
    old = {"n": 20, "moving_pct": 40.0, "fault": "ad", "fault_n": 8, "early": 5}  # data/dmwarn.json, an old session
    assert F.shown(old)
    assert F.cue(old) == "Strafing 8/20"


def by_shot(marks: str) -> list[dict]:
    """find() a shot at a time, A/D the moving key: L early after letting go, T early after a tap, H held,
    "." a still one that pushes the oldest out."""
    shots, moved = seq(*(("still" if m == "." else "ad", 1) for m in marks))
    soon = {u: LET_GO if m == "L" else TAPPED for (u, _), m in zip(shots, marks) if m in "LT"}
    return [f for i in range(F.N, len(shots) + 1) if (f := F.find(shots[:i], moved, soon))]


def test_the_early_wording_changes_only_on_a_lead_of_three() -> None:
    def said(marks: str) -> list[int]:
        return [f.get("early", 0) for f in by_shot(marks)]

    still = "." * 14
    assert said(still + "LLLLHH") == [4]
    assert said(still + "LLLLHH" + "HHHHH") == [4, 4, 4, 4, 4, 0]  # held leads by one, by two: it stays
    assert said(still + "HHHHLL" + "LLLLL") == [0, 0, 0, 0, 0, 7]  # and the same the other way
    assert said(still + "LLL.HH" + "." * 15) == [3] * 15 + [0]  # under three early ones: the fault's own words


def test_tap_or_wait_is_what_most_of_the_early_ones_need() -> None:
    def said(marks: str) -> list[str | None]:
        return [f.get("early_how") for f in by_shot(marks)]

    still = "." * 14
    assert said(still + "LLLLTT" + "TTT") == ["release"] * 3 + ["counter"]  # 4:2, 4:3, a tie keeps the word, 4:5
    assert said(still + "TTTTLL" + "LLL") == ["counter"] * 3 + ["release"]
    assert said(still + "TTTLLL") == ["release"]  # a tie at first: letting go


def test_early_clicks_do_not_change_which_fault_is_named() -> None:
    shots, moved = seq(("still", 7), ("release", 6), ("ws", 7))  # split in two, ws would lose to release
    soon = {u: LET_GO for u, _ in shots}  # a let-go stop that is no moving shot: never "early"
    assert F.find(shots, moved, soon) == {"fault": "ws", "fault_n": 7, "early": 7, "early_how": "release"}
    assert F.find(*seq(("release", 9), ("still", 11)), soon) == {"fault": "release", "fault_n": 9}
    few = {"fault": "ad", "fault_n": 3, "early": 3, "early_how": "release"}
    assert F.cue(few) is None  # the group is what has to be over 15 %


def test_the_review_counts_held_and_early() -> None:
    first = {"moving_ws_pct": 1.0, "moving_ad_pct": 2.0, "moving_held": 3, "moving_early": 4, "other": 9}
    rules = F.keep(first)
    assert rules == {"moving_ws_pct": 1.0, "moving_ad_pct": 2.0, "moving_held": 3, "moving_early": 4,
                     "early_limit": None,
                     "early_counter": None, "early_counter_ms": None, "early_counter_speed": None,
                     "early_release": None, "early_release_ms": None, "early_release_speed": None,
                     "early_step": None, "early_step_ms": None}
    assert F.line(rules) == "; first shots on the move: 3 with a key held, 4 early (stopping, still too fast)"
    assert F.line(F.keep({})) == ""  # a session judged before them


def test_the_early_clicks_split_by_how_he_stopped() -> None:
    stops = {1.0: 40, 2.0: 61, 3.0: 90, 4.0: 10}
    speeds = {1.0: (80, 76), 2.0: (201, 76), 3.0: (90, 73)}
    got = F.split({1.0: "release", 2.0: "release", 3.0: "counter"}, stops, speeds, {})
    assert got == {"early_step": 0, "early_step_ms": None, "early_counter": 1, "early_counter_ms": 90, "early_counter_speed": 90, "early_limit": 76,
                   "early_release": 2, "early_release_ms": 50, "early_release_speed": 140,
                   "early_t": [(1.0, "after letting go"), (2.0, "after letting go"), (3.0, "after a tap")]}
    assert F.split({}, stops, {}, {}) == {"early_step": 0, "early_step_ms": None, "early_counter": 0, "early_counter_ms": None, "early_counter_speed": None,
                                  "early_release": 0, "early_release_ms": None, "early_release_speed": None, "early_limit": None}
    rules = F.keep(got | {"moving_held": 0, "moving_early": 3})
    assert F.line(rules) == ("; first shots on the move: 0 with a key held, early (stopping, still too fast): "
                             "1 after a tap, median 90 ms; 2 after letting go, median 50 ms")
    one = rules | {"early_counter": 0, "early_counter_ms": None}
    assert F.line(one).endswith(": 0 after a tap; 2 after letting go, median 50 ms")  # no median of none
    held = F.keep(F.split({}, {}, {}, {}) | {"moving_held": 2, "moving_early": 0})
    assert F.line(held) == "; first shots on the move: 2 with a key held, 0 early (stopping, still too fast)"


def test_the_review_counts_the_steps_among_the_early_ones() -> None:
    how = {1.0: "release", 2.0: "release", 3.0: "release"}
    rules = F.keep(F.split(how, {u: 40 for u in how}, {u: (80, 76) for u in how}, {1.0: 151, 3.0: 77}) | {"moving_held": 0, "moving_early": 3})
    assert (rules["early_step"], rules["early_step_ms"]) == (2, 114)
    assert F.line(rules).endswith("3 after letting go, median 40 ms; of these, 2 a step from standing, median 114 ms after the press")
