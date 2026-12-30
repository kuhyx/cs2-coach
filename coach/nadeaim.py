"""His aim on landed throws against his misses in the lineups drill (review 1797683317: spot 3 missed
4 times at the same point, 110 to 115 u off around 1174, 1190, with dpitch 0.2 and dyaw 0.1, mixed
in with lands whose rows logged no aim, so nothing showed what set the two apart).

Since then every thrown row logs "dpitch" and "dyaw" (NadeDrill Bias.cs, landed or not; null on a
stuck one): his angles at the release less the lineup's, pitch + down (aim higher), yaw + left (aim
more right). A plain miss (result "missed") that bursts within SAME_U of an earlier plain miss of its
lineup in the session gets the row's "same_miss" (NadeDrill SameMiss.cs), shown in place of the why:

    SAME MISS AGAIN (2x): short-left
    your landed throws: pitch -0.1 to +0.3, this one +0.2: a hair HIGHER

advice() is its second line, from the session's landed throws of the lineup so far. ranges() gives
the review each lineup's pitch and yaw range on landed throws next to the range on misses
(coach.nadereview's "aim_ranges"), a tilted throw (coach.nadeplaced.tilted) no part of the misses'.
"""
from __future__ import annotations

import math

from coach import nadebox, nadecentre, nadeclean, nadeedge, nadeexact, nadeplaced

SAME_U = 25.0   # the plugin's SameMiss.U: units between two bursts, the same miss
HAIR = 0.1      # SameMiss's Hair: degrees from the middle of his landed aim, none to name
NO_LAND = "no land yet: move the aim a hair, not the jump"
AXES = ("dpitch", "dyaw")


def _aim(r: dict) -> tuple[float, float] | None:
    return (r["dpitch"], r["dyaw"]) if all(isinstance(r.get(k), (int, float)) for k in AXES) else None


def num(v: float) -> str:
    """SameMiss.Num: signed, one decimal."""
    return "0.0" if round(v, 1) == 0 else f"{v:+.1f}"


def advice(landed: list[tuple[float, float]], aim: tuple[float, float]) -> str:
    """SameMiss.Advice: this throw's aim against his landed ones' (see the module)."""
    if not landed:
        return NO_LAND
    axis, off, outside = 0, 0.0, False
    for i in range(2):
        lo, hi, v = min(a[i] for a in landed), max(a[i] for a in landed), aim[i]
        o = v - hi if v > hi else v - lo if v < lo else 0
        mid = v - (lo + hi) / 2
        if o != 0 and (not outside or abs(o) > abs(off)):
            axis, off, outside = i, o, True
        elif not outside and abs(mid) > abs(off):
            axis, off = i, mid
    lo, hi = min(a[axis] for a in landed), max(a[axis] for a in landed)
    word = ("HIGHER" if off > 0 else "LOWER") if axis == 0 else ("more RIGHT" if off > 0 else "more LEFT")
    fix = f"{abs(off):.1f}° {word}" if outside else "the same aim: change it a hair, not the jump" if abs(off) < HAIR else f"a hair {word}"
    return f"your landed throws: {('pitch', 'yaw')[axis]} {num(lo)} to {num(hi)}, this one {num(aim[axis])}: {fix}"


def expected(rows: list[dict]) -> list[tuple[str, str | None] | None]:
    """Per row (in order): None, or the start of its same_miss and its second line (None without an aim)."""
    misses: dict[tuple, list] = {}
    lands: dict[tuple, list] = {}
    out: list[tuple[str, str | None] | None] = []
    for r in rows:
        key, land, aim = (r.get("session"), r.get("label")), r.get("land"), _aim(r)
        got = None
        if r.get("rush") is True:   # coach.naderush: no part of his aim
            out.append(None)
            continue
        if r.get("result") == "missed" and isinstance(land, list) and len(land) == 3:
            n = sum(math.dist(m, land) <= SAME_U for m in misses.get(key, []))
            if n:
                got = (f"SAME MISS AGAIN ({n + 1}x)", advice(lands.get(key, []), aim) if aim else None)
            misses.setdefault(key, []).append(land)
        if r.get("result") == "landed" and aim:
            lands.setdefault(key, []).append(aim)
        out.append(got)
    return out


def _span(aims: list[tuple[float, float]]) -> dict | None:
    if not aims:
        return None
    return {"n": len(aims), **{k[1:]: [min(a[i] for a in aims), max(a[i] for a in aims)] for i, k in enumerate(AXES)}}


def ranges(rows: list[dict]) -> dict:
    """label -> {"landed": {"n", "pitch": [lo, hi], "yaw": [lo, hi]} | None, "missed": the same over its
    misses (missed, bounced, wrong_lineup)}, over the thrown rows with an aim, the misses without the tilted
    ones; a lineup with neither is left out."""
    by: dict[str, dict[str, list]] = {}
    for r in rows:
        if isinstance(r, dict) and "result" in r and (a := _aim(r)) and r.get("how") != "stuck" and r.get("rush") is not True:
            side = "landed" if r["result"] == "landed" else "missed"
            if side == "landed" or not nadeplaced.tilted(r):
                by.setdefault(str(r.get("label", r.get("spot"))), {"landed": [], "missed": []})[side].append(a)
    return {k: {s: _span(v[s]) for s in ("landed", "missed")} for k, v in by.items()}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    thrown = [r for r in rows if r.get("how") != "stuck"]
    want = expected(rows)
    same = [(r, w) for r, w in zip(rows, want) if w]

    def fits(r: dict, w: tuple[str, str | None] | None) -> bool:
        s = r.get("same_miss")
        if w is None:
            return s is None
        return isinstance(s, str) and s.startswith(w[0]) and (w[1] is None or s.endswith("\n" + w[1]))

    return [("every thrown row logged its aim (dpitch, dyaw), a landed one too, a stuck one none",
             any(r["landed"] for r in thrown) and all(_aim(r) for r in thrown)
             and all(r.get("dpitch") is None and r.get("dyaw") is None for r in rows if r.get("how") == "stuck")),
            (f"a miss bursting within {SAME_U:.0f} u of an earlier miss of its lineup said SAME MISS AGAIN with his landed aim, no other did",
             bool(same) and all(fits(r, w) for r, w in zip(rows, want))), *nadebox.checks(rows), *nadeclean.checks(rows), *nadeedge.checks(rows), *nadecentre.checks(rows), *nadeexact.checks(rows)]
