"""The lineups drill's schedule: where he is with each book lineup and which a session takes.

As on a nade training map (Yprac Hub, Nade Arena: a ring where to stand, a mark where to aim,
a ring where it lands, how to throw it), then past them, kuhy 2026-12-18: "I want to master
nades to the point where someone goes 'throw smoke to smoke out this position' and I can just
do it". Each lineup goes learn -> aim -> call (stage(), from the NadeDrill plugin's rows in
results.jsonl); plan() picks a session's SESSION_SPOTS: the ones under way, NEW_SPOTS new ones,
REVIEW mastered ones; the recall lap (coach.naderecall) first. A session of smokes takes five
(coach.nadefive).
"""
from __future__ import annotations

import json
from collections import Counter

from coach import nadedeaths, nadefive, nadehabit, naderecall, nadefragile, nadeselfflash, nadesets, nadetech, nadetypos, nadeways
from coach.nadedrill import HABIT, NAMES, ORDER

SESSION_SPOTS = 12  # book lineups in one session (a map has up to ~100: plan() picks them)
NEW_SPOTS = 3       # never-thrown lineups a session takes on
FIRST_NEW = 6       # ... with none under way, a map's first session (review 1798457114: he passed 5 in 19 minutes)
REVIEW = 2          # mastered lineups a session reviews
LEARN_LANDS = 2     # lands with the marks before he aims on his own
AIM_SESSIONS = 2    # sessions whose first unaided throw landed before it is only called
MASTERED = 2        # calls landed first throw: mastered
DIFFICULTY = nadeways.DIFFICULTY


def past_rows(mp: str) -> list[dict]:
    """The plugin's rows on `mp` so far (its results.jsonl keeps every session's), labels through coach.nadetypos."""
    from coach import nadelift, serverdrills   # serverdrills imports this module
    try:
        lines = (serverdrills.folder("nades") / "results.jsonl").read_text().splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("map") == mp and r.get("label"):
            out.append(r | {"label": nadetypos.fix(r["label"])})   # an older label, its typo fixed since
    return nadelift.lift(out)   # a landed throw ends "target suspect"


def stage(rows: list[dict]) -> tuple[str, int]:
    """Where he is with one lineup, from its rows (oldest first), as on a nade training map and
    then past it: "learn" (stand pillar, run line, aim circle, landing ring; LEARN_LANDS lands),
    "aim" (placed on its spot, the aim his own; AIM_SESSIONS sessions whose first throw landed),
    "call" (only the call, "Smoke: Window": he walks there from spawn and throws). A call whose
    first throw missed sends it back to "aim" until one lands. A retest (a blind throw later in the
    session, "retest": true) moves no stage, nor does a "learn_void" learn throw; a blind-lap rep of a lineup that
    passed in the session is a counted first throw ("promoted": true, coach.nadepromote, nadeclosing) and moves it like any. Returns (stage, call sessions
    landed since): MASTERED of them is mastered (only a review now and then)."""
    st, n = "learn", 0
    # a suspect target's throws don't count (coach.nadesuspect), nor a retest's (NadeDrill Retest.cs, review 1797596074),
    # nor a learn throw with the wrong click or a moved mouse (LearnVoid.cs, review 1797711069)
    for r in (r for r in rows if not r.get("suspect") and not r.get("retest") and not r.get("learn_void")):
        rs, first = r.get("stage") or "aim", r.get("first") and not r.get("shown")
        if st == "learn":
            n += bool(r.get("landed"))
            st, n = ("aim", 0) if n >= LEARN_LANDS else (st, n)
        elif st == "aim" and first and rs != "learn":
            n += bool(r.get("landed"))
            st, n = ("call", 0) if n >= AIM_SESSIONS else (st, n)
        elif st == "call" and first and rs == "call":
            st, n = (st, n + 1) if r.get("landed") else ("aim", AIM_SESSIONS - 1)
    return st, n


