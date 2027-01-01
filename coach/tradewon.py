"""The trade drill's win (plugins/TradeDrill/Model.Won.cs; review 1798831481: "there just seems no way for me to
win even if I clear every lap correctly").

The plugin writes {"event": "won", "lap", "pct", "active_min"} once: every spot cleared, a later lap of two thirds
of them cleared, the gate met. From that row the block counts as done ("goal_met", coach.serverplay.met): verified,
only its played minutes credited, and nothing ends by itself, so he may stop or play the bonus laps. A Start after
it does not ask for Trade again (coach.leadin): the minutes it left unplayed are the drill's.
"""
from __future__ import annotations

CHECK = "one won row, in a later lap, with its trade %, active minutes and the win before the end row"


def score(rows: list[dict]) -> dict:
    """"goal_met" and "won_pct" (None: not won)."""
    won = next((r for r in rows if r.get("event") == "won"), None)
    return {"goal_met": won is not None, "won_pct": won.get("pct") if won else None}


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    events = [r.get("event") for r in rows if r.get("event") in ("won", "timeup")]
    won = [r for r in rows if r.get("event") == "won"]
    ok = (events == ["won", "timeup"] and won[0].get("lap", 0) >= 2 and 60 <= won[0].get("pct", 0) <= 100
          and isinstance(won[0].get("active_min"), (int, float)))
    return [(CHECK, ok)]
