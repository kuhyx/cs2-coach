"""Rule deathmatch: a medi-shot click is no first shot (idea 1798638284-2). coach.dmlast.Live knows the
medi-shot only from the GSI post naming it, and that post is late: 0.04 to 1.96 s after his click (DM
12-30: a click at video 330.42 was judged an AK shot at 215 u/s, its post 0.68 s later). The score is
judged after the session, so its replay (coach.dmshots) can look ahead: a mouse1 press is dropped when
he drew the medi-shot just before it, took nothing else since, and a post soon names it.

Every further press before that post goes too: he clicks the medi-shot every 0.16 s, and dropping only
those near the key made the next one of the chain a first shot (7 in DM 12-21).

All three are needed. A later post alone would drop real shots followed by a heal (posts 0.97 to 1.9 s
after them); the key alone would drop shots with no medi-shot left to draw (two in DM 12-21). The idea's
0.6 s window misses the case above, hence 2 s. KEY is CS2's default bind (slot12): the repo has no
reader of his binds, and his cs2_user_keys file, which lists only changed ones, did not list x (12-30).

The live strip cannot wait for a later post, so it can still count such a click."""
from __future__ import annotations

import bisect
from collections.abc import Iterable, Iterator

KEY = "x"       # draws the medi-shot
DRAWN_S = 1.0   # s from KEY to the click at most (0.04 to 0.91 in his logs)
POST_S = 2.0    # s from the click to the post naming the medi-shot at most
OTHER_KEYS = frozenset("1234567890")  # take something else into his hands
WHEEL = frozenset("45")               # so does the mouse wheel


def without(events: Iterable[tuple[float, str, str]], samples: list[dict]) -> Iterator[tuple[float, str, str]]:
    """`events` ((unix time, kind, code), coach.inputs.input_events) less his medi-shot clicks, by the
    GSI `samples` of the session."""
    posts = sorted(s["t"] for s in samples if s.get("me") and "healthshot" in (s.get("gun") or ""))
    drawn: float | None = None
    named = float("-inf")  # the post naming the medi-shot a click was dropped for
    for t, kind, code in events:
        if kind == "k+" and code == KEY:
            drawn = t
        elif (kind == "k+" and code in OTHER_KEYS) or (kind == "b+" and code in WHEEL):
            drawn, named = None, float("-inf")
        elif kind == "b+" and code == "1" and drawn is not None:
            if t - drawn <= DRAWN_S:
                i = bisect.bisect_left(posts, t)
                if i < len(posts) and posts[i] - t <= POST_S:
                    named = posts[i]
            if t <= named:
                continue
        yield t, kind, code
