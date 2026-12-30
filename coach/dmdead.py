"""Rule deathmatch: a click while he is dead is no first shot (review 1797840367: 212 presses, GSI saw 87
rounds used, 19 deaths; a click on the death screen or the killer cam read as a stopped first shot, so
it lowered the moving share).

spans() reads the session's GSI posts: he is dead from his own post with health 0, or from the first
post of another player (the view on his killer) when his deaths counter rose by his next own post,
until his next own post with health above 0 (the respawn). coach.dmshots' replay drops a click from
one of those posts to the respawn ("dead_clicks"; coach.inputs too, by the nearest earlier post); coach.dmdrill.judge keeps the count and the
spans in rules ("dead_clicks", "dead_t"), the review line says the count and the session review
(coach.sessionreview, by coach.dmshots.of) drops the same clicks from its own first shots. The live strip
(coach.dmlast.Live) drops them by its sim.dead flag (GSI health 0, or another player's post).
"""
from __future__ import annotations

from coach import dmlate
from coach.session_math import SAMPLE_GAP, on_live

Span = tuple[float, float]


def spans(a: dict, samples: list[dict]) -> list[Span]:
    """(from, to) of each time he was dead on the live map, `to` the respawn post (not in it)."""
    out: list[Span] = []
    start: float | None = None  # his own post with health 0
    away: float | None = None   # the first post of another player since his last own one
    deaths: int | None = None
    for s in samples:
        if not on_live(a, s):
            if start is not None:
                out.append((start, s["t"]))
            start = away = deaths = None
            continue
        if not s.get("me"):
            away = s["t"] if away is None else away
            continue
        hp, d = s.get("hp"), s.get("deaths")
        if hp == 0:
            start = (away if away is not None else s["t"]) if start is None else start
        elif isinstance(hp, int):
            died = isinstance(d, int) and deaths is not None and d > deaths
            lo = start if start is not None else away if died else None
            if lo is not None:
                out.append((lo, s["t"]))
            start = None
        away = None
        deaths = d if isinstance(d, int) else deaths
    if start is not None:
        out.append((start, samples[-1]["t"] + SAMPLE_GAP))
    return out


def keep(dead: list[Span], first: dict) -> dict:
    """rules' "dead_clicks" (first shots dropped), "dead_t" (the spans) and, when a shot came just before one,
    "late_t" and "moving_range" (coach.dmlate's verdicts, and the moving share with the unknown ones), for the session review."""
    return {"dead_clicks": first.get("dead_clicks", 0), "dead_t": [[round(x, 2), round(b, 2)] for x, b in dead],
            **{k: first[k] for k in ("late_t", "moving_range") if k in first}}


def of(rec: dict) -> list[Span] | None:
    """A recorded DM session's dead spans (rules "dead_t"); None for a session that kept none."""
    got = (((rec.get("evidence") or {}).get("rules") or {}).get("dead_t"))
    return [(float(x), float(b)) for x, b in got] if isinstance(got, list) else None


def line(rules: dict) -> str:
    """The review line's part: "; 12 clicks while dead, not first shots", "" with none, and
    coach.dmlate's counts of the clicks just before a death, with their moving share."""
    dead = f"; {n} clicks while dead, not first shots" if (n := rules.get("dead_clicks")) else ""
    return dead + dmlate.line(rules)
