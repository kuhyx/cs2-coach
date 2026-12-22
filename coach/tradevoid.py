"""Trade drill: a rep whose killer died by another hand is void (plugins/TradeDrill/TradeDrill.Void.cs).

Review 1797609737: a missed_noshot and a missed_unseen rep ended with killer_hp_end 0 and dmg_dealt 0, the killer
dead at the window's end without his hit, and both counted against his trade %. The plugin now ends such a rep
"void" with "killer_died_by" {"by": "world|self|mate|<name>|unknown", "weapon", "s" (since the cue)}, keeps it out
of its Progress (the same spot and try again), and logs killer_hp_end null for a dead pawn. Here: void reps out of
the score (coach.tradedrill.score) and the self-test's check of its staged void.
"""
from __future__ import annotations

from coach.tradeafk import AFK

VOID = "void"
TEST_REP = 3            # the self-test voids the rep after its 3rd counted one (TradeDrill.Void.cs TestVoidTries)
CHECK = "a rep whose killer died by another hand was void, logged who killed him, and its spot and try came again"


def counted(reps: list[dict]) -> list[dict]:
    """The reps that count: all but the void ones, the afk ones (coach.tradeafk) and the P250 ones (coach.tradescaffold)."""
    return [r for r in reps if r.get("result") not in (VOID, AFK) and not r.get("scaffold")]


def voided(reps: list[dict]) -> int:
    return sum(r.get("result") == VOID for r in reps)


def void_ok(rows: list[dict]) -> bool:
    """The self-test's one void rep: after TEST_REP counted reps, the killer's death by another hand logged, no trade,
    no killer_hp_end; the next rep the same spot and try."""
    rs = [r for r in rows if "result" in r and r["result"] != AFK]
    at = [i for i, r in enumerate(rs) if r["result"] == VOID]
    if len(at) != 1 or at[0] != TEST_REP or at[0] + 1 >= len(rs):
        return False
    v, nxt = rs[at[0]], rs[at[0] + 1]
    by = v.get("killer_died_by")
    return (isinstance(by, dict) and by.get("by") not in (None, "me", "unknown") and v.get("traded") is False
            and v.get("killer_hp_end") is None and (nxt.get("spot"), nxt.get("run")) == (v.get("spot"), v.get("run")))
