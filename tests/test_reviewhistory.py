"""coach.reviewhistory: a review's "before" holds only earlier sessions of the drill, later ones go to "after"."""
from __future__ import annotations

from coach import reviewhistory as H

REC = {"drill": "spray", "date": "2026-12-20", "started": 1797797602.0, "ended": 1797797684.0, "minutes": 1}


def s(t: float, drill: str = "spray", **kw: object) -> dict:
    return {"drill": drill, "date": "2026-12-20", "started": t, "why": f"w{t:.0f}", "minutes": 20} | kw


def test_before_only_earlier_after_named() -> None:
    later = s(1797797690.0)  # review 1797797601: played after the attempt (map time from 1797797700)
    rows = [s(float(t)) for t in range(1, 8)] + [later, s(1797797999.0), s(1797798999.0), s(5.0, "dm"), REC]
    out = H.around(REC, rows)
    assert [b["why"] for b in out["before"]] == ["w3", "w4", "w5", "w6", "w7"]  # the last 5, this one not among them
    assert [a["why"] for a in out["after"]] == ["w1797797690", "w1797797999"]  # the first 2 after it
    assert set(out["before"][0]) == set(H.KEYS) and "AFTER" in out["after_note"]


def test_no_later_sessions_no_after() -> None:
    nostart = {"drill": "spray", "minutes": 3}  # an old line without a start sorts first
    out = H.around(REC, [s(9.0), nostart, REC])
    assert out == {"before": [{"date": None, "why": None, "minutes": 3, "evidence": None},
                              {"date": "2026-12-20", "why": "w9", "minutes": 20, "evidence": None}]}
