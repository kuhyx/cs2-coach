"""Strafe drill: the taps open with tap-and-click reps, no aiming (review 1797861631, StrafeDrill.Taps.cs).

His last tap came on average 484 ms before the shot: finding and aiming at the bot was mixed into the same
moment as learning the stop. A session's first reps are at one mid-range spot with its one gun; while he
strafes the bot comes standing on his crosshair line and never shoots (a knife, frozen), so he only taps the other
key and clicks ("Tap, click"). Each result is the usual one sentence. Their rows have "kind": "tap" and end at his
first shot (result "shot", or "moving"). They stay out of the gate (score() drops them before strafedrill.score)
and add no spot weight (the plugin's tally never records them). score() adds "tap_reps", "tap_counter" and
"tap_early_ms".

They end when they are clean, not after 10 (idea 1798641538-4): once TAP_NEED of the last TAP_WINDOW are COUNTER,
at most TAP_MAX; the last one's row has "tap_end" ("clean", "cap"). The click before he stopped is the fault they
train, so the review gets the median "early_ms" of the opening's moving shots (brief()).

The bot never stands in his face (idea 1798650060-0: a pillar in the crosshair pulled him to point-blank, and his knife
killed twice): no nearer than MIN_DIST, or the spot's own distance. A nearer wall holds him back, HOLD_S at most, then
he comes at the killer's place. Each tap row has "tap_dist" (the nearest he stood), "tap_wait_s" (held back this long)
and "tap_wall" (a wall came into the crosshair after he showed); rows from before have none, only checks() asks for them.
"""
from __future__ import annotations

import statistics

KIND = "tap"
TAP_WINDOW, TAP_NEED, TAP_MAX = 10, 8, 25  # StrafeDrill.Taps.cs TapWindow, TapNeed, TapMax
TEST_WINDOW, TEST_NEED, TEST_MAX = 3, 2, 4  # its self-test's
MIN_DIST, HOLD_S = 300, 3.0  # TapMinDist, TapHoldS
OPENED = ("the taps opened with tap-and-click reps: the first rows, at one spot with one gun, the bot never "
          "shooting, no spot weight added")
ENDED = (f"the opening ended both ways: released, at the cap of {TEST_MAX} reps; then tapped, clean once {TEST_NEED} "
         f"of the last {TEST_WINDOW} were counter-strafes")
APART = (f"the tap-and-click bot never stood nearer than {MIN_DIST} u and never hit, also with a wall in the crosshair: held back "
         f"until the view left it, and after {HOLD_S:.0f} s at his own place")


def tap(r: dict) -> bool:
    return r.get("kind") == KIND


def out(rs: list[dict]) -> list[dict]:
    """The rows without the tap-and-click reps: what the gate scores."""
    return [r for r in rs if not tap(r)]


def counter(r: dict) -> bool:
    return r.get("stop") == "counter" and r.get("moving") is False


def score(rs: list[dict]) -> dict:
    """"tap_reps": the tap-and-click reps; "tap_counter": how many of them were a counter-strafe; "tap_early_ms":
    the median ms early of their moving shots (None: none)."""
    taps = [r for r in rs if tap(r) and "result" in r]
    early = [r["early_ms"] for r in taps if isinstance(r.get("early_ms"), (int, float))]
    return {"tap_reps": len(taps), "tap_counter": sum(map(counter, taps)),
            "tap_early_ms": statistics.median(early) if early else None}


def brief(rec: dict) -> dict:
    """The session review's part for a strafe session with an opening."""
    s = score(rec.get("rows") or []) if rec.get("drill") == "strafe" else {"tap_reps": 0}
    if not s["tap_reps"]:
        return {}
    ends = [r["tap_end"] for r in rec["rows"] if r.get("tap_end")]
    end = {"clean": f", ended clean ({TAP_NEED} of the last {TAP_WINDOW} counter-strafed)",
           "cap": f", stopped at the {TAP_MAX}-rep cap, never clean"}.get(ends[-1] if ends else "", "")
    early = "" if s["tap_early_ms"] is None else f"; its moving shots came a median {s['tap_early_ms']:.0f} ms early"
    return {"strafe_opening": f"tap-and-click opening: {s['tap_reps']} reps, {s['tap_counter']} counter-strafes{end}{early}"}


def apart(r: dict) -> bool:
    """The bot stood at least MIN_DIST off (or the spot's own distance) until the first shot."""
    d = r.get("tap_dist")
    return d is not None and d >= min(MIN_DIST, r.get("dist") or MIN_DIST) and not r.get("dmg_taken")


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: the tap rows first and only there, at one spot and gun, a stop named, no damage taken, the
    same weight on each, then the other reps; and the opening played twice, ending at the cap and then clean;
    and the bot never near, with a wall that held him back a while and one that did to the end (StrafeDrill.TapTest.cs)."""
    n = sum(map(tap, reps))
    first = reps[:n]
    opened = (n > 0 and all(map(tap, first)) and len({(r.get("spot"), r.get("weapon")) for r in first}) == 1
              and any(r.get("stop") for r in first) and not any(r.get("dmg_taken") for r in first)
              and len({r.get("weight") for r in first}) == 1 and len(reps) > n)
    again = first[TEST_MAX:]
    ended = ([(i, r["tap_end"]) for i, r in enumerate(first) if r.get("tap_end")] == [(TEST_MAX - 1, "cap"), (n - 1, "clean")]
             and TEST_WINDOW <= len(again) and sum(map(counter, again[-TEST_WINDOW:])) >= TEST_NEED)
    held = [r["tap_wait_s"] for r in first if r.get("tap_wall") and r.get("tap_wait_s")]
    walled = any(w < HOLD_S for w in held) and any(w >= HOLD_S for w in held)
    return [(OPENED, opened), (ENDED, ended), (APART, walled and all(map(apart, first)))]
