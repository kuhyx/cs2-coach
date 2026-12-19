"""Which way in the bot came from, in the xhair drill's rows (idea 1797709033595-0).

An angle spot's rep logs "from": "killer" (where the match killer stood) or "decoy" (the second
way in, coach.xhairdecoy). score() reports the win rate of each side: a rep then shows whether he
checked both ways, because he can't win it by learning one side. The self-test's check needs both
sides seen.
"""
from __future__ import annotations

SIDES = ("killer", "decoy")


def sides(reps: list[dict]) -> dict[str, dict]:
    """Per side: reps, wins, % won (None without reps), over the rows that say where the bot came from."""
    from coach.xhairscore import won  # xhairscore imports this module
    out = {}
    for side in SIDES:
        rs = [r for r in reps if r.get("from") == side]
        w = sum(map(won, rs))
        out[side] = {"reps": len(rs), "won": w, "pct": round(100 * w / len(rs), 1) if rs else None}
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's check: every row with a "from" says killer or decoy, and both were seen."""
    seen = [r["from"] for r in reps if "from" in r]
    return [("an angle spot's rep logs where the bot came from (killer|decoy), both seen",
             bool(seen) and all(f in SIDES for f in seen) and set(seen) == set(SIDES))]
