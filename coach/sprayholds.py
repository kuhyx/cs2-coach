"""The spray drill's review on Recoil Master counts his rifle sprays, not first shots (idea 1797789708-2).

Review 1797789708: the knife clicks while he changed guns (weapon_knife_t at t=931-984) were
counted as moving rifle first shots, and still, moving and counter percentages mean nothing on a
map where he stands for every spray (coach.sprayframes.note leaves first_shots out). The brief's
"rifle_sprays" instead: his mouse1 holds of MIN_S or more inside the session's windows, counted
per gun in his hands at the press (GSI's guns_t), with their median hold. A knife or a pistol
hold, or one GSI read no gun for, is no rifle spray: only their count is kept ("not_rifle").
The same rifles and MIN_S as coach.rmactive's active minutes.

The hits too (idea 1798651269-5): review 1798651269 got "76 sprays, median hold 6.13 s, score 40";
that 50 of the 75 were clean, 17 failed by one bullet and the first 4 all failed had to be dug
out of the tracker and CS2's log. "hits" has, per gun and bullet time, what the map printed
(coach.sprayframes.sprays), whole magazines only: the shorter ones are "not_full". "rungs", the
board changes and each gun's rungs before and after, can only be told while the session runs (the
pointer moves on, GSI's samples go), so coach.rmladder.score works it out and history keeps it.
"""
from __future__ import annotations

from itertools import groupby
from statistics import median

from coach import reviewframes, rmactive, rmladder, rmreal, sprayboard, sprayframes, videogaps
from coach.inputs import input_events

MIN_S = rmactive.HOLD_S   # the spray that makes a minute active (coach.rmactive)
NOTE = (f"his mouse1 holds of {MIN_S} s or more with a rifle in hand (GSI's gun at the press), per gun: "
        "count and median hold; knife and pistol holds are left out (not_rifle). No still, moving or counter "
        "%: he stands for every spray")
HITS = ("hits: the sprays the map printed, by gun and bullet time, whole magazines only (shorter ones: not_full). "
        "by_length: of the not_full ones, clean/all at each spray length he set on the board ('AK-47 50% 24' = 24 "
        "bullets), without those he let go early. "
        "clean = every bullet hit; missed_by = sprays that failed by that many bullets; inner_pct = bullets in the "
        "inner ring; first_5_clean and last_15_clean = clean ones among its first 5 and last 15. Empty: the map's "
        "chat button was off. rungs: the ladder's cleared rungs per gun before and after; board_changes = full "
        "sprays that came after a shot at a board button, his first one left out")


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


def _key(r: dict) -> str:
    return f"{sprayframes._name(r.get('gun'))} {r.get('bt') or '?'}%"


def _full(r: dict) -> bool:
    return r["of"] >= rmladder.MAG.get(r.get("gun") or "", 20)


def hits(rs: list[dict]) -> dict:
    """Of these sprays (coach.sprayframes.sprays): each gun and bullet time's hits, how many were not_full,
    and the clean ones per length he set."""
    rs = [r for r in rs if sprayframes._rifle(r.get("gun"))]
    by: dict[str, list[dict]] = {}
    for r in rs:
        if _full(r):
            by.setdefault(_key(r), []).append(r)
    out = {}
    for k, g in by.items():
        miss = [max(0, r["of"] - r["in"]) for r in g]  # the map prints a 31/30 now and then
        ok = [m == 0 for m in miss]
        ring = [r for r in g if r.get("inner") is not None]
        out[k] = {"full": len(g), "clean": sum(ok),
                  "missed_by": {"1": miss.count(1), "2": miss.count(2), "3": miss.count(3), "4+": sum(m > 3 for m in miss)},
                  "inner_pct": round(100 * sum(r["inner"] for r in ring) / sum(r["of"] for r in ring), 1) if ring else None,
                  "first_5_clean": sum(ok[:5]), "last_15_clean": sum(ok[-15:]),
                  "longest_clean_run": max(len(list(run)) if c else 0 for c, run in groupby(ok))}
    at: dict[str, list[bool]] = {}  # a spray length he set (coach.rmlength), idea 1798652118-2
    for r in rs:
        if not _full(r) and r["of"] == r.get("length"):
            at.setdefault(f"{_key(r)} {r['of']}", []).append(r["in"] >= r["of"])
    return {"hits_note": HITS, "hits": out, "not_full": len(rs) - sum(map(len, by.values())),
            "by_length": {k: f"{sum(v)}/{len(v)}" for k, v in at.items()}}


def rungs(rs: list[dict], had: dict[str, int], lg: dict) -> dict:
    """The session's rungs per gun, from the pointers it had to coach.rmladder.walk's (lg), and its board
    changes by the gun and bullet time shot next. A shot at the board: a click or a printed tap without a
    hit, or bullets only the map's SESS counter saw ("off", idea 1798651269-1)."""
    changes: dict[str, int] = {}
    shot = begun = False
    for r in rs:
        shot |= (r["of"] < rmladder.TAP and not r.get("in")) or (r.get("off") or 0) > 0
        if _full(r):
            if shot and begun:
                changes[_key(r)] = changes.get(_key(r), 0) + 1
            shot, begun = False, True
    return {"before": {n: had.get(g, 0) for g, n in rmladder.GUNS}, "after": {n: lg["ladder"][g] for g, n in rmladder.GUNS},
            "next": lg["next"], "board_changes": changes}


STRETCHES = ("stretches: hits' whole magazines of each gun and bullet time, split at each board change (not one that "
             "only set the spray length): at_s = the video time of the stretch's first one (null: no video), full, clean "
             "and the longest run without a clean one. A fall from one stretch to the next is the setting, not his hand")


def stretches(rec: dict, rs: list[dict]) -> dict:
    """Of these sprays: each gun and bullet time between the board's changes (coach.sprayboard)."""
    from coach.sessionreview import find_video
    mkv = find_video(rec)
    dur = reviewframes.duration(mkv) if mkv else None
    start = reviewframes.video_start(mkv, dur) if dur else None
    gaps = videogaps.read(mkv) if start is not None else []
    at = (lambda u: None) if start is None else (lambda u: round(videogaps.video_t(u, start, gaps)))
    by = sprayboard.stretches([r for r in rs if sprayframes._rifle(r.get("gun"))])
    return {"stretches_note": STRETCHES, "stretches": {
        _key(g[0][0]): [sprayboard.entry(s, at(s[0]["u"])) for s in g] for g in by.values()}}


def brief(rec: dict) -> dict:
    """{"rifle_sprays": ...} on Recoil Master, {} for any other session."""
    if not sprayframes.on(rec):
        return {}
    from coach.sessionreview import _logs  # its INPUTS (tests point it elsewhere)
    logs, ev = _logs(rec), rec.get("evidence") or {}
    rs = sprayframes.sprays(rec, logs)[0]
    return {"rifle_sprays": count(holds(rec, logs), ev.get("guns_t") or []) | hits(rs) | stretches(rec, rs)
            | ({"rungs": ev["rungs"]} if "rungs" in ev else {}) | rmreal.brief(rec)}
