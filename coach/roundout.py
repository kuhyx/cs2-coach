"""A flagged death with a grenade or a knife in his hand (plan reports/review-plan-2026-12-19.md, R7/P1b).

coach.duels keeps his last gun in a lost duel's trace, so the guide asked where that gun's crosshair
was and whether he stood still for its first shot: D2a round 20 read "3.1° on him" while he held an
HE, which means nothing. coach.deathctx reads the weapon in his hand a tick before he died
("in_hand"); with a grenade or a knife out the guide drops those questions and asks why it was out
there instead (his own call: the demo can't tell a throw from walking an open angle with it).
"""
from __future__ import annotations

OUT = ("grenade", "flashbang", "molotov", "decoy", "knife", "bayonet")  # demoparser2's active_weapon_name, lower case
AIM_QS = ("When he started shooting, where was your crosshair?", "At your first shot, where was your crosshair?",
          "Your first shot: were you standing still?", "You never fired. Why?")  # coach.roundguide._duel: about a gun he didn't hold
AIM_FACTS = ("aim_off", "aim_u", "aim_dist", "speed")
OPTIONS = ["Throwing it now", "Should have been behind cover", "Should have had the rifle"]


def out(flag: dict) -> str | None:
    """The grenade or knife in his hand as he died ("High Explosive Grenade", "knife_t"); None: a gun, or
    an old report without "in_hand"."""
    w = flag.get("in_hand")
    return w if w and any(x in w.lower() for x in OUT) else None


def ask(flag: dict, facts: dict, questions: list[dict], at: int) -> None:
    """With a grenade or knife out: the aim questions of `questions` give way to "Why was it out here?"
    (in their place, at the stop the crosshair question had, else `at`), in place."""
    w = out(flag)
    if not w:
        return
    gone = [i for i, q in enumerate(questions) if q.get("q") in AIM_QS]
    jump = questions[gone[0]]["jump"] if gone else at
    for k in AIM_FACTS:
        facts.pop(k, None)
    facts["in_hand"] = w
    questions[:] = [q for i, q in enumerate(questions) if i not in gone]
    questions.insert(gone[0] if gone else 0, {
        "q": "Why was it out here?", "options": OPTIONS, "answer": None, "why": "", "jump": jump,
        "hint": f"A tick before you died you held the {w}, not a gun: were you throwing it, or walking an open"
                f" angle with it out? Watch this stop for where cover was"})
