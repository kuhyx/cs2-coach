"""Rule deathmatch: a click just before GSI reports his death is a dead click (review 1798638284: at
t=44.54 and t=239.25 the screen already showed him dead, GSI posted the death 0.3 s and 0.6 s later, and
the clicks between read as moving first shots).

A first shot up to LATE_S before a death post is judged by his magazine (judge): "fired" when a bullet
left the gun or he got a kill (the shot stays), "dry" when a post REFLECT_S after the click still has the
same rounds (a dead click, coach.dmdead), else "unknown" (no post in between: CS2 posts only when
something changed; another gun, a reload, a record that kept no ammo), out of the first shots but not
counted as a dead click. LATE_S is 1.0, not 0.6 (review 1798639876: a dead click 0.78 s before the death
post). line() puts the three counts in the review line.

The unknown ones are left out, yet some were real shots of a fight he lost (review 1798460611: 64 of them, 29
moving; the moving share is 27.5 % without them, 32.3 % with them). So the moving share is also said with them in,
rules["moving_range"] (keep, share): in the review line and between maps on his console (coach.dmhint), never on
the strip. The check, the map targets and the score stay on the measured share.

A first shot between the death post and the respawn post is no shot at all, as in the score
(coach.dmdead): the strip can take one before it has read the death post (review 1798833068: two clicks
just after a death read as moving).

drop() does it for the score (coach.dmshots.replay); its verdicts stay in rules ("late_t"), as a session
keeps no ammo for the review's replay. Watch does it on the strip (tools/dmstrip.py) when the death post
arrives. Light imports only: the strip runs on the system Python."""
from __future__ import annotations

from collections import deque

from coach import dmlast

LATE_S = 1.0      # a first shot this long before the death post may be a click on a dead screen
REFLECT_S = 0.15  # an ammo post this long after the click shows its bullet (GSI "buffer" 0.1 s)


def judge(u: float, end: float, posts: list[dict], kills_t: list[float] | tuple = ()) -> str:
    """"fired", "dry" or "unknown" for the click at `u`, dead from the post at `end`; `posts` (GSI
    samples in time order) after `end` are not read, so the strip and the score see the same."""
    if any(u < k <= end for k in kills_t):
        return "fired"
    kills, before, later = None, None, []
    for s in posts:
        if s["t"] > end:
            break
        if not s.get("me"):
            continue
        if isinstance(k := s.get("kills"), int):
            if s["t"] > u and kills is not None and k > kills:
                return "fired"  # a trade kill
            kills = k
        if s.get("hp") != 0 and s.get("gun") and isinstance(s.get("ammo"), int):
            if s["t"] <= u:
                before = s
            elif s["t"] < end:
                later.append(s)
    same = [s for s in later if before and s["gun"] == before["gun"]]
    if any(s["ammo"] < before["ammo"] for s in same):
        return "fired"
    return "dry" if any(s["ammo"] == before["ammo"] > 0 and s["t"] - u >= REFLECT_S for s in same) else "unknown"


def drop(live, samples: list[dict], dead: list[tuple[float, float]], kills_t: list[float] | tuple = (),
         recorded: list | None = None) -> list[list]:
    """Take the first shots that did not fire before a death out of `live` (coach.dmshots.Judged): a dry
    one becomes a dead click, and the presses after it are no follow-ups. `recorded`: the verdicts the
    score kept (rules "late_t"; an older one has no class), used as they are; a shot not in them was no late one
    when it was scored (LATE_S was 0.6). Returns [[X time ms, verdict, class]] of the shots judged."""
    known, posts = {e[0]: e[1] for e in recorded or []}, sorted(samples, key=lambda s: s["t"])
    judged, kept = [], []
    for t, c in live.shots:
        u = t / 1000
        end = next((a for a, _ in dead if 0 < a - u <= LATE_S), None)
        if end is not None and (recorded is None or t in known):
            judged.append([t, v := known.get(t) or judge(u, end, posts, kills_t), c])
            if v == "dry":
                live.gone.append(t)
                live.follow = [f for f in live.follow if not u < f[0] / 1000 < end]
            if v != "fired":
                continue
        kept.append((t, c))
    live.shots = kept
    return judged


