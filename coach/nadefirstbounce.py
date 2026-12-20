"""The lineups drill's self-test of where a throw first touched the ground (the plugin's
FirstBounce.cs; review 1797771266: his HE bursts 90-117 u off, after the roll and the fuse, could
not tell him whether his throw was right).

Every throw row has "first_bounce", the projectile's first contact ([x, y, z], null when it never
touched), and "first_bounce_off", its signed distance from the spot's book "first_bounce" along
the throw (null without one). coach.nadetest gives the BOUNCE copy (coach.nadebounce: thrown at
the floor at his feet, so it always bounces) a book first bounce at his feet: its rows have both.
"""
from __future__ import annotations

from coach.nadebounce import BOUNCE

NEAR = 200.0   # units: a throw at the floor at his feet first bounces this close to them


def stage(spot: dict) -> dict:
    """`spot` with a book first bounce at his feet."""
    return {**spot, "first_bounce": list(spot["pos"])}


def _point(v: object) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) for c in v)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows (with "landed")."""
    thrown = [r for r in rows if r.get("how") != "stuck"]
    staged = [r for r in thrown if str(r.get("label")).endswith(BOUNCE)]
    return [("every throw logged its first bounce (null or a point), a stuck one none; the one at his feet "
             "first bounced by them, its first_bounce_off from the book's there, no spot without a book one has it",
             bool(staged) and all(r.get("first_bounce") is None or _point(r.get("first_bounce")) for r in thrown)
             and all(r.get("first_bounce") is None and r.get("first_bounce_off") is None for r in rows if r.get("how") == "stuck")
             and all(_point(r.get("first_bounce")) and isinstance(r.get("first_bounce_off"), (int, float))
                     and abs(r["first_bounce_off"]) <= NEAR for r in staged))]
