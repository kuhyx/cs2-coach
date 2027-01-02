"""Trade drill: every rep is at full speed, the killer's clock the spot's react_s (plugins/TradeDrill).

kuhy, 2027-01-02: every opponent is at full strength and he is permanently at 1 HP. The stage ladder (review
1797606066: a new spot's killer held 1 s after the cue until he traded it) broke it and is gone. Its old rows still
carry "stage": a rep below TOP was the easier duel, so full() leaves it out of traded_pct and the laps' trades.

checks() is the e2e's: each rep row logs "react_s", the killer's clock as the plugin ran it, and "me" and "killer",
both feet, by which a later session knows the spot (coach.tradereach.key).
"""
from __future__ import annotations

from coach import tradereach, tradeseen

TOP = 1             # an old row's full-speed duel; a row without "stage": that too
SEEN_TOL_S = 0.3    # a fight this soon over react_s after the killer's clock: measured, not only logged
FULL = "every rep ran at full speed: react_s the spot's, no easier stage, and a killer fought that soon after he could"
FEET = "every rep row had his feet and the killer's"


def stage(r: dict) -> int:
    """A rep row's stage (old rows; TOP since 2027-01-02)."""
    s = r.get("stage")
    return s if isinstance(s, int) else TOP


def full(reps: list[dict]) -> list[dict]:
    """The full-speed reps."""
    return [r for r in reps if stage(r) >= TOP]


def _soon(r: dict, react_s: float) -> bool:
    """His killer fought within SEEN_TOL_S over react_s after his clock."""
    t, fight = tradeseen.clock(r), r.get("fight_s")
    return t is not None and isinstance(fight, (int, float)) and fight - t <= react_s + SEEN_TOL_S


def checks(reps: list[dict], react_s: float) -> list[tuple[str, bool]]:
    """The self-test's, on its counted reps: no slower killer."""
    speed = bool(reps) and all(r.get("react_s") == react_s and "stage" not in r for r in reps)
    feet = bool(reps) and all(None not in tradereach.key("", "", r.get("me"), r.get("killer"))[2:] for r in reps)
    return [(FULL, speed and any(_soon(r, react_s) for r in reps)), (FEET, feet)]
