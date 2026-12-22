"""Strafe drill: a bot he hit was not unseen (StrafeDrill.Hit.cs).

Review 1797862536: spot 30 logged timeout_unseen with saw=false although he hit the bot for 32 damage, so idea
1797772856-3 (coach.strafeunseen) gave that failed spot no weight and could have parked it, and idea 1797861631-0
(coach.strafeblocked) could have called it blocked. The game's Spotted flag misses bots he does see (spot 14 there:
a 90 damage head hit, saw=false). Now his first damage on the bot marks it seen from the moment it appeared, so
react_s is measured as before, and a timeout with damage dealt is timeout_alive: bad, never unseen or blocked. Each
rep row has "saw_by": "spotted", "hit" (seen only by his hit) or None (never seen). score() adds "saw_by_hit".
"""
from __future__ import annotations

from coach.strafeunseen import UNSEENS

SAW_BY = ("spotted", "hit")
SEEN = "a rep he hit the bot in was seen: saw true, saw_by spotted or hit, never timeout_unseen or blocked"


def _hit(r: dict) -> bool:
    d = r.get("dmg_dealt")
    return isinstance(d, int) and not isinstance(d, bool) and d > 0


def seen(r: dict) -> bool:
    """A rep row's sight as the plugin logs it: saw_by matches saw, and a hit rep was seen and no unseen rep."""
    by = r.get("saw_by")
    if by not in (None, *SAW_BY) or (by is not None) != (r.get("saw") is True):
        return False
    return not _hit(r) or (by is not None and r.get("result") not in UNSEENS)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: some rep hit the bot, and every rep's sight is as seen() wants."""
    return [(SEEN, any(map(_hit, reps)) and all(seen(r) for r in reps))]


def score(reps: list[dict]) -> dict:
    """"saw_by_hit": the reps the bot was seen in only by his hit (Spotted never fired)."""
    return {"saw_by_hit": sum(r.get("saw_by") == "hit" for r in reps)}
