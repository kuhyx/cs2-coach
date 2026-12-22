"""Trade drill: a pistol at range is one tap at a time (plugins/TradeDrill/TradeDrill.Tap.cs).

Review 1797711430, spot 2 (his CZ75 against a P90, the killer 950 u off): the first CZ shot landed 0.3 to 2 deg
off, then the held auto sprayed the follow-up away: 10 reps did 72 to 94 damage and the killer lived. Ported from
the peeks drill's pistol rule (coach.peekpistol, idea 1797597201-2). On a spot whose killer is over FAR_U away
(2D) with a pistol ("tap_far"), the rep's shots are timed: two under HELD_MS apart make the rep "held". A kill in
a held rep ends TRADED_HELD, no trade (traded false: a non-trade for the ladder, tries and hints); a loss in it
stays "lost"; either way its line says "HELD: 100 ms between shots, tap every 0.25 s" (his gap; coach.tradescaffold:
two held CZ reps in a row bring two P250 reps). Every rep row logs "tap_far", "held" and "tap_gap_ms" (his shortest gap between shots, null under 2
shots). Self-test: once a rep ended lost_hit, each rep is the tap rep (any gun at any range, the killer on 90 HP,
so the bot playing him fires several shots) until one ends TRADED_HELD; its row says "test_tap".
"""
from __future__ import annotations

TRADED_HELD = "traded_held"
FAR_U = 600.0        # TradeDrill.Tap.cs TapFarU
HELD_MS = 200        # TradeDrill.Tap.cs TapGapS
CHECK = (f"every rep logged tap_far, held and tap_gap_ms; a kill in a held rep (two shots under {HELD_MS} ms apart) was "
         f"{TRADED_HELD}, no trade, and no other kill was held")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_held(r: dict) -> bool:
    """The row's shots made it held: a gap under HELD_MS on a tap spot."""
    return r.get("tap_far") is True and _num(r.get("tap_gap_ms")) and r["tap_gap_ms"] < HELD_MS


def tap_score(reps: list[dict]) -> dict:
    """For the review: the held reps, the kills they cost, the losses with held shots."""
    held = [r for r in reps if r.get("held") is True]
    return {"held_reps": len(held), "held_kills": sum(r.get("result") == TRADED_HELD for r in held),
            "held_losses": sum(r.get("result") == "lost" for r in held)}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's tap check over its rep rows: logged, the held kill alone is TRADED_HELD (and no trade)."""
    kills = [r for r in reps if r.get("result") in ("traded", TRADED_HELD)]
    logged = bool(reps) and all(isinstance(r.get("tap_far"), bool) and isinstance(r.get("held"), bool)
                                and r["held"] is is_held(r) and "tap_gap_ms" in r for r in reps)
    return [(CHECK, logged and any(r["result"] == TRADED_HELD for r in kills)
             and all((r["result"] == TRADED_HELD) is r["held"] and r.get("traded") is (r["result"] == "traded") for r in kills))]
