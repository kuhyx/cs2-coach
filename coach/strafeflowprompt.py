"""Counter-strafe flow: after 2 let-gos in a row, the big text names the key to tap (review 1797611987;
plugins/StrafeFlow/StrafeFlow.Prompt.cs).

His let-gos came in clusters (7 in a row, 5 right after his best streak, 4 twice) and self pace showed
only the streak. At his own pace, after the 2nd let_go row in a row the big streak number is swapped
for the counter key of his current run ("TAP D" on an A run, "TAP A" on a D run) for his next
PROMPT_RUNS runs (each judged stop or short run is one; another let-go starts the count over); a clean
stop from a run at speed ends it early. Each stop row says "prompted" (the stop came while the key was
shown), its "tap_key" and the "prompt_big" text on screen. score() adds prompts(): the prompted stops
apart from the rest, so the coach can tell a prompted let-go from an unprompted one.
"""
from __future__ import annotations

PROMPT_AFTER = 2   # let-gos in a row that bring the key (plugin PromptAfter)
PROMPT_RUNS = 3    # runs it stays for (plugin PromptRuns)


def expected(own: list[dict]) -> list[bool]:
    """Which of his self-paced stops the plugin prompted, from the rows alone: the stop's own result,
    the short runs between rows (its "short" counter) and the let-go count decide."""
    out: list[bool] = []
    left = letgos = shorts = 0
    for r in own:
        left = max(0, left - max(0, (r.get("short") or 0) - shorts))
        shorts = r.get("short") or 0
        out.append(left > 0)
        letgos = letgos + 1 if r.get("result") == "let_go" else 0
        left = max(0, left - 1)
        if letgos >= PROMPT_AFTER:
            left = PROMPT_RUNS
        elif r.get("result") == "clean" and r.get("in_sync"):
            left = 0
    return out


def prompts(stops: list[dict]) -> dict:
    """The prompted stops of the session apart from the rest."""
    own = [r for r in stops if r.get("pace") == "self"]
    on = [r for r in own if r.get("prompted")]
    off = [r for r in own if not r.get("prompted")]
    return {"prompted": len(on), "prompted_clean": sum(bool(r.get("clean")) for r in on),
            "prompted_let_go": sum(r["result"] == "let_go" for r in on),
            "unprompted_let_go": sum(r["result"] == "let_go" for r in off)}


def test_checks(own: list[dict]) -> list[tuple[str, bool]]:
    """The self-test: its bot lets go on runs 2 and 3, so its next stop is prompted, clean and in
    sync, which ends the prompt; every stop it prompts shows the counter key of its run."""
    own = [r for r in own if "result" in r and r.get("pace") == "self"]
    on = [r for r in own if r.get("prompted")]
    return [("prompt: it came after 2 let-gos in a row and ended on a clean stop at speed",
             bool(on) and [bool(r.get("prompted")) for r in own] == expected(own)),
            ("prompt: the big text named the counter key of the run, not the streak",
             bool(on) and all(r.get("tap_key") == ("A" if r.get("dir") == "D" else "D")
                              and r.get("prompt_big") == f"TAP {r['tap_key']} #ffa500" for r in on)),
            ("prompt: no other stop showed a key", bool(own) and all(r.get("tap_key") is None and r.get("prompt_big") is None
                                                       for r in own if not r.get("prompted")))]
