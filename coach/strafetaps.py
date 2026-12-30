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

After an opening that ended at the cap they come back (idea 1798650060-2, StrafeDrill.TapBack.cs): BACK_REPS in a row
after every BACK_EVERY main reps, a block of their own (kuhy: "One task per block, never mixed"), until TAP_NEED of the
last TAP_WINDOW tap reps, the opening's included, are COUNTER. Their rows have "tap_back" (the block's number) and
"tap_back_end" ("clean" on the rep that met the rule). score() counts them apart from the opening's.

Their spot has open space in front (idea 1798650748-1, StrafeDrill.TapOpen.cs: by its recorded distance alone it was a
lane between crates): of the spots with OPEN_U or more along their view, from the start and from 64 u to its left and
right, the one nearest MID_DIST; none: the longest shortest reach. The first tap row has the three as "tap_reach".
"""
from __future__ import annotations

import itertools
import statistics

from coach import strafeopening

KIND = "tap"
TAP_WINDOW, TAP_NEED, TAP_MAX = 10, 8, 25  # StrafeDrill.Taps.cs TapWindow, TapNeed, TapMax
TEST_WINDOW, TEST_NEED, TEST_MAX = 3, 2, 4  # its self-test's
MIN_DIST, HOLD_S = 300, 3.0  # TapMinDist, TapHoldS
OPEN_U, MID_DIST = 400, 575  # StrafeDrill.TapOpen.cs TapOpenU, TapMidDist
BACK_EVERY, BACK_REPS = 20, 5  # StrafeDrill.TapBack.cs BackEvery, BackReps
TEST_BACK_EVERY, TEST_BACK_REPS = 4, 3  # its self-test's
OPENED = ("the taps opened with tap-and-click reps: the first rows, at one spot with one gun, the bot never "
          "shooting, no spot weight added")
ENDED = (f"the opening ended both ways: released, at the cap of {TEST_MAX} reps; then tapped, clean once {TEST_NEED} "
         f"of the last {TEST_WINDOW} were counter-strafes")
APART = (f"the tap-and-click bot never stood nearer than {MIN_DIST} u and never hit, also with a wall in the crosshair: held back "
         f"until the view left it, and after {HOLD_S:.0f} s at his own place")
BACK = (f"tap-and-click reps came back after the opening in blocks of {TEST_BACK_REPS}, at its spot and gun, {TEST_BACK_EVERY} "
        f"or more main reps before each; the first released, a later one ended clean, then no more")

OPEN = (f"the tap-and-click spot has open space in front: {OPEN_U} u from the start and from both sides, the nearest to "
        f"{MID_DIST} u, or the most there is; its three reaches on the first tap row")


def tap(r: dict) -> bool:
    return r.get("kind") == KIND


def back(r: dict) -> bool:
    """A tap rep that came back after the opening."""
    return tap(r) and bool(r.get("tap_back"))


def out(rs: list[dict]) -> list[dict]:
    """The rows without the tap-and-click reps: what the gate scores."""
    return [r for r in rs if not tap(r)]


def counter(r: dict) -> bool:
    return r.get("stop") == "counter" and r.get("moving") is False


def score(rs: list[dict]) -> dict:
    """"tap_reps": the opening's tap-and-click reps; "tap_counter": how many of them were a counter-strafe;
    "tap_early_ms": the median ms early of their moving shots (None: none). "tap_back_reps", "tap_back_counter": the
    same two of those that came back after it."""
    done = [r for r in rs if tap(r) and "result" in r]
    taps, backs = [r for r in done if not back(r)], [r for r in done if back(r)]
    early = [r["early_ms"] for r in taps if isinstance(r.get("early_ms"), (int, float))]
    return {"tap_reps": len(taps), "tap_counter": sum(map(counter, taps)),
            "tap_early_ms": statistics.median(early) if early else None,
            "tap_back_reps": len(backs), "tap_back_counter": sum(map(counter, backs))}


def brief(rec: dict) -> dict:
    """The session review's part for a strafe session with an opening, or with one earlier that day."""
    s = score(rec.get("rows") or []) if rec.get("drill") == "strafe" else {"tap_reps": 0}
    if not s["tap_reps"] and not s.get("tap_back_reps"):
        return strafeopening.brief(rec)
    ends = [r["tap_end"] for r in rec["rows"] if r.get("tap_end")]
    end = {"clean": f", ended clean ({TAP_NEED} of the last {TAP_WINDOW} counter-strafed)",
           "cap": f", stopped at the {TAP_MAX}-rep cap, never clean",
           "time": f", cut at half the time of a session under {strafeopening.SHORT_MIN} minutes, the day's next one goes on",
           }.get(ends[-1] if ends else "", "")
    early = "" if s["tap_early_ms"] is None else f"; its moving shots came a median {s['tap_early_ms']:.0f} ms early"
    got = strafeopening.brief(rec)
    if s["tap_reps"]:
        got["strafe_opening"] = f"tap-and-click opening: {s['tap_reps']} reps, {s['tap_counter']} counter-strafes{end}{early}"
    if s["tap_back_reps"]:
        backs = [r for r in rec["rows"] if back(r)]
        clean = "then clean" if any(r.get("tap_back_end") for r in backs) else "not clean yet"
        got["strafe_tap_back"] = (f"tap-and-click reps came back after it, {len({r['tap_back'] for r in backs})} blocks: "
                                  f"{s['tap_back_reps']} reps, {s['tap_back_counter']} counter-strafes, {clean} "
                                  f"({TAP_NEED} of the last {TAP_WINDOW})")
    return got


