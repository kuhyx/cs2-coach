"""Two enemies: shoot the one who can see you first (plugins/PeekReplay/PeekReplay.Other.cs), [1797709033580-0].

Round review 1797709033580 (Mirage, round 4): "my crosshair was nowhere near the closet danger or the person who actualy
shot me", 23.5 deg off the killer, seen by one; round 1: "2 enemies in front of me". add() puts a second enemy on each
traced duel ("other": [[t, x, y, z, yaw, pitch], ...]): the alive enemy, not the killer, closest to his crosshair (within
NEAR_DEG of his yaw) in the duel's last LOOK_S. The plugin walks a second bot on that path; his first shot going to it
while the killer could see him is WRONG ("wrong_target", a loss). The other one dying first keeps a win from counting
("other_first") only if the killer was already there (his head visible, or he had spotted him); else "other_early" and a
head-first win on the killer counts, [1798832836-0]. Every rep logs "other", "first_target" ("killer" / "other" / null),
"killer_off_deg" (his crosshair off the killer at the killer's first shot), "other_first" and "other_early". The
self-test stages reps with the killer's path, 1.5 s earlier, as the other bot ("test_other"): until one logged his first
target, then until the other bot, slain before the killer showed, logged "other_early".
"""
from __future__ import annotations

import math

from coach.duels import _POS, STEP, TICKRATE, TRACE_S

WRONG = "wrong_target"
FIELDS = ("other", "first_target", "killer_off_deg", "other_first", "other_early")
LOOK_S, NEAR_DEG = 3.0, 60.0
LOGGED = "every rep logs other, first_target (killer/other, only with another bot), killer_off_deg, other_first and other_early"
RULE = f"{WRONG} only when his first shot went to the other bot (a loss), and no counted win had the other one die first with the killer there"
STAGED = "the staged two-bot rep logged his first target"
EARLY = "the other bot slain before the killer showed logged other_early, not other_first"


def _off(me, e) -> float:
    d = math.degrees(math.atan2(e["Y"] - me["Y"], e["X"] - me["X"])) - me["yaw"]
    return abs((d + 180) % 360 - 180)


def add(parser, duels: list[dict], player: str) -> None:
    """Fill duel["trace"]["other"] in place (None: no second enemy near his crosshair); one parse_ticks call."""
    want = [d for d in duels if "trace" in d]
    for d in want:
        d["trace"]["other"] = None
    if not want:
        return
    span = int(TRACE_S * TICKRATE)
    ticks = sorted({t for d in want for t in range(d["tick"] - span, d["tick"] + 1, STEP)})
    df = parser.parse_ticks(_POS + ["team_num", "is_alive"], players=None, ticks=ticks)
    if df is None or not len(df) or "team_num" not in df:
        return
    df["steamid"] = df["steamid"].astype(str)
    by_tick: dict[int, dict[str, dict]] = {}
    for _, r in df.iterrows():
        by_tick.setdefault(int(r["tick"]), {})[r["steamid"]] = r
    for d in want:
        end, best = d["tick"], None
        for t in range(end - int(LOOK_S * TICKRATE), end + 1, STEP):
            rows = by_tick.get(t, {})
            me = rows.get(player)
            if me is None:
                continue
            for sid, e in rows.items():
                if sid in (player, str(d.get("killer"))) or not e["is_alive"] or e["team_num"] in (me["team_num"], 0, 1):
                    continue
                off = _off(me, e)
                if off <= NEAR_DEG and (best is None or off < best[0]):
                    best = (off, sid)
        if best is None:
            continue
        path = [[round((t - end) / TICKRATE, 3), *(round(float(e[k]), 1) for k in _POS)]
                for t in range(end - span, end + 1, STEP) if (e := by_tick.get(t, {}).get(best[1])) is not None and e["is_alive"]]
        d["trace"]["other"] = path if len(path) > 1 else None


def spot(tr: dict) -> dict:
    """The replay spot's "other" path (peekreplay.replay_spot), when the trace has one."""
    return {"other": o} if (o := tr.get("other")) and len(o) > 1 else {}


def _logged(r: dict) -> bool:
    off = r.get("killer_off_deg")
    return all(k in r for k in FIELDS) and isinstance(r["other"], bool) and isinstance(r["other_first"], bool) \
        and isinstance(r["other_early"], bool) and (r["other"] or not r["other_early"]) \
        and (off is None or isinstance(off, (int, float)) and not isinstance(off, bool) and 0 <= off <= 180) \
        and r["first_target"] in ((None, "killer", "other", "both") if r["other"] else (None,))


def _ruled(r: dict) -> bool:
    if r.get("result") == WRONG:
        return r.get("other") is True and r.get("first_target") == "other" and r.get("won") is False and r.get("counted") is False
    first = r.get("other_first") is True
    return not (first and (r.get("counted") is True or r.get("other_early") is True))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "other" in r]
    return [(LOGGED, bool(taken) and all(_logged(r) for r in taken)),
            (RULE, bool(taken) and all(_ruled(r) for r in taken)),
            (STAGED, any(r.get("test_other") is True and r.get("other") is True and r.get("first_target") for r in reps)),
            (EARLY, any(r.get("test_other") is True and r.get("other_early") is True and r.get("other_first") is False
                        for r in reps))]
