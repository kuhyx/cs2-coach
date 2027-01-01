"""coach.dmholds: DM kills and headshot kills by how long mouse1 was held (review 1798641538)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import dmconsole, dmdrill, dmhint, dmholds
from coach.dmside import Plan

A = {"mode": "deathmatch"}
AK, M4, DEAGLE = "weapon_ak47", "weapon_m4a1_silencer", "weapon_deagle"
NONE = {"taps": [0, 0], "bursts": [0, 0], "sprays": [0, 0], "unmatched": 0}


def s(t: float, kills: int, hs: int = 0, gun: str = AK) -> dict:
    return {"t": t, "mode": "deathmatch", "me": True, "kills": kills, "rhs": hs, "gun": gun}


def press(t: float, ms: int | None) -> list[tuple[float, str, str]]:
    """One mouse1 hold; ms None: no release logged."""
    return [(t, "b+", "1")] + ([] if ms is None else [(t + ms / 1000, "b-", "1")])


def by_hold(samples: list[dict], clicks: list, sp: Plan | None = None, dead: list | None = None,
            shots: list | None = None) -> dict:
    """keep()'s counts, a first shot logged at every press."""
    if shots is None:
        shots = [(t, "still") for t, kind, _ in clicks if kind == "b+"]
    sp = sp or Plan({}, mine={AK, DEAGLE})
    return dmholds.keep(sp, A, samples, shots, clicks, dead or [])["kills_by_hold"]


def test_the_limits_are_200_and_500_ms() -> None:
    ss, clicks = [s(0, 0)], []
    for i, ms in enumerate((199, 200, 499, 500), 1):
        clicks += press(10 * i, ms)
        ss.append(s(10 * i + 1, i, i))
    assert by_hold(ss, clicks) == {"taps": [1, 1], "bursts": [2, 2], "sprays": [1, 1], "unmatched": 0}


def test_a_semi_auto_hold_is_a_tap() -> None:
    assert by_hold([s(0, 0), s(11, 1, 1, DEAGLE)], press(10, 900)) == NONE | {"taps": [1, 1]}


def test_a_hold_still_down_counts_up_to_the_post() -> None:
    assert by_hold([s(0, 0), s(10.6, 2, 0)], press(10, None)) == NONE | {"sprays": [2, 0]}


def test_a_press_on_the_death_screen_takes_no_kill() -> None:
    clicks = press(10, 600) + press(10.8, 50)
    assert by_hold([s(0, 0), s(11, 1, 1)], clicks, dead=[(10.7, 12)]) == NONE | {"sprays": [1, 1]}


def test_only_the_guns_that_count_on_that_side() -> None:
    sp = Plan({}, mine={AK, M4}, maps=[(0, 25, "T", {AK}), (25, 99, "CT", {M4})])
    ss = [s(0, 0), s(11, 1, 0, "weapon_knife"), s(21, 2, 0, "weapon_galilar"), s(31, 3, 1, AK), s(41, 4, 1, M4)]
    clicks = press(10, 50) + press(20, 50) + press(30, 50) + press(40, 800)
    assert by_hold(ss, clicks, sp) == NONE | {"sprays": [1, 0]}
    assert by_hold(ss[:2], clicks, sp) == {}  # a knife kill alone


def test_a_kill_with_no_shot_is_not_matched() -> None:
    assert by_hold([s(0, 0), s(30, 1, 1)], press(10, 50)) == NONE | {"unmatched": 1}
    # a logged shot with no press before the post: no hold to give it
    assert by_hold([s(0, 0), s(9, 1)], press(10, 50), shots=[(8.5, "still")]) == NONE | {"unmatched": 1}


def test_nothing_without_a_first_shot_log_or_a_kill() -> None:
    assert by_hold([s(0, 0), s(11, 1)], [], shots=[]) == {}
    assert by_hold([s(0, 0), s(11, 0)], press(10, 50)) == {}


def test_the_review_and_console_lines() -> None:
    rules = {"kills_by_hold": {"taps": [5, 3], "bursts": [9, 4], "sprays": [7, 1], "unmatched": 3}}
    assert dmholds.line(rules) == "; kills (headshots) by mouse1 hold: taps 5 (3), bursts 9 (4), sprays 7 (1), 3 not matched"
    assert dmholds.live(rules) == " · Kills (headshots) by mouse1 hold: taps 5 (3), bursts 9 (4), sprays 7 (1), 3 not matched"
    assert dmholds.live({"kills_by_hold": NONE | {"taps": [1, 0]}}).endswith("sprays 0 (0)")
    for old in ({}, {"kills_by_hold": {}}):
        assert dmholds.line(old) == dmholds.live(old) == ""


def test_the_opening_is_crossed_with_the_hold() -> None:
    ss = [s(0, 0), s(11, 1, 1), s(21, 3, 1), s(31, 4, 1), s(70, 5, 1)]
    clicks = press(10, 100) + press(20, 700) + press(30, 700)
    shots = [(10.0, "still"), (20.0, "moving"), (30.0, "moving")]
    kept = dmholds.keep(Plan({}, mine={AK}), A, ss, shots, clicks, [])
    # the unmatched kill at 70 is in neither cell
    assert kept["kills_by_open_hold"] == {"still": {"taps": [1, 1]}, "moving": {"sprays": [3, 0]}}
    assert dmholds.line(kept).endswith("1 not matched; by opening and hold: still + tap 1 (1), moving + spray 3 (0)")
    assert dmholds.live(kept).endswith("; by opening and hold: still + tap 1 (1), moving + spray 3 (0)")


def test_judge_keeps_it_and_the_review_line_shows_it(tmp_path: Path) -> None:
    (tmp_path / "dm.json").write_text(json.dumps({"guns": [AK], "rule": "tap"}))
    ss = [s(0, 0), s(11, 1, 1), s(21, 2, 1), s(60, 3, 1)]
    clicks = press(10, 100) + press(20, 700)
    def first(_logs: list, _wins: list, _samples: list, out: list, *_: object) -> dict:
        out.extend([(10.0, "still"), (20.0, "still")])
        return {"first_shots": 2}

    with mock.patch.object(dmdrill.dmshots, "first", first):
        rules = dmdrill.judge(A, ss, [], clicks, [(0.0, 100.0)], 300.0, tmp_path, tmp_path)["rules"]
    assert rules["kills_by_hold"] == {"taps": [1, 1], "bursts": [0, 0], "sprays": [1, 0], "unmatched": 1}
    assert rules["kills_by_hold"]["unmatched"] == rules["unmatched"]
    assert ("; kills (headshots) by mouse1 hold: taps 1 (1), bursts 0 (0), sprays 1 (0), 1 not matched"
            "; by opening and hold: still + tap 1 (1), still + spray 1 (0)") in dmdrill.report(rules)


def test_the_console_has_it_between_maps_and_the_strip_does_not() -> None:
    rules = {"kills_by_hold": NONE | {"sprays": [7, 1]}}
    a = {"drill": "dm", "started": 1.0}
    with mock.patch.object(dmhint.dmblock, "watch", return_value=(0.0, "queued", "searching")), \
            mock.patch.object(dmconsole, "once") as once:
        shown = dmhint.hint(a, {"seen_map": True, "rules": rules}, 100.0)
    assert "Kills (headshots) by mouse1 hold: taps 0 (0), bursts 0 (0), sprays 7 (1)" in once.call_args.args[1]
    assert "hold" not in str(shown)
