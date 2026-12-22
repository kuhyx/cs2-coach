"""A guided review of one flagged round (kuhy, 2026-12-18: "just watching demo feels like I would
not achieve too much since I dont really know what to do while watching, I expcetd coach to
support me in that").

The stops to make in the replay, what happened there in numbers, and questions with the answer
the demo holds (None: his own judgement). The questions follow the flag's kind (coach.matchflags,
kuhy, 2026-12-19: "REALLY all review points are about either not trading or losing opening
duels?"): a lost duel's trace (coach.duels) asks who shot first, where his crosshair was (in u at his
range, coach.duelmath.miss) and if he stood still; coach.roundkinds adds the kind's own (teammates and
angles, the grenades he held) and coach.fightcall puts "Should you have taken this fight?" first; a missed trade asks where his mate died and where he looked then, and
coach.tradeanswer if he could have traded him.

    {"jumps": [{"label", "cmd", "t": s from his death (a missed trade: the mate's), < 0 before}],
     "facts": {...}, "questions": [{"q", "options", "answer", "why", "hint": what the data says,
                                    shown when he is "Not sure", "jump": the stop that shows it}]}

The app's review page (app/lib/screens/review_round.dart) asks each before it shows the answer.
"""
from __future__ import annotations

from coach import duelhits, duelmath, fightcall, roundkinds, roundout, tradeanswer
from coach.duelmath import FIRST_SHOT_GAP, SAME, TICKRATE, miss, speed  # noqa: F401 (tests use speed)
from coach.weapons import WEAPONS

FLAG_LEAD = 5 * TICKRATE        # coach.matchflags flags a moment this many ticks before it
HEAD, BODY = 4.0, 30.0          # u off his head at his range: inside his 8 u head, within a body's width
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


def aim(u: float) -> int:
    """The crosshair answer from `u`, the u between his head and the crosshair at his range (kuhy, 2026-12-19,
    "1°" on the neck, "18°" called a small flick: degrees alone ignore range): 0 on him, 1 a small flick, 2 the
    wrong angle."""
    return 0 if u < HEAD else 1 if u < BODY else 2


def _where(m: dict) -> str:
    """'4 u low, 2 u left': which way the crosshair was off his head; '' when off by a whole angle."""
    if aim(m["u"]) == 2:
        return ""
    up, right = m["up"], m["right"]
    return f", {abs(up):.0f} u {'high' if up > 0 else 'low'}, {abs(right):.0f} u {'right' if right > 0 else 'left'}"


def aim_q(m: dict, facts: dict, q: str, him: str, lead: str, jump: int) -> dict:
    """The crosshair question from `m` (coach.duelmath.miss): `him` ('him', 'his killer'), `lead` the hint's
    first words; adds its numbers to `facts`."""
    facts |= {"aim_off": m["deg"], "aim_u": m["u"], "aim_dist": m["dist"]}
    return {"q": q, "options": [f"On {him}", "Close: a small flick", "Far off: the wrong angle"],
            "answer": aim(m["u"]), "why": f"{m['u']:.0f} u at {m['dist']} u, {m['deg']:.1f}° off {him}", "jump": jump,
            "hint": f"{lead} your crosshair was {m['u']:.0f} u from {'his' if him == 'him' else him + "'s"} head{_where(m)}, {m['dist']} u away"
                    f" ({m['deg']:.1f}°; on {him}: under {HEAD:.0f} u, inside an 8 u head; a small flick: under"
                    f" {BODY:.0f} u, a body's width)"}


def _duel(f: dict, jumps: list[dict], questions: list[dict], facts: dict, death: int) -> None:
    """The questions a lost duel's numbers answer."""
    mine, his = f["mine"], f["his"]
    hits = duelhits.line(f)  # his own hits and his next shot: on the shot-first hint, else on the still one
    if mine is not None and his is not None:
        gap = f["gap"]
        facts["gap_s"] = gap
        who = "you" if gap < 0 else "he"
        ms = f"{abs(gap) * 1000:.0f} ms apart"  # kuhy read "The same moment" at "0.02 s" as a bug
        questions.append({"q": "Who shot first?", "options": ["You", "Him", f"A draw: within {SAME:g} s"],
                          "answer": 2 if abs(gap) < SAME else 0 if gap < 0 else 1, "why": ms,
                          "hint": (f"Your burst began {-mine:.2f} s before you died, his {-his:.2f} s: {who} fired first"
                                   if abs(gap) >= SAME else f"You both opened fire {ms}, under {SAME * 1000:.0f} ms: a draw") + hits})
        hits = ""
    if his is not None:  # he fired first: where his own first bullet went (coach.duelmath.facts' "aim_at")
        t, stop, q, lead = (mine, "Paused just before your first shot", "At your first shot, where was your crosshair?",
                            "At your first shot") if f["aim_at"] == "mine" else (
            his, "Paused just before he shoots", "When he started shooting, where was your crosshair?", "At his first bullet")
        jumps.append(_jump(death, t - PRE, f"{stop}: where is your crosshair?", "; demo_pause"))
        questions.append(aim_q(f["miss"], facts, q, "him", lead, len(jumps) - 1))
    if mine is not None:
        jumps.append(_jump(death, mine - PRE, "Your first shot, at quarter speed: were you still?", "; demo_timescale 0.25"))
        v, top = f["speed"], f["limit"]
        facts["speed"] = v
        questions.append({"q": "Your first shot: were you standing still?", "options": ["Still", "Moving"],
                          "answer": 0 if v <= top else 1, "why": f"{v} u/s, accurate below {top}", "jump": len(jumps) - 1,
                          "hint": f"You moved at {v} u/s as you fired; your {f['gun'] or 'gun'} is accurate only below {top} u/s" + hits})
    elif his is not None:
        questions.append({"q": "You never fired. Why?", "options": [
            "I didn't see him", "I saw him too late", "Reloading or switching", "Flashed"], "answer": None, "why": "",
            "hint": (f"He opened fire {-his:.2f} s before you died" if round(his, 2) else  # 411 r1 read "-0.00 s"
                     "His last burst was one shot, the one that killed you,") + " and you never shot back: watch the stop before his shot"})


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
        m = miss({"me": [*me["pos"], me["ang"][1], me["ang"][0]], "killer": [*killer["pos"], 0, 0]})
        questions.append(aim_q(m, facts, "When your mate died, where was your crosshair?", "his killer",
                               "Pause at your mate's death:", 1))
    questions.append({"q": "What held you back?", "options": [
        "I didn't see it happen", "Waiting for him to come to me", "Busy with another enemy", "Reloading or switching"],
        "answer": None, "why": "", "hint": f"His killer had a {gun(killer.get('weapon'))}, you a {gun(me.get('weapon'))};"
                                f" watch from your mate's death to the moment he was in sight" + (duelhits.EMPTY * duelhits.empty(me))})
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
    roundout.ask(flag, facts, questions, len(jumps) - 1)  # a grenade or knife out: no aim questions
    fightcall.first(flag, facts["my_hp"], questions, tr)  # last, so it stays first: the call before the aim
    return {"jumps": jumps, "facts": facts, "questions": questions}
