"""coach.moments: Claude's marked moments in a session video, cleaned for the app."""
from __future__ import annotations

from coach import moments as M


def test_shape_kinds_and_clamping() -> None:
    assert M.shape({"kind": "rect", "x": -1, "y": 0.5, "w": 2, "h": 0.25, "label": "x" * 99}) == \
        {"kind": "rect", "x": 0.0, "y": 0.5, "w": 1.0, "h": 0.25, "label": "x" * 80}
    assert M.shape({"kind": "arrow", "x": 0, "y": 0, "x2": 1, "y2": 1}) == \
        {"kind": "arrow", "x": 0.0, "y": 0.0, "x2": 1.0, "y2": 1.0, "label": ""}
    assert M.shape({"kind": "circle", "x": 0.5, "y": 0.5, "r": 0.1})["r"] == 0.1
    assert M.shape({"kind": "point", "x": 0.5, "y": 0.123456})["y"] == 0.1235
    for bad in ({"kind": "point", "x": 0.5}, {"kind": "point", "x": True, "y": 0}, {"kind": "star"}, "rect",
                {"kind": "circle", "x": 0, "y": 0, "r": "big"}):
        assert M.shape(bad) is None


def test_clean_keeps_good_moments_in_order() -> None:
    raw = [{"t": 90, "title": "b", "text": "t", "shapes": [{"kind": "point", "x": 0.1, "y": 0.2}, {"kind": "?"}]},
           {"t": 10, "title": "a", "shapes": {"kind": "point"}}, {"t": -1}, {"t": "5"}, "junk",
           {"t": 1000, "title": "after the end"}]
    out = M.clean(raw, 600.0)
    assert [m["title"] for m in out] == ["a", "b"]
    assert out[0] == {"t": 10.0, "title": "a", "text": "", "shapes": []}
    assert out[1]["shapes"] == [{"kind": "point", "x": 0.1, "y": 0.2, "label": ""}]
    assert len(M.clean(raw)) == 3  # no length known: the late one stays
    assert M.clean(None) == [] and M.clean({"t": 1}) == []
    assert len(M.clean([{"t": i} for i in range(99)])) == M.MAX_MOMENTS
