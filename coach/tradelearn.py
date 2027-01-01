"""Trade drill: the swing point learned from his own trades (plugins/TradeDrill/TradeDrill.Learn.cs).

Review 1798831481: at Bombsite A and Short Stairs the plugin's 250 u search finds no swing point, so there was no
green ring on a hinted rep and the window stayed 5 s (both late kills were there). Yet he traded from both: he first
has a line about 232 u and 354 u from his start. A session row names such a spot (the plugin's "no_trade_spot" when
it had no point, "swing_learned" when it used one: spot number, label, his feet and the killer's), and that
session's traded reps of the spot number say where he first saw the killer ("saw_pos"). session.json gives the spot
"swing_at", the median of them over all his sessions; the plugin uses it only where its own search finds none.
"""
from __future__ import annotations

from coach import tradereach
from coach.xhairscore import median

EVENT = "swing_learned"        # TradeDrill.Learn.cs
NOT_COUNTED = ("void", "afk")  # no Progress.Record, as a scaffold rep
CHECK = ("a spot with no swing point used the one sent: swing_u its distance, from_sight, the green ring on its first "
         "counted rep without a hint and on no later unhinted one, no no_trade_spot")


def _xyz(p: object) -> bool:
    return isinstance(p, list) and len(p) == 3 and all(isinstance(v, (int, float)) for v in p)


def points(sessions: list[dict]) -> dict[tuple, list[float]]:
    """Spot key (coach.tradereach.key) -> the median saw_pos of his traded reps there."""
    seen: dict[tuple, list] = {}
    for h in sessions:
        if h.get("drill") != "trade":
            continue
        rows = [r for r in h.get("rows") or [] if isinstance(r, dict)]
        spots = {r["spot"]: tradereach.key(r.get("map"), r.get("label"), r.get("me"), r.get("killer"))
                 for r in rows if r.get("event") in (EVENT, tradereach.EVENT) and r.get("spot") is not None}
        for r in rows:
            if r.get("traded") is True and _xyz(r.get("saw_pos")) and r.get("spot") in spots:
                seen.setdefault(spots[r["spot"]], []).append(r["saw_pos"])
    return {k: [median([p[i] for p in ps]) for i in range(3)] for k, ps in seen.items()}


def add(mp: str, spots: list[dict], sessions: list[dict] | None = None) -> list[dict]:
    """`spots` of map `mp`, each with a learned point carrying it as "swing_at"; `sessions` default his history."""
    if sessions is None:
        from coach import history  # here: coach.history imports the drills
        sessions = history.load()
    got = points(sessions)

    def at(s: dict) -> list[float] | None:
        return got.get(tradereach.key(mp, s.get("label"), (s.get("me") or {}).get("pos"), (s.get("killer") or {}).get("pos")))
    return [s | {"swing_at": p} if (p := at(s)) else s for s in spots]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: its blind spot (coach.tradeswing.stage) played on the learned point. No check on rows of a
    plugin that did not log "ring" yet (old sessions)."""
    got = [r for r in rows if r.get("event") == EVENT]
    if not got and not any("ring" in r for r in rows):
        return []
    ok = bool(got)
    for g in got:
        mine = [r for r in rows if "result" in r and r.get("spot") == g.get("spot")]
        counted = [r for r in mine if r["result"] not in NOT_COUNTED and not r.get("scaffold")]
        ok = (ok and bool(counted)
              and all(r.get("swing_learned") is True and r.get("los_from_start") is False
                      and r.get("swing_u") == g.get("swing_u") for r in mine)
              and counted[0].get("ring") is True and counted[0].get("hint") is False
              and counted[0].get("from_sight") is True
              and all(r.get("ring") is False for r in counted[1:] if r.get("hint") is False)
              and not any(r.get("event") == tradereach.EVENT and r.get("spot") == g.get("spot") for r in rows))
    return [(CHECK, ok)]
