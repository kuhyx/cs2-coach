"""Counter-strafe flow: the AK only (review 1797522918; plugins/StrafeFlow/StrafeFlow.Weapon.cs).

He had the knife out from about t=60 s (cue speeds of 224-250 u/s, the knife's, not the AK's 215),
so about two thirds of that session was off the rifle. The knife is gone since review 1797520644's
no-shooting change; behind it the plugin reads his held weapon each tick. Off the session's gun he
is put back on it, and a cue running then is not judged:

    {"t", "session", "map", "result": "wrong_weapon", "weapon": what he held ("none": nothing),
     "phase": "move|stop", "dir", "off": his cut cues so far, "after": his judged stops so far,
     "level", "name", "clean": false}

Like a missed cue it is no stop: not in his stops, clean_pct or streak; score() reports them apart
as "off_weapon". Every stop row says the "weapon" he held when it was judged. The self-test bot
drops its gun on its 4th stop's cue (TEST_OFF_AFTER stops judged; a bot takes no `use weapon_knife`).
"""
from __future__ import annotations

TEST_OFF_AFTER = 3  # the self-test: off the gun on the cue after this many stops (plugin TestOffAfter)


def off(r: dict) -> bool:
    """A cue cut because he was off the gun (no stop)."""
    return r.get("result") == "wrong_weapon"


def test_checks(rs: list[dict], weapon: str) -> list[tuple[str, bool]]:
    """The self-test's knife on one cue: one wrong_weapon row, not judged, then back on the gun;
    every judged stop on the gun."""
    cut = [r for r in rs if off(r)]
    stops = [r for r in rs if "result" in r and not off(r) and r.get("result") != "no_move"]
    later = [r for r in stops if (r.get("stop") or 0) > TEST_OFF_AFTER]
    return [("off the AK, the cue was not judged (wrong_weapon)",
             len(cut) == 1 and cut[0].get("weapon") != weapon and cut[0].get("after") == TEST_OFF_AFTER),
            ("then he was back on the AK and judged again", bool(later) and later[0].get("weapon") == weapon),
            ("every judged stop was on the AK", bool(stops) and all(r.get("weapon") == weapon for r in stops))]
