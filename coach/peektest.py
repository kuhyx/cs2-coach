"""The replayed peek drill's headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py).

A bot plays me (PeekReplay session "test": true) on TEST_MAP, sturdy (STURDY: PeekReplay.Hp.cs). The
session is short: lap 1 needs one head-first win a spot, the later laps TEST_LAP_WINS in a row. The
plugin ends it on "timeup" once every case it stages was played (PeekReplay.Test.cs TestCovered: the away
rep, a body-first win, the pushed win, a spray, a pistol spam, a gun swap, a no_followup, an exposed win, a moved
burst, an AWP miss held, a block repeat, a later lap's win, miss, one more rep at a spot), its clock
(PLUGIN_MINUTES, game time) only a cap, so a slow bot still gets there. The game is TIMESCALE times faster
(host_timescale; kuhy 2026-12-18: "the entire thing should not take longer than 1 minute"), so those
minutes take PLUGIN_MINUTES / TIMESCALE on the wall. The coach's MINUTES are one active minute: in the
e2e sandbox it logs only once the plugin wrote its end row (tools/peekserver/e2e.py), not on its minutes.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from coach import peekduel, peekexpose, peekfollow, peekgun, peekjitter, peekleash, peekmiss, peekreplay, safety
from coach.peekreplay import AWAY, RIFLES, STOPS, WON_MOVING

TEST_MAP = "de_dust2"
STURDY = (300, 100)            # the bot playing me starts at this HP and armor (PeekReplay.Hp.cs)
FAIR_RANGE = 800.0             # the bot playing me and his killer find each other within this (units)
SPRAY_FAR_U, SPRAY_FAR, SPRAY_NEAR = 900.0, 5, 8  # PeekReplay.Spray.cs: no-hit bullets that end a rep, past / within
TEST_LAP_WINS = 2              # head-first wins in a row after lap 1 (the real drill: LAP_WINS)
PLUGIN_MINUTES = 5.0           # the plugin's clock (game time), a cap: it ends once every case was played
TIMESCALE = 6.0                # the game this many times faster: 5 game minutes in 50 s
MINUTES = 1.0                  # the coach's: the e2e logs on the plugin's end row (e2e.py sandbox)
HINT_REPS, HINT_AFTER = 2, 2   # PeekReplay Model.cs Progress: hinted reps, after a timeout_unseen or this many LOSSES in a row
RELEASE_MIN_MS = 80            # FirstStop.ReleaseMinS: a release shot sooner after the stop is on the move
MOVED = f"a head-first win with the first shot moving was {WON_MOVING}, not counted"
BLOCK = 3                      # Progress.Block: a miss serves its spot again at once, up to this many tries in a row


def gap(spot: dict) -> float:
    """How far apart the two stood when the duel ended (0 for a spot with no paths)."""
    me, killer = spot.get("me_frames"), spot.get("frames")
    return math.dist(me[-1][1:3], killer[-1][1:3]) if me and killer else 0.0


def pick(spots: list[dict], n: int) -> list[dict]:
    """The `n` spots a bot playing me can win (all real duels): I had a rifle and they ended up close:
    bots 1500 units apart never saw each other (timeout_unseen), and the nearest won most reps
    (the farthest of 5 on dust2 took 10 to 29 reps, kept to the 12 s timeout: 2026-12-18), and no AWP or
    Scout killer (coach.peekexpose: the session has none, its exposed rep is staged): dust2's nearest, Bombsite B
    vs Hole, is an AWP's, and in the e2e of 2026-12-19 its stopped head-first wins were won_exposed at 1.4 to 2.2 s,
    so it never cleared lap 1 and lap 2 never came within PLUGIN_MINUTES."""
    return sorted(spots, key=lambda s: (s["me"]["weapon"] not in RIFLES, s["killer"].get("weapon") in peekexpose.SNIPERS,
                                        gap(s) > FAIR_RANGE, gap(s)))[:n]


def stage(tmp: Path, n: int) -> dict:
    """`n` winnable spots of TEST_MAP into tmp/peeks/; the session opts (see the module doc)."""
    (tmp / "peeks").mkdir(exist_ok=True)
    spots = pick(json.loads(peekreplay.replay_file(TEST_MAP).read_text()), n)
    peekreplay.replay_file(TEST_MAP, tmp / "peeks").write_text(json.dumps(spots))
    return {"folder": tmp / "peeks", "wins_needed": 1, "lap_wins": TEST_LAP_WINS, "plugin_minutes": PLUGIN_MINUTES, "past": []}


def _next(reps: list[dict], i: int) -> int | None:
    """The index of the next rep of rep i's spot in its lap (None: the spot was not played on)."""
    r = reps[i]
    return next((j for j in range(i + 1, len(reps))
                 if reps[j].get("spot") == r.get("spot") and reps[j].get("lap", 1) == r.get("lap", 1)), None)


