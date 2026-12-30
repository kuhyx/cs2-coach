"""A magazine that keeps failing gets a length step: 24 bullets, 26, then the whole one again (idea 1798652118-3).

Review 1798652118: he built this step himself, but stayed at 28 for 71 sprays with 56% clean, no better than the
full magazine (58%); 24 bullets was clearly easier (76%), so there the end of the spray can be learned. So: once
fewer than CLEAN of his last LAST full magazines on the rung's gun and bullet time are clean, the app's one line
(coach.rmnow) reads "24 bullets."; ROW clean sprays of 24 in a row make it "26 bullets.", ROW of 26 give the rung's
line back. A clean full magazine clears its rung and the next rung mostly has the same bullet time, so the magazines
are counted per gun and bullet time, what makes them hard, not per mode, dot and impacts.

A spray at the asked length is row["asked"]: minutes on the ladder and no clear (a clear needs the whole magazine).
A clean one starts the "Stuck" count (coach.rmstall) over; a missed one, short of the magazine, adds nothing to it.
Other lengths say nothing to the length step. 24 and 26 are of
30; the M4A1-S holds 20, so there they are 14 and 16. The counts are this session's.
"""
from __future__ import annotations

from collections import deque

from coach import rmladder as R

LAST, CLEAN = 10, 5  # his last full magazines, and fewer clean ones than this is failing
ROW = 3              # clean sprays in a row at a length to go up
SHORT = (6, 4)       # bullets under the magazine, one length after the other


class Short:
    """The full magazines on the ladder's gun and bullet time, and the length asked for."""

    def __init__(self) -> None:
        self.on: tuple[str, int] | None = None
        self.hand: tuple = (None, None)      # gun and bullet time of his last spray
        self._reset()

    def _reset(self) -> None:
        self.full: deque[bool] = deque(maxlen=LAST)
        self.step: int | None = None         # index in SHORT while a length is asked
        self.clean = 0                       # in a row at it

    def _turn(self, cur: str, cl: dict[str, int]) -> None:
        """Another gun or bullet time on the ladder starts over."""
        on = (cur, R.rung(R.at(cur, cl[cur]))[2])
        if on != self.on:
            self.on = on
            self._reset()

    def see(self, row: dict, cur: str | None, cl: dict[str, int]) -> None:
        """One printed spray (5+ bullets), before walk clears with it."""
        self.hand = (row["gun"], row["bt"])
        if cur is None:
            return
        self._turn(cur, cl)
        if (row["gun"], row["bt"]) != self.on:
            return
        mag = R.MAG[cur]
        if self.step is None:
            if row["of"] < mag:
                return
            self.full.append(row["clean"])
            if len(self.full) == LAST and sum(self.full) < CLEAN:
                self.step, self.clean = 0, 0
        elif row["of"] == mag - SHORT[self.step]:
            row["asked"] = row["ladder"] = True
            self.clean = self.clean + 1 if row["in"] >= row["of"] else 0
            if self.clean < ROW:
                return
            if self.step + 1 < len(SHORT):
                self.step, self.clean = self.step + 1, 0
            else:
                self._reset()

    def log(self, cur: str | None, cl: dict[str, int]) -> int | None:
        """ev["log"]["ask"]: the bullets to spray now; None with another gun or bullet time in hand (the rung's line or
        coach.rmclean's names what to change, and a length sprayed there would not count)."""
        if cur is None:
            return None
        self._turn(cur, cl)
        here = self.hand[0] == cur and self.hand[1] in (None, self.on[1])
        return R.MAG[cur] - SHORT[self.step] if self.step is not None and here else None


def line(lg: dict) -> str | None:
    """The app's one big line while a length is asked (None: the rung's own line)."""
    return f"{lg['ask']} bullets." if lg.get("ask") else None
