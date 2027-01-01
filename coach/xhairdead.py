"""Crosshair prefire: a click made while dead is no first shot (idea 1798657390-3; Deathmatch has had
it since 1797840367-3, coach.dmdead).

The course respawns him about 0.3 s after a death (his video of review 1798657390: median 0.27 s over 64
deaths), and he keeps clicking through it. The GSI posts of a session are gone once it ends, so judge()
reads them while it runs (coach.practice.evidence): the dead spans (coach.dmdead: his own post with health
0, or the view on his killer, until his health is back) go into evidence "dead_t", the first shots dropped
into "dead_clicks". of() gives the session review the same spans, so its first_shots and its stills leave
those clicks out. A session recorded before this has no "dead_t" and reads as it did.

The death post comes late: 0.15 s after the server log's death line (deaths_t less the line's whole second:
0.14 to 1.17 s over 70 deaths), and at 8:22 of that video a click 0.04 s before the post was on a dead
screen. So a click in the last LEAD_S before a death post starts the span too, unless his magazine or a
kill shows that it fired (coach.dmlate.judge).
"""
from __future__ import annotations

from pathlib import Path

from coach import dmdead, dmlate, inputs

LEAD_S = 0.15  # the death post's lag behind the death (see above)


def spans(a: dict, samples: list[dict], clicks: list[tuple[float, str, str]], kills_t: list[float]) -> list[tuple[float, float]]:
    """coach.dmdead's spans, each from the earliest click of the LEAD_S before it that did not fire."""
    posts = sorted(samples, key=lambda s: s["t"])
    downs = [t for t, kind, code in clicks if kind == "b+" and code == "1"]
    return [(min([lo] + [u for u in downs if lo - LEAD_S <= u < lo and dmlate.judge(u, lo, posts, kills_t) != "fired"]), hi)
            for lo, hi in dmdead.spans(a, posts)]


def judge(a: dict, samples: list[dict], logs: list[Path], clicks: list[tuple[float, str, str]],
          wins: list[tuple[float, float]], kills_t: list[float]) -> dict:
    """The xhair session's evidence "dead_t" and "dead_clicks"; {} for another drill."""
    if a.get("drill") != "xhair":
        return {}
    dead = spans(a, samples, clicks, kills_t)
    first = inputs.analyze_log_window(logs, wins, dead=dead) or {}
    return {"dead_t": [[round(lo, 3), round(hi, 3)] for lo, hi in dead], "dead_clicks": first.get("dead_clicks", 0)}


def of(rec: dict) -> list[tuple[float, float]] | None:
    """A recorded xhair session's dead spans; None for another drill or a session that kept none."""
    got = (rec.get("evidence") or {}).get("dead_t") if rec.get("drill") == "xhair" else None
    return [(float(lo), float(hi)) for lo, hi in got] if isinstance(got, list) else None