def _came_back(opening: dict, reps: list[dict]) -> bool:
    """The self-test's blocks; `reps`: the rows after the opening."""
    runs = [(b, list(g)) for b, g in itertools.groupby(reps, back)]
    blocks, mains = [g for b, g in runs if b], [g for b, g in runs if not b]
    rows = [r for g in blocks for r in g]
    clean = [i for i in range(TEST_WINDOW - 1, len(rows)) if sum(map(counter, rows[i + 1 - TEST_WINDOW:i + 1])) >= TEST_NEED]
    return (len(blocks) > 1 and not runs[0][0] and all(len(g) >= TEST_BACK_EVERY for g in mains[:len(blocks)])
            and all({r["tap_back"] for r in g} == {i} and len({r.get("weight") for r in g}) == 1 for i, g in enumerate(blocks, 1))
            and {(r.get("spot"), r.get("weapon")) for r in rows} == {(opening.get("spot"), opening.get("weapon"))}
            and not any(r.get("dmg_taken") for r in rows) and not any(map(counter, blocks[0]))
            and all(len(g) == TEST_BACK_REPS for g in blocks[:-1])
            and clean == [i for i, r in enumerate(rows) if r.get("tap_back_end")] == [len(rows) - 1])


def apart(r: dict) -> bool:
    """The bot stood at least MIN_DIST off (or the spot's own distance) until the first shot."""
    d = r.get("tap_dist")
    return d is not None and d >= min(MIN_DIST, r.get("dist") or MIN_DIST) and not r.get("dmg_taken")


def _open(r: dict) -> bool:
    """The row's spot is the rule's, from the self-test's "test_reaches": [spot, dist, left, start, right] of each."""
    got = {int(i): (reach, abs(d - MID_DIST)) for i, d, *reach in r.get("test_reaches") or [] if len(reach) == 3}
    fits = [i for i, (reach, _) in got.items() if min(reach) >= OPEN_U]
    best = (min(fits, key=lambda i: got[i][1]) if fits
            else min(got, key=lambda i: (-min(got[i][0]), got[i][1]), default=None))
    return best is not None and r.get("spot") == best and r.get("tap_reach") == got[best][0]


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: the tap rows first and only there, at one spot and gun, a stop named, no damage taken, the
    same weight on each, then the other reps; the opening played twice, ending at the cap and then clean; the bot
    never near, with a wall that held him back a while and one that did to the end (StrafeDrill.TapTest.cs); the
    blocks that came back after it; their spot open in front (a hot reload chooses again, so a later row can tell too);
    and the opening once a day (coach.strafeopening)."""
    n = sum(tap(r) and not back(r) for r in reps)
    first = reps[:n]
    opened = (n > 0 and all(tap(r) and not back(r) for r in first) and len({(r.get("spot"), r.get("weapon")) for r in first}) == 1
              and any(r.get("stop") for r in first) and not any(r.get("dmg_taken") for r in first)
              and len({r.get("weight") for r in first}) == 1 and len(reps) > n)
    again = first[TEST_MAX:]
    ended = ([(i, r["tap_end"]) for i, r in enumerate(first) if r.get("tap_end")] == [(TEST_MAX - 1, "cap"), (n - 1, "clean")]
             and TEST_WINDOW <= len(again) and sum(map(counter, again[-TEST_WINDOW:])) >= TEST_NEED)
    held = [r["tap_wait_s"] for r in first if r.get("tap_wall") and r.get("tap_wait_s")]
    walled = any(w < HOLD_S for w in held) and any(w >= HOLD_S for w in held)
    return [(OPENED, opened), (ENDED, ended), (APART, walled and all(map(apart, first))),
            (BACK, bool(first) and _came_back(first[0], reps[n:])),
            (OPEN, bool(first) and all(map(_open, first[:1] + [r for r in reps if r.get("tap_reach")]))), *strafeopening.checks(reps)]
