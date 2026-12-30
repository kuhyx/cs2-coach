"""The spray ladder per gun, and only its minutes credited (idea 1797775445-1).

Review 1797775445: 7.3 min on the M4A1-S and 11 min on the M4A4 while the AK-47 hadn't cleared
its first rung, and 9 rifle switches; the rule (drills/drill/spray.json) is AK-47 first, then
M4A4, then M4A1-S. So each gun keeps its own pointer in data/spray_ladder.json, e.g.
{"weapon_ak47": {"cleared": 2, "next": "AK-47 10% mode 3, dot 2"}, ...}; coach.rmladder.walk
moves each one. The ladder's gun is the first in order short of its 60 rungs, and a session's
minutes (active_min: what pays the lock and verifies the day) are only the minutes with a spray
on that gun at its rung's or the next rung's bullet time. Every other minute goes to the review
as off_ladder_min, by gun and bullet time. The app's one sentence for the drill is the rung to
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
            d["how"] = s
    return p


def save(d: dict, ev: dict) -> None:
    """Each gun's pointer to its file."""
    if d.get("metric") != "rungs_cleared" or "ladder" not in (lg := ev.get("log") or {}):
        return
    PTR.parent.mkdir(parents=True, exist_ok=True)
    PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": c, "next": R.label(R.at(g, c)) if c < R.PER else None}
                               for g, c in lg["ladder"].items()}, indent=1) + "\n")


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


def credit(ev: dict, ts: list[float], rs: list[dict]) -> None:
    """Only the minutes on the ladder count: a minute with input (ts, on the map) takes the sprays
    it overlaps, else the nearest one; it counts when one of them is "ladder" (rmladder.walk).
    Sets active_min, off_ladder_min {"<gun> <bt>%": minutes} and redoes ok_time and verified."""
    sp = [(x["t"] - (x["hold_s"] or 1), x["t"], x) for x in rs if x["of"] >= R.TAP]
    on, off = 0, {}
    for m in sorted({int(t // 60) for t in ts}):
        lo, hi = m * 60, m * 60 + 60
        own = [x for a, b, x in sp if a < hi and b >= lo] or [min(sp, key=lambda s: max(s[0] - hi, lo - s[1]))[2]]
        if any(x["ladder"] for x in own):
            on += 1
        else:
            k = f"{own[0]['gun']} {own[0]['bt']}%"
            off[k] = off.get(k, 0) + 1
    ev["active_min"], ev["off_ladder_min"] = on, off
    ev["ok_time"] = on >= ev["need_min"]
    ev["verified"] = ev["seen_map"] and ev["ok_time"] and ev["ok_shots"]
