"""coach.reviewgate: no review for a drill session that never reached its map (review 1797797601)."""
from __future__ import annotations

from coach import reviewgate as G

REC = {"drill": "spray", "started": 100.0, "ended": 182.0, "rows": [], "evidence": {"seen_map": False}}


def test_too_short_or_none() -> None:
    assert G.skip(None, 60) and G.skip(REC | {"ended": 130.0, "evidence": {}}, 60)


def test_never_on_the_map_with_no_rows() -> None:
    assert G.skip(REC, 60)  # the 82 s session of review 1797797601
    assert not G.skip(REC | {"rows": [{"spot": 1}]}, 60)  # reps were played
    assert not G.skip(REC | {"evidence": {"seen_map": True}}, 60)
    assert not G.skip(REC | {"evidence": {}}, 60)  # older records without seen_map: reviewed as before
    assert not G.skip(REC | {"drill": "match"}, 60)  # a match no-show keeps its review (idea 1797685834-3)
