"""A guided review of one flagged round (kuhy, 2026-12-18: "just watching demo feels like I would
not achieve too much since I dont really know what to do while watching, I expcetd coach to
support me in that").

From the duel's trace (coach.duels: 4 s of both players' positions and view, the shots of each)
it gives the demo ticks to stop at, what happened there in numbers, and questions with the
answer the demo holds (None: his own judgement). The app's review page (app/lib/screens/
review_round.dart) asks each before it shows the answer.
"""
from __future__ import annotations

import math

from coach.analyze import FIRST_SHOT_GAP, MAX_SPEED, MOVING_FRACTION, TICKRATE
from coach.weapons import classname

FLAG_LEAD = 5 * TICKRATE        # coach.analyze flags a death this many ticks before it
ON, CLOSE = 5.0, 20.0           # degrees off his head: crosshair on him, a small flick
SAME = 0.1                      # s: two first shots this close are the same moment


def _frame(frames: list[dict], t: float) -> int:
    return min(range(len(frames)), key=lambda i: abs(frames[i]["t"] - t))


def speed(frames: list[dict], t: float) -> float:
    """His ground speed (u/s) at `t` s, from the frames either side of it."""
    i = _frame(frames, t)
    a, b = frames[max(i - 1, 0)], frames[min(i + 1, len(frames) - 1)]
    dt = b["t"] - a["t"]
    return math.hypot(b["me"][0] - a["me"][0], b["me"][1] - a["me"][1]) / dt if dt else 0.0


def aim_off(f: dict) -> float:
    """Degrees between where he looked and the killer in frame `f`."""
    me, k = f["me"], f["killer"]
    dx, dy, dz = k[0] - me[0], k[1] - me[1], k[2] - me[2]
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    dyaw = (me[3] - yaw + 180) % 360 - 180
    return round(math.hypot(dyaw, me[4] - pitch), 1)


def nades(report: dict, rnd: int, death: int) -> list[str]:
    """The grenades he threw in round `rnd` (1-based) before he died."""
    return [t["nade"] for t in report.get("throws") or []
            if t.get("round") == rnd - 1 and int(t.get("tick") or 0) < death]


def guide(report: dict, flag: dict) -> dict | None:
    """The guide for flagged round `flag` of match `report`, None without its duel's trace."""
    death = int(flag.get("tick") or 0) + FLAG_LEAD
    duel = next((d for d in report.get("lost_duels") or [] if d.get("tick") == death), None)
    tr = (duel or {}).get("trace") or {}
    frames = tr.get("frames") or []
    if not frames:
        return None
    mine, his = tr.get("my_shots") or [], tr.get("killer_shots") or []
    me = tr.get("me") or {}

    def at(t: float) -> int:
        return death + round(t * TICKRATE)

    jumps = [{"label": "The set-up, 5 s before: where are you going, where is your team?",
              "cmd": f"demo_gototick {death - FLAG_LEAD}"}]
    facts: dict = {"his_gun": (tr.get("killer") or {}).get("weapon"), "my_gun": me.get("weapon"),
                   "my_hp": me.get("health"), "nades": nades(report, int(flag.get("round") or 0), death)}
    questions = []
    if mine and his:
        gap = round(mine[0] - his[0], 2)
        facts["gap_s"] = gap
        questions.append({"q": "Who shot first?", "options": ["You", "Him", "The same moment"],
                          "answer": 2 if abs(gap) < SAME else 0 if gap < 0 else 1,
                          "why": f"{abs(gap):.2f} s apart"})
    if his:
        jumps.append({"label": "Paused just before he shoots: where is your crosshair?",
                      "cmd": f"demo_gototick {at(his[0]) - FIRST_SHOT_GAP}; demo_pause"})
        off = aim_off(frames[_frame(frames, his[0])])
        facts["aim_off"] = off
        questions.append({"q": "When he started shooting, where was your crosshair?",
                          "options": ["On him", "Close: a small flick", "Far off: the wrong angle"],
                          "answer": 0 if off < ON else 1 if off < CLOSE else 2, "why": f"{off:.0f}° off him"})
    if mine:
        jumps.append({"label": "Your first shot, at quarter speed: were you still?",
                      "cmd": f"demo_gototick {at(mine[0]) - FIRST_SHOT_GAP}; demo_timescale 0.25"})
        w = (classname(me.get("weapon")) or "").removeprefix("weapon_")
        v, limit = speed(frames, mine[0]), MAX_SPEED.get(w, 230) * MOVING_FRACTION
        facts["speed"] = round(v)
        questions.append({"q": "Your first shot: were you standing still?", "options": ["Still", "Moving"],
                          "answer": 0 if v <= limit else 1, "why": f"{v:.0f} u/s, accurate below {limit:.0f}"})
    elif his:
        questions.append({"q": "You never fired. Why?", "options": [
            "I didn't see him", "I saw him too late", "Reloading or switching", "Flashed"], "answer": None})
    if "opening" in str(flag.get("why")):
        questions.append({"q": "Did you have to take this duel first?", "options": [
            "Yes, my job this round", "No: I could wait for a teammate or utility", "Not sure"], "answer": None})
    else:
        questions.append({"q": "Could a teammate trade you?", "options": [
            "Yes, he was close but late", "No, too far", "He was close but looking elsewhere"], "answer": None})
    return {"jumps": jumps, "facts": facts, "questions": questions}
