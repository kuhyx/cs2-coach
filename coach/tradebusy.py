"""Trade chances that were no trade: he was busy with a closer enemy, or the killer was on another level.

Round review 1797709033588 (de_dust2 round 1, the killer 796 u off and 117 u up on short): "I had 2 enemies in
front of me ... this was NOT trade opportunity". coach.trades checks only the distance and the engine's spotted
flag, and a sliver of head counts as spotted. So each chance (coach.trades.chances) also gets:

    "busy": the living enemies, the killer not counted, nearer him (2D, a tick before the mate's death) than the
            killer, that he had spotted or that had him spotted within BUSY_S of the death (the flag flickers:
            round 1's two at 129 and 337 u were spotted from 0.75 s and -1.31 s, not on the tick itself);
    "killer_dz": the killer's Z minus his, in units, rounded (> 0: the killer above him).

A busy chance with its killer past BUSY_DIST is no trade (not_trade): coach.tradedrill leaves it out of the drill
and coach.deathkinds gives it NOT_TRADE, never a missed trade. A killer more than LEVEL_DZ above or below him and
past LEVEL_DIST (level) goes in the drill's last band (coach.tradeband).
"""
from __future__ import annotations

import math

TICKRATE = 64                 # as coach.trades
STEP = 4                      # ticks between the spotted samples (coach.trades.SIGHT_STEP)
BUSY_S = 1.0                  # an enemy spotted this close to the mate's death, before or after, kept him busy
BUSY_DIST = 600.0             # a busy chance with the killer farther than this is no trade
LEVEL_DZ = 96.0               # the killer this much above or below him: another level
LEVEL_DIST = 700.0            # ... and this far: the last band
NOT_TRADE = "other enemy closer: not a trade"
_PROPS = ["X", "Y", "team_num", "is_alive", "approximate_spotted_by"]


def _ids(v: object) -> set[str]:
    return {str(x) for x in v} if v is not None and not isinstance(v, float) else set()


def _num(v: object) -> float:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def drill(c: dict) -> bool:
    """A chance for the trade drill: he or the killer saw the other (coach.trades seen_s), and not not_trade."""
    return c.get("seen_s") is not None and not not_trade(c)


def not_trade(c: dict) -> bool:
    """Busy with a closer enemy while the killer stood past BUSY_DIST."""
    return _num(c.get("busy")) >= 1 and _num(c.get("killer_dist")) > BUSY_DIST


def level(c: dict) -> bool:
    """The killer on another level (past LEVEL_DZ above or below) and past LEVEL_DIST."""
    return abs(_num(c.get("killer_dz"))) > LEVEL_DZ and _num(c.get("killer_dist")) > LEVEL_DIST


def mark(parser, chances: list[dict], killers: dict[int, str], player: str) -> list[dict]:
    """Each chance with its "busy" and "killer_dz"; `killers`: the chance's tick -> its killer's steam id."""
    half = int(BUSY_S * TICKRATE)
    ticks = sorted({x for c in chances for x in (c["tick"] - 1, *range(c["tick"] - half, c["tick"] + half + 1, STEP))})
    df = parser.parse_ticks(_PROPS, players=None, ticks=ticks) if ticks else None
    ok = df is not None and "approximate_spotted_by" in df  # an empty frame has no columns either
    rows = {(int(r.tick), str(r.steamid)): r for r in df.itertuples()} if ok else {}
    for c in chances:
        t, killer, me = c["tick"], killers.get(c["tick"]), rows.get((c["tick"] - 1, player))
        near = [who for (tk, who), r in rows.items() if me is not None and tk == t - 1 and who != killer and r.is_alive
                and r.team_num not in (me.team_num, 0, 1)  # an enemy; 0 and 1: no team, the spectators
                and math.hypot(r.X - c["me"]["pos"][0], r.Y - c["me"]["pos"][1]) < c["killer_dist"]]
        seen = lambda x, a, b: a in _ids(getattr(rows.get((x, b)), "approximate_spotted_by", None))
        c["busy"] = sum(any(seen(x, player, who) or seen(x, who, player) for x in range(t - half, t + half + 1, STEP))
                        for who in near)
        c["killer_dz"] = round(c["killer"]["pos"][2] - c["me"]["pos"][2])
    return chances

