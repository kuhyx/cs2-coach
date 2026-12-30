"""The counter-strafes the key log missed (idea 1798650748-4), one rule for coach.inputs.analyze_log and the
Deathmatch's coach.dmlast.Live.by_keys.

Both name a stop from the run key: let go at most 300 ms before the shot, its opposite pressed within WIN_MS of
that. Review 1798650748: 14 of 24 first shots read "release", though in 13 of them the other key went down within
104 ms of letting go: he clicked 305 to 459 ms after the run key came up, so the pair was already forgotten. And a
click with the counter key still down, the stop he is to learn, read "moving" (in DM "still"). tap() finds both by
the counter key itself, his last one: pressed within WIN_MS of its opposite's release, and

  late   up again, let go last of all keys (the caller asks only while that was at most 300 ms ago)
  fast   still down at the shot, the only key held

HOLD_MS bounds how long it was down in both: a counter key is a brake for about 150 ms, then it runs him the other
way (coach.movesim: from a rifle's full speed he is over 34 % again 160 to 212 ms after the press). Without the
bound every A-D strafe that ends in letting go would be a counter-strafe: in his recorded DMs 169 of 330 such stops
had the key down over 150 ms, 102 of them over 300 ms. No imports: the strip runs on the system Python."""
from __future__ import annotations

OPPOSITE = {"w": "s", "s": "w", "a": "d", "d": "a"}
WIN_MS = 120   # the counter key's press and the run key's release, at most this far apart
HOLD_MS = 150  # the counter key down at most this long (StrafeDrill's CounterS is the same 150 ms)


def tap(t: int, down: dict[str, int], pressed: dict[str, int], released: dict[str, int]) -> str | None:
    """The counter key of the stop before a shot at `t` ms, None: no such tap. `down`: the move keys held (press
    time each); `pressed`, `released`: each move key's last press and release."""
    if len(down) > 1 or not released:
        return None
    k = next(iter(down)) if down else max(released, key=released.__getitem__)
    if k not in pressed or OPPOSITE[k] not in released:
        return None
    held = (t if down else released[k]) - pressed[k]
    return k if held <= HOLD_MS and abs(pressed[k] - released[OPPOSITE[k]]) <= WIN_MS else None
