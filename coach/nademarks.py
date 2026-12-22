"""Where to throw, in the lineups drill's self-test (kuhy, 2026-12-20: molotov and HE lineups "often
do not show at all").

The aim cross stops short of a wall in front of his eye (AimWall.cs); every row's "aim_at" is how far
along the lineup's angles it is drawn. The self-test stages SPOT, the Dust2 HE he throws from a
window, its angles into the frame a few units from his eye, at learn."""
from __future__ import annotations

SPOT, WALL = "CT B Site HE From B Window(Ninja)", " (wall) (learn)"
OPEN_U = 200.0   # the plugin's Spot.AimDist: nothing in front, nothing under


def stage(spots: list[dict]) -> list[dict]:
    """SPOT's lineup from `spots` (the map's), staged at learn; none when the map has none."""
    s = next((s for s in spots if s["nade"] == "hegrenade" and SPOT in s["label"]), None)
    return [{**s, "label": s["label"] + WALL, "stage": "learn"}] if s else []


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows."""
    at = [r.get("aim_at") for r in rows if str(r.get("label")).endswith(WALL)]
    return [("the aim cross of an HE aimed into a window frame stopped short of the wall (aim_at under 200 u), "
             f"one in the open kept its 200 u ({at})",
             bool(at) and all(x is not None and x < OPEN_U for x in at) and any(r.get("aim_at") == OPEN_U for r in rows))]
