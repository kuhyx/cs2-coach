"""Strafe drill: the taps open with tap-and-click reps, no aiming (review 1797861631, StrafeDrill.Taps.cs).

His last tap came on average 484 ms before the shot: finding and aiming at the bot was mixed into the same
moment as learning the stop. A session's first TAP_N reps are at one mid-range spot with its one gun; while he
strafes the bot comes standing on his crosshair line and never shoots (a knife, frozen), so he only taps the other
key and clicks ("Tap, click"). Each result is the usual one sentence. Their rows have "kind": "tap" and end at his
first shot (result "shot", or "moving"). They stay out of the gate (score() drops them before strafedrill.score)
and add no spot weight (the plugin's tally never records them). score() adds "tap_reps" and "tap_counter".
"""
from __future__ import annotations

KIND = "tap"
TAP_N, TEST_TAP_N = 10, 3  # StrafeDrill.Taps.cs TapN, TestTapN
OPENED = ("the taps opened with tap-and-click reps: the first rows, at one spot with one gun, the bot never "
          "shooting, no spot weight added")


def tap(r: dict) -> bool:
    return r.get("kind") == KIND


def out(rs: list[dict]) -> list[dict]:
    """The rows without the tap-and-click reps: what the gate scores."""
    return [r for r in rs if not tap(r)]


def score(rs: list[dict]) -> dict:
    """"tap_reps": the tap-and-click reps; "tap_counter": how many of them were a counter-strafe."""
    taps = [r for r in rs if tap(r) and "result" in r]
    return {"tap_reps": len(taps), "tap_counter": sum(r.get("stop") == "counter" and r.get("moving") is False for r in taps)}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: exactly TEST_TAP_N tap rows first, at one spot and gun, a stop named in one, no damage
    taken, the same weight on each, then the other reps."""
    n = sum(map(tap, reps))
    first = reps[:TEST_TAP_N]
    ok = (n == TEST_TAP_N and all(map(tap, first)) and len({(r.get("spot"), r.get("weapon")) for r in first}) == 1
          and any(r.get("stop") for r in first) and not any(r.get("dmg_taken") for r in first)
          and len({r.get("weight") for r in first}) == 1 and len(reps) > n)
    return [(OPENED, ok)]
