"""Utility drill: bots that react once he has a flash spot down.

Review 1797520807: frozen bots looking where the enemies looked made the Shop-type flashes
easy (4.7 s twice); real enemies turn away. A flash spot he threw useful REACT_RUN times in a
row (his "run" there, over every session's rows: run(); shown F8 throws not counted, a wasted
one starts it over) gets bots that react (plugins/UtilityDrill/React.cs): each starts turned
0-START_DEG degrees off its match look at random, and turns away from the flash TURN_S after it
saw it (in its view, no wall between). A pop flash still blinds them, a long lob does not.
HEs and molotovs keep still bots: turning does not change what they do.

Rows add "run" (his run at the throw) and "react" (None: still bots): per bot "start" (its
offset), "saw" (seconds before the burst it saw the flash, None: never), "turned", "away"
(its look off the burst at the burst, degrees).
"""
from __future__ import annotations

from coach import utilgap

REACT_RUN = 3     # plugin Tally.ReactRun
START_DEG = 60.0  # plugin StartOffDeg
TURN_S = 0.2      # plugin TurnS
TICK_S = 0.05     # the plugin sees and turns on ticks: this much slack on TURN_S
AWAY_DEG = 90.0   # a bot that turned looks at least this far off the burst


def run(spots: list[dict], rows: list[dict]) -> list[dict]:
    """Each spot with "run": his useful throws there in a row up to his last (0: none)."""
    n: dict[tuple, int] = {}
    for r in rows:
        if r.get("shown") or "useful" not in r:
            continue
        k = utilgap.key(r.get("label"), r.get("match"))
        n[k] = n.get(k, 0) + 1 if r["useful"] else 0
    return [s | {"run": n.get(utilgap.key(s.get("label"), s.get("match")), 0)} for s in spots]


def reacts(nade: object, run_: object) -> bool:
    return nade == "flashbang" and isinstance(run_, int) and run_ >= REACT_RUN


def seed(spots: list[dict]) -> list[dict]:
    """The self-test's past: REACT_RUN useful throws at its first flash spot, so its bots react."""
    s = next((s for s in spots if s.get("nade") == "flashbang"), None)
    return [] if s is None else [{"label": s.get("label"), "match": s.get("match"), "hit": s.get("match"),
                                  "useful": True}] * REACT_RUN


def runs_ok(throws: list[dict]) -> bool:
    """Every row says its run, and a spot's next counted throw has it one up after a useful
    throw, 0 after a wasted one (a shown throw leaves it)."""
    last: dict[object, dict] = {}
    for r in throws:
        if not isinstance(r.get("run"), int):
            return False
        p = last.get(r.get("spot"))
        if p is not None and r["run"] != (p["run"] + 1 if p.get("useful") else 0):
            return False
        if not r.get("shown"):
            last[r.get("spot")] = r
    return True


def bots_ok(react: dict) -> bool:
    """Starts within START_DEG; a bot that saw it TURN_S before the burst turned, one that
    never saw it did not, and every turned one looked AWAY_DEG off the burst."""
    try:
        start, saw, turned, away = (react[k] for k in ("start", "saw", "turned", "away"))
        rows = list(zip(start, saw, turned, away, strict=True))
    except (KeyError, TypeError, ValueError):
        return False
    return bool(rows) and all(
        abs(st) <= START_DEG and (not t or (sw is not None and aw >= AWAY_DEG))
        and (sw is None or sw < TURN_S + TICK_S or t)
        for st, sw, t, aw in rows)


def checks(throws: list[dict]) -> list[tuple[str, bool]]:
    react = [r for r in throws if r.get("react") is not None]
    return [("each throw's run went up after a useful throw, back to 0 after a wasted one", bool(throws) and runs_ok(throws)),
            (f"the bots reacted exactly at a flash spot useful {REACT_RUN} times in a row",
             bool(react) and all((r.get("react") is not None) == reacts(r.get("nade"), r.get("run")) for r in throws)),
            ("a reacting bot turned from a flash it saw, only then",
             all(bots_ok(r["react"]) for r in react) and any(any(r["react"].get("turned") or []) for r in react))]


def score(reps: list[dict]) -> dict:
    """Throws against reacting bots, and how many of them were useful."""
    react = [r for r in reps if r.get("react") is not None]
    return {"react_throws": len(react), "react_useful": sum(bool(r.get("useful")) for r in react)}
