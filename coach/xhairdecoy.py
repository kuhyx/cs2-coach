"""The xhair drill's decoy: an angle spot's second way in (idea 1797709033595-0, round review
1797709033595: Upper Tunnel on Dust2, "I did not consider lower tunnel rush at all": the P90 came
from lower tunnel while he watched the B tunnel exit; twice his notes blamed a second way in he
wasn't watching).

An angle spot (match_deg over ANGLE_DEG, idea 1797509004-3) always sent the bot from the killer's
side, so after a few reps he knew where it came from and the drill stopped training the habit of
checking both. Now such a spot also carries a "decoy": a bot position along the line he WAS looking
in the match (his match yaw at contact). Every rep the plugin sends the bot from the killer's side
or the decoy's, 50/50, and the row logs "from": "killer"|"decoy" (plugins/XhairReplay/XhairReplay.Decoy.cs).

Offline there is no navmesh or trace, so the decoy written here is an estimate: from where he
starts, along that yaw, as far as the killer stood (his range, so height and angle cost the same
either way), on his floor level, facing him, the killer's gun and health. The plugin traces it on the
server: where a wall is in the way the point steps back toward him until a player fits on open floor
with a clear line from his eye (Decoy.cs); none fits: the rep is the killer's and the row says so
("from_fit": false). He must not learn the side from the screen: no HUD line, no flash.
"""
from __future__ import annotations

import math

ANGLE_DEG = 30.0   # the plugin's Aim.AngleDeg: a spot more than this off in the match is an angle spot
MIN_AHEAD = 200.0  # the decoy is never nearer than this along the ground (as xhairreplay.MIN_GROUND)


def contact_yaw(s: dict) -> float:
    """His view's yaw at contact in the match: the last frame of his path, else his start view."""
    frames = s.get("me_frames")
    return frames[-1][4] if frames else s["me"]["ang"][1]


def decoy(s: dict) -> dict:
    """The decoy side of spot `s`: its killer's gun and health at the point along his match yaw."""
    x, y, z = s["me"]["pos"]
    kx, ky = s["killer"]["pos"][:2]
    ahead = max(math.hypot(kx - x, ky - y), MIN_AHEAD)
    yaw = math.radians(contact_yaw(s))
    pos = [round(x + ahead * math.cos(yaw), 1), round(y + ahead * math.sin(yaw), 1), z]
    back = math.degrees(math.atan2(y - pos[1], x - pos[0]))  # facing him
    return s["killer"] | {"pos": pos, "ang": [0.0, round(back, 1)]}


def attach(s: dict) -> dict:
    """`s` with its decoy when it is an angle spot without one (a file written before this keeps its spots)."""
    if s.get("match_deg", 0) > ANGLE_DEG and "decoy" not in s:
        return s | {"decoy": decoy(s)}
    return s


STAGED = 2         # the self-test's angle spots: the plugin alternates killer, decoy over them


def staged(ss: list[dict]) -> list[dict]:
    """The self-test's angle spots: STAGED copies of the first spot of `ss`, labelled "(angle n)", their
    match_deg over ANGLE_DEG so each carries a decoy (the test bot's path walks the real spot's
    view, so the real decoy sits near the killer: both ways in are in his sight). [] without a spot."""
    if not ss:
        return []
    base = {k: v for k, v in ss[0].items() if k != "decoy"}
    return [attach(base | {"label": f"{base['label']} (angle {i})", "match_deg": ANGLE_DEG + 10.0 + i})
            for i in range(1, STAGED + 1)]
