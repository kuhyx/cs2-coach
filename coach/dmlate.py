"""Rule deathmatch: a click just before GSI reports his death is a dead click (review 1798638284: at
t=44.54 and t=239.25 the screen already showed him dead, GSI posted the death 0.3 s and 0.6 s later, and
the clicks between read as moving first shots).

A first shot up to LATE_S before a death post is judged by his magazine (judge): "fired" when a bullet
left the gun or he got a kill (the shot stays), "dry" when a post REFLECT_S after the click still has the
same rounds (a dead click, coach.dmdead), else "unknown" (no post in between: CS2 posts only when
something changed; another gun, a reload, a record that kept no ammo), out of the first shots but not
counted as a dead click. LATE_S is 1.0, not 0.6 (review 1798639876: a dead click 0.78 s before the death
post). line() puts the three counts in the review line.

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
    score kept (rules "late_t"), used as they are; a shot not in them was no late one when it was scored
    (LATE_S was 0.6). Returns [[X time ms, verdict]] of the shots judged."""
    known, posts = dict(recorded or []), sorted(samples, key=lambda s: s["t"])
    judged, kept = [], []
    for t, c in live.shots:
        u = t / 1000
        end = next((a for a, _ in dead if 0 < a - u <= LATE_S), None)
        if end is not None and (recorded is None or t in known):
            judged.append([t, v := known.get(t) or judge(u, end, posts, kills_t)])
            if v == "dry":
                live.gone.append(t)
                live.follow = [f for f in live.follow if not u < f[0] / 1000 < end]
            if v != "fired":
                continue
        kept.append((t, c))
    live.shots = kept
    return judged


def line(rules: dict) -> str:
    """The review line's part: "; late clicks: 3 fired / 1 dry / 2 unknown", "" with none."""
    if not (got := [v for _, v in rules.get("late_t") or []]):
        return ""
    return "; late clicks: " + " / ".join(f"{got.count(v)} {v}" for v in ("fired", "dry", "unknown"))


class Watch:
    """The strip's side: the GSI posts as they come and his latest first shots, judged on a death post."""

    def __init__(self) -> None:
        self.posts: deque = deque(maxlen=40)    # 4 s of them or more (at most ~10 a second)
        self.pending: deque = deque(maxlen=8)   # (unix time, X time ms) of first shots since the last death

    def shot(self, t: int, now: float) -> None:
        self.pending.append((now, t))

    def post(self, smp: dict, live: dmlast.Live) -> bool:
        """The newest post (may be one already seen); True when it took a shot back out of `live`."""
        if self.posts and smp["t"] == self.posts[-1]["t"]:
            return False
        self.posts.append(smp)
        if smp.get("me") and smp.get("hp") != 0:
            return False
        end, posts = smp["t"], list(self.posts)
        gone = {t for u, t in self.pending if 0 < end - u <= LATE_S and judge(u, end, posts) != "fired"}
        self.pending.clear()
        if not any(t in gone for t, _ in live.shots):
            return False
        live.shots = [s for s in live.shots if s[0] not in gone]
        live.last = dmlast.last_shots(live.shots, live.moved, live.stop, live.speed, live.keyed)
        return True
