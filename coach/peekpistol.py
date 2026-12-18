"""The peek drill's pistol at range, checked on the self-test's rows (plugins/PeekReplay/PeekReplay.Pistol.cs).

Review 1797597201: in 3 straight losses on spot 11 he fired 8 USP shots at a bot standing still in the Mid
Doors gap and hit nothing; spray_miss (5 bullets past 900 u) never ended those reps. With a pistol past
FAR_U from the bot, a shot under RESET_MS after his last one, before any hit, ends the rep "pistol_spam", a
loss ("USP at range: one tap, wait for the reset"). Every rep row logs "tap_gap_ms", the median ms between
his shots (null under 2 shots). The self-test stages one rep where any gun at any range counts ("test_pistol").
"""
from __future__ import annotations

PISTOLS = tuple(f"weapon_{w}" for w in ("glock", "usp_silencer", "hkp2000", "p250", "fiveseven", "tec9", "cz75a",
                                         "deagle", "elite", "revolver"))  # PeekReplay.Pistol.cs Pistols
FAR_U, RESET_MS = 600.0, 300           # PistolFarU, ResetS
SPAM = "pistol_spam"
LOGGED = "every rep logs tap_gap_ms, the median ms between his shots (null under 2 shots); a rep had 2 or more"
SPAMMED = (f"a pistol past {FAR_U:.0f} u fired again under {RESET_MS} ms with no hit ended its rep as {SPAM} "
           "(the self-test's staged rep: any gun, any range), a loss, not counted")


def _gap(r: dict) -> bool:
    g = r.get("tap_gap_ms")
    if (r.get("shots") or 0) < 2:
        return g is None
    return isinstance(g, int) and not isinstance(g, bool) and g >= 0


def _spam(r: dict) -> bool:
    at_range = r.get("test_pistol") is True or (r.get("weapon") in PISTOLS and (r.get("dist") or 0) > FAR_U)
    two = r.get("shots") != 2 or (r.get("tap_gap_ms") or 0) < RESET_MS  # 2 shots: their one gap was the spam
    return (at_range and two and r.get("won") is False and r.get("counted") is False and r.get("my_hits") == 0
            and (r.get("shots") or 0) >= 2)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    spam = [r for r in reps if r.get("result") == SPAM]
    tapped = any((r.get("shots") or 0) >= 2 for r in reps)
    return [(LOGGED, tapped and all(_gap(r) for r in reps)), (SPAMMED, bool(spam) and all(_spam(r) for r in spam))]
