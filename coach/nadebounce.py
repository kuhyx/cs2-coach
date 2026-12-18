"""The lineups drill's self-test of a throw that bounces back off the wall in front of him (the
plugin's Bounce.cs; review 1797595598: 10 of his 13 hold-W window smokes burst in T spawn, 2300
to 2650 u short of the window, and the result only said "17.2° down" or "jump").

coach.nadetest stages BOUNCE, a copy of the first spot aimed PITCH down (at the floor at his
feet): every throw of it bursts or rests by his release, short of its target, so its rows are
"bounced" with "bounce_at" (the first bounce, else the burst), and no row without "bounced" has
one. Its why stays the plugin's (Spot.Why); the result's second line is Bounce.Text instead.
"""
from __future__ import annotations

BOUNCE = " (bounce)"   # the staged copy's label ends so
PITCH = 89.0           # degrees down: straight at the floor


def stage(first: dict) -> dict:
    """The first spot again, thrown at the floor at his feet."""
    return {**first, "label": first["label"] + BOUNCE, "ang": [PITCH, first["ang"][1]]}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows (with "landed")."""
    back = [r for r in rows if str(r.get("label")).endswith(BOUNCE) and r.get("how") != "stuck"]
    return [("a throw at the floor at his feet bounced back: \"bounced\" with bounce_at, a miss; no other result has bounce_at",
             bool(back) and all(r.get("result") == "bounced" and not r["landed"] and isinstance(r.get("bounce_at"), list)
                                and len(r["bounce_at"]) == 3 for r in back)
             and all((r.get("result") == "bounced") == isinstance(r.get("bounce_at"), list) for r in rows))]
