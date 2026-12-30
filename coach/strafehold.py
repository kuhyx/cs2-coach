"""Strafe drill: was the counter key still down at the shot (idea 1798650748-3, plugins/StrafeDrill/StrafeDrill.Hold.cs).

Review 1798650748: every tap-and-click shot came late, and no row showed the fault behind it: he lifts the counter key
before he clicks. His key log of that session: 15 real taps, held a median 88 ms, clicked a median 220 ms after
lifting, none with the key still down. A first shot after a real tap (the other key down within 80 ms of letting go)
now has on its row "key_down_at_shot", and when the key was up by then "hold_ms" (tap to key up) and "lift_to_shot_ms"
(key up to shot; together tap_ms). Without a real tap all three are null; rows from before have none of them.

The review gets the share of his stopped first shots fired with the key still down, and the two medians of the rest
(brief()), the tap-and-click reps apart from the duel spots, where he has to find the bot first."""
from __future__ import annotations

import statistics

from coach import strafetaps

FIELDS = ("hold_ms", "lift_to_shot_ms", "key_down_at_shot")
CHECK = ("the counter key's release is on the row: one stopped shot with it still down, one after lifting it "
         "(held + lifted = tap)")


def taps(rows: list[dict]) -> list[dict]:
    """The rows whose stopped first shot followed a real counter tap."""
    return [r for r in rows if isinstance(r.get("key_down_at_shot"), bool) and r.get("moving") is False]


def says(name: str, rs: list[dict]) -> str:
    up = [r for r in rs if not r["key_down_at_shot"]]
    down = len(rs) - len(up)
    text = f"{name}: {down} of {len(rs)} ({100 * down / len(rs):.0f} %)"
    if not up:
        return text
    hold, lift = (statistics.median(r[k] for r in up) for k in FIELDS[:2])
    return f"{text}, the others clicked a median {lift:.0f} ms after lifting it (held {hold:.0f} ms)"


def brief(rec: dict) -> dict:
    """The session review's part for a strafe session with a real tap."""
    rs = taps(rec.get("rows") or []) if rec.get("drill") == "strafe" else []
    kinds = (("tap-and-click reps", [r for r in rs if strafetaps.tap(r)]), ("duel spots", strafetaps.out(rs)))
    parts = [says(name, of) for name, of in kinds if of]
    return {"strafe_key_down": "stopped first shots after a real counter tap, fired with the counter key still down: "
                               + "; ".join(parts)} if parts else {}


def fits(r: dict) -> bool:
    """A row's three fields agree: no real tap, all null; key still down, no ms; key up, held + lifted = tap_ms."""
    hold, lift, down = (r.get(k) for k in FIELDS)
    if down is not False:
        return hold is None and lift is None
    return None not in (hold, lift) and hold > 0 and abs(hold + lift - r["tap_ms"]) <= 1  # each rounded to 1 ms


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every row fits(), and both kinds were played (the held one: StrafeDrill.Hold.cs TestHoldS)."""
    rs = taps(reps)
    return [(CHECK, all(map(fits, reps)) and any(r["key_down_at_shot"] for r in rs)
             and any(r["lift_to_shot_ms"] for r in rs))]
