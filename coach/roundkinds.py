"""The questions a flagged death's kind asks (coach.matchflags), after its duel's (coach.roundguide).

The demo guides (csdb.gg, mapsense.gg, tapin.gg, boosteria.org): a positioning death is reviewed
by where his teammates were and how many angles saw him; a utility death by the grenades he
still held; an opening death by whether he had to take it; an economy one (coach.economy) by the
money: the team's buys, the gun he could have saved, what his killer had bought. Each question's "hint" is what the
data says, shown when he is "Not sure"; "jump" is the guide's stop that shows it.
"""
from __future__ import annotations

from coach import deathctx

ISOLATED_DIST = 1200        # as coach.deathkinds: no teammate within this, nobody can trade him
SIDE, BEHIND = 20.0, 135.0  # degrees off where he looked: the killer to his side, behind him
POSITIONING = {"alone", "crossfire", "flank", "caught", "spot"}


def _mates(flag: dict, at: int) -> dict:
    """Where his nearest teammate was; without the flag's number (an old report) his own call."""
    if "mate_dist" not in flag:
        return {"q": "Could a teammate trade you?", "options": [
            "Yes, he was close but late", "No, too far", "He was close but looking elsewhere"], "answer": None,
            "why": "", "hint": "", "jump": 0}
    d = flag["mate_dist"]
    if "mate_saw" not in flag:  # a report from before the sight was read: the distance alone
        return {"q": "Where was your nearest teammate?", "options": [
            "Close enough to trade you", "Too far to trade you", "No teammate alive"],
            "answer": 2 if d is None else 1 if d > ISOLATED_DIST else 0,
            "why": "no teammate alive" if d is None else f"nearest teammate {d} u away",
            "hint": "Every teammate was dead: a clutch, nobody to trade you" if d is None
            else f"A tick before you died your nearest teammate was {d} u away (a trade needs under {ISOLATED_DIST} u)",
            "jump": at}
    saw = flag["mate_saw"]
    answer = 3 if d is None else 0 if saw is not None else 2 if d > ISOLATED_DIST else 1
    when = "" if saw is None else f"{-saw:.1f} s before you died" if saw < 0 else f"{saw:.1f} s after you died"
    return {"q": "Could a teammate trade you?", "options": [
        "Yes: a teammate saw your killer", "No: close, but no teammate could see him", "No: too far", "No teammate alive"],
        "answer": answer,
        "why": ["a teammate saw him " + when, f"nearest teammate {d} u away, none saw him",
                f"nearest teammate {d} u away", "no teammate alive"][answer],
        "hint": "Every teammate was dead: a clutch, nobody to trade you" if d is None
        else f"Your nearest teammate was {d} u away; " + (
            f"a teammate had your killer in sight {when}: a trade was on" if saw is not None else
            f"no teammate had your killer in sight from {deathctx.SIGHT_BEFORE_S:.0f} s before you died to "
            f"{deathctx.SIGHT_AFTER_S:.0f} s after (a wall, a smoke or another level): nobody could trade you"),
        "jump": at}


def _angles(flag: dict, f: dict | None, at: int) -> list[dict]:
    out = []
    seen = flag.get("seen_by") or 0
    if seen:
        out.append({"q": "How many enemies could see you?", "options": ["One", "Two or more"],
                    "answer": 0 if seen == 1 else 1, "why": f"{seen} had you spotted", "jump": at,
                    "hint": f"{seen} {'enemy' if seen == 1 else 'enemies'} had you in sight a tick before you died"})
    if flag.get("kind") == "flank" and f and f["off"] is not None:
        off = f["off"]
        out.append({"q": "Where did he shoot you from?", "options": ["Where I was looking", "From my side", "From behind me"],
                    "answer": 0 if off < SIDE else 1 if off < BEHIND else 2, "why": f"{off:.0f}° from where you looked",
                    "hint": f"As he opened fire he stood {off:.0f}° away from your crosshair: an angle nobody covered for you",
                    "jump": 1})
    return out


def _utility(flag: dict, facts: dict) -> list[dict]:
    held, thrown = flag.get("held") or [], facts.get("nades") or []
    did = f"you threw {', '.join(thrown)} before it" if thrown else "you threw nothing that round"
    return [{"q": "Which grenades did you still have when you died?", "options": ["None", "One", "Two or more"],
             "answer": min(len(held), 2), "why": ", ".join(held) or "none",
             "hint": f"A tick before you died you still had {', '.join(held) or 'nothing'}; {did}", "jump": 0},
            {"q": "Which one could have won this fight?", "options": [
                "A flash before the peek", "A smoke on his angle", "A molly to push him off", "None of them"],
             "answer": None, "why": "", "jump": 0,
             "hint": f"You held {', '.join(held) or 'nothing'}: watch the set-up for where it could have gone"}]


