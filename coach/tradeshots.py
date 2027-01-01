"""Trade drill: every shot and hit of a rep, and the slow follow-up's word (plugins/TradeDrill/TradeDrill.Shots.cs).

Review 1798832249: at Short Stairs his follow-ups went from 0.18 s to 0.30-0.47 s and he was never told; the row kept
the first hit and the next shot only, so the reps that timed out on 35 HP could not say whether he stopped firing,
missed or ran out of bullets. Every rep row logs "shots" (each of his shots, s after the cue), "hits" ([s, the
killer's HP left, hitgroup] each), "kill_after_hit_s" (his first hit that left the killer alive to the kill, else
null), "bullets_left" (in his gun at the end; null: no gun seen) and "again_s". A "traded" or "missed_late" rep whose
followup_s (coach.tradefollow) is over its FOLLOW_S, not with a bolt-action gun, shows "Again 0.46" as its result and
logs that number in "again_s" (else null); a trade stays a trade. The self-test stages one slow follow-up
("test_again"). coach.tradefollow runs these checks with its own and passes its FOLLOW_S and BOLT.

Every rep row also logs "burst", [s after the cue, his speed, hitgroup, damage] per shot (the last two null: a miss);
shots after a missed rep that a late kill would still count go on the late_kill row's "burst". score() gives the review
"by_gun": the reps' kills per gun, the shots fired per kill and the median gap between two shots of a rep.
"""
from __future__ import annotations

from statistics import median

LOGGED = ("every rep logged its shots and hits after the cue (a hit for each of my_hits, first_shot_s the first shot), "
          "kill_after_hit_s only after a hit that left the killer alive, and bullets_left (the clip less his shots)")
RULE = ("again_s was followup_s exactly on a traded or missed_late rep with a late follow-up (no bolt-action gun), "
        "else null")
STAGED = ("the self-test's slow follow-up was traded by its second hit and showed \"Again\", both shots and hits "
          "logged")
BURST = ("every rep logged its burst, a shot each with his speed, and on it each bullet's hit group and damage "
         "(null: a miss)")
TOL_S = 0.02
CLIPS = {"weapon_p250": 13, "weapon_usp_silencer": 12}  # the self-test's guns, full at a rep's start


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def again(r: dict, follow_s: float, bolt: tuple[str, ...]) -> float | None:
    """The follow-up time the rep's result shows (TradeDrill.Shots.cs SlowFollow)."""
    f = r.get("followup_s")
    slow = r.get("result") in ("traded", "missed_late") and r.get("weapon") not in bolt and _num(f) and f > follow_s
    return f if slow else None


def _left(r: dict, shots: list) -> bool:
    """bullets_left: a count, and with a gun of CLIPS the full clip less his shots (no reload within one clip)."""
    left, full = r["bullets_left"], CLIPS.get(r.get("weapon"))
    if left is None:
        return not shots
    return isinstance(left, int) and left >= 0 and (full is None or len(shots) >= full or left == full - len(shots))


def _row(r: dict) -> bool:
    shots, hits = r.get("shots"), r.get("hits")
    if not (isinstance(shots, list) and isinstance(hits, list) and "kill_after_hit_s" in r and "bullets_left" in r):
        return False
    kill = r["kill_after_hit_s"]
    return (all(map(_num, shots)) and shots == sorted(shots) and (shots[0] if shots else None) == r.get("first_shot_s")
            and len(hits) == (r.get("my_hits") or 0)
            and all(len(h) == 3 and all(map(_num, h)) and h[1] >= 0 for h in hits)
            and (kill is None or _num(kill) and kill >= 0 and _num(r.get("killer_hp_after")))
            and _left(r, shots))


def _burst(r: dict) -> bool:
    """burst: the rep's shots with their speed; its bullet hits are the rep's (a knife's are no shot's)."""
    b = r.get("burst")
    if not isinstance(b, list) or not all(len(x) == 4 and _num(x[1]) for x in b) or [x[0] for x in b] != r.get("shots"):
        return False
    hit = [x for x in b if x[2] is not None]
    if not all(_num(x[2]) and _num(x[3]) and x[3] > 0 for x in hit):
        return False
    n = len(r.get("hits") or [])
    return len(hit) <= n if r.get("knifed") else len(hit) == n


def score(reps: list[dict]) -> dict:
    """Per gun, over the reps' logged shots: kills, shots per kill and the median gap between two shots."""
    guns: dict[str, list[dict]] = {}
    for r in reps:
        if r.get("shots"):
            guns.setdefault(str(r.get("weapon")), []).append(r)
    out = {}
    for gun, rs in sorted(guns.items()):
        kills = [len(r["shots"]) for r in rs if any(h[1] == 0 for h in r.get("hits") or [])]
        gaps = [b - a for r in rs for a, b in zip(r["shots"], r["shots"][1:])]
        out[gun] = {"kills": len(kills), "shots_per_kill": round(sum(kills) / len(kills), 1) if kills else None,
                    "gap_s": round(median(gaps), 2) if gaps else None}
    return {"by_gun": out}


def _staged(r: dict) -> bool:
    shots, hits, kill = r.get("shots") or [], r.get("hits") or [], r.get("kill_after_hit_s")
    return (r.get("traded") is True and len(shots) >= 2 and len(hits) >= 2 and hits[-1][1] == 0
            and _num(kill) and kill >= r["again_s"] - TOL_S)


def checks(reps: list[dict], follow_s: float, bolt: tuple[str, ...]) -> list[tuple[str, bool]]:
    """The self-test's, over its counted reps."""
    staged = [r for r in reps if r.get("test_again") is True and _num(r.get("again_s"))]
    return [(LOGGED, bool(reps) and all(_row(r) for r in reps)),
            (RULE, bool(reps) and all("again_s" in r and r["again_s"] == again(r, follow_s, bolt) for r in reps)),
            (STAGED, bool(staged) and all(map(_staged, staged))),
            (BURST, bool(reps) and all(map(_burst, reps)))]