def _later(reps: list[dict], i: int) -> bool:
    """Another rep of rep i's spot came after it in its lap (the spot was not cleared by it)."""
    return _next(reps, i) is not None


def _missed(r: dict) -> bool:
    return r.get("result") not in AWAY and not r.get("counted")


def laps(reps: list[dict], need: int = TEST_LAP_WINS) -> list[tuple[str, bool]]:
    """The laps after the first, from the rows: who came into lap 2, and the runs in a row."""
    one = [(i, r) for i, r in enumerate(reps) if r.get("lap", 1) == 1]
    later = [(i, r) for i, r in enumerate(reps) if r.get("lap", 1) > 1]
    spots = {r.get("spot") for _, r in one}
    missed = {r.get("spot") for _, r in one if _missed(r)}
    last = {s: max(i for i, r in one if r.get("spot") == s) for s in spots}
    run: dict[tuple, int] = {}
    by_rule = True
    for _, r in later:
        key = (r["lap"], r.get("spot"))
        by_rule &= run.get(key, 0) < need  # a spot whose run was full is not played again in that lap
        if r.get("result") not in AWAY:
            run[key] = run.get(key, 0) + 1 if r.get("counted") else 0
    broke = any(r.get("counted") and (j := _next(reps, i)) is not None and _missed(reps[j]) and _later(reps, j)
                for i, r in later)
    return [
        ("lap 2 came once every spot was cleared, with only the spots that had a miss in lap 1",
         bool(later) and all(reps[i].get("counted") for i in last.values())
         and {r.get("spot") for _, r in later if r["lap"] == 2} <= (missed or spots)),  # no miss: all (Progress.NewLap)
        (f"lap 2: one head-first win did not clear a spot ({need} in a row)",
         any(r.get("counted") and _later(reps, i) for i, r in later)),
        ("lap 2: a miss after a head-first win started the spot's run again", broke),
        (f"later laps by the rule: no spot played on after {need} head-first wins in a row", bool(later) and by_rule),
    ]


def stops(reps: list[dict]) -> list[tuple[str, bool]]:
    """His stop on every rep (PeekReplay.Stop.cs): the plugin pushes the bot playing me sideways until a rep
    of it is won, and tells that rep's first hit head."""
    shot = [r for r in reps if (r.get("shots") or 0) > 0]
    won = [r for r in reps if r.get("won")]
    return [
        ("every rep with a shot logged his speed at the first shot, the gun's limit and how he stopped",
         bool(shot) and all(isinstance(r.get("speed"), (int, float)) and (r.get("limit") or 0) > 0
                            and r.get("stop") in STOPS for r in shot)),
        ("moving = his first shot over the gun's limit, and only then was the stop moving",
         bool(shot) and all(r.get("moving") is ((r.get("speed") or 0) > (r.get("limit") or 0)) is (r.get("stop") == "moving") for r in shot)),
        (MOVED, any(r.get("result") == WON_MOVING and r.get("head_first") is True and r.get("moving") is True
                    and r.get("counted") is False for r in reps)),
        (f"a win was {WON_MOVING} exactly when its first shot moved or was released under {RELEASE_MIN_MS} ms after the stop",
         bool(won) and all((r["result"] == WON_MOVING) is (r.get("stop") == "moving" or r.get("stop") == "release"
                                                           and (r.get("stop_ms") or 0) < RELEASE_MIN_MS) for r in won)),
    ]


