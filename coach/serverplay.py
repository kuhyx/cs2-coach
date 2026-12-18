"""What a server drill session the plugin calls complete counts for (coach.serverdrills.evidence).

Split out of coach.serverdrills (file size).
"""
from __future__ import annotations


def played(rs: list[dict], ev: dict) -> bool:
    """A rep that did more than time out, and keys pressed on the map when the key log runs. The
    timings drill ran itself idle through all 18 runs on timeouts, said complete and passed with
    0 active minutes (kuhy, 2026-12-17: "I just passed lurk and rotate timings though I did not play it").
    A timings run he never moved in (no_move) is no play either."""
    return any(not str(r.get("result")).startswith(("None", "timeout", "no_move")) for r in rs) and (ev["active_min"] > 0 or not ev["inputs"])


def short(ev: dict) -> dict:
    """A complete session short of its minutes: it meets its drill's own requirement, and credits
    only its active minutes ("credited_min"); the rest of its minutes stay open ("open_min") for
    the next block or map (review 1797597201: peeks said complete at 5 of 69 minutes, logged
    ok_time and verified, and read as the whole block done). {} when its minutes are all in."""
    rest = round(ev["need_min"] - ev["active_min"], 1)
    return {"credited_min": ev["active_min"], "open_min": rest} if rest > 0 else {}