def ask(flag: dict, f: dict | None, facts: dict, questions: list[dict], at: int) -> None:
    """Add the questions of `flag`'s kind; `f`: its duel's numbers (coach.duelmath.facts), `at`: the
    guide's last stop."""
    kind = flag.get("kind")
    if kind in POSITIONING:
        questions += [_mates(flag, 0), *_angles(flag, f, at)]
    if kind == "utility":
        questions += _utility(flag, facts)
    if kind == "spot":
        questions.append({"q": "You keep dying here. What would you change?", "options": [
            "Another angle", "A flash or smoke first", "Hold back for a mate", "Skip the spot"], "answer": None,
            "why": "", "hint": f"{flag.get('why')}: watch the set-up, how you walked in", "jump": 0})
    if kind in ("save", "anti_eco"):
        questions += _economy(kind, flag.get("eco") or {})
    if kind == "opening" or "opening" in str(flag.get("why")):
        mate = flag.get("mate_dist")
        questions.append({"q": "Did you have to take this duel first?", "options": [
            "Yes, my job this round", "No: I could wait for a teammate or utility", "Not sure"], "answer": None, "why": "",
            "hint": "The round's first death: your team played 4 v 5 from here"
                    + (f"; your nearest teammate was {mate} u away" if mate is not None else "")
                    + ("" if "mate_saw" not in flag else ", and no teammate saw your killer" if flag["mate_saw"] is None
                       else ", and a teammate saw your killer"), "jump": 0})
    elif kind not in POSITIONING:
        questions.append(_mates(flag, 0))


ROUND = {"buy_alone", "save_alone", "no_drop"}   # coach.economy: a round's buy, not a death


def _team(eco: dict) -> str:
    return ", ".join(f"${b}" for b, _ in eco.get("mates") or []) or "none"


def _alive(eco: dict) -> list[dict]:
    us, them = ((eco.get("alive") or [None, None]) + [None, None])[:2]
    if us is None or them is None:
        return []
    us += 1
    return [{"q": "How many were alive on each side when you took this fight?",
             "options": ["We had more", "About even", "They had 2 or more more"],
             "answer": 0 if us > them else 2 if them - us >= 2 else 1, "why": f"{us} v {them}", "jump": 0,
             "hint": f"A tick before you died it was {us} of you against {them}, and you carried ${eco.get('gear')} of gear"}]


def _economy(kind: str, eco: dict) -> list[dict]:
    """The questions of a death kind of coach.economy."""
    nxt = eco.get("next_start")
    if kind == "save":
        return [*_alive(eco), {"q": "Could you have saved the gun?", "options": [
            "Yes: hide and keep it", "No: the bomb or the clock forced it", "Not sure"], "answer": None, "why": "",
            "hint": f"The round was lost; you died with ${eco.get('gear')} of gear"
                    + (f" and started the next round with ${nxt} (a rifle and armor cost about $3700)" if nxt is not None else ""),
            "jump": 0}]
    kb, gear = eco.get("killer_buy"), eco.get("gear")
    return [{"q": "What had your killer bought?", "options": ["A full buy", "A force", "An eco: a pistol"],
             "answer": 2 if (kb or 0) < 1500 else 1, "why": f"${kb} of gear", "jump": 0,
             "hint": f"At the end of buy time his gear was worth ${kb}, yours ${gear}"},
            {"q": "What let him win it?", "options": [
                "Too close: in his pistol's range", "I was alone, nobody traded", "I peeked him myself"], "answer": None,
             "why": "", "jump": 0, "hint": "Watch the set-up: an eco wins by getting close or catching one player alone"}]


def buy(flag: dict) -> dict:
    """The guide of a round whose buy broke from the team's: the buy, then what came of it."""
    k, eco = flag.get("kind"), flag.get("eco") or {}
    t = int(flag.get("death_tick") or 0)
    jumps = [{"label": "The buy: the team's money and what each one buys (scoreboard: Tab)",
              "cmd": f"demo_gototick {t - 18 * 64}; demo_pause", "t": -18.0},
             {"label": "Buy time ends: who has what", "cmd": f"demo_gototick {t}; demo_pause", "t": 0.0}]
    team, start, left = _team(eco), eco.get("start"), eco.get("left")
    q = [{"q": "What did your teammates buy?", "options": ["Full buys", "A mix", "They saved"],
          "answer": 2 if k == "buy_alone" else 0 if k == "save_alone" else 1,
          "why": f"their gear: {team}", "jump": 1, "hint": f"When buy time ended your teammates' gear was worth {team}"}]
    if k == "buy_alone":
        q.append({"q": "Why did you buy?", "options": ["Nobody called a save", "I had the money", "To force with them"],
                  "answer": None, "why": "", "jump": 0,
                  "hint": f"You spent ${eco.get('spent')} of ${start}; with them saving, that money buys you a rifle together next round"})
    elif k == "save_alone":
        q.append({"q": "Could you buy with them?", "options": ["Yes: a full buy", "Only a force", "No"], "answer": 0,
                  "why": f"${start} at the round start", "jump": 0,
                  "hint": f"You had ${start} as the round began; a rifle and armor cost about $3700"})
    else:
        q.append({"q": "Could you drop a teammate a gun?", "options": ["Yes", "No: not enough money"], "answer": 0,
                  "why": f"${left} left after your buy", "jump": 1,
                  "hint": f"You kept ${left} after buying; the teammates' money at the start: "
                          + ", ".join(f"${s}" for _, s in eco.get("mates") or [])})
    return {"jumps": jumps, "facts": {"buy": eco.get("buy"), "start": start, "spent": eco.get("spent"), "left": left,
                                      "team": [b for b, _ in eco.get("mates") or []]}, "questions": q}
