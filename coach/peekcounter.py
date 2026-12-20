"""The peek drill's counter-strafe check: information only (review 1797684756: of his stops from movement
only 25 % were counter-strafes, release stops 18.6 % of his first shots; moving first shots were already low,
so the next step is a cleaner stop). Ports the DM check (coach.dmcounter, idea 1797520982-1) without its hold:
here it never touches head_first_pct or the gate, it is only shown.

of(score) reads the stops coach.peekreplay.score counted (counter, release, moving: "still" had no move to
stop) and gives "counter_of_moving_stops_pct" (counter / (counter + release + moving), None with no stops from
movement) and "checks", the dmdrill check format with "info": True and "ok" None while unmeasured. line() is
the end report's (coach.review) line: head first, moving and counter-strafes together.
"""
from __future__ import annotations

COUNTER_MIN = 30.0   # % counter-strafed of his stops from movement
CHECK = "counter-strafed stops (% of stops from movement)"
FROM_MOVEMENT = ("counter", "release", "moving")


def of(g: dict) -> dict:
    """The score's counter-strafe share of stops from movement and its information-only check."""
    stops = g.get("stops") or {}
    moved = sum(stops.get(k, 0) for k in FROM_MOVEMENT)
    value = round(100 * stops.get("counter", 0) / moved, 1) if moved else None
    ok = None if value is None else value >= COUNTER_MIN
    return {"counter_of_moving_stops_pct": value,
            "checks": [{"what": CHECK, "value": value, "limit": COUNTER_MIN, "higher": True, "ok": ok, "info": True}]}


def line(g: dict) -> str | None:
    """"head first 60.0 %, moving 12.5 %, counter-strafes 25.0 % of stops from movement (info, 30.0 % wanted)", or
    None while no stop from movement was measured."""
    if (c := g.get("counter_of_moving_stops_pct")) is None:
        return None
    return (f"head first {g.get('head_first_pct')} %, moving {g.get('moving_pct')} %, counter-strafes {c} % of stops "
            f"from movement ({'info, kept' if c >= COUNTER_MIN else f'info, {COUNTER_MIN} % wanted'})")
