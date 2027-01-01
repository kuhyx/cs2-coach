"""How much of the day a lead-in that is a share of it takes (drills.json "lead_share": Trade, then Peeks),
and its fewest minutes.

Review 1798830540 (idea 4): trade took half of the merged drill while it last scored 91.6 % against its 60
and peeks 38.8 % and 27.8 % against 55, so half the time went to the part he already passed. A drill's
"lead_small" {share, least, at, back_under} gives the lead-in that smaller share once a session of it
scored "at" or more, until one scores under "back_under", and only while the drill's own last session is
under its gate. Decided from the logged sessions at every start, so nothing new is stored.
"""
from __future__ import annotations

from coach.weekhours import gated, passes


def pick(d: dict, lead: dict, sessions: list[dict]) -> tuple[float, int]:
    """(the share of the day, the fewest minutes) of `lead`, the lead-in of drill `d`."""
    full, small = (d["lead_share"], lead["minutes"]), d.get("lead_small")
    if not small:
        return full
    own = _scores(d["id"], sessions)
    if not own or passes(d, own[-1]):  # never measured, or passing too: no reason to favour it
        return full
    ahead = False
    for v in _scores(lead["id"], sessions):  # oldest first: between the two bounds it stays as it was
        if v >= small["at"]:
            ahead = True
        elif v < small["back_under"]:
            ahead = False
    return (small["share"], small["least"]) if ahead else full


def _scores(drill_id: str, sessions: list[dict]) -> list[float]:
    """The drill's logged scores that count toward its gate, oldest first (coach.weekhours.gate_passed's
    order and filter)."""
    mine = (s for s in sessions if s.get("drill") == drill_id and gated(s))
    return [s["value"] for s in sorted(mine, key=lambda s: s.get("date") or "")
            if isinstance(s.get("value"), int | float)]
