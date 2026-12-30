"""The spray length per gun: it starts where he left off (idea 1798655993-2, after 1798652118-3).

Review 1798652118: he built a length step himself; 24 bullets was clearly easier than the whole magazine (76%
clean against 58%), so there the end of the spray can be learned. Review 1798655993: on the AK the fixed step (24,
and only after 10 full magazines) was far too long: 14 bullets was solid (22 of 26), 16 broke (4 of 16), 20 went
from 1 of 13 to 9 of 12. So each gun keeps a length beside its rung (data/spray_ladder.json, coach.rmgun):
ROW clean sprays in a row at the length asked raise it by STEP up to the magazine, FAILS missed ones in a row
lower it by STEP, and ROW clean in a row at a length of his own, longer than the one kept (or with none kept),
make that the length. Below the magazine the app's one line (coach.rmnow) reads "AK 75%: 20 bullets.", from the
session's start; at the magazine it is the rung's own line again. A new rung has no length: the whole magazine.

A spray at the asked length is row["asked"]: minutes on the ladder and no clear (a clear needs the whole magazine).
A clean one starts the "Stuck" count (coach.rmstall) over; a missed one, short of the magazine, adds nothing to it.
Only the ladder's gun at its rung's bullet time counts, and a length's run is its own: sprays of other lengths
neither add to it nor break it. The runs are this session's; only the length is kept.
"""
from __future__ import annotations

from coach import rmgun
from coach import rmladder as R

ROW = 3              # clean sprays in a row at a length to keep it or go up
FAILS = 5            # missed ones in a row at the asked length to go down
STEP = 2             # bullets, as the map's length buttons
LEAST = R.TAP + 1    # the shortest length asked: fewer bullets than TAP are a board button


class Short:
    """Each gun's length on its current rung; None: none kept, so the whole magazine."""

    def __init__(self, length: dict[str, int] | None = None) -> None:
        self.start = dict(length or {})
        self.length = dict(self.start)
        self.rung: dict[str, int] = {}                # gun -> the rungs cleared its length is for
        self.runs: dict[tuple[str, int], int] = {}    # (gun, bullets) -> clean (+) or missed (-) in a row
        self.hand: tuple = (None, None)               # gun and bullet time of his last spray

    def _fresh(self, cl: dict[str, int]) -> None:
        """A new rung starts at the full magazine."""
        for g, c in cl.items():
            if self.rung.setdefault(g, c) != c:
                self.rung[g] = c
                self._set(g, None)

    def _set(self, g: str, n: int | None) -> None:
        if n is None:
            self.length.pop(g, None)
        else:
            self.length[g] = n
        self.runs = {k: v for k, v in self.runs.items() if k[0] != g}

    def see(self, row: dict, cur: str | None, cl: dict[str, int]) -> None:
        """One printed spray (5+ bullets), before walk clears with it."""
        self._fresh(cl)
        self.hand = (row["gun"], row["bt"])
        if cur is None or row["gun"] != cur or row["bt"] != R.rung(R.at(cur, cl[cur]))[2]:
            return
        mag, kept = R.MAG[cur], self.length.get(cur)
        asked, n = kept or mag, min(row["of"], mag)
        if n == asked < mag:
            row["asked"] = row["ladder"] = True
        was = self.runs.get((cur, n), 0)
        run = max(was, 0) + 1 if row["in"] >= row["of"] else min(was, 0) - 1
        self.runs[cur, n] = run
        if run >= ROW:
            if n == asked:
                self._set(cur, min(mag, n + STEP))
            elif n >= LEAST and (kept is None or n > kept):
                self._set(cur, n)
        elif run <= -FAILS and n == asked:
            self._set(cur, max(LEAST, n - STEP))

    def log(self, cur: str | None, cl: dict[str, int]) -> dict:
        """ev["log"]: "ask" the bullets to spray now (None with the whole magazine, or with another gun or bullet time
        in hand: the rung's line or coach.rmclean's names what to change), "length" to keep, "length_from" it had."""
        self._fresh(cl)
        ask = None
        if cur is not None and self.hand[0] in (None, cur) \
                and self.hand[1] in (None, R.rung(R.at(cur, cl[cur]))[2]):
            ask = before(cl, self.length)["ask"]
        return {"ask": ask, "length": self.length, "length_from": self.start}


def before(cl: dict[str, int], length: dict[str, int]) -> dict:
    """What line() reads, from the kept lengths alone: the line before his first spray."""
    g = R.current(cl)
    n = length.get(g) if g else None
    return {"gun": g, "ladder": cl, "ask": n if n and n < R.MAG[g] else None}


def line(lg: dict) -> str | None:
    """The app's one big line while a length is asked (None: the rung's own line)."""
    if not lg.get("ask"):
        return None
    g = lg["gun"]
    return f"{rmgun.SHORT[g]} {R.rung(R.at(g, lg['ladder'][g]))[2]}%: {lg['ask']} bullets."
