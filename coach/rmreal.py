"""Every spray session opens with three full magazines at real speed (idea 1798652118-4).

Matches are played at 100 % bullet time and the only evidence for it was one spray: 12 of 30. The map loads with
bullet time off, so no button is needed. The app's one line reads "3 sprays at 100%." until the third full magazine
on the ladder's gun, then the rung's line. Their mean hits out of 30 is the session's "real_speed" (the M4A1-S's 20
are scaled to 30), shown to the review beside the earlier sessions'. The three clear nothing and count
as ladder minutes.

Real speed is told from the hold, not from row["bt"]: a whole magazine at 75 % takes at least (mag-1) x cycle / 0.75
s, so a shorter hold is 100 % even when he lets go late (rmladder.bullet_time reads 75 % from 0.45 s late, on the
M4A1-S from 0.25 s). A slower full magazine means he has moved on: the opening ends, the rung's line is back, and
fewer than three save no number. A short spray or another gun's is none of the three and counts as before.
"""
from __future__ import annotations

from coach import rmladder as R

N = 3  # full magazines at real speed


class Real:
    """One session's opening, in time order."""

    def __init__(self) -> None:
        self.hits: list[float] = []  # out of 30
        self.gun: str | None = None
        self.open = True

    def see(self, row: dict, cur: str | None) -> bool:
        """One printed spray (5+ bullets): True (and row["real"]) when it is one of the three."""
        self.open = self.open and cur is not None
        gun, hold = row["gun"], row.get("hold_s")
        if not self.open or gun not in R.MAG or row["of"] < R.MAG[gun]:
            return False
        fast = bool(hold) and row["bt"] in (None, 75, 100) and hold < (R.MAG[gun] - 1) * R.CYCLE.get(gun, 0.1) / 0.75
        if not fast and (hold or row["bt"] not in (None, 100)):
            self.open = False
        if not fast or gun != cur:
            return False
        row["bt"], row["real"], self.gun = 100, True, gun
        self.hits.append(min(row["in"], row["of"]) * 30 / row["of"])
        self.open = len(self.hits) < N
        return True

    def log(self) -> dict:
        """ev["log"]["real"]: whether the opening is still on, and its number once it has all three."""
        speed = round(sum(self.hits) / N, 1) if len(self.hits) == N else None
        return {"open": self.open, "speed": speed, "gun": self.gun}


def line(lg: dict) -> str | None:
    """The app's one big line during the opening, from before the first spray (None: the rung's own line)."""
    return f"{N} sprays at 100%." if lg.get("gun", "") is not None and (lg.get("real") or {"open": True})["open"] else None


def keep(ev: dict) -> None:
    """The session's "real_speed" and the gun it was shot with, from ev["log"]."""
    real = ev["log"]["real"]
    if real["speed"] is not None:
        ev["real_speed"], ev["real_speed_gun"] = real["speed"], real["gun"]


NOTE = ("real_speed: mean hits out of 30 of the 3 full magazines at 100% bullet time (what matches are played at) that "
        "open a session, on the ladder's gun; null: he did not shoot all three. Say this session's beside the earlier ones")


def brief(rec: dict) -> dict:
    """The review's {"real_speed": ...}: this session's beside the earlier spray sessions' ({} with none yet)."""
    from coach import history

    def entry(r: dict) -> dict:
        ev = r.get("evidence") or {}
        return {"date": r.get("date"), "gun": dict(R.GUNS).get(ev.get("real_speed_gun")), "hits": ev.get("real_speed")}

    now = entry(rec)
    earlier = [entry(r) for r in history.load() if r.get("drill") == rec.get("drill")
               and (r.get("started") or 0) < (rec.get("started") or 0) and entry(r)["hits"] is not None]
    if now["hits"] is None and not earlier:
        return {}
    return {"real_speed": {"note": NOTE, "this": now, "earlier": earlier}}
