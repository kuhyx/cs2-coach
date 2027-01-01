"""Trade drill: a spot he already trades at full speed starts at full speed (plugins/TradeDrill/Model.Fast.cs).

Review 1798832736: all 5 scored reps were against the slow killer, so nothing counted for the gate, though his two
sessions earlier that day scored 85.0 and 71.1 on these spots; review 1798832249: nine slow reps, all traded. The
ladder (coach.tradestage) lived only in the plugin's Progress and began slow each session. Now session.json gives
"stage0": 1 to a spot whose last LAST full-speed reps of earlier sessions hold NEED trades or more; the spot is
the same map, label and both feet (coach.tradereach.key), so each rep row logs "me" and "killer" (a row from before
never matches). Such a spot's first counted row says "stage_from"; 3 non-trades in a row still drop it to slow.
"""
from __future__ import annotations

from coach import tradereach, tradestage, tradevoid

LAST = 3
NEED = 2
SOURCE = "earlier sessions"     # a row's "stage_from"
CHECK = ("the seeded spot alone started at full speed, its first counted row saying stage_from; "
         "every rep row had his feet and the killer's")


def fast(sessions: list[dict]) -> set[tuple]:
    """The keys of the spots that start at full speed."""
    got: dict[tuple, list[bool]] = {}
    for h in sessions:
        if h.get("drill") != "trade":
            continue
        reps = [r for r in h.get("rows") or [] if isinstance(r, dict) and "result" in r]
        for r in tradestage.full(tradevoid.counted(reps)):
            k = tradereach.key(r.get("map"), r.get("label"), r.get("me"), r.get("killer"))
            got.setdefault(k, []).append(r.get("traded") is True)
    return {k for k, v in got.items() if len(v) >= LAST and sum(v[-LAST:]) >= NEED}


def mark(mp: str, spots: list[dict], sessions: list[dict] | None = None) -> list[dict]:
    """`spots` of map `mp`, the ones to start at full speed with "stage0"; `sessions` default his history."""
    if sessions is None:
        from coach import history  # here: coach.history imports the drills
        sessions = history.load()
    keys = fast(sessions)

    def at(s: dict) -> tuple:
        return tradereach.key(mp, s.get("label"), (s.get("me") or {}).get("pos"), (s.get("killer") or {}).get("pos"))
    return [s | {"stage0": tradestage.TOP} if at(s) in keys else s for s in spots]


def seed(spots: list[dict]) -> list[dict]:
    """The self-test's spots, the first served already at full speed: its opening misses (one pushed, two staged)
    drop it to slow again, so every later rep plays as without the seed."""
    return [s | {"stage0": tradestage.TOP} if i == 0 else s for i, s in enumerate(spots)]


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's, on its counted reps."""
    first = {r.get("spot"): r for r in reversed(reps)}
    said = [r for r in reps if "stage_from" in r]
    ok = (len(said) == 1 and said[0] is first[said[0].get("spot")] and said[0]["stage_from"] == SOURCE
          and said[0].get("stage") == tradestage.TOP
          and all(tradereach.key("", "", r.get("me"), r.get("killer"))[2:].count(None) == 0 for r in reps))
    return [(CHECK, ok)]
