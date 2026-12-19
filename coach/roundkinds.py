"""The questions a flagged death's kind asks (coach.matchflags), after its duel's (coach.roundguide).

The demo guides (csdb.gg, mapsense.gg, tapin.gg, boosteria.org): a positioning death is reviewed
by where his teammates were and how many angles saw him; a utility death by the grenades he
still held; an opening death by whether he had to take it. Each question's "hint" is what the
data says, shown when he is "Not sure"; "jump" is the guide's stop that shows it.
"""
from __future__ import annotations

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
    return {"q": "Where was your nearest teammate?", "options": [
        "Close enough to trade you", "Too far to trade you", "No teammate alive"],
        "answer": 2 if d is None else 1 if d > ISOLATED_DIST else 0,
        "why": "no teammate alive" if d is None else f"nearest teammate {d} u away",
        "hint": "Every teammate was dead: a clutch, nobody to trade you" if d is None
        else f"A tick before you died your nearest teammate was {d} u away (a trade needs under {ISOLATED_DIST} u)",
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
    if kind == "opening" or "opening" in str(flag.get("why")):
        mate = flag.get("mate_dist")
        questions.append({"q": "Did you have to take this duel first?", "options": [
            "Yes, my job this round", "No: I could wait for a teammate or utility", "Not sure"], "answer": None, "why": "",
            "hint": "The round's first death: your team played 4 v 5 from here"
                    + (f"; your nearest teammate was {mate} u away" if mate is not None else ""), "jump": 0})
    elif kind not in POSITIONING:
        questions.append(_mates(flag, 0))
