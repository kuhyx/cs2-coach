"""Rule deathmatch: a click on an empty magazine is no shot (review 1798462069: the rifle at 0, and a
click 0.12 s after he pressed 2 for his pistol, before it was up, was scored as a moving first shot).

The magazine is the one in his last own GSI post that names a gun (see): at 0, his clicks fire nothing
until such a post has rounds or another gun. A post without a gun (a reload, mid switch) changes
nothing. Dead or on the scoreboard's cursor a click is not one of these (coach.dmdead, coach.dmboard).
Such a click is no first shot and no follow-up tap (coach.dmlast.Live.idle) and does not start the
500 ms to the next first shot, so the next bullet he fires counts as one.

GSI posts come up to 0.6 s late, both ways: the click above is caught because the post still named the
rifle, one right after a reload may be called empty although it fired, and one before the 0 is posted
is still a shot.

The score (coach.dmshots) keeps them as rules "empty_clicks" and their times "empty_t", since a recorded
session has no ammo for the review's replay; the review line gives the count. On the strip
(tools/dmstrip.py) "EMPTY 0" replaces the shot line until his next first shot, under SLUMP and over
SPRAY: a whole magazine sprayed is how he gets there.
Light imports only: the strip runs on the system Python.
"""
from __future__ import annotations

KEYS = ("empty_clicks", "empty_t")
Win = tuple[float, float]


def see(live, smp: dict) -> None:
    """One GSI post (may be one already seen) into `live.empty` (coach.dmlast.Live)."""
    if smp.get("me") is False or smp.get("hp") == 0:
        live.empty = False  # dead: he respawns with a full one
    elif smp.get("gun"):
        live.empty = smp.get("ammo") == 0  # a knife or an old record has no "ammo"


def click(live, kind: str, code: str) -> bool:
    """This key or button is a click on an empty magazine."""
    return (kind, code) == ("b+", "1") and live.empty and not live.sim.dead and not live.board.cursor


def count(clicks: list[int], wins: list[Win], skip: list[Win]) -> dict:
    """coach.dmshots.first's "empty_clicks" and "empty_t" (ms) inside the windows, none in a no-shot
    drill's; {} with no such click."""
    mine = [t for t in clicks if any(a <= t / 1000 <= b for a, b in wins) and not any(a <= t / 1000 <= b for a, b in skip)]
    return {"empty_clicks": len(mine), "empty_t": mine} if mine else {}


def keep(first: dict) -> dict:
    """rules' "empty_clicks" and "empty_t", neither without such a click."""
    return {k: first[k] for k in KEYS if k in first}


def line(rules: dict) -> str:
    """The review line's part: "; 3 clicks on an empty magazine, not counted", "" with none."""
    return f"; {n} click{'s' if n > 1 else ''} on an empty magazine, not counted" if (n := rules.get("empty_clicks")) else ""


def heard(st: dict, live, ev: tuple[int, str, str], now: float) -> str | None:
    """The strip's side: one key or button on the map; an empty click sets st["empty"] and returns his
    console's line."""
    if not click(live, *ev[1:]):
        return None
    st["empty"] = (now, st.get("session"))
    return "Click on an empty magazine: nothing fired, not counted"


def strip(st: dict) -> str | None:
    """"EMPTY 0" while the click is this session's and newer than his last first shot, else None."""
    at = st.get("empty")
    return "EMPTY 0" if at and at[0] > st.get("shot_at", 0) and at[1] == st.get("session") else None
