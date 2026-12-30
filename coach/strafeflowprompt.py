"""Counter-strafe flow: after 2 let-gos in a row, the big text names the key to tap (review 1797611987;
plugins/StrafeFlow/StrafeFlow.Prompt.cs).

His let-gos came in clusters (7 in a row, 5 right after his best streak, 4 twice) and self pace showed
only the streak. At his own pace, after the 2nd let_go row in a row the big streak number is swapped
for the counter key of the run ("TAP D" on an A run, "TAP A" on a D run) for his next
PROMPT_RUNS runs (each judged stop or short run is one; another let-go starts the count over); a clean
stop from a run at speed ends it early. Each stop row says "prompted" (the stop came while the key was
shown), its "tap_key" and the "prompt_big" text on screen. score() adds prompts(): the prompted stops
apart from the rest, so the coach can tell a prompted let-go from an unprompted one.

Review 1797772732: 38 of his 40 stops were late taps and none a let-go, so the key never came on.
After LATE_AFTER late_tap rows in a row the big text prompts the roll instead: "D DOWN, THEN LIFT A"
on an A run, "A DOWN, THEN LIFT D" on a D run, for PROMPT_RUNS runs the same way; a stop whose gap_ms
is a roll (coach.strafeflowself.rolled, at most ROLL_MS) ends it early. A prompted row's
"prompt_kind" says which prompt it was ("let_go" or "late"), and prompts() adds the median gap of
the prompted and of the unprompted stops, and their late taps.

Review 1798649965: in the pause the prompt followed the key he had just tapped, so it named the other
side's keys before every run on the same side (12 of 12 prompted pauses). Now it stays about the coming
side (the lead's, else the last judged run's) until a new run is under way, and each row logs the pause's
text as "prompt_rest".
"""
from __future__ import annotations

from coach.strafeflowself import rolled
from coach.xhairscore import median

PROMPT_AFTER = 2   # let-gos in a row that bring the key (plugin PromptAfter)
LATE_AFTER = 3     # late taps in a row that bring the roll (plugin LateAfter)
PROMPT_RUNS = 3    # runs it stays for (plugin PromptRuns)
FIELDS = ("prompted", "prompt_kind", "tap_key", "prompt_big", "prompt_rest")  # the self-test's row fields for it


def expected(own: list[dict]) -> list[str | None]:
    """Which prompt the plugin showed at each of his self-paced stops (None: none), from the rows
    alone: the stop's own result and gap, the short runs between rows (its "short" counter) and the
    let-go and late-tap counts decide."""
    out: list[str | None] = []
    left = letgos = lates = shorts = 0
    kind = ""
    for r in own:
        left = max(0, left - max(0, (r.get("short") or 0) - shorts))
        shorts = r.get("short") or 0
        out.append(kind if left > 0 else None)
        letgos = letgos + 1 if r.get("result") == "let_go" else 0
        lates = lates + 1 if r.get("result") == "late_tap" else 0
        left = max(0, left - 1)
        if letgos >= PROMPT_AFTER:
            left, kind = PROMPT_RUNS, "let_go"
        elif lates >= LATE_AFTER:
            left, kind = PROMPT_RUNS, "late"
        elif rolled(r.get("gap_ms")) if kind == "late" else r.get("result") == "clean" and r.get("in_sync"):
            left = 0
    return out


def big(r: dict) -> str:
    """The prompt a prompted row should have shown, with its color (orange)."""
    key, held = r["tap_key"], "A" if r["tap_key"] == "D" else "D"
    return (f"{key} DOWN, THEN LIFT {held}" if r.get("prompt_kind") == "late" else f"TAP {key}") + " #ffa500"


def coming(prev: dict | None, r: dict) -> str | None:
    """The side ("A" or "D") the pause before stop r was about; prev: the stop before it. A row's
    "lead" says the lead was on in its pause, and then its own run is the lead side."""
    return r.get("dir") if r.get("lead") else (prev or {}).get("dir")


def rest(prev: dict | None, r: dict) -> str | None:
    """The prompt the pause before stop r should have shown (None: none)."""
    side = coming(prev, r)
    return big({**r, "tap_key": "A" if side == "D" else "D"}) if r.get("prompted") and side else None


def gaps(rs: list[dict]) -> int | None:
    """The median gap_ms of these stops' taps (None: no tap)."""
    g = [r["gap_ms"] for r in rs if isinstance(r.get("gap_ms"), int)]
    return round(median(g)) if g else None


def prompts(stops: list[dict]) -> dict:
    """The prompted stops of the session apart from the rest."""
    own = [r for r in stops if r.get("pace") == "self"]
    on = [r for r in own if r.get("prompted")]
    off = [r for r in own if not r.get("prompted")]
    return {"prompted": len(on), "prompted_clean": sum(bool(r.get("clean")) for r in on),
            "prompted_let_go": sum(r["result"] == "let_go" for r in on),
            "unprompted_let_go": sum(r["result"] == "let_go" for r in off),
            "prompted_late_tap": sum(r["result"] == "late_tap" for r in on),
            "unprompted_late_tap": sum(r["result"] == "late_tap" for r in off),
            "prompted_gap_ms": gaps(on), "unprompted_gap_ms": gaps(off)}


def test_checks(own: list[dict]) -> list[tuple[str, bool]]:
    """The self-test: its bot lets go on runs 2 and 3, so its next stop is prompted, clean and in
    sync, which ends the prompt; later it taps late 3 runs in a row, so its next stop is prompted to
    roll, and that stop's roll ends it; every stop it prompts shows the counter key of its run."""
    own = [r for r in own if "result" in r and r.get("pace") == "self"]
    on = [r for r in own if r.get("prompted")]
    kinds = {r.get("prompt_kind") for r in on}
    right = [(bool(r.get("prompted")), r.get("prompt_kind")) for r in own] == [(k is not None, k) for k in expected(own)]
    return [("prompt: it came after 2 let-gos in a row and ended on a clean stop at speed", "let_go" in kinds and right),
            ("prompt: 3 late taps in a row brought the roll, and a rolled stop ended it", "late" in kinds and right),
            ("prompt: the big text named the counter key of the run, not the streak",
             bool(on) and all(r.get("tap_key") == ("A" if r.get("dir") == "D" else "D")
                              and r.get("prompt_big") == big(r) for r in on)),
            ("prompt: in the pause it kept the keys of the last judged run's side (the lead's)",
             "late" in kinds and all(r.get("prompt_rest") == rest(p, r) for p, r in zip([None, *own], own))),
            ("prompt: no other stop showed a key", bool(own) and all(r.get("tap_key") is None and r.get("prompt_big") is None
                                                       and r.get("prompt_kind") is None
                                                       for r in own if not r.get("prompted")))]
