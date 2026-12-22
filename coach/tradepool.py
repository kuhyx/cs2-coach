"""Trade drill: a session serves at least MIN_SPOTS spots, so a map short of them is not drilled (coach.tradedrill.maps).

Review 1797770943: the de_mirage session had 2 spots, both "Mate down at Underpass"; spot 1 cleared by row 10, so
laps 2 to 4 were 23 reps of spot 2 alone, one angle, not trading. A map's spot file (data/trades/trades_<map>.json,
coach.tradedrill.spots) already holds the usable chances of every one of his demos on it, the newest first; usable
here is those less the ones out of reach (coach.tradereach.keep) and the skipped ones (coach.skipped). The launch (coach.launch.target, coach.refill)
takes its map from maps(): the maps with MIN_SPOTS usable spots or more; none has: the one(s) with the most. So a
map short of 5 gives way to one with more, and the session (its band order, the 8-rep park) is unchanged.
"""
from __future__ import annotations

from pathlib import Path

from coach import skipped, tradereach

MIN_SPOTS = 5


def usable(mp: str, f: Path, rows: list[dict]) -> int:
    """Map `mp`'s spots in its spot file `f` that a session would serve (coach.tradereach.keep)."""
    return len(tradereach.keep(mp, skipped.read("TradeDrill", mp, f), rows)[0])


def maps(files: dict[str, Path], rows: list[dict] | None = None) -> list[str]:
    """Of `files` (map -> its spot file, in launch order; no file: no spots) the maps with MIN_SPOTS usable spots or more; if none
    has, the ones with the most (none with a spot: none). `rows`: the no_trade_spot rows (default tradereach.past())."""
    past = tradereach.past() if rows is None else rows
    n = {m: k for m, f in files.items() if f.exists() and (k := usable(m, f, past))}
    full = [m for m in n if n[m] >= MIN_SPOTS]
    return full or [m for m in n if n[m] == max(n.values(), default=0)]
