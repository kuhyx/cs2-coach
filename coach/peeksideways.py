"""Which side of the head his first bullets pass, per spot and in all, [1798877130-5].

Review 1798877130: 41 of 52 traced rifle first bullets passed left of the head, but the screen shows one miss at a
time and the bigger error is mostly the height, so the side never showed. From every rep's "first_off" [up, left]
(coach.peekfirstoff, + left): each spot's median sideways miss and the share of its bullets on each side, and one
total, "first bullet: 79 % left". A bullet dead on the middle is on neither side. Left out: a spot whose gun is an
AWP or a Scout (he aims at the chest there), a first shot at the other enemy (measured from the killer's head) and
a rep away. Score and review only: nothing on the HUD.
"""
from __future__ import annotations

from statistics import median

from coach import peekfirstoff
from coach.peekmiss import SNIPERS
from coach.peekpool import AWAY


def _counts(r: dict) -> bool:
    return ("result" in r and r["result"] not in AWAY and r.get("weapon") not in SNIPERS
            and r.get("first_target") != "other" and peekfirstoff.traced(r))


def _pcts(lefts: list[float]) -> dict:
    n = len(lefts)
    return {"bullets": n, "left_pct": round(100 * sum(v > 0 for v in lefts) / n),
            "right_pct": round(100 * sum(v < 0 for v in lefts) / n)}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """{"first_side": the total and each spot's, None without a traced bullet}; med_left_u is + left, - right."""
    spots: dict[str, list[float]] = {}
    for r in rs:
        if _counts(r) and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)):
            spots.setdefault(str(r.get("label") or "?"), []).append(r["first_off"][1])
    if not spots:
        return {"first_side": None}
    return {"first_side": _pcts([v for s in spots.values() for v in s])
            | {"spots": {k: {"med_left_u": round(median(v), 1)} | _pcts(v) for k, v in sorted(spots.items())}}}


def _total(s: dict) -> str:
    side = "right" if s["right_pct"] > s["left_pct"] else "left"
    return f"first bullet: {s[side + '_pct']} % {side}"


def _spot(name: str, s: dict) -> str:
    u = round(s["med_left_u"])
    mid = f"{abs(u)} u {'left' if u > 0 else 'right'}" if u else "0 u"
    return f"{name} median {mid} ({s['left_pct']} % left, {s['right_pct']} % right of {s['bullets']})"


def line(g: dict) -> str:
    """The total, then each spot's; empty without a traced bullet. g is a score()."""
    s = g.get("first_side")
    return f"{_total(s)} (of {s['bullets']}); " + "; ".join(_spot(k, v) for k, v in s["spots"].items()) if s else ""


def facts(h: list[dict]) -> list[str]:
    """One line per peeks session of `h` (the last 5, a drill's history) with a traced first bullet."""
    return [f"{x.get('date') or ''}: {ln}" for x in h[-5:] if x.get("drill") == "peeks"
            and (ln := line(score(x.get("rows") or [])))]
