"""His open peeks spots in the strafe drill (session review 1797601701, peeks on de_mirage: only
4.4 % of his first shots came after a counter-strafe and 29.5 % after a release, while he kept
losing the same duels, B vs Catwalk and Connector).

A spot of the peeks drill (data/peeks/replay_<map>.json, coach.peekreplay) that is OPEN is one
the pool plays (coach.peekpool.pick) and that his last peeks session on the map did not clear
clean (coach.peekpool.clean; none played yet: all open). It becomes a strafe spot: he starts
where the peeks rep starts him, the bot comes at the place it showed up at his first sights
(near_median of his peeks rows' "sight_at" of that label, all sessions on the map; no sight, no
spot; at most MAX_SPOTS a map), facing each other. One an earlier strafe session dropped (blocked or
unseen twice) is left out until its places change, and the next open one takes its slot (idea 1798650060-6:
Bombsite B vs Catwalk, 0 of 14 traces clear, 17 s lost, was dropped for that session only;
coach.strafeunseen.dropped). The spot carries "peek" (its peeks label) and "counter_only": the
plugin counts a stop there as a counter-strafe only when the other key is pressed within 80 ms
of letting go of his key and within 150 ms of the shot, as on every spot (StrafeDrill.Counter.cs, idea 1797861631-3:
a peeks spot said "COUNTER 254 ms"; now LATE 254 ms); a release at the first shot fails the rep
("released", the HUD's existing RELEASED word, no new line). The score gives "peek_counter":
{label: {"reps", "counter_pct"}}, to compare with the next peeks block. PeekReplay is not
touched: his peeks progress is read through coach.peekpool (his history)."""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

from coach import history, peekpool, peekreplay, strafelate, strafeunseen
from coach.peekreplay import limit
from coach.xhairreplay import aim

MAX_SPOTS = 4  # a map's open spots in the session, the pool's order (most deaths first): they must not drown the rest
FALLBACK_GUN = "weapon_ak47"
SIDE = ("weapon", "health", "armor", "helmet")


def sights(rows: list[dict], label: str) -> list[list[float]]:
    return [r["sight_at"] for r in rows if r.get("label") == label and r.get("result") not in peekpool.AWAY
            and isinstance(r.get("sight_at"), list) and len(r["sight_at"]) == 3 and all(isinstance(c, (int, float)) for c in r["sight_at"])]


def near_median(pts: list[list[float]]) -> list[float]:
    """The sight nearest the median of `pts`: a median taken per axis can be a place where no bot ever stood."""
    mid = [statistics.median(p[i] for p in pts) for i in range(3)]
    return min(pts, key=lambda p: math.dist(p, mid))


def spot(s: dict, mp: str, target: list[float]) -> dict | None:
    """One peeks spot `s` (replay file entry) as a strafe spot at `target`, the bot's place."""
    me = s.get("me") or {}
    if len(me.get("pos") or ()) != 3:
        return None
    pos = me["pos"]
    yaw, pitch = aim(pos, target)
    kyaw, kpitch = aim(target, pos)
    gun = me.get("weapon") or FALLBACK_GUN
    return {"map": mp, "label": f"Peeks: {s['label']}", "peek": s["label"], "counter_only": True,
            "me": {**{k: me[k] for k in SIDE if k in me}, "weapon": gun, "pos": pos, "ang": [round(pitch, 1), round(yaw, 1)]},
            "killer": {**{k: (s.get("killer") or {})[k] for k in SIDE if k in (s.get("killer") or {})},
                       "weapon": (s.get("killer") or {}).get("weapon") or FALLBACK_GUN,
                       "pos": target, "ang": [round(kpitch, 1), round(kyaw, 1)]},
            "killer_frames": [], "dist": round(math.dist(pos, target)), "limit": limit(gun),
            "react_s": s.get("react_s") or 0.3}


def cleared(mine: list[dict], label: str) -> bool:
    """The last session of the map that played `label` cleared it clean (coach.peekpool.clean)."""
    runs = [c for s in mine if (c := peekpool.clean(s["rows"], label, peekreplay.WINS_NEEDED)) is not None]
    return bool(runs) and runs[-1]


def spots(mp: str, sessions: list[dict] | None = None, day: str | None = None,
          folder: Path = peekreplay.OUT, past: list[dict] | None = None) -> list[dict]:
    """The strafe spots of `mp`'s open peeks spots (none: no replay file, or all of them clean or blocked).
    `past`: the history's sessions, for the spots an earlier strafe session dropped."""
    f = peekreplay.replay_file(mp, folder)
    if not f.exists():
        return []
    sessions = peekpool.past() if sessions is None else sessions
    mine = [s for s in sessions if s.get("map") == mp]
    rows = [r for s in mine for r in s["rows"]]
    pool = [s for s in peekpool.pick(json.loads(f.read_text()), mp, peekreplay.WINS_NEEDED, sessions, day)[0]
            if not s.get("recheck")]
    past = history.load() if past is None else past
    out = []
    for s in pool:
        pts = sights(rows, s["label"])
        if not pts or cleared(mine, s["label"]):
            continue
        sp = spot(s, mp, near_median(pts))
        if sp and not strafeunseen.dropped(sp, past):
            out.append(sp)
    return out[:MAX_SPOTS]


def score(reps: list[dict]) -> dict:
    """{"peek_counter": {label: {"reps", "counter_pct"}}} over the reps at a peeks spot with a judged shot."""
    out: dict[str, dict] = {}
    for r in reps:
        if r.get("peek") and "stop" in r and (r.get("moving") is not None or r.get("result") == "parked"):
            o = out.setdefault(r["peek"], {"reps": 0, "counter": 0})
            o["reps"] += 1
            o["counter"] += r["stop"] == "counter" and r.get("moving") is False
    return {"peek_counter": {k: {"reps": v["reps"], "counter_pct": round(100 * v["counter"] / v["reps"], 1)}
                             for k, v in out.items()}}


def stage(ss: list[dict]) -> dict:
    """The self-test's peeks spot: a copy of the staged spot with the longest view, counter only."""
    src = max(ss, key=lambda s: s.get("dist") or 0)
    return src | {"label": f"Peeks: (test, {src['label']})", "peek": src["label"], "counter_only": True}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    mine = [r for r in reps if r.get("peek")]
    return [("a peeks spot was played: counter only, no win after a release there (it fails as released), no COUNTER over 150 ms "
             "after the tap, its counter_pct reported",
             bool(mine) and all(r.get("counter_only") for r in mine)
             and not any(r.get("stop") == "counter" and (r.get("tap_ms") or 0) > strafelate.COUNTER_MS for r in mine)
             and not any(r.get("won") for r in mine if strafelate.released(r))
             and set(score(reps)["peek_counter"]) <= {r["peek"] for r in mine})]
