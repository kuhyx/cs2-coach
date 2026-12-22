"""The strafe drill scores the follow-up after a first hit that leaves the bot alive (StrafeDrill.Follow.cs).

Review 1797772856: three reps were lost or timed out after a head first hit (USP 56 twice on spot 26, the bot
left on 44; P250 92 on spot 12, left on 8, he died; AK 35 on spot 15, left on 65), and the drill scored them the
same as a miss, so it never pointed at the finish. Each rep row now has "follow_need" (the first hit, its pellets
too, left the bot alive), "first_hit_hp" (the bot's HP then), "follow_ms" (that hit to his next shot), "follow_hit"
(that shot hit), "follow_speed" (his speed at it), "finish_ms" (the hit to the kill) and "finish_hp" (the HP he
left the bot on, an unfinished rep only). A rep with no kill after it (lost, a timeout) has the result
"unfinished": bad, +2 weight like a loss; its HUD sentence is "FINISH <hp>" (one word + one number: the one
sentence rule). A kill within FINISH_MS of the first hit is a clean kill as usual; a slower one is not clean.
A shot on the move still ends the rep "moving" first. The self-test makes one rep unfinished: the bot playing
his rep ends lost right after its follow-up shot ("test_follow" on its row).
"""
from __future__ import annotations

from statistics import median

FINISH_MS = 400
LOGGED = "a first hit that left the bot alive: the follow-up's ms, hit and speed logged, a clean win finished in 400 ms"
UNFINISHED = "a first hit, no kill: the rep was unfinished, bad, its HUD sentence FINISH and the bot's HP left"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _row(r: dict) -> bool:
    """A row's follow-up fields agree: none without a needed finish, a clean win only within FINISH_MS."""
    need, ms = r.get("follow_need"), r.get("follow_ms")
    if not isinstance(need, bool):
        return False
    if not need:
        return all(r.get(k) is None for k in ("follow_ms", "follow_hit", "follow_speed", "finish_ms", "finish_hp"))
    sure = (ms is None) == (r.get("follow_hit") is None) == (r.get("follow_speed") is None)
    return sure and (r.get("first_hit_hp") or 0) > 0 and not (r.get("clean") and (r.get("finish_ms") or 0) > FINISH_MS)


def _unfinished(r: dict) -> bool:
    hp = r.get("finish_hp")
    return r.get("result") == "unfinished" and _num(hp) and hp > 0 and r.get("hud_result") == f"FINISH {hp}" and not r.get("won")


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rows = [r for r in reps if "follow_need" in r]
    return [(LOGGED, bool(rows) and all(map(_row, rows))
             and any(_num(r.get("follow_ms")) and _num(r.get("follow_speed")) for r in rows)),
            (UNFINISHED, any(r.get("test_follow") and _unfinished(r) and _num(r.get("follow_ms")) for r in rows)
             and all(_unfinished(r) for r in rows if r.get("result") == "unfinished"))]


def score(reps: list[dict]) -> dict:
    """How he finished: unfinished reps, and the follow-up's median ms and hit share after a first hit left the bot alive."""
    need = [r for r in reps if r.get("follow_need")]
    ms = [r["follow_ms"] for r in need if _num(r.get("follow_ms"))]
    hit = [r["follow_hit"] for r in need if isinstance(r.get("follow_hit"), bool)]
    return {"unfinished": sum(r.get("result") == "unfinished" for r in reps), "follow_need": len(need),
            "follow_ms": median(ms) if ms else None, "follow_hit_pct": round(100 * sum(hit) / len(hit), 1) if hit else None}
