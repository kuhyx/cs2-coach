"""A guided review of one flagged round (kuhy, 2026-12-18: "just watching demo feels like I would
not achieve too much since I dont really know what to do while watching, I expcetd coach to
support me in that").

The stops to make in the replay, what happened there in numbers, and questions with the answer
the demo holds (None: his own judgement). The questions follow the flag's kind (coach.matchflags,
kuhy, 2026-12-19: "REALLY all review points are about either not trading or losing opening
duels?"): a lost duel's trace (coach.duels) asks who shot first, where his crosshair was and if he
stood still; coach.roundkinds adds the kind's own (teammates and angles, the grenades he held);
a missed trade asks where his mate died and where he looked then, and coach.tradeanswer if he could
have traded him.

    {"jumps": [{"label", "cmd", "t": s from his death (a missed trade: the mate's), < 0 before}],
     "facts": {...}, "questions": [{"q", "options", "answer", "why", "hint": what the data says,
                                    shown when he is "Not sure", "jump": the stop that shows it}]}

The app's review page (app/lib/screens/review_round.dart) asks each before it shows the answer.
"""
from __future__ import annotations

from coach import duelmath, roundkinds, tradeanswer
from coach.weapons import WEAPONS
from coach.duelmath import FIRST_SHOT_GAP, TICKRATE, aim_off, speed  # noqa: F401 (tests use speed)

FLAG_LEAD = 5 * TICKRATE        # coach.matchflags flags a moment this many ticks before it
ON, CLOSE = 5.0, 20.0           # degrees off his head: crosshair on him, a small flick
SAME = 0.1                      # s: two first shots this close are a draw
PRE = FIRST_SHOT_GAP / TICKRATE  # s: stop this much before a shot
NAMES = {v: k for k, v in WEAPONS.items()}


def gun(w: str | None) -> str:
    """'ak47' / 'weapon_ak47' / 'AK-47' -> 'AK-47'."""
    w = w or "?"
    return NAMES.get(w.removeprefix("weapon_"), w)


def nades(report: dict, rnd: int, death: int) -> list[str]:
    """The grenades he threw in round `rnd` (1-based) before he died."""
    return [t["nade"] for t in report.get("throws") or []
            if t.get("round") == rnd - 1 and int(t.get("tick") or 0) < death]


def _jump(death: int, t: float, label: str, tail: str = "") -> dict:
    return {"label": label, "cmd": f"demo_gototick {death + round(t * TICKRATE)}{tail}", "t": round(t, 2)}


def aim(off: float) -> int:
    """The crosshair answer: 0 on him, 1 a small flick, 2 the wrong angle."""
    return 0 if off < ON else 1 if off < CLOSE else 2


def _duel(f: dict, jumps: list[dict], questions: list[dict], facts: dict, death: int) -> None:
    """The questions a lost duel's numbers answer."""
    mine, his = f["mine"], f["his"]
    if mine is not None and his is not None:
        gap = f["gap"]
        facts["gap_s"] = gap
        who = "you" if gap < 0 else "he"
        ms = f"{abs(gap) * 1000:.0f} ms apart"  # kuhy read "The same moment" at "0.02 s" as a bug
        questions.append({"q": "Who shot first?", "options": ["You", "Him", f"A draw: within {SAME:g} s"],
                          "answer": 2 if abs(gap) < SAME else 0 if gap < 0 else 1, "why": ms,
                          "hint": f"Your burst began {-mine:.2f} s before you died, his {-his:.2f} s: {who} fired first"
                                  if abs(gap) >= SAME else f"You both opened fire {ms}, under {SAME * 1000:.0f} ms: a draw"})
    if his is not None:
        jumps.append(_jump(death, his - PRE, "Paused just before he shoots: where is your crosshair?", "; demo_pause"))
        off = f["off"]
        facts["aim_off"] = off
        questions.append({"q": "When he started shooting, where was your crosshair?",
                          "options": ["On him", "Close: a small flick", "Far off: the wrong angle"],
                          "answer": aim(off), "why": f"{off:.0f}° off him", "jump": len(jumps) - 1,
                          "hint": f"At his first bullet your crosshair pointed {off:.0f}° away from him"
                                  f" (on him: under {ON:.0f}°, a small flick: under {CLOSE:.0f}°)"})
    if mine is not None:
        jumps.append(_jump(death, mine - PRE, "Your first shot, at quarter speed: were you still?", "; demo_timescale 0.25"))
        v, top = f["speed"], f["limit"]
        facts["speed"] = v
        questions.append({"q": "Your first shot: were you standing still?", "options": ["Still", "Moving"],
                          "answer": 0 if v <= top else 1, "why": f"{v} u/s, accurate below {top}", "jump": len(jumps) - 1,
                          "hint": f"You moved at {v} u/s as you fired; your {f['gun'] or 'gun'} is accurate only below {top} u/s"})
    elif his is not None:
        questions.append({"q": "You never fired. Why?", "options": [
            "I didn't see him", "I saw him too late", "Reloading or switching", "Flashed"], "answer": None, "why": "",
            "hint": f"He opened fire {-his:.2f} s before you died and you never shot back: watch the stop before his shot"})


