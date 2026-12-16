"""Moments in a session video Claude points at (kuhy, 2026-12-16: "claude should timestamp
specific moments and even draw red squares, arrows, circles and points to what i should pay
attention to").

A review's "moments" (coach.sessionreview asks for them; the app draws them over the video):

    [{"t": seconds into the video, "title": str, "text": str,
      "shapes": [{"kind": "rect", "x", "y", "w", "h", "label"},     top left corner, size
                 {"kind": "circle", "x", "y", "r", "label"},        centre, radius
                 {"kind": "arrow", "x", "y", "x2", "y2", "label"},  tail -> head
                 {"kind": "point", "x", "y", "label"}]}]

Every coordinate is a fraction of the frame (0..1; x of its width, y of its height, r of
its width), so they fit the video at any size. clean() keeps only well-formed ones.
"""
from __future__ import annotations

MAX_MOMENTS = 40
MAX_SHAPES = 8
KEYS = {"rect": ("x", "y", "w", "h"), "circle": ("x", "y", "r"), "arrow": ("x", "y", "x2", "y2"),
        "point": ("x", "y")}
SHAPE = ('"moments": [{"t": seconds into the video (use the frames\' t), "title": str, "text": str, '
         '"shapes": [{"kind": "rect"|"circle"|"arrow"|"point", "x": 0..1, "y": 0..1, '
         '"w", "h" (rect, from its top left), "r" (circle), "x2", "y2" (arrow head), "label": str}]}]')
ASK = ("Also mark MOMENTS in his screen video: each frame has its time t (seconds into the "
       "video). For what he should look at, give the moment's t, a short title, what to see, and "
       "shapes drawn on the frame (coordinates are fractions of the frame: 0,0 top left, 1,1 "
       "bottom right): a rect or circle around it, an arrow to it, a point on it.")


def _num(v: object) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def shape(s: object) -> dict | None:
    """One shape with its coordinates clamped to the frame; None if malformed."""
    if not isinstance(s, dict) or s.get("kind") not in KEYS:
        return None
    out: dict = {"kind": s["kind"]}
    for k in KEYS[s["kind"]]:
        v = _num(s.get(k))
        if v is None:
            return None
        out[k] = round(min(1.0, max(0.0, v)), 4)
    out["label"] = str(s.get("label") or "")[:80]
    return out


def clean(raw: object, dur: float | None = None) -> list[dict]:
    """The well-formed moments, in time order, inside the video's length when known."""
    out = []
    for m in raw if isinstance(raw, list) else []:
        t = _num(m.get("t")) if isinstance(m, dict) else None
        if t is None or t < 0 or (dur is not None and t > dur):
            continue
        raw_shapes = m.get("shapes") if isinstance(m.get("shapes"), list) else []
        shapes = [x for x in (shape(s) for s in raw_shapes[:MAX_SHAPES]) if x]
        out.append({"t": round(t, 2), "title": str(m.get("title") or "")[:120],
                    "text": str(m.get("text") or "")[:1000], "shapes": shapes})
    return sorted(out, key=lambda m: m["t"])[:MAX_MOMENTS]
