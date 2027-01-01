"""What a server drill session the plugin calls complete counts for, and a live_shots drill's
shots (coach.serverdrills.evidence).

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


def met(ev: dict, rs: list[dict], g: dict, clock: bool) -> None:
    """A session that met its drill's own requirement short of its minutes, in place: complete (a clock drill's
    only in a self-test), or its goal reached with more to play ("goal_met": trade's win, coach.tradewon, which
    does not end the session; coach.practice logs it once he leaves or clicks Finish)."""
    done = g["complete"] and (not clock or any(r.get("test") for r in rs))
    if (done or g.get("goal_met")) and played(rs, ev):
        ev |= short(ev)
        ev["ok_time"] = True
        ev["verified"] = ev["seen_map"] and ev["ok_shots"]


def windows(rs: list[dict]) -> list[tuple[float, float]]:
    """When his reps ran: each row's t - secs .. t, 0.2 s either side (a shot outside is no rep's)."""
    return [(r["t"] - r["secs"] - 0.2, r["t"] + 0.2) for r in rs
            if isinstance(r.get("t"), (int, float)) and isinstance(r.get("secs"), (int, float))]


def live(ev: dict, rs: list[dict], clicks: list[tuple[float, str, str]], row_shots: bool = False) -> None:
    """A live_shots drill's shots, in place: his clicks inside its reps (windows()); the rest are
    "idle_shots" (pick 1797509004-2: 5 shots while loading). `row_shots`: its shots are the bullets
    its rows count, "shots" (peeks, idea 1797596495-4: the key log's 412 shots, only 167 bullets
    in reps, the rest in pauses and menus)."""
    reps = windows(rs)
    n = sum(kind == "b+" and code == "1" and any(a <= t <= b for a, b in reps) for t, kind, code in clicks)
    ev["shots"], ev["idle_shots"] = n, ev["shots"] - n
    if row_shots:
        ev["shots"] = sum(int(r.get("shots") or 0) for r in rs if "result" in r)
    ev["ok_shots"] = ev["shots"] >= ev["need_shots"]