def times(reps: list[dict]) -> list[tuple[str, bool]]:
    """Each rep's game times for the demo parser (PeekReplay.Sight.cs, coach.drilldemo)."""
    num = lambda v: isinstance(v, (int, float))  # noqa: E731
    return [
        ("every rep logs its start in game time, one with a shot its first shot's (at or after it)",
         bool(reps) and all(num(r.get("rep_gt")) and (not r.get("shots") or r["shot_gt"] >= r["rep_gt"]) for r in reps)),
        ("a rep logs his first sight of the bot by line-of-sight traces (not the radar) and the bot's place then",
         any(num(r.get("sight_gt")) and len(r.get("sight_at") or []) == 3 and r.get("sight") == "trace" for r in reps)),
    ]


SPRAYED = f"a no-hit spray ended its rep as spray_miss: {SPRAY_FAR} bullets past {SPRAY_FAR_U:.0f} u, {SPRAY_NEAR} closer, not counted"


def sprays(reps: list[dict]) -> list[tuple[str, bool]]:
    """A no-hit spray ends the rep (PeekReplay.Spray.cs); the plugin tells no hit of the bot playing me
    once its pushed rep is done, until a rep ended so."""
    shot = [r for r in reps if (r.get("shots") or 0) > 0]
    miss = [r for r in reps if r.get("result") == "spray_miss"]
    return [
        ("every rep with a shot logged his distance to the bot at his last shot",
         bool(shot) and all(isinstance(r.get("dist"), (int, float)) for r in shot)),
        (SPRAYED,
         bool(miss) and all(r.get("won") is False and r.get("counted") is False and r.get("my_hits") == 0
                            and r.get("shots") == (SPRAY_FAR if (r.get("dist") or 0) > SPRAY_FAR_U else SPRAY_NEAR) for r in miss)),
    ]


LOSSES = ("lost", "spray_miss", *peekfollow.LOSSES, "moved_burst", peekmiss.STAYED)  # any other rep (win, timeout) ends a spot's losses in a row
HINTED = (f"after a timeout_unseen or {HINT_AFTER} losses ({', '.join(LOSSES)}) in a row on a spot, its next {HINT_REPS} reps were hinted, "
          "and only those; none counted")


def hints(reps: list[dict]) -> list[tuple[str, bool]]:
    """Where the fight was (PeekReplay.Hint.cs), the rule replayed on the rows (a spot's count goes on across
    laps; an away rep is none). The plugin hides the bot playing me's hits on its spray_miss spot's next
    reps too, until that spot's losses in a row brought its hints, so the e2e sees them."""
    left: dict = {}
    lost: dict = {}
    ok, seen = True, False
    for r in reps:
        if r.get("result") in AWAY:
            continue
        s = r.get("spot")
        want = left.get(s, 0) > 0
        ok &= bool(r.get("hint")) is want and not (want and r.get("counted"))
        seen |= want
        left[s] = left.get(s, 0) - want
        lost[s] = lost.get(s, 0) + 1 if r.get("result") in LOSSES else 0
        if r.get("result") == "timeout_unseen" or lost[s] >= HINT_AFTER:
            left[s], lost[s] = HINT_REPS, 0
    return [(HINTED, seen and ok)]


BLOCKED = (f"a miss served its spot again at once, up to {BLOCK} tries in a row (its row's run), "
           "a counted win or the last try moved on")


def blocks(reps: list[dict]) -> list[tuple[str, bool]]:
    """Block repeats (Model.cs Progress.Next), the rule replayed on the rows: after a miss short of BLOCK tries
    in a row, the next rep (an away one is none) is the same spot, its run one more; else its run is 1."""
    prev: dict | None = None
    run, ok, seen = 0, True, False
    for r in reps:
        if r.get("result") in AWAY:
            continue
        again = prev is not None and _missed(prev) and run < BLOCK
        same = prev is not None and (r.get("lap", 1), r.get("spot")) == (prev.get("lap", 1), prev.get("spot"))
        run = run + 1 if again else 1
        ok &= (same or not again) and r.get("run", run) == run
        seen |= again and r.get("run") == run
        prev = r
    return [(BLOCKED, seen and ok)]