def keep(late: list[list], mine: list[tuple[float, str]], wins: list[tuple[float, float]], skip: list[tuple[float, float]]) -> dict:
    """coach.dmshots.first's "late_t" (drop()'s, {} with none) and, with an unknown one inside the windows (none in a
    no-shot drill's), "moving_range": the moving share of the first shots `mine` ((unix time, class), at least one)
    as measured, "pct", and with the "unknown" late clicks counted too, "with_unknown_pct"."""
    if not late:
        return {}
    out = [c for t, v, c in late if v == "unknown" and any(a <= t / 1000 <= b for a, b in wins)
           and not any(a <= t / 1000 <= b for a, b in skip)]
    if not out:
        return {"late_t": late}
    hit = [c for _, c in mine]
    pct, both = (round(100 * x.count("moving") / len(x), 1) for x in (hit, hit + out))
    return {"late_t": late, "moving_range": {"pct": pct, "with_unknown_pct": both, "unknown": len(out)}}


def share(rules: dict) -> str:
    """"moving 27.5 %, 32.3 % with 64 unknown clicks before a death", "" with no unknown one."""
    if not (r := rules.get("moving_range")):
        return ""
    return f"moving {r['pct']:g} %, {r['with_unknown_pct']:g} % with {(n := r['unknown'])} unknown click{'s' * (n != 1)} before a death"


def line(rules: dict) -> str:
    """The review line's part: "; late clicks: 3 fired / 1 dry / 2 unknown; " and share(), "" with none."""
    if not (got := [e[1] for e in rules.get("late_t") or []]):
        return ""
    return "; late clicks: " + " / ".join(f"{got.count(v)} {v}" for v in ("fired", "dry", "unknown")) + (f"; {s}" if (s := share(rules)) else "")


def live(rules: dict) -> str:
    """The between-maps console line's part, " · Moving 27.5 %, 32.3 % with ...", "" with no unknown one."""
    return f" · {s[0].upper()}{s[1:]}" if (s := share(rules)) else ""


class Watch:
    """The strip's side: the GSI posts as they come and his latest first shots, judged on a death post."""

    def __init__(self) -> None:
        self.posts: deque = deque(maxlen=40)    # 4 s of them or more (at most ~10 a second)
        self.pending: deque = deque(maxlen=8)   # (unix time, X time ms) of first shots not yet judged
        self.died: float | None = None  # the death post's time, until the respawn post

    def shot(self, t: int, now: float) -> None:
        self.pending.append((now, t))

    def post(self, smp: dict, live: dmlast.Live) -> bool:
        """The newest post (may be one already seen); True when it took a shot back out of `live`."""
        if self.posts and smp["t"] == self.posts[-1]["t"]:
            return False
        self.posts.append(smp)
        alive = bool(smp.get("me")) and smp.get("hp") != 0
        if alive and self.died is None:
            return False
        now, posts, gone = smp["t"], list(self.posts), set()
        if self.died is None:  # the death post: the clicks just before it
            self.died = now
            gone = {t for u, t in self.pending if 0 < now - u <= LATE_S and judge(u, now, posts) != "fired"}
        gone |= {t for u, t in self.pending if u >= self.died and not (alive and u >= now)}  # clicked while dead
        later = [p for p in self.pending if alive and p[0] >= now]
        self.pending.clear()
        self.pending.extend(later)
        if alive:
            self.died = None
        if not any(t in gone for t, _ in live.shots):
            return False
        live.shots = [s for s in live.shots if s[0] not in gone]
        live.last = dmlast.last_shots(live.shots, live.moved, live.stop, live.speed, live.keyed)
        return True
