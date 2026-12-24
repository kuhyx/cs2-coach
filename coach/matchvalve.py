"""Which kind of game a match session was: who opened it, and whether Valve lists it (review 1798138088:
the reviewer had to infer an auto session from the code, and could not tell matchmaking from a game
hosted with bots, which looks ranked to GSI: coach.gamecredit).

A match row of coach.history says
  "auto"   true: the coach opened it as he got on a ranked map (coach.automatch); false: he started it
           (▶, or the coach after its flow lead-in)
  "how"    "auto", else how the start reached CS2 (coach.launch)
  "valve"  true: he was on the map while a match of Valve's list was played; false: a list fetched late
           enough reaches back past it and has none (a hosted game, a demo); no key: not known (yet)

stamp() writes "valve", last in coach.gamecredit.settle: it pays and voids nothing. A row that paid 0
minutes has no ledger entry, so it goes over the history, not the ledger. No verdict (the row stays as
it is) while no list was fetched `lag` past its end (a failed fetch leaves the last one's time), when
the list does not reach back to it or came over MAX_AGE_S later (Valve may have dropped the match), and
for a match that never reached its map (coach.matchnoshow). Each settle judges again: a match he left
early is on Valve's list only once it is over, so its false turns true.
"""
from __future__ import annotations

from coach import history, matchnoshow

MAX_AGE_S = 14 * 86400  # a list this much younger than the session proves nothing about it
FIELDS = ("auto", "how", "valve")
Span = tuple[float, float]


def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _on_map(r: dict) -> list[Span]:
    """When he was on its map (evidence "wins"; none kept: the whole session)."""
    wins = (r.get("evidence") or {}).get("wins")
    return [(w[0], w[1]) for w in wins] if wins else [(r["started"], r["ended"])]


def verdict(r: dict, spans: list[Span], seen: dict, lag: float) -> bool | None:
    """Is match row `r` one of Valve's matches (`spans`: when each was played)? `seen`: when his own
    list last came and how far back it reaches (coach.matchfetch "valve_seen"). None: not known."""
    if r.get("drill") != matchnoshow.MATCH or matchnoshow.kind(r) or not (_num(r.get("started")) and _num(r.get("ended"))):
        return None
    at, oldest = seen.get("at") or 0, seen.get("oldest")
    if oldest is None or at < r["ended"] + lag:
        return None
    if any(a <= hi and b >= lo for a, b in _on_map(r) for lo, hi in spans):
        return True
    return None if r["started"] < oldest or at - r["started"] > MAX_AGE_S else False


def stamp(spans: list[Span], seen: dict, lag: float) -> int:
    """Write each match row's verdict into the history; how many lines changed."""
    n = 0
    for r in history.load():
        v = verdict(r, spans, seen, lag)
        if v is not None and r.get("valve") is not v:
            n += history.rewrite(r | {"valve": v})
    return n


def section(hist: list[dict]) -> list[str]:
    """The practice review's matches: only those on Valve's list count as one, the rest is named apart.
    A row with no verdict (older than this, or not judged yet) is not known, never "not a match"."""
    rows = [r for r in hist if r.get("drill") == matchnoshow.MATCH]
    if not rows:
        return []
    off = [r for r in rows if matchnoshow.kind(r)]
    on = [r for r in rows if not matchnoshow.kind(r)]
    real, other = ([r for r in on if r.get("valve") is v] for v in (True, False))
    unknown = [r for r in on if not isinstance(r.get("valve"), bool)]
    auto = sum(r.get("auto") is True for r in real)
    out = [f"{len(real)} match(es) on Valve's list" + (f", {auto} opened by the coach itself" if auto else "")]
    for some, what in ((other, "hosted or unlisted, not counted as a match"),
                       (unknown, "not known yet: no Valve list judged it"),
                       (off, "never reached a map")):
        if some:
            out.append(f"{len(some)} {what} (last {some[-1].get('date')})")
    return ["## Matches", "", *[f"- {x}" for x in out], ""]


def about(r: dict) -> str:
    """Which kind of game match row `r` was, for the session review's brief."""
    who = "who opened it was not recorded" if not isinstance(r.get("auto"), bool) else \
        "the coach opened it by itself as he got on a ranked map: he pressed no ▶" if r["auto"] else \
        "he started it as a session (▶, or the coach after its flow lead-in)"
    if matchnoshow.kind(r):
        return f"{who}; it never reached a map"
    return f"{who}; " + {
        True: "Valve lists it: real matchmaking",
        False: "Valve's match list does not have it: a game he hosted (bots), a demo, or a match he left that was "
               "still played when the list came. Do not judge it as matchmaking",
    }.get(r.get("valve"), "not known yet whether Valve lists it (that takes a list fetched 30 min or more after its "
                          "end): it may be matchmaking or a game hosted with bots. Say so where it matters, assume neither")
