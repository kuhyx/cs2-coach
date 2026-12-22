"""The spray drill's review on Recoil Master counts his rifle sprays, not first shots (idea 1797789708-2).

Review 1797789708: the knife clicks while he changed guns (weapon_knife_t at t=931-984) were
counted as moving rifle first shots, and still, moving and counter percentages mean nothing on a
map where he stands for every spray (coach.sprayframes.note leaves first_shots out). The brief's
"rifle_sprays" instead: his mouse1 holds of MIN_S or more inside the session's windows, counted
per gun in his hands at the press (GSI's guns_t), with their median hold. A knife or a pistol
hold, or one GSI read no gun for, is no rifle spray: only their count is kept ("not_rifle").
The same rifles and MIN_S as coach.rmactive's active minutes.
"""
from __future__ import annotations

from statistics import median

from coach import rmactive, rmladder, sprayframes
from coach.inputs import input_events

MIN_S = rmactive.HOLD_S   # the spray that makes a minute active (coach.rmactive)
NOTE = (f"his mouse1 holds of {MIN_S} s or more with a rifle in hand (GSI's gun at the press), per gun: "
        "count and median hold; knife and pistol holds are left out (not_rifle). No still, moving or counter "
        "%: he stands for every spray")


def holds(rec: dict, logs: list) -> list[tuple[float, float]]:
    """His mouse1 (press, release) holds whose press is inside the session's windows."""
    ev = rec.get("evidence") or {}
    wins = [tuple(w) for w in ev.get("wins") or []] or [(rec["started"], rec["ended"])]
    lo, hi = min(a for a, _ in wins), max(b for _, b in wins)
    hs = rmladder.holds([(t, k, c) for t, k, c in input_events(logs, lo - 5, hi + 5) if k in ("b+", "b-")])
    return [h for h in hs if any(a <= h[0] <= b for a, b in wins)]


def count(hs: list[tuple[float, float]], guns_t: list) -> dict:
    """The brief's rifle_sprays of these holds."""
    by: dict[str, list[float]] = {}
    other = 0
    for a, b in hs:
        if round(b - a, 2) < MIN_S:  # ms in the log
            continue
        g = rmladder.gun_at(guns_t, a)
        if g in rmactive.RIFLES:
            by.setdefault(dict(rmladder.GUNS).get(g, g), []).append(b - a)
        else:
            other += 1
    return {"note": NOTE, "guns": {g: {"sprays": len(v), "median_hold_s": round(median(v), 2)} for g, v in by.items()},
            "not_rifle": other}


def brief(rec: dict) -> dict:
    """{"rifle_sprays": ...} on Recoil Master, {} for any other session."""
    if not sprayframes.on(rec):
        return {}
    from coach.sessionreview import _logs  # its INPUTS (tests point it elsewhere)
    return {"rifle_sprays": count(holds(rec, _logs(rec)), (rec.get("evidence") or {}).get("guns_t") or [])}
