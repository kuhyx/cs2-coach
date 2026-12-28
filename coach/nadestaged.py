"""The lineups drill's self-test: the earlier rows (taught.jsonl, the session's "taught_from") of the
special copies that need a history of their own, by how their label ends (coach.nadetest.test_stage)."""
from __future__ import annotations

from coach import nadenudge, nadeselfflash, nadeturn

ROWS = {nadeselfflash.SELF: nadeturn.staged, nadenudge.TEST: nadenudge.staged}


def rows(mp: str, spots: list[dict]) -> list[dict]:
    """Each copy's earlier rows on `mp`, in the spots' order."""
    return [r for s in spots for end, staged in ROWS.items() if s["label"].endswith(end) for r in staged(mp, s["label"])]
