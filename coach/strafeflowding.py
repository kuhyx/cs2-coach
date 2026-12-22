"""Counter-strafe flow: a sound for each result at his own pace (review 1797861550; plugin StrafeFlow.Ding.cs).

He stops about once a second, which leaves little time to read, and self pace played no sound
("sounds" was null on every row). Now each self-paced stop plays one short sound to him on the tick
it is judged: CLEAN for clean, MISS for anything else (late tap, slow, let-go, overshoot, late), so
he hears a roll without looking away from the crosshair. A self row's "sound" is the one it played,
its "sounds" 1 when the engine played it (0 not).
"""
from __future__ import annotations

CLEAN = "UI.ArmsRace.Kill1"            # the arms race kill ding (plugin CleanDing)
MISS = "UI.ArmsRace.Weapon_LevelDown"  # the arms race level-down blip (plugin MissDing)


def sound_for(r: dict) -> str:
    """The sound a judged self stop plays."""
    return CLEAN if r.get("clean") is True else MISS


def test_checks(own: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's self-paced stops each played their result's sound, both kinds among them."""
    return [("self pace: each stop played its result's sound, one for clean, another for the rest",
             bool(own) and all(r.get("sounds") == 1 and r.get("sound") == sound_for(r) for r in own)
             and {r.get("sound") for r in own} == {CLEAN, MISS})]
