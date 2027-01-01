"""Trade drill: the spots he can't trade from, left out of his later sessions (plugins/TradeDrill/TradeDrill.Reach.cs).

Review 1797710241340, round 19: "the enemy was hidden behind the wall on another height ... I would have to rush
the boxes and jump on short". coach.trades finds a chance by the engine's spotted flag, which a glimpse sets, so
some drill spots are no trade at all. The plugin traces each spot's look at its first rep; out of sight from his
feet with no swing point within 250 u (coach.tradeswing: only a jump gets him there), it logs

    {"event": "no_trade_spot", "spot" (1-based, null for a probe), "label", "me", "killer" (the feet, x y z),
     "probe": true (the self-test's trace of a real spot, never a reason to drop it)}

keep() leaves such a spot (same map, label and both feet to 0.1 u) out of every later session; never all of a
map's spots. session.json's "plan" says which: {"out_of_reach": ["Bombsite A"]}, and the coach's report line
(coach.review) "Bombsite A: killer out of reach, not drilled".

A row is no verdict on a spot he traded from: the 250 u search misses the ways he walks (review 1797865499:
spots 2 and 3 traded 13 times each, 350-480 u walked). past() ignores every no_trade_spot row of a spot a traded
rep has in the session of any of its rows, so such a spot stays in the drill, and keep() gives it the swing point
learned from those trades (coach.tradelearn).
"""
from __future__ import annotations

from coach.tradefloor import PREFIX

EVENT = "no_trade_spot"
CHECK = "every probe out of sight with no swing point logged a no_trade_spot row, its label and both feet"


def _feet(p: object) -> tuple | None:
    if isinstance(p, list) and len(p) == 3 and all(isinstance(v, (int, float)) for v in p):
        return tuple(round(float(v), 1) for v in p)
    return None


def _pos(s: dict, who: str) -> object:
    return (s.get(who) or {}).get("pos")


def key(mp: object, label: object, me: object, killer: object) -> tuple:
    return mp, label, _feet(me), _feet(killer)


def _row_key(r: dict) -> tuple:
    return key(r.get("map"), r.get("label"), r.get("me"), r.get("killer"))


def past() -> list[dict]:
    """The no_trade_spot rows of his trade sessions (not the self-test's probes), oldest first, less those of a spot
    he traded from in a session that has its row (it is in reach)."""
    from coach import history  # here: coach.history imports the drills
    out: list[dict] = []
    reached: set[tuple] = set()
    for h in history.load():
        if h.get("drill") != "trade":
            continue
        rows = [r for r in h.get("rows") or [] if isinstance(r, dict)]
        traded = {r.get("spot") for r in rows if r.get("traded") is True and r.get("spot") is not None}
        ours = [r for r in rows if r.get("event") == EVENT and not r.get("probe")]
        reached |= {_row_key(r) for r in ours if r.get("spot") in traded}
        out += ours
    return [r for r in out if _row_key(r) not in reached]


def keep(mp: str, spots: list[dict], rows: list[dict] | None = None) -> tuple[list[dict], dict]:
    """`spots` of map `mp` less the ones a row of `rows` (default past()) found out of reach, and the plan.
    With no `rows` given (a real session) each spot with a learned swing point carries it (coach.tradelearn)."""
    if rows is None:
        from coach import tradelearn  # here: it keys its points with this module
        spots, rows = tradelearn.add(mp, spots), past()
    out = {_row_key(r) for r in rows}
    gone = [s for s in spots if key(mp, s.get("label"), _pos(s, "me"), _pos(s, "killer")) in out]
    if not gone or len(gone) == len(spots):
        return spots, {}
    return [s for s in spots if s not in gone], {"out_of_reach": [str(s.get("label")).removeprefix(PREFIX) for s in gone]}


def lines(h: list[dict]) -> list[str]:
    """The report's lines, one per session of `h` that left spots out: "Bombsite A: killer out of reach, not drilled"."""
    return [f"{x.get('date') or ''}: " + ", ".join(f"{n}: killer out of reach, not drilled" for n in gone)
            for x in h if (gone := (((x.get("evidence") or {}).get("plan") or {}).get("out_of_reach") or []))]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: each probe with los_from_start false and swing_u null has its no_trade_spot probe row."""
    lost = [r.get("label") for r in rows if r.get("event") == "swing_probe" and r.get("los_from_start") is False
            and r.get("swing_u") is None]
    got = [r for r in rows if r.get("event") == EVENT]
    shaped = all(isinstance(r.get("label"), str) and _feet(r.get("me")) and _feet(r.get("killer")) for r in got)
    probes = [r.get("label") for r in got if r.get("probe") is True]
    return [(CHECK, bool(lost) and shaped and sorted(lost) == sorted(probes))]
