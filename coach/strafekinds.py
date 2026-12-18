"""The strafe drill's two kinds of rep, told apart (review 1797522606-5).

In DM many of his first shots come as he walks forward around a corner, while the strafe drill
only trained A/D stops. StrafeDrill now also plays W reps (StrafeDrill.Forward.cs): the screen
says W, he walks forward at the killer, the bot comes in ahead, and the counter-strafe is a tap
of S. Each row has "kind": "ad" (strafe A-D, the counter A or D) or "w" (walk W, the counter S);
rows from before have none and were A-D. Both count in the same counter_pct; score() adds the
two counter rates apart. Never mixed (kuhy, 2026-12-18: "I get easily confused"): W reps come only
as the W block, a session's second half, once his A-D gate passed (unlocked(): session "w_block").
"""
from __future__ import annotations

KINDS = {"ad": "counter_ad_pct", "w": "counter_ws_pct"}


def kind(r: dict) -> str:
    return "w" if r.get("kind") == "w" else "ad"


def split(judged: list[dict], enough: bool) -> dict:
    """counter_ad_pct and counter_ws_pct: counter-strafed first shots of each kind's judged reps
    (a first shot or parked), as counter_pct (None while too few reps or none of that kind);
    "forward_reps": the W reps judged."""
    out: dict = {"forward_reps": sum(kind(r) == "w" for r in judged)}
    for k, key in KINDS.items():
        rs = [r for r in judged if kind(r) == k]
        counter = sum(r["stop"] == "counter" and r.get("moving") is False for r in rs)
        out[key] = round(100 * counter / len(rs), 1) if rs and enough else None
    return out


def unlocked() -> bool:
    """His A-D gate passed (coach.today.gate_passed, the plan's pass_streak): W reps from now on."""
    from coach import today
    from coach.gui_data import load_tracker, plan
    p = plan()
    d = next(x for x in p["drills"] if x["id"] == "strafe")
    return today.gate_passed(d, load_tracker()["sessions"], p.get("pass_streak", 3))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: at its far spot a W rep, judged by W/S (an S tap while walking forward), and
    the W reps a block after the A-D ones, never mixed (in row order)."""
    w = [r for r in reps if r.get("kind") == "w"]
    first = next((i for i, r in enumerate(reps) if r.get("kind") == "w"), len(reps))
    return [("a forward-peek (W) rep was played at a far spot, an S tap read, after the A-D reps as a block",
             any((r.get("taps") or 0) > 0 and r.get("stop") for r in w)
             and all(r.get("dist", 0) >= 400 for r in w) and any(kind(r) == "ad" for r in reps)
             and not any(kind(r) == "ad" for r in reps[first:]))]