def _trade(report: dict, flag: dict, death: int) -> dict | None:
    """A missed trade: his mate's death at `death`, from coach.trades' chance."""
    c = next((c for c in report.get("trade_chances") or [] if c.get("tick") == death), None)
    if not c:
        return None
    me, killer, seen = c.get("me") or {}, c.get("killer") or {}, float(c.get("seen_s") or 0)
    jumps = [_jump(death, -5, "The set-up, 5 s before: where are you and your mate going?"),
             _jump(death, 0, "Your mate dies: where are you looking?", "; demo_pause")]
    if seen >= SAME:  # in sight at once: the mate's death is that stop
        jumps.append(_jump(death, seen, "His killer in sight: the moment to swing", "; demo_pause"))
    when = ("never in sight" if c.get("seen_s") is None else f"in sight {seen:.1f} s after" if seen >= SAME
            else "in sight at once")
    facts = {"his_gun": gun(killer.get("weapon")), "my_gun": gun(me.get("weapon")), "my_hp": None,
             "nades": nades(report, int(flag.get("round") or 0), death)}
    answer, why = tradeanswer.answer(c)
    dz = c.get("killer_dz") or 0
    questions = [{"q": "Could you trade him?", "options": tradeanswer.OPTIONS,
                  "answer": answer, "why": why, "jump": len(jumps) - 1,
                  "hint": f"Your mate fell {c.get('dist')} u from you; his killer, {c.get('killer_dist')} u from you"
                          + (f" and {tradeanswer.level(dz)}" if abs(dz) > tradeanswer.LEVEL_DZ else "") + f", was {when} and lived"
                          + (f"; {c['busy']} other {'enemy' if c['busy'] == 1 else 'enemies'} nearer you in sight too"
                             if c.get("busy") else "")}]
    if me.get("pos") and me.get("ang") and killer.get("pos"):
        off = aim_off({"me": [*me["pos"], me["ang"][1], me["ang"][0]], "killer": [*killer["pos"], 0, 0]})
        facts["aim_off"] = off
        questions.append({"q": "When your mate died, where was your crosshair?",
                          "options": ["On his killer", "Close: a small flick", "Far off: the wrong angle"],
                          "answer": aim(off), "why": f"{off:.0f}° off his killer", "jump": 1,
                          "hint": f"Pause at your mate's death: your crosshair was {off:.0f}° away from his killer"})
    questions.append({"q": "What held you back?", "options": [
        "I didn't see it happen", "Waiting for him to come to me", "Busy with another enemy", "Reloading or switching"],
        "answer": None, "why": "", "hint": f"His killer had a {gun(killer.get('weapon'))}, you a {gun(me.get('weapon'))};"
                                f" watch from your mate's death to the moment he was in sight"})
    return {"jumps": jumps, "facts": facts, "questions": questions}


def guide(report: dict, flag: dict) -> dict | None:
    """The guide for flagged round `flag` of match `report`; None without its moment's data."""
    death = int(flag.get("death_tick") or int(flag.get("tick") or 0) + FLAG_LEAD)
    kind = flag.get("kind")
    if kind == "trade":
        return _trade(report, flag, death)
    if kind in roundkinds.ROUND:
        return roundkinds.buy(flag)
    duel = next((d for d in report.get("lost_duels") or [] if d.get("tick") == death), None)
    tr = (duel or {}).get("trace") or {}
    f = duelmath.facts(tr)
    if not f and not kind:
        return None
    jumps = [_jump(death, -5, "The set-up, 5 s before: where are you going, where is your team?")]
    facts: dict = {"his_gun": (tr.get("killer") or {}).get("weapon"), "my_gun": (tr.get("me") or {}).get("weapon"),
                   "my_hp": (tr.get("me") or {}).get("health"), "nades": nades(report, int(flag.get("round") or 0), death)}
    questions: list[dict] = []
    if f:
        _duel(f, jumps, questions, facts, death)
    else:
        jumps.append(_jump(death, -1, "A second before you die: the radar, who sees you, who is near?", "; demo_pause"))
    roundkinds.ask(flag, f, facts, questions, len(jumps) - 1)
    return {"jumps": jumps, "facts": facts, "questions": questions}
