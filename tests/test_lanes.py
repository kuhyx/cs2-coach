"""coach.lanes: how many ideas are worked on at once (kuhy, 2026-12-18: "as many ideas in parallel as were
most requested in one implement note")."""
from __future__ import annotations

import json

from coach import lanes
from coach import sessionreview as S


def review(i: str, n: int) -> dict:
    return {"id": i, "review": {"drill_changes": [{"id": f"{i}-{k}"} for k in range(n)]}}


def test_parallel_is_the_most_changes_of_one_review() -> None:
    assert lanes.parallel([]) == 1
    assert lanes.parallel([{"review": None}, {}, review("a", 0)]) == 1
    assert lanes.parallel([review("a", 6), review("b", 9), review("c", 8)]) == 9


def test_count_reads_the_reviews() -> None:
    assert lanes.count() == 1  # conftest: no reviews
    S.REVIEWS.mkdir(parents=True, exist_ok=True)
    for r in (review("1", 3), review("2", 5)):
        (S.REVIEWS / f"{r['id']}.json").write_text(json.dumps(r))
    assert lanes.count() == 5


def test_lanes_by_drill_oldest_first() -> None:
    todo = [{"id": "1-0", "drill": "peeks"}, {"id": "1-1", "drill": "xhair"}, {"id": "2-0", "drill": "peeks"}]
    assert lanes.lanes(todo) == {"peeks": ["1-0", "2-0"], "xhair": ["1-1"]}
    assert lanes.lanes([]) == {}


def test_rules_name_the_number_and_the_lanes() -> None:
    text = lanes.rules(9)
    assert "9 ideas at once" in text and "own git worktree" in text and "oldest first" in text
    assert "rebases on origin/main" in text and "same plugin or drill" in text and "9 test servers" in text
