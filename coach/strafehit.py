"""Strafe drill: what says he saw the bot, so when react_s starts (StrafeDrill.Hit.cs, StrafeDrill.InSight.cs).

Review 1797862536: spot 30 logged timeout_unseen with saw=false although he hit the bot for 32 damage, so idea
1797772856-3 (coach.strafeunseen) gave that failed spot no weight and could have parked it, and idea 1797861631-0
(coach.strafeblocked) could have called it blocked. The game's Spotted flag misses bots he does see (spot 14 there:
a 90 damage head hit, saw=false). Now his first damage on the bot marks it seen from the moment it appeared, so
react_s is measured as before, and a timeout with damage dealt is timeout_alive: bad, never unseen or blocked.

Review 1798650060: three kills at Connector vs Bombsite A were "prefire" at 0.08, 0.03 and 0.036 s although a trace
from his eye to the bot had been clear for 0.25 s or more: Spotted was late. Now the first clear trace (chest or
head, every 0.1 s) with the bot under 40 degrees off his crosshair starts the clock, or Spotted where it is earlier.
Rows from before have a shorter react_s for the same shot (a longer one where his hit alone said he saw him).

Each rep row has "saw_by": "trace", "spotted", "hit" (seen only by his hit) or None (never seen); older rows never
have "trace". score() adds "saw_by_hit".
"""
from __future__ import annotations

from coach.strafeunseen import UNSEENS

SAW_BY = ("trace", "spotted", "hit")
SEEN = ("a rep he hit the bot in was seen: saw true, saw_by trace, spotted or hit, never timeout_unseen or blocked; "
        "a clear trace started the reaction clock (saw_by trace, with its seen_off_deg)")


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
    """The self-test's: some rep hit the bot, and every rep's sight is as seen() wants; a trace saw him in some rep."""
    traced = [r for r in reps if r.get("saw_by") == "trace"]
    clock = bool(traced) and all(isinstance(r.get("seen_off_deg"), (int, float)) for r in traced)
    return [(SEEN, any(map(_hit, reps)) and all(seen(r) for r in reps) and clock)]


def score(reps: list[dict]) -> dict:
    """"saw_by_hit": the reps the bot was seen in only by his hit (no clear trace, no Spotted)."""
    return {"saw_by_hit": sum(r.get("saw_by") == "hit" for r in reps)}
