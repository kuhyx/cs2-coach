"""The crosshair drill's bot e2e checks (coach.serverdrills: xhairreplay.test_checks), out of
coach.xhairreplay so each file stays under 15000 bytes. The rows' judges are in coach.xhairscore,
coach.safety (no shooting between reps, idea 1797519772-8) and coach.xhairhint and coach.xhairplace.
"""
from __future__ import annotations

from coach import safety, xhairbig, xhairburst, xhairhint, xhairafk, xhairmoving, xhairplace, xhairscope, xhairside, xhairslow, xhairvoid
from coach.xhairscore import clean, dead_ok, drawn_ok, flick_ok, kills_ok, laps_ok


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [("degrees off his head measured at first sight", any(isinstance(r.get("off_deg"), (int, float)) for r in reps)),
            ("a fight followed (hits or a kill)", any(r.get("hits") or r.get("result") == "lost" for r in reps)),
            ("crosshair height measured", any(isinstance(r.get("height_off"), (int, float)) for r in reps)),
            ("grace and first-sight time logged", any("grace" in r and "seen_t" in r for r in reps)),
            ("first sight from line-of-sight traces, not the radar", any(r.get("sight") == "trace" for r in reps)),
            ("on his head scaled with his distance (0.4 to 2.5 degrees)",
             any(isinstance(d := r.get("on_deg"), (int, float)) and 0.4 <= d <= 2.5 for r in reps)),
            ("a rep seen in its first 0.1 s is a flick, with its own grace", any("kind" in r for r in reps)
             and all(flick_ok(r) for r in reps if "kind" in r)),
            ("the clock started with his gun out (draw_s logged, under the 4 s cap)", drawn_ok(reps)),
            ("a flick from over 30 degrees off gets the longer grace (the turned spot)",
             any(r.get("kind") == "flick" and (r.get("start_off") or 0) > 30 and r.get("grace", 0) > 0.5 for r in reps)),
            ("shots and first hit logged; a kill is won only in 3 shots or fewer, the first hit on his head, or one sniper shot", kills_ok(reps)),
            ("a test lap: different spots drawn evenly, numbered, played whole (at most 3)", laps_ok([r for r in reps if xhairvoid.counted(r)])),
            ("his head out of sight 1 s after a shot (2 s with none) ends the rep", dead_ok(reps)), *safety.checks(reps),
            *xhairside.checks(reps), *xhairscope.checks(reps), *xhairslow.checks(reps), *xhairhint.checks(reps),
            *xhairburst.checks(reps), *xhairplace.checks(reps), *xhairafk.checks(reps), *xhairvoid.checks(reps),
            *xhairbig.checks(reps), *xhairmoving.checks(reps, clean)]
