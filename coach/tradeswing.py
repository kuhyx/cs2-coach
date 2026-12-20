"""Trade drill: where to swing when the killer is out of sight from his spot (plugins/TradeDrill/Swing.cs).

Review 1797609737: spot 2 (Bombsite A, killer on Short Stairs) had 7 missed_unseen in 20 reps, 4 of them with the
red line on; from under the wall he had no line of sight to it, and even his trades there took 1.94-2.91 s to first
sight. The plugin traces his eye to the killer's head at each spot's first rep; blocked, the nearest point within
MAX_U he can walk to and see him from is the spot's swing point (16 u grid). A hinted rep shows it as a green ring
and "swing 120 u right to see him". Each rep row logs "los_from_start" (null: no trace) and "swing_u" (0 in sight,
null none found). sight() reports saw_s per spot with them, so a slow swing (in sight, or a short swing, and still
a late saw_s) can be told from no line of sight.
"""
from __future__ import annotations

from coach.xhairscore import median

MAX_U = 250.0                  # Swing.MaxU
GRID_U = 16.0                  # Swing.Grid
LOGGED = "every rep logged los_from_start and swing_u: 0 in sight, a number within 250 u or null when out of sight"
PROBED = "the map's real spots were traced: one out of sight from the start got a swing point within 250 u"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def sight(reps: list[dict]) -> list[dict]:
    """Per spot (in spot order): its reps, median saw_s, its missed_unseen (and no_swing), los_from_start and swing_u (its last
    rep's)."""
    out: dict[object, dict] = {}
    for r in reps:
        if "los_from_start" not in r:
            continue
        o = out.setdefault(r.get("spot"), {"spot": r.get("spot"), "label": r.get("label"), "reps": 0, "unseen": 0, "saws": []})
        o["reps"] += 1
        o["unseen"] += r.get("result") in ("missed_unseen", "no_swing")  # no_swing: coach.tradesight
        if _num(r.get("saw_s")):
            o["saws"].append(r["saw_s"])
        o["los_from_start"], o["swing_u"] = r["los_from_start"], r.get("swing_u")
    return [{k: v for k, v in o.items() if k != "saws"} | {"saw_s": median(o["saws"])}
            for _, o in sorted(out.items(), key=lambda kv: (not _num(kv[0]), kv[0] if _num(kv[0]) else 0))]


def fine(r: dict) -> bool:
    """A row's sight fields as the plugin gives them."""
    los, u = r.get("los_from_start"), r.get("swing_u")
    if los is True:
        return u == 0
    return los is False and (u is None or (_num(u) and 0 < u <= MAX_U + GRID_U))


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: its reps' sight fields, and its probes of the map's real spots."""
    reps = [r for r in rows if "result" in r]
    probes = [r for r in rows if r.get("event") == "swing_probe"]
    return [(LOGGED, bool(reps) and all(fine(r) for r in reps)),
            (PROBED, bool(probes) and all(fine(r) for r in probes)
             and any(r["los_from_start"] is False and _num(r.get("swing_u")) for r in probes))]


def probes(real: list[dict]) -> list[dict]:
    """The self-test's probes: the map's real spots, his feet and the killer's."""
    return [{"label": s.get("label", ""), "me": s["me"]["pos"], "killer": s["killer"]["pos"]} for s in real]
