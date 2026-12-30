"""A rung that stalls suggests one bullet time down (idea 1797797687-3).

Review 1797797687: 33 active minutes on the AK at 50% and no clear on record. The goal is the 180
rungs cleared in order, and repeating one too hard for half an hour teaches little. So, inside
coach.rmladder.walk: once 15 full magazines with a miss (holds of rmactive.HOLD_S or more, the count against
min_shots, idea 1797797687-2) went to the ladder's rung on its gun and bullet time with no clear,
the session is stuck, and the app's one big line (coach.rmnow) says "Stuck: practise at 25%."
(one bullet time below; at 10% there is none, so the rung's own line stays). His sprays on that
gun at that bullet time then count as minutes on the ladder (rmgun.off_ladder). A spray with every
bullet a hit there or on the rung ends it, short of the magazine too: the line goes back to the rung and its count starts over (2026-12-30: it said
"Stuck: 25%" at 34 of 56 clean at 50%, the setting not changed so none of them a clear). The pointer never moves back,
and a rung clears only at its own settings, as before.

A short spray with a miss leaves the count as it is (idea 1798655993-0): he shortens the spray on
purpose and builds it back up, and a 14 of 14 on the AK counted as a failure toward "Stuck: 50%".
"""
from __future__ import annotations

from coach import rmladder as R
from coach.rmactive import HOLD_S

STALL = 15   # full magazines with a miss on one rung since the last spray with every bullet a hit


def below(bt: int) -> int | None:
    """The bullet time one step below bt (None at the lowest)."""
    i = R.BTS.index(bt)
    return R.BTS[i - 1] if i else None


class Stall:
    """The ladder gun's current rung: his sprays on it since it became the rung (or since the
    last step-down ended), and the bullet time to practise at once that reaches STALL."""

    def __init__(self) -> None:
        self.rung: int | None = None
        self.n = 0
        self.at: int | None = None

    def see(self, row: dict, cur: str | None, cl: dict[str, int]) -> None:
        """One printed spray (5+ bullets), before walk clears with it."""
        if cur is None or row["gun"] != cur:
            return
        r = R.at(cur, cl[cur])
        if r != self.rung:
            self.rung, self.n, self.at = r, 0, None
        bt = R.rung(r)[2]
        perfect = row["in"] >= row["of"]  # every bullet a hit, at any spray length
        full = row["of"] >= R.MAG[cur]
        if self.at is not None and row["bt"] == self.at:
            row["ladder"] = True   # practising where the line sent him: minutes on the ladder
            if perfect:
                self.n, self.at = 0, None   # back to the rung
        elif row["bt"] == bt and perfect:
            self.n, self.at = 0, None   # not too hard
        elif row["bt"] == bt and full and (row.get("hold_s") or 0) >= HOLD_S:
            self.n += 1
            if self.n >= STALL:
                self.at = below(bt)

    def log(self) -> dict | None:
        """ev["log"]["stuck"]: the rung, its sprays and the bullet time to practise at."""
        if self.at is None:
            return None
        return {"rung": R.label(self.rung or 0), "sprays": self.n, "bt": self.at}


def line(lg: dict) -> str | None:
    """The app's one big line while stuck (None: the rung's own line)."""
    s = lg.get("stuck")
    return f"Stuck: {s['bt']}%" if s else None

