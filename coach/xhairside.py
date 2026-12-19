"""Which way in the bot came from, in the xhair drill's rows (idea 1797709033595-0).

An angle spot's rep logs "from": "killer" (where the match killer stood) or "decoy" (the second
way in, coach.xhairdecoy). score() reports the win rate of each side: a rep then shows whether he
checked both ways, because he can't win it by learning one side. The self-test's check needs both
sides seen.

A spot is won only when both sides are (idea 1797710123230-0, round review 1797710123230: round 22,
short 94 degrees off while he watched the smoke, the third time after rounds 2 and 10): a spot whose
rows say "from" passes the spot check (coach.xhairscore spots_ok, so the gate) only when the killer's
side and the decoy's each won at least SIDE_PCT % of their last SIDE_LAST reps. A side with no rep yet
is not won. The exception is a decoy that never fit open floor at that spot (no decoy rep, a
"from_fit": false), because then the bot only comes from the killer's side. He wins the spot by
picking a spot or an angle that covers both ways in, not by remembering one.
"""
from __future__ import annotations

SIDES = ("killer", "decoy")
SIDE_LAST = 4      # each side of an angle spot: at least SIDE_PCT % won over its last 4 reps
SIDE_PCT = 50.0


def sides(reps: list[dict]) -> dict[str, dict]:
    """Per side: reps, wins, % won (None without reps), over the rows that say where the bot came from."""
    from coach.xhairscore import won  # xhairscore imports this module
    out = {}
    for side in SIDES:
        rs = [r for r in reps if r.get("from") == side]
        w = sum(map(won, rs))
        out[side] = {"reps": len(rs), "won": w, "pct": round(100 * w / len(rs), 1) if rs else None}
    return out


def spot_sides(rs: list[dict]) -> dict | None:
    """One spot's reps `rs`: each side's last SIDE_LAST (reps, % won), the sides it is held to
    ("need") and whether every one of them is at SIDE_PCT % or better ("ok"); None: no row says "from"."""
    from coach.xhairscore import won
    if not any("from" in r for r in rs):
        return None
    out: dict = {}
    for side in SIDES:
        last = [r for r in rs if r.get("from") == side][-SIDE_LAST:]
        out[side] = {"last": len(last), "pct": round(100 * sum(map(won, last)) / len(last), 1) if last else None}
    unfit = not out["decoy"]["last"] and any(r.get("from_fit") is False for r in rs)
    out["need"] = ["killer"] if unfit else list(SIDES)
    out["ok"] = all(out[s]["pct"] is not None and out[s]["pct"] >= SIDE_PCT for s in out["need"])
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's check: every row with a "from" says killer or decoy, and both were seen."""
    seen = [r["from"] for r in reps if "from" in r]
    return [("an angle spot's rep logs where the bot came from (killer|decoy), both seen",
             bool(seen) and all(f in SIDES for f in seen) and set(seen) == set(SIDES))]
