"""The nade book for the phone's lineup drills (kuhy, 2026-12-29: "figure out a way to drill them
completely on the phone (without actually playing cs2)"): where he stands, where it lands and how it is
thrown, asked from memory on the radar.

The same lineups the drill on the server teaches (coach.nadedrill.load_book, teachable), in 1024 px radar
pixels as the callouts are, the ones he has thrown first. GET /api/lineups, kept on the phone:

    {"maps": {"de_mirage": [{"id", "nade": "smokegrenade" | "flashbang" | "molotov" | "hegrenade", "side",
     "name", "callout", "how": "stand still, jumpthrow", "thrown": his throws, "pos": [x, y], "land": [x, y],
     "pos_lower", "land_lower": on the lower floor's radar}, ...]}}
"""
from __future__ import annotations

from collections import Counter

from coach import nadedrill, nadeplan, radar


def _px(ov: dict, p: list[float]) -> tuple[list[float], bool]:
    """A world point on the radar, and whether it is on the lower floor's."""
    x, y = (p[0] - ov["pos_x"]) / ov["scale"], (ov["pos_y"] - p[1]) / ov["scale"]
    return [round(x, 1), round(y, 1)], "lower_below" in ov and p[2] < ov["lower_below"]


def row(ov: dict, e: dict, thrown: int) -> dict:
    (pos, pos_lower), (land, land_lower) = _px(ov, e["pos"]), _px(ov, e["land"])
    return {"id": e["id"], "nade": nadedrill.kind(e["nade"]), "side": e["side"], "name": nadedrill.title(e["name"]),
            "callout": e.get("callout") or e["name"], "how": nadedrill.how_text(e), "thrown": thrown,
            "pos": pos, "pos_lower": pos_lower, "land": land, "land_lower": land_lower}


def load() -> dict:
    """Every map with a radar; the lineups he threw most first, then the book's order."""
    ovs, out = radar.overviews(), {}
    for mp, es in nadedrill.load_book().items():
        if mp not in ovs:
            continue
        thrown = Counter(r["label"] for r in nadeplan.past_rows(mp))
        rows = [row(ovs[mp], e, thrown[nadedrill.book_spot(mp, e)["label"]]) for e in es if nadedrill.teachable(e)]
        out[mp] = sorted(rows, key=lambda r: -r["thrown"])
    return {"maps": out}
