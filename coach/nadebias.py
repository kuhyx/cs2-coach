"""His aim bias over his last blind misses in the lineups drill (review 1797596074: all 3 blind
misses that day were low, 3.7°, 44.3° and 27.0°, and left, 6.3°, 9.8° and 2.1°, and the why's
"44.3° up" read like where he aimed).

The plugin (NadeDrill Bias.cs) logs on every missed row "dpitch" and "dyaw": his angles at the
release less the lineup's, in the game's angles (pitch + is down, yaw + is left), so dpitch > 0
he aimed LOW (the fix: aim higher), dyaw > 0 he aimed LEFT (aim more right); null on a landed or
stuck row. Its why says the fix, "aim 44° HIGHER, 10° more RIGHT". It keeps his last LAST blind
misses (view blind, not shown, not target_suspect, not a sibling's lineup) and, once MIN or more
of them and SHARE share a direction, a blind throw's HUD says so in place of the technique line,
"your blind misses: 3/3 LOW (avg 25°): check the height anchor" (the row's "bias": the line its
throw showed). score() is the same over a session's rows (coach.nadedrill.score's "aim_bias").

STAGED are the self-test's earlier blind misses (coach.nadetest's taught.jsonl, which the plugin's
test session reads as its past rows): 3 low ones, so its first blind throw shows "3/3 LOW".
"""
from __future__ import annotations

LAST, MIN, SHARE, DEG = 10, 3, 0.7, 0.5   # the plugin's Bias.Last, Min, Share, Deg
AXES = (("dpitch", "LOW", "HIGH", "height"), ("dyaw", "LEFT", "RIGHT", "side"))
STAGED_DPITCH = (3.7, 44.3, 27.0)   # review 1797596074's three
TEST_OFF = 20.0   # the plugin's TestOffDeg: the bot's off throws go this far left (dyaw +)


def misses(rows: list[dict]) -> list[dict]:
    """His last LAST blind misses with their error, oldest first."""
    ms = [r for r in rows if isinstance(r, dict) and r.get("view") == "blind" and r.get("landed") is False
          and not r.get("shown") and not r.get("suspect") and not r.get("wrong_lineup")
          and all(isinstance(r.get(k), (int, float)) for k in ("dpitch", "dyaw"))]
    return ms[-LAST:]


def line(ms: list[dict]) -> str | None:
    """The plugin's Bias.Line: the HUD's line over `ms` (misses()), None without a shared direction."""
    n, best, top = len(ms), None, -1.0
    if n < MIN:
        return None
    for k, plus, minus, anchor in AXES:
        mean = sum(r[k] for r in ms) / n
        p, q = sum(r[k] > DEG for r in ms), sum(r[k] < -DEG for r in ms)
        if max(p, q) < SHARE * n or abs(mean) <= top:
            continue
        best, top = f"{max(p, q)}/{n} {plus if p >= q else minus} (avg {abs(mean):.0f}°): check the {anchor} anchor", abs(mean)
    return "your blind misses: " + best if best else None


def score(rows: list[dict]) -> dict:
    """"aim_bias" over the session's last blind misses: their signed means, how many went each way
    and the HUD's line; None without one."""
    ms = misses(rows)
    if not ms:
        return {"aim_bias": None}
    mean = {k: round(sum(r[k] for r in ms) / len(ms), 1) for k, *_ in AXES}
    ways = {w: sum(s * r[k] > DEG for r in ms) for k, plus, minus, _ in AXES for w, s in ((plus.lower(), 1), (minus.lower(), -1))}
    return {"aim_bias": {"n": len(ms), **mean, **ways, "line": line(ms),
                         "sign": "dpitch > 0 aimed low (aim higher), dyaw > 0 aimed left (aim more right)"}}


def staged() -> list[dict]:
    """The self-test's earlier blind misses (see the module), on another map."""
    return [{"map": "de_other", "session": "e2e-earlier", "label": f"bias {i}", "view": "blind", "landed": False,
             "dpitch": d, "dyaw": 0.0} for i, d in enumerate(STAGED_DPITCH)]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed")."""
    thrown = [r for r in rows if r.get("how") != "stuck"]
    missed = [r for r in thrown if not r["landed"]]
    err = [r for r in missed if all(isinstance(r.get(k), (int, float)) for k in ("dpitch", "dyaw"))]
    first = line([{"dpitch": d, "dyaw": 0.0} for d in STAGED_DPITCH])
    return [("every missed throw logged its signed error (dpitch, dyaw), a landed or stuck one none",
             bool(missed) and err == missed
             and all(r.get("dpitch") is None and r.get("dyaw") is None for r in rows if r["landed"] or r.get("how") == "stuck")),
            (f"a throw {TEST_OFF:.0f}° off to the left: dyaw {TEST_OFF:.0f}, its why the fix \"{TEST_OFF:.0f}° more RIGHT\"",
             any(abs(r["dyaw"] - TEST_OFF) <= 0.1 and abs(r["dpitch"]) <= 0.1 and f"aim {TEST_OFF:.0f}° more RIGHT" in str(r.get("why"))
                 for r in err)),
            (f"the earlier blind misses' bias on a blind throw's HUD: \"{first}\", none off a blind throw",
             any(r.get("bias") == first for r in rows if r.get("view") == "blind")
             and all(r.get("bias") is None for r in rows if r.get("view") != "blind" or r.get("shown")))]
