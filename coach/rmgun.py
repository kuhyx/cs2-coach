"""The spray ladder per gun (idea 1797775445-1); every active minute counts, on the ladder or not.

Review 1797775445: 7.3 min on the M4A1-S and 11 min on the M4A4 while the AK-47 hadn't cleared
its first rung, and 9 rifle switches; the rule (drills/drill/spray.json) was AK-47 first, then
M4A4, then M4A1-S. So each gun keeps its own pointer in data/spray_ladder.json, e.g.
{"weapon_ak47": {"cleared": 2, "next": "AK-47 10% mode 3, dot 2"}, ...}; coach.rmladder.walk
moves each one. The ladder's gun is the first one due: one bullet time on all three before the next
(coach.rmladder.due, idea 1798652118-1). A minute with no spray on a gun that is due, at its rung's or the
next rung's bullet time, is off the ladder: it goes to the review as off_ladder_min, by gun and bullet
time, and still pays the lock and the day (active_min, coach.rmactive).
Until 2026-12-30 it did not (kuhy, 34 min in with 21 credited, 11 of them lost on the AK at 50% once the
rung moved to 75%: "I am ACTIVELY doing spray control which should be the most important"). The app's one sentence for the drill is the rung to
do, e.g. "AK 10%: mode 3, dot 3, impacts on." (coach.gui_data.state); the game shows nothing new.
"""
from __future__ import annotations

import json
import logging

from coach import rmladder as R
from coach.paths import ROOT

PTR = ROOT / "data" / "spray_ladder.json"
log = logging.getLogger(__name__)
SHORT = {"ak47": "AK", "m4a1": "M4A4", "m4a1_silencer": "M4A1-S"}


def load(d: dict) -> dict[str, int]:
    """Gun -> rungs cleared on it. Before the first save: what his past sprays show (coach.rmpast, saved
    here), else the old single pointer (the last logged spray session), the guns in order (60 each)."""
    try:
        raw = json.loads(PTR.read_text())
    except (OSError, ValueError):
        from coach import rmpast
        if not (r := R.start(d)) and (past := rmpast.start(d)):
            save(d, {"log": {"ladder": past}})
            return past
        return {g: max(0, min(R.PER, r - i * R.PER)) for i, (g, _) in enumerate(R.GUNS)}
    return {g: int((raw.get(f"weapon_{g}") or {}).get("cleared", 0)) for g, _ in R.GUNS}


def lengths() -> dict[str, int]:
    """Gun -> the spray length kept for its rung (coach.rmshort; none kept: the whole magazine)."""
    try:
        raw = json.loads(PTR.read_text())
    except (OSError, ValueError):
        return {}
    return {g: int(n) for g, _ in R.GUNS if (n := (raw.get(f"weapon_{g}") or {}).get("length"))}


def known(d: dict) -> bool:
    """A pointer: saved, or a logged rung. Until then only the gun is checked (review
    1797797687: 33 min at AK 50% with no rung ever logged, so the ladder's 10% is a guess)."""
    return PTR.exists() or R.start(d) > 0


def sentence(cl: dict[str, int]) -> str | None:
    """The rung to do now as one sentence (None: all 180 cleared)."""
    if (g := R.current(cl)) is None:
        return None
    _, hints, bt, step = R.rung(R.at(g, cl.get(g, 0)))
    return f"{SHORT[g]} {bt}%: {R.STEPS[step]}" + ("" if hints else ", no hints") + "."


def how(p: dict) -> dict:
    """The plan as served to the app: the spray drill's one sentence is its rung to do."""
    for d in p.get("drills") or []:
        if d.get("metric") == "rungs_cleared" and (s := sentence(load(d))):
            from coach import rmshort  # its length first, as in the live line
            d["how"] = rmshort.line(rmshort.before(load(d), lengths())) or s
    return p


def save(d: dict, ev: dict) -> None:
    """Each gun's pointer, and its spray length, to its file."""
    if d.get("metric") != "rungs_cleared" or "ladder" not in (lg := ev.get("log") or {}):
        return
    PTR.parent.mkdir(parents=True, exist_ok=True)
    ln = lg.get("length") or {}
    PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": c, "next": R.label(R.at(g, c)) if c < R.PER else None}
                               | ({"length": ln[g]} if g in ln else {}) for g, c in lg["ladder"].items()},
                              indent=1) + "\n")


def keep(a: dict, ev: dict | None) -> None:
    """A spray session keeps its measured clears however it ended (review 1797797687: dropped, they were lost), short
    or not: it is the whole day's minutes in one (coach.blocks "whole"). Saved only here, by coach.history.record once
    its line is written, from that line's evidence: evidence worked out after the save starts at the moved pointer and
    counts the clears again (review 1798651269: 2 clears, tracker and pointer 38, history 40). Never raises."""
    if "ladder" not in ((ev or {}).get("log") or {}):
        return
    try:
        from coach import practice
        save(practice._drill(str(a.get("drill"))), ev)
    except Exception:  # a session's end must not fail on its rung
        log.exception("rmgun: the rung of %s not kept", a.get("drill"))


def off_ladder(ev: dict, ts: list[float], rs: list[dict]) -> None:
    """Sets off_ladder_min {"<gun> <bt>%": minutes}, for the review only: an active minute (ts, on the map)
    takes the sprays it overlaps, else the nearest one; it is off when none is "ladder" (rmladder.walk)."""
    sp = [(x["t"] - (x["hold_s"] or 1), x["t"], x) for x in rs if x["of"] >= R.TAP]
    off: dict[str, int] = {}
    for m in sorted({int(t // 60) for t in ts}):
        lo, hi = m * 60, m * 60 + 60
        own = [x for a, b, x in sp if a < hi and b >= lo] or [min(sp, key=lambda s: max(s[0] - hi, lo - s[1]))[2]]
        if not any(x["ladder"] for x in own):
            k = f"{own[0]['gun']} {own[0]['bt']}%"
            off[k] = off.get(k, 0) + 1
    ev["off_ladder_min"] = off
