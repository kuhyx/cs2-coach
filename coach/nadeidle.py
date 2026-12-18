"""The lineups drill's time with no input (the plugin's Idle.cs; review 1797596074: on spot 3 his
view stood still from 111.6 s to 260.4 s of the video, the throw's clock waited but the session's
ran on, and the 5-minute session ended "timeup" on 3 first throws).

Every NadeDrill row and its end row ("complete" or "timeup") carry "idle_s", the session's seconds
with no input so far (no key, no turn of his view, 3 s or more: the Esc menu, alt-tab, away; from
his last input; the scoreboard is not idle). The session's minutes are the coach's active ones
(coach.practice "active_min", minutes with his input: one count everywhere, kuhy 2026-12-18), so
an idle minute does not count and the session waits for him. lost() gives the review the time lost
to idle; checks() are the self-test's (coach.nadetest: its second throw idle past RESTART_S).
"""
from __future__ import annotations

SIGN = ("idle_s: seconds he gave no input (no key, no turn, 3 s or more: a menu, alt-tab, away) "
        "while a throw waited; the HUD said PAUSED and they are not in his active minutes. Report the time lost to idle.")


def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def lost(rows: list) -> dict:
    """The session's idle seconds (the last count the rows give; null: a plugin before Idle.cs)."""
    got = [float(r["idle_s"]) for r in rows if isinstance(r, dict) and _num(r.get("idle_s"))]
    return {"idle_s": max(got) if got else None, "idle_sign": SIGN}


def checks(reps: list[dict], board_s: float, restart_s: float) -> list[tuple[str, bool]]:
    """`reps`: every row of the self-test, in order: its first throw paused board_s by the
    scoreboard (not idle), its second idle past restart_s."""
    rows = [r for r in reps if "landed" in r]
    idle = [r.get("idle_s") for r in rows]
    ends = [r for r in reps if r.get("event") in ("complete", "timeup")]
    board = [r for r in rows if board_s / 2 <= (r.get("paused_s") or 0) < restart_s]
    away = [r for r in rows if (r.get("paused_s") or 0) >= restart_s]
    return [("the idle pause went on the session's idle_s (every row, the end row), the scoreboard's did not",
             bool(rows) and all(map(_num, idle)) and idle == sorted(idle)
             and bool(board) and board[0]["idle_s"] == 0
             and bool(away) and all(r["idle_s"] >= restart_s for r in away)
             and bool(ends) and all(_num(e.get("idle_s")) and e["idle_s"] >= max(idle) for e in ends))]
