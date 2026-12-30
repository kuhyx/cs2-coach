"""How close to the centre a lineup's landing burst (NadeDrill Edge.cs, review 1797758181: T B Rush
landed 65 to 69 u off, yaw 3° off the book, for about 30 laps and counted clean every time; Car
Bottom landed 9 to 12 u off, about 0.2° from a 291 u miss).

A landing is "centred" under SHARE of its ring's radius (gamelog.LAND_R), at most CAP_U units (a
flash's ring is 250 u: half of it would call T B Rush's 68 u centred), else "edge": the row's
"grade" (null: no landing). The HUD's result word says EDGE for LANDED on an edge landing, and the
line a miss's why takes names its bigger aim error, fix(): "aim 3.1° more RIGHT". A landing whose aim
sits within NEAR degrees of a missed or bounced aim of its lineup in the session says instead
near_miss(): "EDGE: 0.2° from a miss, aim 0.5° LOWER" (away from that miss). A miss whose why has a
jump, release-timing or click part is no such miss, aim_miss() (review 1798456040: a jumped CT Spawn
throw had the right aim, and 7 of his 10 centred landings after it were told to move off it). The row's "edge" is
that line (null: none); an edge one with the aim right and his feet off says where he stood
(coach.nadeedgestood). A retest counts as landed only if centred (coach.nadescore.clean).
lineups() gives the review each lineup's centred and edge landings and its closest landed aim to a
missed one ("landings").
"""
from __future__ import annotations

import math

from coach import gamelog, nadebox, nadeedgestood

SHARE, CAP_U = 0.5, 60.0   # the plugin's Edge.Share, Edge.CapU
NEAR = 0.5                 # Edge.Near: degrees from a missed aim
MIN = 0.5                  # Edge.Min: the smallest aim error named
MISS = ("missed", "bounced")
AXES = ("dpitch", "dyaw")


def _aim(r: dict) -> tuple[float, float] | None:
    return (r["dpitch"], r["dyaw"]) if all(isinstance(r.get(k), (int, float)) for k in AXES) else None


def aim_miss(r: dict) -> bool:
    """Edge.AimMiss: a miss or bounce whose why has no jump, release-timing or click part."""
    why = str(r.get("why") or "")
    return r.get("result") in MISS and not any(p in why for p in ("u/s", " the jump", "click, the lineup:"))


def centred(dist: float, nade: str) -> bool:
    """Edge.Centred with the ring of `nade`."""
    return dist < min(SHARE * gamelog.LAND_R[nade], CAP_U)


def _big(p: float, y: float) -> tuple[int, float]:
    return (1, y) if abs(y) > abs(p) else (0, p)


def fix(aim: tuple[float, float]) -> str | None:
    """Edge.Fix: an edge landing's bigger aim error as the fix (pitch + higher, yaw + more right)."""
    k, v = _big(*aim)
    if abs(v) <= MIN:
        return None
    return f"aim {abs(v):.1f}° " + (("HIGHER" if v > 0 else "LOWER") if k == 0 else ("more RIGHT" if v > 0 else "more LEFT"))


def _gap(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]))


def near_miss(missed: list[tuple[float, float]], aim: tuple[float, float]) -> str | None:
    """Edge.NearMiss: `aim` within NEAR of the nearest of `missed`, the fix away from it."""
    if not missed:
        return None
    m = min(missed, key=lambda x: _gap(x, aim))
    gap = _gap(m, aim)
    if gap > NEAR + 1e-9:
        return None
    k, v = _big(aim[0] - m[0], aim[1] - m[1])
    text = f"EDGE: {gap:.1f}° from a miss"
    if abs(v) < 0.05:
        return text
    return text + f", aim {NEAR:.1f}° " + (("LOWER" if v > 0 else "HIGHER") if k == 0 else ("more LEFT" if v > 0 else "more RIGHT"))


