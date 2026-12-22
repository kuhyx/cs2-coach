"""Trade drill: his stop on every first shot (plugins/TradeDrill/TradeDrill.Stop.cs).

Review 1797606066: 0 % counter-strafes, 40 % of his first shots moving in the demo; at t 156.91 he fired the AK
holding A and died with 2 hits, and the rep rows had no speed or stop. The peeks drill's judge
(plugins/PeekReplay/FirstStop.cs, linked into TradeDrill) takes his first shot after the cue: each rep row
logs "speed", "limit" (his gun's accurate speed, coach.peekreplay.limit), "moving" (over it), "stop" (one of
coach.peekreplay.STOPS) and "stop_ms" (the stop to the shot). A kill opened by a shot on the move (moving, or
a release under coach.peektest.RELEASE_MIN_MS after the stop, as peeks' won_moving) is TRADED_MOVING: no
trade, it doesn't count toward the spot's trades. score() gives counter_pct and moving_pct of the reps with a
first shot. The self-test pushes the bot playing him until a rep ends TRADED_MOVING and holds it still on the
others.
"""
from __future__ import annotations

from coach import firststop
from coach.peekreplay import STOPS
from coach.peektest import RELEASE_MIN_MS

TRADED_MOVING = "traded_moving"
TEST_PUSH_V = 250.0     # the self-test's pushed rep: the bot playing him this fast sideways
LOGGED = "every rep with a first shot logged his speed, the gun's limit and how he stopped; no other rep did"
MOVED = f"a kill opened by a moving first shot was {TRADED_MOVING}, no trade"
EXACT = f"a kill was {TRADED_MOVING} exactly when its first shot moved or was released under {RELEASE_MIN_MS} ms after the stop"


def shot(reps: list[dict]) -> list[dict]:
    """The reps with a first shot logged (rows before the stop was: none)."""
    return [r for r in reps if r.get("stop") is not None]


def on_the_move(r: dict) -> bool:
    """The first shot was on the move: moving, or released too soon after the stop (FirstStop.Moving)."""
    return r.get("stop") == "moving" or r.get("stop") == "release" and (r.get("stop_ms") or 0) < RELEASE_MIN_MS


def stop_score(reps: list[dict]) -> dict:
    """counter_pct and moving_pct of the reps with a first shot, each stop's count, the trades on the move."""
    s = shot(reps)
    stops = {k: sum(r["stop"] == k for r in s) for k in STOPS}
    return {"shots": len(s), "stops": stops, "traded_moving": sum(r.get("result") == TRADED_MOVING for r in reps),
            "counter_pct": round(100 * stops["counter"] / len(s), 1) if s else None,
            "moving_pct": round(100 * stops["moving"] / len(s), 1) if s else None}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's stop checks over its rep rows."""
    s = shot(reps)
    kills = [r for r in reps if r.get("result") in ("traded", TRADED_MOVING)]
    return [
        (LOGGED, bool(s) and all(isinstance(r.get("speed"), (int, float)) and (r.get("limit") or 0) > 0
                                 and r["stop"] in STOPS and r.get("moving") is (r["speed"] > r["limit"]) is (r["stop"] == "moving")
                                 for r in s)
         and all(r.get("speed") is None for r in reps if r.get("first_shot_s") is None)
         and all(r.get("stop") is not None for r in reps if r.get("first_shot_s") is not None)),
        (MOVED, any(r["result"] == TRADED_MOVING and r.get("moving") is True and r.get("traded") is False for r in kills)),
        (EXACT, bool(kills) and all((r["result"] == TRADED_MOVING) is on_the_move(r) for r in kills)),
        *firststop.checks(reps),  # the counter rule (FirstStop.cs)
    ]
