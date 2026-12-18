"""A drill session's GOTV demo: found by the drill's id in its name, and read rep by rep.

Review 1797519465 (peeks) got cs2coach_xhairreplay_20261217_155648.dem, a 2 s xhair session's
demo: the session's own (cs2coach_peekreplay_...) was in the time window too, and the newest
NAME won. So coach.recording names a collected demo after the drill (cs2coach_peeks_<time>.dem),
and find() takes only the drill's own (by its id, or its plugin's name for older demos), the
newest by time stamp. A finished demo still in the server's folder (the next session kept the
server up, so collect() left it there: reviews 1797596495 and 1797597201 had none) is taken now.

reps(): the demo parser after the session, per rep row that tells its game time (PeekReplay.Sight.cs:
rep_gt, sight_gt, sight_at): his first shot of the rep from the demo's weapon_fire, the time from
his first sight of the bot to it (negative: he fired before he saw him), his crosshair's angle off
the bot's head at first sight (his view in the demo, the bot's place from the row: demoparser2
has no bot in parse_ticks) and his speed at the shot. Game time (Server.CurrentTime) is the
demo's game_time, the same clock.
"""
from __future__ import annotations

import math
import shutil
import time
from pathlib import Path

from coach import analyze, recording, serverdrills, xhairreplay

PREFIX = "cs2coach_"
STAMP = "%Y%m%d_%H%M%S"


def drill_of(plugin: str) -> str | None:
    """The drill id of a plugin's demo name part (peekreplay -> peeks)."""
    return next((d.id for d in serverdrills.DRILLS.values() if d.plugin.lower() == plugin), None)


def renamed(name: str) -> str:
    """cs2coach_<plugin>_<time>.dem as cs2coach_<drill>_<time>.dem; any other name as it is."""
    stem, _, ext = name.partition(".")
    if not stem.startswith(PREFIX) or stem.count("_") < 3:
        return name
    who, day, hms = stem[len(PREFIX):].rsplit("_", 2)
    return f"{PREFIX}{drill_of(who) or who}_{day}_{hms}.{ext}"


def _when(f: Path) -> float | None:
    try:
        return time.mktime(time.strptime("_".join(f.stem.rsplit("_", 2)[-2:]), STAMP))
    except ValueError:
        return None


def _names(drill: str) -> set[str]:
    """Its demo names: its id, its plugin's and the ids of the drills sharing the plugin (a
    smokes session's demo was named cs2coach_nades_..., drill_of() takes the first)."""
    d = serverdrills.get(drill)
    return {drill} | ({d.plugin.lower()} | {k for k, v in serverdrills.DRILLS.items() if v.plugin == d.plugin} if d else set())


def find(rec: dict, now: float | None = None) -> Path | None:
    """The session's demo (see the module doc); None (and deleted) if he played no rep (recording.kept)."""
    drill = str(rec.get("drill"))
    lo, hi = rec["started"] - 120, rec["ended"] + 5
    csgo = recording._csgo()
    now = now or time.time()
    found = []
    for folder in (recording.DRILL_DEMOS, csgo):
        for f in sorted(folder.glob(PREFIX + "*.dem")) if folder and folder.is_dir() else []:
            t = _when(f)
            if t is None or not lo <= t <= hi or f.stem[len(PREFIX):].rsplit("_", 2)[0] not in _names(drill):
                continue
            if folder == csgo:
                if now - f.stat().st_mtime < recording.SETTLE_S:
                    continue  # still being written
                recording.DRILL_DEMOS.mkdir(parents=True, exist_ok=True)
                f = Path(shutil.move(str(f), recording.DRILL_DEMOS / renamed(f.name)))
            found.append((t, f))
    return recording.kept(rec, max(found)[1]) if found else None


def _near(df, gt: float) -> dict | None:
    """The row of df whose game_time is closest to gt."""
    if not len(df):
        return None
    return df.iloc[int((df["game_time"] - gt).abs().to_numpy().argmin())].to_dict()


def _num(v: object) -> float | None:
    try:
        f = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def rep(row: dict, fires, view) -> dict:
    """One rep from the demo: fires and view are his weapon_fire rows and his ticks (game_time, X..yaw)."""
    start = row["rep_gt"]
    mine = fires[(fires["game_time"] >= start) & (fires["game_time"] <= start + (row.get("secs") or 0) + 0.05)]
    shot = mine.iloc[0].to_dict() if len(mine) else None
    sight, bot = row.get("sight_gt"), row.get("sight_at")
    seen = _near(view, sight) if sight is not None else None
    me = [_num(seen[k]) for k in ("X", "Y", "Z", "yaw", "pitch")] if seen else []
    vx, vy = (_num(shot.get(k)) for k in ("user_velocity_X", "user_velocity_Y")) if shot else (None, None)
    return {"spot": row.get("spot"), "lap": row.get("lap"), "result": row.get("result"),
            "sight_to_shot_s": round(shot["game_time"] - sight, 3) if shot and sight is not None else None,
            "sight_deg": xhairreplay.off_deg(me, bot) if me and None not in me and bot else None,  # type: ignore[arg-type]
            "shot_speed": round(math.hypot(vx, vy), 1) if vx is not None and vy is not None else None}


def reps(demo: Path | None, rows: list[dict] | None, player: str | None = None) -> list[dict] | None:
    """Each rep row with a game time, read from the demo (see the module doc); None if there is
    none or the demo can't be read."""
    timed = [r for r in rows or [] if isinstance(r.get("rep_gt"), (int, float))]
    if demo is None or not timed:
        return None
    from demoparser2 import DemoParser
    from coach import ingest
    me = player or ingest.steamid64()
    try:
        p = DemoParser(str(demo))
        fires = p.parse_event("weapon_fire", player=["velocity_X", "velocity_Y"], other=["game_time"])
        view = p.parse_ticks(["game_time", "X", "Y", "Z", "pitch", "yaw"])
    except KeyboardInterrupt:
        raise
    except BaseException:  # noqa: BLE001  (as in recording.readable)
        return None
    fires = analyze._live(fires)  # [] when he never fired
    fires = fires[(fires["user_steamid"].map(analyze._sid) == me)
                  & ~fires["weapon"].astype(str).str.contains("|".join(analyze.NON_GUNS))].sort_values("game_time")
    view = view[view["steamid"].map(analyze._sid) == me] if "steamid" in view.columns else view  # no tick: no column
    return [rep(r, fires, view) for r in timed]