def expected(rows: list[dict], test: bool = True) -> list[tuple[str | None, str | None]]:
    """Per row (in order): its (grade, edge) as the plugin writes them (`test`: coach.nadecentre's, nadeexact's)."""
    from coach import nadecentre, nadeexact
    missed: dict[tuple, list] = {}
    out = []
    for r, box, (_, own), (_, ex) in zip(rows, nadebox.expected(rows), nadecentre.expected(rows, test), nadeexact.expected(rows, test)):
        key, aim, land = (r.get("session"), r.get("label")), _aim(r), bool(r.get("landed"))
        if r.get("rush") is True:   # coach.naderush: no part of his aim
            out.append((None, None))
            continue
        grade = edge = None
        if land and isinstance(r.get("dist"), (int, float)):
            nade = r.get("nade", "smokegrenade")
            grade = "centred" if centred(r["dist"], nade) or any(d is not None and centred(d, nade) for d in (own, ex)) else "edge"
            if aim:
                edge = (nadeedgestood.line(r, box, aim) if grade == "edge" else None) or near_miss(missed.get(key, []), aim) or (None if grade == "centred" else fix(aim))
        if aim_miss(r) and aim:
            missed.setdefault(key, []).append(aim)
        out.append((grade, edge))
    return out


def lineups(rows: list[dict]) -> dict:
    """label -> {"centred", "edge": landings, "near_miss": landings told EDGE near a miss, "gap": the
    closest of a landed aim to an aim miss's in degrees (None: no pair)}; lineups with no landing left out."""
    by: dict[str, dict[str, list]] = {}
    for r in rows:
        k = str(r.get("label", r.get("spot")))
        b = by.setdefault(k, {"landed": [], "missed": [], "rows": []})
        if r.get("landed"):
            b["rows"].append(r)
        if (a := _aim(r)) and (r.get("landed") or aim_miss(r)) and r.get("rush") is not True:
            b["landed" if r.get("landed") else "missed"].append(a)
    gaps = {k: min((_gap(a, m) for a in v["landed"] for m in v["missed"]), default=None) for k, v in by.items()}
    return {k: {"centred": sum(r.get("grade") != "edge" for r in v["rows"]), "edge": sum(r.get("grade") == "edge" for r in v["rows"]),
                "near_miss": sum(str(r.get("edge")).startswith("EDGE:") for r in v["rows"]),
                "gap": None if gaps[k] is None else round(gaps[k], 1)} for k, v in by.items() if v["rows"]}


def after_technique(rows: list[dict]) -> list[dict]:
    """The centred landings within NEAR of an earlier jumped or wrong-click miss's aim of their lineup."""
    missed: dict[tuple, list] = {}
    out = []
    for r in rows:
        key, aim = (r.get("session"), r.get("label")), _aim(r)
        if not aim or r.get("rush") is True:
            continue
        if r.get("grade") == "centred" and any(_gap(m, aim) <= NEAR for m in missed.get(key, [])):
            out.append(r)
        if r.get("result") in MISS and not aim_miss(r):
            missed.setdefault(key, []).append(aim)
    return out


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    from coach import nadescore
    want = expected(rows)
    edge = [r for r in rows if r.get("grade") == "edge"]
    rt = [r for r in edge if r.get("retest") and r.get("level") == "retest" and not r.get("shown")]
    return [(f"every landing was graded centred (under half its ring, at most {CAP_U:.0f} u) or edge, a miss none; "
             "an edge one said its aim's fix, one near a miss EDGE, no other did",
             bool(edge) and any(g == "centred" for g, _ in want)
             and all((r.get("grade"), r.get("edge")) == w for r, w in zip(rows, want))),
            ("a centred landing at the aim of a jumped or wrong-click miss said no edge line",
             any(r.get("edge") is None for r in after_technique(rows))),
            ("a retest that landed on the edge counted as no land",
             bool(rt) and all(not nadescore.clean(r) for r in rt))]