MANY_REPS = ("a body-first win was not counted: its spot came up again", MOVED, SPRAYED, HINTED, BLOCKED, peekjitter.VARIED, *peekfollow.MANY, peekgun.SWAPPED,
             peekexpose.STAGED, *peekmiss.MANY)  # checks lap 1 alone may miss


def checks(reps: list[dict], more_maps: bool = False) -> list[tuple[str, bool]]:
    """What the bot's reps must show besides the generic checks. Bots hit the body first; the plugin
    tells a spot's next first hit head once it had a body-first win (PeekReplay.cs TestHead). `more_maps`
    (e2e --more-maps): another map is left, so lap 1 cleared ends it "complete", no lap 2 (coach.refill).
    It leaves out MANY_REPS: lap 1 may clear in a rep a spot (a push that did not take, a one-shot win), and
    only the later laps always have them; the run without more_maps checks those."""
    wins = [(i, r) for i, r in enumerate(reps) if r.get("won")]
    out = [
        ("a body-first win was not counted: its spot came up again",
         any(r.get("head_first") is False and r.get("counted") is False and _later(reps, i) for i, r in wins)),
        ("a head-first win counted and cleared its spot in lap 1 (one win a spot)",
         any(r.get("head_first") is True and r.get("counted") is True and r.get("lap", 1) == 1 and not _later(reps, i)
             for i, r in wins)),
        ("only head-first or one-shot wins counted, the first shot not moving, no hint",
         bool(wins) and all(r.get("counted") is ((r.get("head_first") is True or r.get("one_shot") is True)
                                                 and r.get("result") == "won" and not r.get("hint") and not r.get("swapped")) for _, r in wins)),
        *stops(reps),
        *times(reps),
        *sprays(reps),
        *peekleash.checks(reps),  # PeekReplay.Leash.cs
        *hints(reps),
        *blocks(reps),
        *peekduel.checks(reps),
        *peekjitter.checks(reps),  # varied timing once a spot is won (PeekReplay.Jitter.cs)
        *peekfollow.checks(reps),  # pistols: one tap at range, a head hit followed up (Pistol.cs, Follow.cs)
        *peekgun.checks(reps),  # the rep's gun kept up (PeekReplay.Gun.cs)
        *peekexpose.checks(reps),  # an AWPer's view (PeekReplay.Expose.cs)
        *peekmiss.checks(reps),  # off the angle after a miss (Miss.cs)
        *safety.checks(reps),  # no shooting between reps (PeekReplay.Safety.cs)
        ("the bot engaged on his own (replay -> fight)", any(r.get("engage") for r in reps)),
        ("a rep was won by a kill", any(r.get("won") for r in reps)),
        ("a first hit was told head or body", any(r.get("head_first") is not None for r in reps)),
        ("away: the first rep timed out as timeout_afk (no try), the same spot waited for a key, then counted",
         len(reps) > 1 and reps[0].get("result") in AWAY and reps[1].get("spot") == reps[0].get("spot")
         and "idle" in (reps[1].get("away") or []) and (reps[1].get("away_s") or 0) > 0
         and reps[1].get("result") not in AWAY),
        ("rep start HP: the away rep at 1 HP, no armor (Game.Fragile, as the real drill), the rest sturdy",
         bool(reps) and all((r.get("hp"), r.get("armor")) == ((1, 0) if r.get("result") in AWAY else STURDY) for r in reps)),
        *(laps(reps) if not more_maps else [
            ("more maps: lap 1 cleared ended it, no lap 2", bool(reps) and all(r.get("lap", 1) == 1 for r in reps))]),
    ]
    return [c for c in out if not (more_maps and c[0] in MANY_REPS)]
