"""Claude reads every round he reviews (kuhy, 2026-12-19: "are my thoughts and answers going anywhere? Is Claude
reading them, for example to say if they are a good idea? Is it maybe taking them into consideration when devising
drills?").

The app's review page (app/lib/screens/review_round.dart) saves his note and his answer to each of the guide's
questions next to the demo's (coach.gui_data "review", answers()). queue(id) then starts
`python -m coach.roundreview <id>` as a user unit of its own, so the request never waits for it. The job gathers the
flag (kind, why, also, held, mate_dist, mate_saw, eco), the guide's questions with the demo's answers
(coach.roundguide), his answers and his note, the match's leak and his earlier round reviews, and asks Claude headless
and read-only (coach.sessionreview.ask) whether his read and his plan are a good idea, what to correct where he
misjudged, and the lessons to keep. That lands in the review's "feedback" ({"status": "pending" | "done" | "failed",
...}), which the app's state poll shows on the round. `python -m coach.roundreview all`: every review
not read yet, AT_ONCE at a time (locked(): no read loses another's feedback or repeats its drill changes).

The drills: a round review's drill_changes (only where his reviews keep naming something a drill should train) get ids
"<review id>-<n>" like a session review's and join the ideas (coach.ideas._changes: deduped, accepted, worked off by the
one task). And every session review gets his latest round reviews with their lessons (context()), so the drills and
drill changes it suggests follow what he finds in his matches.

One drill change per pattern (plan reports/review-plan-2026-12-19.md, idea 1797713043657-8: 9 of his reviews gave 7
near-copies of one grenade-in-hand idea and 2 of one burst idea, reworded past ideas.same): where an accepted or open
idea already trains the round's pattern, Claude names it in builds_on ({id, note}) instead of a new change, and its
note reaches that idea's implementer (also(), coach.ideas.listing). Each earlier review in the brief carries its
flag's kind and Claude's read, so a pattern he already read right gets 2-3 sentences of feedback.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import subprocess
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

from coach import changes as ratedchanges, claudegate, hudrule, ideas, roundguide, throwrule
from coach.paths import MATCHES, ROOT

SHAPE = ('{"feedback": str, "read": str, "plan": str, "corrections": [str], "lessons": [str], '
         '"drill_changes": [{"drill": str, "title": str, "why": str, "change": str}], '
         '"builds_on": [{"id": str, "note": str}]}')
FLAG_KEYS = ("round", "place", "kind", "why", "also", "killer_weapon", "held", "mate_dist", "mate_saw", "seen_by",
             "eco")
EARLIER = 12  # his latest round reviews a prompt gets
AT_ONCE = 4  # the backfill's Claude reads at the same time
ASK = ("HIS ROUND REVIEWS: rounds of his matches he died in, what he wrote he will do instead (note) and the "
       "coach's lessons from it, newest last. Where a drill trains what they name, weigh them in the drills you "
       "suggest and in drill_changes.")


def answers(v: object) -> list[dict]:
    """His answers as the app sent them: {q, pick: the option he chose, "Not sure", or None: none; demo: the
    demo's answer, None: his own judgement}."""
    out = []
    for a in v if isinstance(v, list) else []:
        if isinstance(a, dict) and str(a.get("q") or "").strip():
            out.append({"q": str(a["q"])[:300]}
                       | {k: None if a.get(k) in (None, "") else str(a[k])[:200] for k in ("pick", "demo")})
    return out[:20]


def stamp(reviews: list[dict]) -> str:
    """A new review's id: ms now, all digits (coach.ideas.marks reads "<id>-<n>"), above every earlier one."""
    return str(max([int(time.time() * 1000)] + [int(r["id"]) + 1 for r in reviews if str(r.get("id", "")).isdigit()]))


def _tracker() -> dict:
    from coach import gui_data  # it imports this module
    return gui_data.load_tracker()


@contextlib.contextmanager
def locked() -> Iterator[None]:
    """The tracker to itself while a read writes its feedback (the backfill runs AT_ONCE of them)."""
    from coach import gui_data
    gui_data.DATA.parent.mkdir(parents=True, exist_ok=True)
    with open(gui_data.DATA.with_suffix(".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def _find(t: dict, i: str) -> dict | None:
    return next((r for r in t.get("reviews") or [] if r.get("id") == i), None)


def flag_of(r: dict, reps: dict | None = None) -> tuple[dict | None, dict | None]:
    """The match report and the flag the review is of: by tick, else by round (the app's reviewOf). `reps`: the
    reports read so far, by match."""
    reps = {} if reps is None else reps
    m = str(r.get("match"))
    if m not in reps:
        try:
            reps[m] = json.loads((MATCHES / f"{m}.json").read_text())
        except (OSError, ValueError):
            reps[m] = None
    rep = reps[m]
    if rep is None:
        return None, None
    flags = rep.get("flagged_rounds") or []
    return rep, next((f for f in flags if f.get("tick") == r.get("tick")), None) or next(
        (f for f in flags if r.get("round") and f.get("round") == r.get("round")), None)


def verdict(a: dict) -> str:
    pick, demo = a.get("pick"), a.get("demo")
    if pick is None:
        return "not answered"
    if pick == "Not sure":
        return "not sure"
    if demo is None:
        return "his own judgement: no demo answer"
    return "right" if pick == demo else "wrong"


def _short(r: dict) -> dict:
    return {"date": r.get("date"), "round": r.get("round"), "note": (r.get("note") or "")[:400],
            "lessons": (r.get("feedback") or {}).get("lessons") or []}


def brief(r: dict, others: list[dict]) -> dict:
    """Everything Claude gets about review `r`; `others`: his other round reviews, oldest first."""
    reps: dict = {}
    rep, f = flag_of(r, reps)
    g = roundguide.guide(rep, f) if rep and f else None
    mine = r.get("answers") or []
    return {
        "review": {k: r.get(k) for k in ("date", "match", "round", "note", "seconds")},
        "answers": [a | {"verdict": verdict(a)} for a in mine] if mine else None,
        "answers_note": None if mine else "his answers to the questions were not saved with this review",
        "flag": {k: f.get(k) for k in FLAG_KEYS} if f else None,
        "guide": {"facts": g.get("facts"), "questions": [
            {"q": q.get("q"), "options": q.get("options"), "why": q.get("why"), "hint": q.get("hint"),
             "demo": None if q.get("answer") is None else q["options"][q["answer"]]}
            for q in g.get("questions") or []]} if g else None,
        "match": {k: rep.get(k) for k in ("map", "leak", "verdict")} if rep else None,
        "earlier": [_short(o) | {"kind": (flag_of(o, reps)[1] or {}).get("kind"),
                                 "read": _text((o.get("feedback") or {}).get("read"), 300)} for o in others[-EARLIER:]],
    }


def prompt(b: dict) -> str:
    return ("You are kuhy's CS2 coach. He just reviewed one round of a match he died in: he watched its replay, "
            "answered the guide's questions (answers: his pick next to what the demo shows, and the verdict) and "
            "wrote what he will do instead (review.note). flag is why the coach flagged the round (held: the "
            "grenades he died with; mate_dist: his nearest living teammate, in units; mate_saw: the s from his "
            "death at which a living teammate first saw his killer, null: none did; eco: the money), guide the "
            "facts the demo holds. Tell him, short and plain, whether his read of the round and his plan are a "
            "good idea and why, and where he misjudged it (his note or a pick against the demo's numbers) what "
            "to correct. Distance alone does not mean a trade was on: when mate_saw is null, take his own read "
            "about walls, smoke and levels seriously. Cite numbers. lessons: 1 to 3 short rules for his next "
            "games. drill_changes: only where his reviews (this one and the earlier ones) keep naming something "
            "a drill should train and does not yet; you may read drills/ and plugins/ to see what the drills do. "
            "At most ONE drill change per pattern (the fault behind the death: died holding a grenade, shot while "
            "moving, ...). When an EARLIER IDEAS one that is accepted or open already trains this round's pattern, "
            "in any words, suggest none for it: add {id: that idea's id, note: what this round adds to it, one "
            "sentence} to builds_on, or leave both out. When an earlier review (earlier: its flag kind and the "
            "coach's read) shows he already read this pattern right, keep feedback to 2 or 3 sentences. "
            + throwrule.THROWS + " " + hudrule.SENTENCE + f" Answer with ONE JSON object only, no prose around it, shaped: {SHAPE}\n\nROUND REVIEW:\n"
            + json.dumps(b, default=str))


def _text(v: object, n: int = 1500) -> str:
    return str(v or "").strip()[:n]


def _texts(v: object) -> list[str]:
    return [_text(s, 500) for s in v if _text(s)][:6] if isinstance(v, list) else []


def _builds(v: object, prior: list[dict]) -> list[dict]:
    """Claude's builds_on, only of accepted or open earlier ideas, one note each."""
    known = {p["id"] for p in prior if p["fate"] in ("accepted", "open")}
    out: dict[str, str] = {}
    for b in v if isinstance(v, list) else []:
        if isinstance(b, dict) and b.get("id") in known and _text(b.get("note"), 300):
            out.setdefault(b["id"], _text(b["note"], 300))
    return [{"id": k, "note": n} for k, n in out.items()][:3]


def run(i: str) -> dict | None:
    """Claude's feedback on review `i`, kept with it; None when no review has that id."""
    from coach import gui_data as G, sessionreview as S
    t = _tracker()
    r = _find(t, i)
    if r is None:
        return None
    why = claudegate.paused()
    if why:  # near his weekly usage limit: pending, for claudegate.resume
        return _hold(i, why)
    prior = ideas.earlier(S.load(), S._done(), skip=i)  # no repeats of earlier drill changes, none against them
    a = S.ask(prompt(brief(r, [o for o in t["reviews"] if o is not r])) + ideas.context(prior) + ratedchanges.rejected())
    fb: dict = {"status": "failed", "made": time.time()}
    if a is None:  # into todoImplementer at once (kuhy, 2026-12-20)
        fb["error"] = S.WHY["error"]
        S.failed(i, "Round review", S.WHY["error"])
    with locked():
        if a is not None:  # deduped again here: a read that ran beside this one may have asked the same
            prior = ideas.earlier(S.load(), S._done(), skip=i)
            new = ideas.dedupe([c for c in a.get("drill_changes") or [] if isinstance(c, dict)], prior)
            fb |= {"status": "done"} | {k: _text(a.get(k)) for k in ("feedback", "read", "plan")} \
                | {k: _texts(a.get(k)) for k in ("corrections", "lessons")} \
                | {"drill_changes": [c | {"id": f"{i}-{n}"} for n, c in enumerate(new)],
                   "builds_on": _builds(a.get("builds_on"), prior)}
        t = _tracker()  # again: a review he saved meanwhile stays, and the other reads' feedback
        r = _find(t, i)
        if r is not None:
            r["feedback"] = fb
            G.save_tracker(t)
    return fb


def changes(skip: str | None = None) -> list[dict]:
    """The drill changes of his round reviews (review `skip` left out), oldest first."""
    return [c for r in _tracker().get("reviews") or [] if r.get("id") != skip
            for c in (r.get("feedback") or {}).get("drill_changes") or []]


def also(todo: list[dict]) -> list[dict]:
    """The ideas `todo`, each with what later round reviews add to it (their builds_on) as "also", oldest first."""
    add: dict[str, list[str]] = {}
    for r in _tracker().get("reviews") or []:
        for b in (r.get("feedback") or {}).get("builds_on") or []:
            add.setdefault(b.get("id"), []).append(
                f"round review {r.get('id')} ({r.get('date')}, round {r.get('round')}): {b.get('note')}")
    return [c | {"also": add[c["id"]]} if c.get("id") in add else c for c in todo]


def context(n: int = EARLIER) -> str:
    """His latest round reviews with their lessons, for a session review's prompt."""
    rows = [_short(r) for r in (_tracker().get("reviews") or [])[-n:]]
    return f"\n\n{ASK}\n" + json.dumps(rows, separators=(",", ":")) if rows else ""


def _hold(i: str, why: str) -> dict:
    """Review `i` pending while the coach's Claude calls are paused (coach.claudegate); its feedback."""
    from coach import gui_data as G
    fb = {"status": "pending", "paused": why}
    with locked():
        t = _tracker()
        r = _find(t, i)
        if r is not None:
            r["feedback"] = fb
            G.save_tracker(t)
    return fb


def queue(i: str) -> bool:
    """Start Claude's read of review `i` in a user unit of its own: never waits for it. False if it did not start.
    While paused (coach.claudegate) it starts nothing: the review stays pending for claudegate.resume."""
    why = claudegate.paused()
    if why:
        _hold(i, why)
        return True
    cmd = ["systemd-run", "--user", f"--unit=cs2-coach-roundreview-{i}", "--collect", "--quiet",
           f"--working-directory={ROOT}", "--property=Nice=19", "uv", "run", "--frozen",
           "python", "-m", "coach.roundreview", i]
    return subprocess.run(cmd, capture_output=True, check=False).returncode == 0


def main(argv: list[str] | None = None) -> int:
    """`<id>`: read that review; `all`: every review without done feedback (the ones from before this, too)."""
    from coach import gui_data as G
    args = argv if argv is not None else sys.argv[1:]
    ids = args[:1]
    if ids == ["all"]:
        with locked():
            t = _tracker()
            for r in t.get("reviews") or []:
                r.setdefault("id", stamp(t["reviews"]))
            ids = [r["id"] for r in t.get("reviews") or [] if (r.get("feedback") or {}).get("status") != "done"]
            for r in t.get("reviews") or []:
                if r["id"] in ids:
                    r["feedback"] = {"status": "pending"}  # the app shows Claude reading it
            G.save_tracker(t)
    with ThreadPoolExecutor(AT_ONCE) as pool:  # each read is a Claude call of its own
        read = [fb for fb in pool.map(run, ids) if fb is not None]
    ideas.ensure()  # its drill changes, if any, go to the one task
    return 0 if ids and len(read) == len(ids) else 1


if __name__ == "__main__":
    raise SystemExit(main())
