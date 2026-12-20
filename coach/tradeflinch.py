"""Trade drill: the headshot flinch (plugins/TradeDrill/TradeDrill.Flinch.cs, idea 1797711430-4).

Review 1797711430: 4 spot 1 losses (rows 489, 493, 891, 896) did 93 damage to the helmeted killer with the first
shot and he died 0.04 to 0.14 s later; even a perfect 0.15 s follow-up could not land before the 0.4 s killer shot.
Builds on the follow-up (coach.tradefollow, idea 1797609176-5). His first hit that leaves the killer alive, when it
is a head hit, holds the killer's weapon for FLINCH_S from that hit (the killer is the game's bot AI; the plugin
blocks his attack, as the self-test blocks the bot playing him). Every rep row says "flinch" (true or false) and
"flinch_shot_s", the time from that hit to the killer's next shot (null: none). No HUD line. The self-test tells
its follow-up rep's hit head. score() adds "flinches" and "flinch_lost" (those that still ended a loss).
"""
from __future__ import annotations

FLINCH_S = 0.2         # TradeDrill.Flinch.cs FlinchS
TICK_S = 1 / 64
LOSSES = ("lost", "lost_hit")
LOGGED = ("every rep logged flinch (true or false) and flinch_shot_s; a flinch had a hit that left the killer alive, "
          f"and his next shot came {FLINCH_S} s after it or later")
STAGED = "the self-test's follow-up rep flinched the killer on its hit (told head)"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _row(r: dict) -> bool:
    if not isinstance(r.get("flinch"), bool) or "flinch_shot_s" not in r:
        return False
    shot = r["flinch_shot_s"]
    if not r["flinch"]:
        return shot is None
    return _num(r.get("killer_hp_after")) and (shot is None or _num(shot) and shot >= FLINCH_S - TICK_S)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's flinch checks over its rep rows."""
    staged = [r for r in reps if r.get("test_follow") is True and _num(r.get("killer_hp_after"))]
    return [(LOGGED, bool(reps) and all(_row(r) for r in reps)),
            (STAGED, bool(staged) and all(r.get("flinch") is True for r in staged))]


def score(reps: list[dict]) -> dict:
    """The reps that flinched the killer and the ones of them that still ended a loss."""
    f = [r for r in reps if r.get("flinch") is True]
    return {"flinches": len(f), "flinch_lost": sum(r.get("result") in LOSSES for r in f)}
