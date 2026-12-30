"""Recoil Master's spray length, from the bullets he fired: a length button is no new setting (idea 1798652118-2).

Review 1798652118: he shortened the spray to 10 bullets and worked back up, one shot at the board for each 2
bullets. SESS counts those shots like any other at the board (row["off"], coach.rmladder), so each one allowed
another clear; and the review saw only "not_full" sprays, not that he was clean up to 24 bullets and not at 28.

The map (the entities in its recoil_master.vpk) stops a spray at one counter: 30 when it loads, 2 more or less for
each shot at its two length buttons, and the magazine of a gun taken from the rack. It never prints it. So:
- A spray 2k bullets off the length, with k or more shots at the board before it: k of them were the length button.
  They come off "off" (his mode, dot or other shots stay in it) and the length is new. Shots before a burst that
  hit nothing (fired at the board) or before a spray that settled nothing still count for the next one.
- Fewer shots than that and a shorter spray: he let go early, the length stays.
- Fewer shots and a longer spray: the length was read wrong (he let go at an even count after another button). It
  is the bullets fired, and the shots taken for it are given back, so no clear is lost to the wrong reading.
- "off" None (the first line of a session, a line without SESS): no telling, an even count is taken as the length.
A new gun starts at its magazine. His gun keys (coach.rmkeys) leave the map's counter alone, so after one of them a
shorter length is only known from its next change on; nothing in the log tells a key from the rack.
"""
from __future__ import annotations

from coach import rmladder as R


class Length:
    """The length through one map load's rows, in time order."""

    def __init__(self) -> None:
        self.gun: str | None = None
        self.now = 0
        self.open: list[dict] = []              # the rows since the length was last sure, the newest first
        self.took: list[tuple[dict, int]] = []  # the last change's shots: the row they came off, how many

    def see(self, row: dict) -> None:
        """Sets row["length"] (None: not one of the ladder's rifles) and lowers "off" by the length's shots."""
        gun, row["length"] = row["gun"], None
        if gun not in R.MAG:
            return
        if gun != self.gun:
            self.gun, self.now, self.open, self.took = gun, R.MAG[gun], [], []
        self.open.insert(0, row)
        if row["in"]:
            self._read(row["of"])
        row["length"] = self.now

    def _read(self, fired: int) -> None:
        by = fired - self.now
        k, even = abs(by) // 2, by % 2 == 0
        took = []
        if even and sum(r["off"] or 0 for r in self.open) >= k:
            for r in self.open:
                if n := min(k, r["off"] or 0):
                    r["off"] -= n
                    k -= n
                    took.append((r, n))
        elif by > 0 or even and any(r["off"] is None for r in self.open):
            for r, n in self.took:
                r["off"] += n
        else:
            return
        self.now, self.open, self.took = fired + fired % 2, [], took