def plan(ss: list[dict], rows: list[dict], size: int = SESSION_SPOTS, new: int = NEW_SPOTS,
         recall: bool = False, up: int = 0) -> list[dict]:
    """A session's book lineups, each with its "stage" (and "callout" text): the ones under way
    first (calls, then aims, then learns; the least recently thrown first), then up to `new`
    never thrown (by technique in kuhy's order, only up to the one unlocked, coach.nadetech;
    then the ones he throws in matches first, coach.nadehabit; then up to half `new` where he dies in matches, coach.nadedeaths; then a call he has no lineup for
    yet first, so a session teaches more calls; then easy
    first, the book's order: smokes, flashes, molotovs, HEs; with none under way,
    FIRST_NEW: a 20-minute session of 3 would be thin, of 12 leaves no time to retest), then
    REVIEW mastered ones (the longest unthrown); `size` in all. Each says which it is ("plan":
    going, new or review; the session's evidence counts them, review 1797593309). A lineup under
    way brings its set (coach.nadesets: the others thrown from its spot) right after it, whole
    or not at all; the new ones it brings count as new. Of the lineups that land on one spot
    (coach.nadeways) only the mastered and the easiest not yet mastered are served, its callout
    "Smoke: Window, 1 of 6 ways"; the others wait (a lineup that blinded him, coach.nadeselfflash, or a bounce-fragile one his feet
    don't explain, coach.nadefragile, too; one they explain gets its "stand_tol"), a set's sibling among them too, as does a
    never-thrown one of a locked technique. Each carries the current "technique" while one is
    locked ("standing throws, 1/3 at call"). `recall` (a real session): the recall lap first,
    and of smokes only coach.nadefive's five. `up`:
    techniques past the unlocked one whose never-thrown lineups may come too (coach.nadenospare)."""
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    last = {k: max((r.get("t") or 0) for r in v) for k, v in by.items()}
    diff = {d: i for i, d in enumerate(DIFFICULTY)}
    book = [s for s in ss if s.get("source") == "book"]
    hab = nadehabit.near(book, ss, HABIT)   # his match habits' lineups: first of the new ones
    died = nadedeaths.tags(book)   # where he dies in matches: up to half the new ones next
    going, fresh, done = [], [], []
    sets, each, at = nadesets.tags(book), {}, {s["label"]: stage(by.get(s["label"], [])) for s in book}
    bad = nadeselfflash.tags(rows)   # a lineup that blinds him: another way of its landing, or none
    bad |= nadefragile.swaps(rows, book)   # a bounce-fragile one his feet don't explain: another way
    wait, ways = nadeways.ways(book, {k for k, (st, n) in at.items() if st == "call" and n >= MASTERED}, bad)
    wait |= bad
    tk, tech = nadetech.current(book, {k: st for k, (st, _) in at.items()}, wait)
    tk += up
    for i, s in enumerate(book):
        if s["label"] in wait or (s["label"] not in by and nadetech.of(s) > tk):
            continue
        st, n = at[s["label"]]
        x = {**s, "stage": st, "callout": f"{NAMES[s['nade']].capitalize()}: {s.get('callout') or s['label']}"} \
            | ({"set": sets[s["label"]]} if s["label"] in sets else {}) \
            | ({"ways": ways[s["label"]]} if s["label"] in ways else {}) \
            | ({"habit": hab[s["label"]]} if s["label"] in hab else {}) | ({"died": died[s["label"]]} if s["label"] in died else {})
        if s["label"] not in by:
            fresh.append((nadetech.of(s), s["label"] not in hab, diff.get(s.get("difficulty") or "", 1), ORDER.index(s["nade"]), i, x))
            each[s["label"]] = x | {"plan": "new"}
        elif st == "call" and n >= MASTERED:
            done.append((last[s["label"]], i, x))
            each[s["label"]] = x | {"plan": "review"}
        else:
            going.append((["call", "aim", "learn"].index(st), last[s["label"]], i, x))
            each[s["label"]] = x | {"plan": "going"}
    under = [each[x["label"]] for *_, x in sorted(going, key=lambda t: t[:3])]
    pick = nadesets.serve(under, each, size)
    have = {x["label"] for x in pick}
    calls = Counter(x["callout"] for *_, x in going + done)
    ranked = []
    for *_, x in sorted(fresh, key=lambda t: t[:5]):
        ranked.append((nadetech.of(x), x["label"] not in hab, calls[x["callout"]], len(ranked), x))
        calls[x["callout"]] += 1
    room, took, up = size - len(pick), sum(x["plan"] == "new" for x in pick), nadedeaths.first(ranked, died, max(1, new // 2))
    news = [each[x["label"]] for *_, x in sorted(ranked, key=lambda t: (*t[:2], t[4]["label"] not in up, *t[2:4]))]
    old = [each[x["label"]] for *_, x in sorted(done, key=lambda t: t[:2])]
    pick += [x for x in news if x["label"] not in have][:max(0, min(new - took if going else max(new, FIRST_NEW), room))]
    pick += [x for x in old if x["label"] not in have][:max(REVIEW, size - len(pick))]
    if recall and nadefive.smokes(book):
        pick = nadefive.pick(under, news, old, each, rows)
    elif recall:   # due lineups first, blind (coach.naderecall)
        pick = naderecall.lap(pick, {k: x for k, x in each.items() if x["plan"] != "new"}, rows)
    tol = nadefragile.tols(rows)   # a bounce-fragile one his feet explain: a tighter STOOD limit
    return [nadeways.call(x) | tol.get(x["label"], {}) | ({"technique": tech} if tech else {}) for x in pick]


def counts(pick: list[dict]) -> dict:
    """How many spots a session took, and of them how many under way, new, review (plan()'s "plan");
    "habit": how many are lineups he throws in matches (coach.nadehabit), "died": where he dies (coach.nadedeaths), when any."""
    n, h, d = Counter(x.get("plan") for x in pick), sum(bool(x.get("habit")) for x in pick), sum(bool(x.get("died")) for x in pick)
    return {"spots": len(pick), "going": n["going"], "new": n["new"], "review": n["review"]} | ({"habit": h} if h else {}) | ({"died": d} if d else {})
