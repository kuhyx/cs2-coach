"""Trade drill: the follow-up shot after a hit that doesn't kill (plugins/TradeDrill/TradeDrill.Follow.cs).

Review 1797609176: 13 of 21 losses had a hit on the killer (32 HP left on average); rows 12-13 a P250 head hit
left him on 6 HP and he died 0.07-0.15 s later with no second hit. Ported from the peeks drill's pistol follow-up
(coach.peekfollow, idea 1797601184-1), for every hit and gun. His first hit that leaves the killer alive logs the
killer's HP after it ("killer_hp_after", else null) and "followup_s", the time to his next shot (null: none). A
rep he dies in with no shot within FOLLOW_S of that hit is LOST_HIT, not "lost": a loss, flashed "6 HP left: fire
again at once". A bolt-action gun (BOLT) can't fire again that soon: its loss stays "lost". The self-test stages
one rep where the bot playing him can't fire after its hit ("test_follow"). score() adds "lost_hit", "hits_alive"
(reps whose hit left the killer alive) and "followup_s" (their median).
"""
from __future__ import annotations

from statistics import median

from coach import tradeflinch, tradeshots

FOLLOW_S = 0.25        # TradeDrill.Follow.cs FollowS
LOST_HIT = "lost_hit"
BOLT = ("weapon_awp", "weapon_ssg08")
LOGGED = ("every rep logged killer_hp_after (his first hit that left the killer alive, else null) and followup_s "
          f"(null with no such hit); every loss with one had its follow-up within {FOLLOW_S} s")
STAGED = (f"a rep he died in with no shot within {FOLLOW_S} s of a hit that left the killer alive ended {LOST_HIT} "
          "(the self-test's staged rep), no trade")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def late(r: dict) -> bool:
    """No follow-up shot within FOLLOW_S of the hit."""
    return not (_num(r.get("followup_s")) and r["followup_s"] <= FOLLOW_S)


def _row(r: dict) -> bool:
    if "killer_hp_after" not in r or "followup_s" not in r:
        return False
    hp, f = r["killer_hp_after"], r["followup_s"]
    if hp is None:
        return f is None and r.get("result") != LOST_HIT
    return (_num(hp) and hp > 0 and (r.get("my_hits") or 0) > 0 and (f is None or _num(f) and f > 0)
            and not (r.get("result") == "lost" and r.get("weapon") not in BOLT and late(r)))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's follow-up checks over its rep rows."""
    ended = [r for r in reps if r.get("result") == LOST_HIT]
    return [(LOGGED, bool(reps) and all(_row(r) for r in reps)),
            (STAGED, bool(ended) and all(r.get("test_follow") is True and _num(r.get("killer_hp_after")) and late(r)
                                         and r.get("traded") is False for r in ended)), *tradeflinch.checks(reps),
            *tradeshots.checks(reps, FOLLOW_S, BOLT)]


def follow_score(reps: list[dict]) -> dict:
    """The lost_hit reps apart, the reps whose hit left the killer alive and their median follow-up."""
    alive = [r for r in reps if _num(r.get("killer_hp_after"))]
    times = [r["followup_s"] for r in alive if _num(r.get("followup_s"))]
    return {"lost_hit": sum(r.get("result") == LOST_HIT for r in reps), "hits_alive": len(alive),
            "followup_s": round(median(times), 2) if times else None} | tradeflinch.score(reps) | tradeshots.score(reps)
