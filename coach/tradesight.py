"""Trade drill: a long swing is no even peek (plugins/TradeDrill/TradeDrill.Sight.cs).

Review 1797757861: spot 2 needs a 226 u walk to the green ring (coach.tradeswing) and his view starts 46-54 deg off;
he saw the killer only at 1.53-1.94 s against a 0.4 s react timed from the cue: 0/3 at full speed, 6 reps never
seeing him, 2 first shots at 1.73-1.74 s before any sight. On a spot whose swing point is over LONG_U away the
killer fights his react time after the first tick he is spotted by him, not after the cue, and the trade window
grows by swing_u / PER_U s. There a rep with no kill whose first shot came before he saw the killer ends
"blind_fire"; a missed_unseen with him never STILL_U from his spot ends "no_swing". Both are misses (ladder,
tries, hints). Every rep row logs "moved_u", "fight_s" (cue to the killer's fight, null none), "trade_s" (its
window) and "from_sight" (a long swing: the window's extra time). Review 1797711430 (the slow killer fired 0.11-0.47 s
after saw_s on spot 2): since idea 1797711430-2 every rep's killer clock starts at mutual sight, his sight and the
killer's own trace to him, so fight_s is at least his react time after saw_s, or after 1 s of an open line he never
turned to (coach.tradeseen.clock; coach.tradekiller checks the shot). score() counts both next to traded_pct; line() is the coach's report line.
"""
from __future__ import annotations

from coach import tradekiller, tradeseen

NO_SWING, BLIND_FIRE = "no_swing", "blind_fire"
RESULTS = (NO_SWING, BLIND_FIRE)
LONG_U = 100.0                 # TradeDrill.Sight.cs LongU
PER_U = 250.0                  # ... PerU
STILL_U = 50.0                 # ... StillU
SLOW_REACT_S, TOP_REACT_S = 1.0, 0.4   # the killer's hold: slow stage, full speed (coach.tradedrill REACT_S)
FIGHT_TOL_S = 0.1
LOGGED = ("every rep logged moved_u, fight_s, trade_s and from_sight; the killer fought no sooner than his react time "
          "after he saw him, the window the session's (longer on a long swing)")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def score(reps: list[dict]) -> dict:
    """The counted reps' no_swing and blind_fire."""
    return {k: sum(r.get("result") == k for r in reps) for k in RESULTS}


def line(g: dict) -> str | None:
    """The coach's report line for a trade session's score `g`, None without either."""
    if not (g.get(NO_SWING) or g.get(BLIND_FIRE)):
        return None
    pct = g.get("traded_pct")
    return (f"traded {pct if pct is not None else '-'} % of full-speed reps; "
            f"{g.get(NO_SWING, 0)} never swung (no_swing), {g.get(BLIND_FIRE, 0)} shot before seeing him (blind_fire)")


def window(swing_u: object, trade_s: float) -> float:
    """A rep's trade window by its swing."""
    return round(trade_s + (round(swing_u) / PER_U if _num(swing_u) and swing_u > LONG_U else 0.0), 2)  # type: ignore[operator]


def fine(r: dict, trade_s: float) -> bool:
    """A rep row's sight fields as the plugin gives them; the killer's fight no sooner than his react time after his clock."""
    if not (_num(r.get("moved_u")) and r["moved_u"] >= 0 and isinstance(r.get("from_sight"), bool)
            and (r.get("fight_s") is None or _num(r.get("fight_s")))):
        return False
    if r.get("trade_s") != window(r.get("swing_u"), trade_s) or r["from_sight"] is not (window(r.get("swing_u"), 0) > 0):
        return False
    react = TOP_REACT_S if r.get("stage", 1) else SLOW_REACT_S
    return r["fight_s"] is None or (t := tradeseen.clock(r)) is not None and r["fight_s"] - t >= react - FIGHT_TOL_S


def checks(reps: list[dict], trade_s: float) -> list[tuple[str, bool]]:
    """The self-test's: every rep's sight fields, and a fight seen."""
    return [(LOGGED, bool(reps) and all(fine(r, trade_s) for r in reps) and any(_num(r.get("fight_s")) for r in reps)),
            *tradeseen.checks(reps), *tradekiller.checks(reps)]
