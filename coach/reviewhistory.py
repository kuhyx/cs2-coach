"""The drill's other sessions in a session review's brief (coach.sessionreview.brief).

around(): "before" holds only sessions of the drill that started before this one, the last 5; sessions that started
after it go to "after" (the first 2), named as such, so a late review never reads later progress as his past (review
1797797601: its last "before" entry played after the attempt, map time from 1797797700, the attempt ended 1797797684)
and can say the attempt was followed, or replaced, by a full session.
"""
from __future__ import annotations

KEYS = ("date", "why", "minutes", "evidence")
AFTER = ("sessions of this drill played AFTER this one (this review ran late): not his history before it, only "
         "what came next, e.g. a full session that replaced a short attempt")


def around(rec: dict, sessions: list[dict]) -> dict:
    t = rec.get("started") or 0
    same = sorted((r for r in sessions if r.get("drill") == rec.get("drill")), key=lambda r: r.get("started") or 0)
    after = [{k: r.get(k) for k in KEYS} for r in same if (r.get("started") or 0) > t][:2]
    return {"before": [{k: r.get(k) for k in KEYS} for r in same if (r.get("started") or 0) < t][-5:]} \
        | ({"after": after, "after_note": AFTER} if after else {})
