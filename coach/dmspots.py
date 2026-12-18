"""Where he fired on the move in deathmatch (session review idea 1797584299-2: 70 kills lost to
moving openings at real DM angles, while the strafe drill used fixed spots).

GSI's player_position (coach.cs2ctl's cfg) gives each sample his feet ("pos") and view ("fwd",
a unit vector); the input log gives his first shots and their class (coach.inputs). Each
first shot classed moving or release gets the nearest sample of him on the live map within
NEAR_S (GSI posts at most every 0.5 s while he moves) as

    {"t", "map", "pos": [x, y, z], "fwd": [x, y, z], "gun", "class"}

coach.dmdrill.judge puts them in the evidence as "moving_at" (kept in data/history.jsonl);
coach.strafeseed groups them into strafe drill spots. No enemy position: GSI has none, so the
StrafeDrill plugin traces along his view for the bot's place."""
from __future__ import annotations

import bisect

from coach.session_math import on_live

NEAR_S = 0.6       # a sample this close to the shot (s) is where he stood
CLASSES = ("moving", "release")


def moving_at(a: dict, shots: list[tuple[float, str]], samples: list[dict]) -> list[dict]:
    """His moving and release first shots (`shots`: (unix time, class), in time order) at the
    nearest sample of him with a position, in play on the drill's map."""
    mine = [s for s in samples if s.get("me") and s.get("pos") and s.get("fwd") and on_live(a, s)]
    ts = [s["t"] for s in mine]
    out = []
    for t, c in shots:
        i = bisect.bisect_left(ts, t)
        near = min(mine[max(0, i - 1):i + 1], key=lambda s: abs(s["t"] - t), default=None)
        if c in CLASSES and near and abs(near["t"] - t) <= NEAR_S:
            out.append({"t": round(t, 2), "map": near.get("map"), "pos": near["pos"], "fwd": near["fwd"],
                        "gun": near.get("gun"), "class": c})
    return out
