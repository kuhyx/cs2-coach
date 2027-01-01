"""Trade drill: no cue until his gun can fire (plugins/TradeDrill/TradeDrill.Gun.cs).

Review 1798832249: in lap 3 at Tunnel Stairs he had the knife out in the wait and got the P250 back about 0.3 s
before TRADE!; the killer fired 0.44 s after the cue and he died without a shot. Now the cue comes LEAD_S or more
after his gun can fire (the equip's own draw at the rep's start too; the knife held: not before he puts it away),
and the wait says "Gun out" while he has it away. A knife before the cue no longer marks the rep "knifed". Each
rep row logs "gun_ready_s" (the gun able to fire -> the cue; null: none in hand at the cue), "gun_held_s" (how
much later this put the cue, off cue_s to get the drawn one) and "gun_out" (he had it away in the wait). The
self-test's knifed rep gets its gun back in the wait and loses it again at the cue. Older rows have none of these.
"""
from __future__ import annotations

from coach import tradeknife

LEAD_S = 0.5            # the cue this long or more after his gun can fire
SPREAD_S = 0.5          # a moved cue is drawn over at least this
CAP_S = 5.0             # moved this far in all, the cue comes anyway
TEST_HELD_S = 1.0       # the self-test's knife rep: its cue this much later or more
TICK_S = 0.02
READY = f"every cue came {LEAD_S:g} s or more after his gun could fire (gun_ready_s)"
HELD = "the knife rep had gun_out and its cue waited for the gun (gun_held_s); no other rep had the gun out"


def num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def held_s(r: dict) -> float:
    """How much later the wait for his gun put the rep's cue (0 in a row from before)."""
    v = r.get("gun_held_s")
    return v if num(v) else 0  # type: ignore[return-value]


def ready_ok(reps: list[dict]) -> bool:
    return bool(reps) and all(num(r.get("gun_ready_s")) and r["gun_ready_s"] >= LEAD_S - TICK_S for r in reps)


def held_ok(reps: list[dict]) -> bool:
    k = tradeknife.TEST_REP
    return (len(reps) > k and held_s(reps[k]) >= TEST_HELD_S
            and [i for i, r in enumerate(reps) if r.get("gun_out")] == [k])


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's gun checks over its rep rows."""
    return [(READY, ready_ok(reps)), (HELD, held_ok(reps))]
