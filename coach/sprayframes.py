"""The spray drill's review frames on Recoil Master: at his finished sprays (idea 1797775445-4).

Review 1797775445: 3 of its 12 frames went to knife and Deagle "moving first shots" in the
lobby, 2 to the empty corridor, none to a spray. He stands for every spray (99.1 % still), so
first-shot classes mean nothing here: the brief leaves first_shots out (note()).

The sprays are coach.rmladder's rows (the map's own Hits/Fired chat lines in CS2's server log,
the gun from GSI, the bullet time from his mouse1 hold): history's evidence "log" sprays, else
read again from the logs. A frame is AFTER_S after the spray's mouse1 release (its hold in the
input log, else the line's time + 0.5 s), the target and its impacts still up. Rifles only
(RIFLES, or a gun GSI did not read): a knife or a pistol never gets one. Of each gun at each
bullet time its worst spray (tier 0) and its best (tier 1), at most coach.reviewframes.FRAMES,
each labelled with gun, bullet time and hits. The best is a full magazine if there is one, then the
most hits, then the most in the inner ring, the latest of equals, and never one with more hits than
bullets (idea 1798652118-5): the map counted 1 to 3 too many in 53 of his 1169 sprays, and review
1798652118 got a 29|26 with 20 inner hits as the AK's best. The yellow board is a shot counter
(fired|magazine, "16|30" at t 1252 of the 15:04 video), not a score: the hits are the log's. A clean
worst spray gets no frame; one such slot shows the first failed spray after the board change with the
biggest drop (coach.sprayboard, idea 1798655993-4). Without
a logged spray (the map's chat off), the frames go AFTER_S after his rifle mouse1 holds of at least
HOLD_S, by gun and hold.
"""
from __future__ import annotations

from coach import rmboard, rmladder, sprayboard
from coach.inputs import input_events
from coach.reviewframes import GAP_S

AFTER_S = 0.5    # after the release: the spray's impacts on the target, the board at its count
HOLD_S = 1.0     # no logged sprays: a rifle hold this long is a spray
RIFLES = {"ak47", "m4a1", "m4a1_silencer", "galilar", "famas", "sg556", "aug"}
NOTE = ("not measured on Recoil Master: he stands for every spray. The frames are at his sprays, "
        f"{AFTER_S} s after each mouse1 release (their 'at'); the yellow board counts shots fired|magazine, not hits")


def on(rec: dict) -> bool:
    return rec.get("drill") == "spray" and rec.get("map") == "recoil_master"


def note(rec: dict) -> str | None:
    """The brief's first_shots_note on Recoil Master (first_shots left out), else None."""
    return NOTE if on(rec) else None


def _rifle(g: object) -> bool:
    return g is None or g in RIFLES


def _name(g: str | None) -> str:
    return dict(rmladder.GUNS).get(g or "", g or "gun ?")


def sprays(rec: dict, logs: list) -> tuple[list[dict], list[tuple[float, float]]]:
    """His logged sprays (rmladder rows, fired >= TAP), each with "u": its mouse1 release, and "board":
    the board changed since the one before (coach.sprayboard); and his mouse1 (press, release) holds inside
    the session's windows."""
    ev = rec.get("evidence") or {}
    wins = [tuple(w) for w in ev.get("wins") or []] or [(rec["started"], rec["ended"])]
    lo, hi = min(a for a, _ in wins), max(b for _, b in wins)
    hs = rmladder.holds([(t, k, c) for t, k, c in input_events(logs, lo - 60, hi + 5) if k in ("b+", "b-")])
    rs = (ev.get("log") or {}).get("sprays") or rmboard.fill(rmladder.rows(
        rmladder.says(rmladder.log_files(lo - 60), wins), hs, ev.get("guns_t") or []), hs, wins)
    out, board = [], False
    for r in rs:
        board |= rmladder.arms(r)
        if r["of"] < rmladder.TAP:
            continue
        rel = [b for a, b in hs if round(b - a, 2) == r.get("hold_s") and abs(b - r["t"] - 0.5) <= rmladder.MATCH_S]
        out.append(r | {"u": min(rel, key=lambda b: abs(b - r["t"] - 0.5)) if rel else r["t"] + 0.5, "board": board})
        board = False
    return out, [h for h in hs if any(a <= h[1] <= b for a, b in wins)]


def events(rs: list[dict]) -> list[dict]:
    """coach.reviewframes moments: the worst (tier 0) and best (tier 1) rifle spray of each gun
    at each bullet time, in ladder order. A clean worst is skipped; then one slot shows where a board
    change cost the most (coach.sprayboard.drop)."""
    by: dict[tuple, list[dict]] = {}
    for r in rs:
        if _rifle(r.get("gun")):
            by.setdefault((r.get("gun"), r.get("bt")), []).append(r)
    out, freed, shown = [], False, []
    for (g, bt), group in by.items():
        lo = min(group, key=lambda r: (r["in"] / r["of"], r["t"]))
        hi = max((r for r in group if r is not lo and r["in"] <= r["of"]), default=None, key=lambda r: (
            r["of"] >= rmladder.MAG.get(g or "", 20), r["in"] / r["of"], r.get("inner") or 0, r["t"]))
        for tier, r, what in ((0, lo, "worst"), (1, hi, "best")):
            if r is None:
                continue
            if tier == 0 and hi and sprayboard.clean(r):
                freed = True
                continue
            shown.append(r)
            out.append(_event(r, tier, f"the {what} of his {len(group)}" if len(group) > 1 else "his only spray"))
    if freed and (d := sprayboard.drop([r for r in rs if _rifle(r.get("gun"))])):
        r, was, now = d
        if r not in shown:
            a, b = (f"{sum(map(sprayboard.clean, s))} of {len(s)}" for s in (was, now))
            out.append(_event(r, 0, f"his first failed one after the board change that cost most ({a} clean before, {b} after)"))
    return out


def _event(r: dict, tier: int, what: str) -> dict:
    ring = f", inner {r['inner']}, outer {r['outer']}" if r.get("inner") is not None else ""
    return {"u": r["u"], "lead": -AFTER_S, "tier": tier,
            "at": f"{AFTER_S} s after his spray: {_name(r.get('gun'))}, bullet time {r.get('bt') or '?'}%, "
                  f"{r['in']}|{r['of']} hits|fired{ring}; {what} at this gun and bullet time "
                  "(the yellow board counts shots, not hits)"}


def holds(hs: list[tuple[float, float]], guns_t: list) -> list[dict]:
    """No logged sprays: his rifle holds of HOLD_S or more, one tier, by gun and hold."""
    out = []
    for a, b in hs:
        g = rmladder.gun_at(guns_t, a)
        if b - a >= HOLD_S and _rifle(g):
            out.append({"u": b, "lead": -AFTER_S, "tier": 0,
                        "at": f"{AFTER_S} s after his spray: {_name(g)}, mouse1 held {b - a:.2f} s (no hits logged)"})
    return out


def plan(rec: dict) -> dict:
    """coach.reviewframes.frames' keyword arguments on Recoil Master (coach.drillframes)."""
    from coach.sessionreview import _logs  # its INPUTS (tests point it elsewhere)
    rs, hs = sprays(rec, _logs(rec))
    evs = events(rs) or holds(hs, (rec.get("evidence") or {}).get("guns_t") or [])
    return {"deaths": None, "evs": evs, "spread": not evs, "gap": GAP_S, "reps": []}
