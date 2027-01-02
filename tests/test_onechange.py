"""coach.onechange: a review changes one thing at most (kuhy, 2027-01-02)."""
from __future__ import annotations

from coach import onechange, reviewplan, roundreview, sessionreview
from coach.paths import ROOT


def test_one_change_at_most() -> None:
    assert onechange.one([{"title": "a"}, {"title": "b"}]) == [{"title": "a"}]
    assert onechange.one([]) == []


def test_every_review_is_told_and_cut() -> None:
    assert onechange.RULE in sessionreview.prompt({})
    for m in (sessionreview, roundreview, reviewplan):
        src = (ROOT / "coach" / f"{m.__name__.split('.')[-1]}.py").read_text()
        assert "onechange.RULE" in src
        assert "onechange.one(" in src
