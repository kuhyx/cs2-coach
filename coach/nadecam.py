"""The landing view sees the landing (review 1798457114: at Church the eye was in a stone wall, f12; on A Long
and Banana, f01 and f10, the white flight line ran at the camera and the view fell, the landing out of it).

NadeDrill LandCam.cs picks the eye (30, 45, 90 deg to a side of the flight, above, low), NadeDrill.CamHold.cs
traces it, holds the pawn there and writes on each throw's row "cam_clear" (a trace from the eye to the
landing; null: no landing view), "cam_u" (units away), "cam_side" (degrees to the side; null: above),
"cam_line" (degrees from the picture's middle to the white line; null: none left) and "cam_slip" (units the
pawn of the view before got off its place). evidence() counts the blocked views for the review.

Self-test: stage() gives the plugin landings to pick an eye for, one {"event": "cam_probe"} row each: BOXED
(staged walls, checked here with a ray of our own, and a recorded flight that came back off a wall by Banana
across the first eye's view) and the test map's book bursts in its real geometry.
tools/peekserver/nadecam.py does REAL, the review's three landings and their recorded flights, on de_inferno.
"""
from __future__ import annotations

import math

EVENT = "cam_probe"
MIN_U, LINE_DEG = 120.0, 20.0   # LandCam.Min; the white line this far off the middle
SLIP = 1.0   # the pawn held within: measured 0.2 u at normal speed and at the test's 8x, one tick's fall (800 / 64 / 64)
BIG = 500
WALL_R, WALL_L = [-BIG, -60, -10, BIG, -50, BIG], [-BIG, 50, -10, BIG, 60, BIG]
AT, DIR = [0.0, 0.0, 0.0], [1.0, 0.0]
BOXED = [
    {"label": "open", "at": AT, "dir": DIR, "boxes": []},
    {"label": "wall right", "at": AT, "dir": DIR, "boxes": [WALL_R]},
    {"label": "wall left", "at": AT, "dir": DIR, "boxes": [WALL_L]},
    {"label": "corner", "at": AT, "dir": DIR, "boxes": [WALL_R, [-60, -BIG, -10, -50, BIG, BIG]]},
    {"label": "alley", "at": AT, "dir": DIR, "boxes": [WALL_R, WALL_L]},
    {"label": "low roof", "at": AT, "dir": DIR, "boxes": [[-BIG, -BIG, 100, BIG, BIG, 110]]},
    {"label": "back off a wall", "at": [1046.3, 2653.5, 135.0], "dir": [0.819, -0.574], "bounce": [909.7, 2799.1, 188.6], "boxes": [],
     "line": [[334, 1652, 254], [403, 1789, 339], [471, 1926, 400], [540, 2063, 435], [609, 2199, 445], [677, 2336, 429], [746, 2473, 388], [815, 2610, 322], [883, 2746, 231], [898, 2777, 207], [906, 2792, 195], [927, 2779, 222], [949, 2755, 242], [974, 2727, 237], [994, 2704, 210], [1009, 2687, 177], [1018, 2677, 153], [1022, 2673, 141], [1046, 2654, 137]]},
    {"label": "every way short", "at": AT, "dir": DIR,
     "boxes": [WALL_R, WALL_L, [-60, -BIG, -10, -50, BIG, BIG], [-BIG, -BIG, 70, BIG, BIG, 80]]},
]
SHORT = "every way short"
REAL = [
    {"label": "A Long (f01)", "at": [1529.4, 280.9, 132.5], "dir": [0.75, -0.662], "bounce": [1154.2, 601.9, 403.3],
     "line": [[719, 235, 162], [797, 301, 230], [874, 367, 288], [951, 433, 335], [1028, 499, 370], [1106, 565, 394], [1180, 580, 404], [1241, 528, 380], [1293, 483, 332], [1345, 439, 259], [1380, 409, 196], [1417, 378, 142], [1461, 340, 187], [1505, 302, 141], [1529, 281, 133]]},
    {"label": "Banana (f10)", "at": [773.1, 1909.5, 138.0], "dir": [0.287, -0.958], "bounce": [676.7, 2335.5, 391.7],
     "line": [[287, 1558, 193], [333, 1651, 258], [380, 1744, 312], [426, 1838, 355], [473, 1931, 387], [520, 2024, 407], [566, 2117, 416], [613, 2211, 414], [659, 2304, 400], [687, 2290, 375], [703, 2221, 329], [718, 2152, 258], [728, 2107, 196], [739, 2062, 150], [752, 2001, 191], [765, 1944, 140], [773, 1912, 140]]},
    {"label": "Church bounce (f12)", "at": [809.9, 3165.4, 162.0], "dir": [0.1, -0.995], "bounce": [948.9, 3046.4, 439.5],
     "line": [[1098, 3286, 212], [1052, 3210, 295], [1005, 3134, 367], [959, 3058, 428], [916, 3101, 462], [874, 3169, 451], [837, 3229, 404], [806, 3280, 336], [807, 3245, 261], [808, 3203, 243], [809, 3184, 164]]},
]


