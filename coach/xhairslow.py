"""The xhair drill's "slow" reps say why (idea 1797606364-3; review 1797606364: 29 "slow" reps, 10 on
one spot with the P250, and a key log of 88.9 % still first shots with a 258 ms median stop-to-shot:
the row could not tell "still moving" from "stopped and waited", so the note "shoot" may have been
the wrong advice).

The plugin (XhairReplay.Slow.cs) samples his ground speed each tick of a rep. When his crosshair
first comes onto the head it writes "speed_on" (u/s then), "stopped_ms" (how long his speed had
been under the gun's accurate speed, "still_limit" = 34 % of its top speed, coach.duelmath; null
while it was over) to the row. A "slow" rep's result text is "still moving: stop earlier" (speed_on
over the limit) or "stopped N ms, on his head: click", in place of the old "shoot" note (no new HUD line).
A spot's median stopped_ms is in coach.xhairscore.spots ("stopped_ms").
"""
from __future__ import annotations

import re
from pathlib import Path

from coach.duelmath import MAX_SPEED
from coach.xhairscore import _num

PLUGIN_TABLE = Path(__file__).resolve().parent.parent / "plugins" / "XhairReplay" / "XhairReplay.Slow.cs"


def plugin_table() -> dict[str, int]:
    """The plugin's top speeds per gun, read from its source (a test compares it to MAX_SPEED)."""
    return {k: int(v) for k, v in re.findall(r'\["(\w+)"\] = (\d+)', PLUGIN_TABLE.read_text())}


def row_ok(r: dict) -> bool:
    """One rep's moving/hesitating fields agree: no stopped_ms while he was over the limit, and a
    stopped_ms (never negative) when under it; both null if his crosshair never came onto the head."""
    on, ms, lim = r.get("speed_on"), r.get("stopped_ms"), r.get("still_limit")
    if on is None:
        return ms is None
    return _num(on) and _num(lim) and (ms is None) == (on > lim) and (ms is None or (_num(ms) and ms >= 0))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rs = [r for r in reps if "result" in r]
    name = ("the gun's accurate speed (still_limit) logged; speed_on and stopped_ms agree, stopped_ms null only "
            "while over it (the test bot's crosshair never gets onto his head, so they stay null)")
    return [(name, any(_num(r.get("still_limit")) for r in rs) and all(map(row_ok, rs)))]
