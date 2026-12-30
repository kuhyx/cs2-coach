"""Counter-strafe flow: one big sentence on the HUD (review 1797861550; plugins/StrafeFlow/StrafeFlow.Big.cs).

kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the
font size should be MUCH BIGGER". Self pace showed the big streak and a center-text result line under it.
The plugin now runs DrillCore's BigHud + OneSentence: one sentence in big text, the result in its color,
at his own pace one word and one number ("STREAK 3" after a clean stop, "LATE 62", "SLOW 210", "LET GO
240"), then the gap target's mark (coach.strafeflowtarget). Each stop row says "hud_lines" (the most
lines the HUD showed since the last stop) and "hud_color" (the result's color); its "said" is the sentence.
A self-test stop row also has "hud_lead", [speed, u]: how far ahead of its resting place the text stood on
the fastest tick since the last stop, which must be 0.030 s of that speed (idea 1798649965-4: it stays
centred while he runs; plugins/DrillCore/ScreenText.cs).
"""
from __future__ import annotations

from coach.strafeflowgap import GREEN_MS, YELLOW_MS
from coach.strafeflowself import self_paced

FIELDS = ("hud_lines", "hud_color", "hud_lead")  # the self-test's row fields for it (and "said", strafeflowtarget)
LIME, YELLOW, RED = "#00ff00", "#ffff00", "#ff0000"
LET_GO_MS = 240  # the cue pace's yellow up to this (plugin LetGoMs)
LEAD_S, LEAD_OFF_U, RUN_SPEED = 0.030, 0.1, 150  # ScreenText's lead, the check's slack, a run (u/s)


def words(r: dict) -> str:
    """A self stop's sentence before the target's mark, as the plugin says it (StrafeFlow.Gap.cs Words)."""
    res = r.get("result") or ""
    n = {"clean": r.get("streak"), "slow": r.get("stop_ms"), "late": r.get("stop_ms"),
         "let_go": r.get("release_ms")}.get(res, r.get("gap_ms"))
    word = {"clean": "STREAK", "late_tap": "LATE", "late": "NO STOP"}.get(res, res.replace("_", " ").upper())
    return word if n is None else f"{word} {n}"


def color(r: dict) -> str:
    """The result's color: at his own pace its gap's, in cue pace its stop's (the old sign's)."""
    if self_paced(r):
        g = r.get("gap_ms")
        return RED if g is None or g > YELLOW_MS else LIME if g <= GREEN_MS else YELLOW
    ms = None if r.get("result") == "let_go" else r.get("decel_ms") if r.get("decel_ms") is not None else r.get("stop_ms")
    return LIME if r.get("result") == "clean" else RED if ms is None or ms > LET_GO_MS else YELLOW


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's stops: one line on the HUD at most, each result in its color, the self ones
    one word and one number."""
    stops = [r for r in rs if "result" in r and "stop" in r]  # judged stops (no_move, wrong_weapon: no "stop")
    own = [r for r in stops if self_paced(r)]
    led = [r["hud_lead"] for r in stops if r.get("hud_lead")]
    return [("one sentence: the HUD never held more than one line", bool(stops) and all(r.get("hud_lines") in (0, 1) for r in stops)
             and any(r.get("hud_lines") == 1 for r in stops)),
            ("one sentence: each result in its color", bool(stops) and all(r.get("hud_color") == color(r) for r in stops)),
            ("one sentence: each self stop said one word and one number",
             bool(own) and all((r.get("said") or "").split(" ✓")[0].split(" ✗")[0] == words(r) for r in own)),
            ("one sentence: the text stays ahead of a running eye by 0.030 s of its velocity",
             any(s >= RUN_SPEED for s, _ in led) and all(abs(u - LEAD_S * s) <= LEAD_OFF_U for s, u in led))]
