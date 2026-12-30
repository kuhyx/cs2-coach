"""The lineups drill's numbers for the session review, from the plugin's rows (NadeDrill, see
coach.nadedrill) instead of the key log's first shots (review 1797596074: first_shots read 17
first shots, 82.4 % still, 0 % counter on a drill that fires no gun: those were grenade throws
and knife swings, numbers that look like a strafe result and mean nothing here).

throws() counts the session's throws, the learn throws voided for the wrong click or a moved mouse
("learn_voids", NadeDrill LearnVoid.cs, review 1797711069), its blind first throws and blind lands, and the mean
signed aim error of the misses, the row's "dpitch" and "dyaw" (coach.nadebias; their signs are
the corrections': dpitch > 0 he aimed low, aim higher; dyaw > 0 he aimed left, aim more right),
before review 1797596074 read from the miss's why ("aim 44° HIGHER, 10° more RIGHT", a correction;
"aim 3.7° higher, 6.3° right" before it, "3.7° up, 6.3° right" before review 1797593309: the plugin
writes an angle only past 0.5 degrees, so a miss without one reads 0 there), and how far his mouse moved on the throws
from the exact angles (the rows' "drift", [dpitch, dyaw]: pitch + down, yaw + left),
and per lineup how many throws bounced back off the wall or roof in front of him ("bounced",
label -> count; review 1797595598: 10 of 13 hold-W window smokes burst in T spawn, the why only
"17.2° down" or "jump"), the session's seconds with no input (coach.nadeidle); and the retests apart,
"retests": "2/3" (a spot landed twice with the marks thrown blind again later in the session, NadeDrill
Retest.cs, review 1797596074; None: none; a passed lineup's with 2 others between is a first throw, coach.nadeclosing), and per lineup the pitch and yaw range of his landed
throws next to his misses' ("aim_ranges", coach.nadeaim.ranges; review 1797683317), and its centred and
edge landings and closest landed aim to a missed one ("landings", coach.nadeedge.lineups; review 1797758181), and the
bounce-fragile lineups' feet and verdict ("fragile", coach.nadefragile.lineups; review 1797862708), the landing views
with a wall in the way ("landing_views_blocked", coach.nadecam; review 1798457114), and the blind test after a sideways
miss with and without a refind ("refind", coach.naderefind; review 1798457114).

A shown throw from a tilted view (coach.nadeplaced.tilted) is left out of the mean aim error and the misses' ranges,
"drill_tilted" counting those misses (review 1798454969: 6 of 21 turned the mean from 0.4 down to 1.1 up).
"""
from __future__ import annotations

import re
from collections import Counter

from coach import nadeaim, nadecam, nadeedge, nadefragile, nadeheld, nadeidle, nadeplaced, naderefind, naderush, nadestartoff
from coach.nadescore import retests

NOTE = "grenade drill: throws are judged in rows (release, jump, aim)"
ANGLE = re.compile(r"(\d+(?:\.\d+)?)° (?:more )?(up|down|higher|lower|right|left)", re.IGNORECASE)
SIGN = {"up": 1.0, "higher": 1.0, "down": -1.0, "lower": -1.0, "right": 1.0, "left": -1.0}
DRIFT = 0.5   # degrees: the plugin's Drift.Max, more is his mouse
MISSED = ("missed", "wrong_lineup", "bounced")   # a miss; wrong_lineup: on a sibling's target (coach.nadesets);
# bounced: back off the wall in front of him (the plugin's Bounce.cs, review 1797595598)


def _aim(r: dict) -> tuple[float, float]:
    """(dpitch, dyaw) of a miss, the correction: up and right positive; its row's, else read off its why."""
    if all(isinstance(r.get(k), (int, float)) for k in ("dpitch", "dyaw")):
        return r["dpitch"], r["dyaw"]
    d = {"pitch": 0.0, "yaw": 0.0}
    for deg, word in ANGLE.findall(r["why"]):
        word = word.lower()
        d["yaw" if word in ("right", "left") else "pitch"] = SIGN[word] * float(deg)
    return d["pitch"], d["yaw"]


def throws(rows: list[dict]) -> dict:
    """The session's throw counts and the misses' mean aim error (see the module)."""
    rs = [r for r in rows if isinstance(r, dict) and "spot" in r and "result" in r]
    blind = [r for r in rs if r.get("view") == "blind"]
    firsts = [r for r in blind if r.get("first")]
    misses = [r for r in rs if r["result"] in MISSED and isinstance(r.get("why"), str)
              and r.get("how") != "stuck" and r.get("rush") is not True]  # a stuck row was never thrown; a rushed one is no aim error (coach.naderush)
    aims = [_aim(r) for r in misses if not nadeplaced.tilted(r)]
    mean = (lambda i: round(sum(a[i] for a in aims) / len(aims), 1)) if aims else (lambda i: None)
    drift = [r["drift"] for r in rs if isinstance(r.get("drift"), list) and len(r["drift"]) == 2]
    moved = [r["drift"] for r in rs if r.get("drift") in drift and nadeplaced.his(r)]   # else the drill's tilt, not his mouse
    return {"throws": len(rs), "blind_first_throws": len(firsts),
            "blind_first_landed": sum(bool(r.get("landed")) for r in firsts),
            "wrong_lineups": sum(r["result"] == "wrong_lineup" for r in rs),
            "jump_blocked": nadeheld.count(rows),   # held by the server (coach.nadeheld): no throws
            "view_faults": len(nadeplaced.faults(rows)),   # the drill's view never held (coach.nadeplaced): no throws
            "learn_voids": sum(bool(r.get("learn_void")) for r in rs),   # learn throws with the wrong click, a moved mouse, a jump or feet off
            "bounced": dict(Counter(str(r.get("label", r["spot"])) for r in rs if r["result"] == "bounced")),
            "retests": retests(rs), "blind_throws": len(blind), "blind_lands": sum(bool(r.get("landed")) for r in blind),
            "aimed_misses": len(aims), "drill_tilted": len(misses) - len(aims), "mean_dpitch": mean(0), "mean_dyaw": mean(1),
            "sign": "corrections, over the aimed misses (dpitch, dyaw, else the why): mean_dpitch > 0 aim higher (up), mean_dyaw > 0 aim right",
            "exact_angle_throws": len(drift), "drifted": sum(max(map(abs, d)) > DRIFT for d in moved),
            "max_drift": max((round(max(map(abs, d)), 1) for d in moved), default=None),
            "drift_sign": "drift [dpitch, dyaw]: his view's move from the exact angles to the release, pitch + down, yaw + left",
            **naderush.evidence(rs), "aim_ranges": nadeaim.ranges(rs), "landings": nadeedge.lineups(rs),
            "fragile": nadefragile.lineups(rs), **nadeidle.lost(rows), **nadecam.evidence(rs), **naderefind.evidence(rs),
            **nadestartoff.evidence(rs)}