def stage(mp: str = "de_dust2") -> list[dict]:
    """BOXED and `mp`'s book bursts, each reached from where it is thrown."""
    from coach import nadedrill   # it reads the match data: only the self-test needs it
    out = list(BOXED)
    for e in (e for e in nadedrill.load_book().get(mp, []) if e.get("pos") and e.get("land")):
        d = [b - a for a, b in zip(e["pos"][:2], e["land"][:2])]
        if (n := math.hypot(*d)) > 1:
            out.append({"label": f"book {len(out)}", "at": e["land"], "dir": [d[0] / n, d[1] / n]})
    return out


def sees(eye: list[float], at: list[float], boxes: list[list[float]]) -> bool:
    """No box is on the way from eye to at."""
    for b in boxes:
        lo, hi = 0.0, 1.0
        for i in range(3):
            d = at[i] - eye[i] or 1e-9
            p, q = sorted(((b[i] - eye[i]) / d, (b[i + 3] - eye[i]) / d))
            lo, hi = max(lo, p), min(hi, q)
        if lo <= hi:
            return False
    return True


def _off(r: dict) -> bool:
    return r.get("cam_line") is None or r["cam_line"] >= LINE_DEG


def probe_checks(rows: list[dict], staged: list[dict]) -> list[tuple[str, bool]]:
    got = {r["label"]: r for r in rows if r.get("event") == EVENT}
    bad = [p["label"] for p in staged if not (r := got.get(p["label"])) or not r["cam_clear"] or not _off(r)
           or not sees(r["eye"], p["at"], p.get("boxes") or []) or r["cam_u"] < MIN_U and p["label"] != SHORT and "boxes" in p]
    return [(f"every staged landing got an eye that sees it, off the flight line ({len(got)} landings, bad: {bad[:6]})", bool(got) and not bad)]


def checks(rows: list[dict], staged: list[dict] | None = None) -> list[tuple[str, bool]]:
    """`rows`: every row of the self-test; `staged`: its landings (None: stage())."""
    ev = evidence(rows)
    slips = [r["cam_slip"] for r in rows if r.get("cam_slip") is not None]
    return [*probe_checks(rows, staged or stage()),
            (f"every landing view saw its landing by a trace, the white line off its middle ({ev})",
             ev["landing_views"] > 0 and not ev["landing_views_blocked"] and all(_off(r) for r in rows if "landed" in r)),
            (f"the camera stayed on its place over the landing (at worst {max(slips, default=None)} u off)",
             bool(slips) and max(slips) <= SLIP)]


def evidence(rows: list[dict]) -> dict:
    """The review's numbers: landing views, those with a wall in the way, and which."""
    views = [r for r in rows if "landed" in r and r.get("cam_clear") is not None]
    blocked = [str(r.get("label")) for r in views if not r["cam_clear"]]
    return {"landing_views": len(views), "landing_views_blocked": len(blocked), "blocked_at": sorted(set(blocked))}
