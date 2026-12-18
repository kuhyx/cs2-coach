"""The peek drill's pistol follow-up (plugins/PeekReplay/PeekReplay.Follow.cs): its rows checked on the self-test,
its median in the coach's score.

Review 1797601184: the bot is Game.Sturdy (100 HP, armor, helmet), so a P250 head tap (about 97) or a USP one
(about 70) never kills; six head-first losses that day had exactly 1 hit. His first hit, if on the head and the
bot lives, logs the bot's HP after it ("bot_hp_after", else null) and "followup_s", the time to his next shot
(null: none). On a pistol spot, a rep he dies in with no shot within FOLLOW_S of that hit is "no_followup", a
loss ("HEAD HIT, 30 HP LEFT: TAP AGAIN"). With pistol_spam (coach.peekpistol, only before any hit, its reset
0.30 s) the two pistol rules agree: one tap at range, then after a head hit the next tap by 0.45 s.
The self-test stages one rep where any gun counts and the bot playing me can't fire after its hit ("test_follow").
score() adds "followup_s", the median of the pistol reps' followup_s, "head_hits_alive", the pistol reps whose
head hit left the bot alive, and "no_followup", those he died in without the follow-up.
"""
from __future__ import annotations

from statistics import median

from coach import peekpistol, peekreplay

FOLLOW_S = 0.45  # PeekReplay.Follow.cs FollowS
NO = "no_followup"
LOSSES = (peekpistol.SPAM, NO)  # the pistol losses (Model.cs Progress.Record's lost)
LOGGED = ("every rep logs bot_hp_after (a first hit on the head that left the bot alive, else null) and followup_s "
          "(null with no such hit); every lost pistol rep with one had its follow-up in time")
STAGED = (f"a rep he died in with no shot within {FOLLOW_S} s of a head hit that left the bot alive ended {NO} "
          "(the self-test's staged rep: any gun), a loss, not counted")
MANY = (peekpistol.SPAMMED, STAGED)  # checks lap 1 alone may miss (coach.peektest.MANY_REPS)


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _late(r: dict) -> bool:
    """No follow-up shot within FOLLOW_S of the head hit."""
    return not (_num(r.get("followup_s")) and r["followup_s"] <= FOLLOW_S)


def _row(r: dict) -> bool:
    hp, f = r.get("bot_hp_after", -1), r.get("followup_s", -1)
    if hp is None:
        return f is None
    pistol = r.get("weapon") in peekpistol.PISTOLS
    return (_num(hp) and hp > 0 and r.get("head_first") is True and (f is None or _num(f) and f > 0)
            and not (pistol and r.get("result") == "lost" and _late(r)))


def _staged(r: dict) -> bool:
    return ((r.get("test_follow") is True or r.get("weapon") in peekpistol.PISTOLS) and r.get("head_first") is True
            and _num(r.get("bot_hp_after")) and r["bot_hp_after"] > 0 and _late(r)
            and r.get("won") is False and r.get("counted") is False)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """Both pistol rules on the self-test's rows: pistol_spam (coach.peekpistol) and the follow-up."""
    ended = [r for r in reps if r.get("result") == NO]
    return [*peekpistol.checks(reps), (LOGGED, bool(reps) and all(_row(r) for r in reps)),
            (STAGED, bool(ended) and all(_staged(r) for r in ended))]


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """coach.peekreplay.score, and the pistol reps' follow-up after a head hit."""
    g = peekreplay.score(rs, wins, slack)
    reps = [r for r in rs if r.get("result") not in (None, *peekreplay.AWAY)
            and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    alive = [r for r in reps if r.get("weapon") in peekpistol.PISTOLS and r.get("bot_hp_after") is not None]
    times = [r["followup_s"] for r in alive if _num(r.get("followup_s"))]
    return g | {"followup_s": round(median(times), 2) if times else None, "head_hits_alive": len(alive),
                "no_followup": sum(r.get("result") == NO for r in alive)}
