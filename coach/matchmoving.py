"""Where he fired on the move in a match: place, view and gun of each moving first shot.

The strafe drill seeds spots from his moving shots (coach.strafeseed, idea 1797584299-2).
They used to come from deathmatch through GSI's player_position, which CS2 does not send
for the player's own view: all 301 kept samples had none, so no spot was ever seeded. A DM
demo cannot be recorded either (record is cheat-protected). His match demos have the place
and view on every weapon_fire, so coach.analyze keeps them in the match report as
"moving_at". No enemy position: the StrafeDrill plugin traces along his view for the bot's
place."""
from __future__ import annotations

import math

import pandas as pd


def rows(shots: pd.DataFrame) -> list[dict]:
    """`shots`: weapon_fire rows (player props throws.FIRE_PROPS). One
    {"pos": [x, y, z], "fwd": [x, y, z], "gun"} each; a shot with no position is left out."""
    out = []
    for s in shots.to_dict("records"):
        v = [s.get(f"user_{k}") for k in ("X", "Y", "Z", "yaw", "pitch")]
        if any(pd.isna(c) for c in v):
            continue
        x, y, z, yaw, pitch = map(float, v)
        cy, p = math.radians(yaw), math.radians(pitch)  # CS2's pitch is positive downwards
        out.append({"pos": [round(x, 1), round(y, 1), round(z, 1)],
                    "fwd": [round(c, 4) for c in (math.cos(p) * math.cos(cy), math.cos(p) * math.sin(cy), -math.sin(p))],
                    "gun": str(s["weapon"])})
    return out
