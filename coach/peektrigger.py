"""The trigger clock: sight to first shot on every rep (plugins/PeekReplay/PeekReplay.Trigger.cs), [1797710777-1].

Review 1797710777: his time from sight to shot was 0.58 to 0.68 s on spot 5 (about 1000 u) and 1.03 to 1.08 s on
spot 6; on spot 5 rep 7 the bot killed him 0.44 s after sight with no shot from him. He still won most of these
because the bot was slow. Ports the crosshair drill's idea 1797509079-2.

Every rep row logs "trigger_s" (his first shot's game time less his first sight of the bot's head, sight_gt and
shot_gt, 0 at the least; null with no sight or no shot) and "trigger_max_s", max(MIN_S, the bot's first shot less
his sight), MIN_S when the bot never shot. A win is slow only if the killer shot first ([1798876652-0]; review
1798876652: "how can doing this in 0.5 seconds be SLOW?", and 14 of 18 slow wins had no shot of his): with no
"bot_first_shot_t" it always counts; with one, a win over trigger_max_s is WON_TRIG: not
counted (it clears no spot, a loss in the spot's last 3), not a loss for the hints. Wins keep their priority:
won_moving, won_exposed, then won_slow_trigger. The flash says "WON, your shot came 0.12 s after his: not counted"; every other rep's
first-shot line ends ", fired 0.62 s after sight". score() gives the median trigger_s per spot (the review's
"trigger_median_s", and a line in the drill's facts).

On a two-enemy rep whose first shot went at the other man (first_target "other", [1798832836-6],
plugins/PeekReplay/PeekReplay.AtKiller.cs) the shot timed is the first one after the sight that is nearer the killer:
"trigger_on": "killer", "killer_shot_gt" in place of shot_gt, and no early_s or first_off for the shot at the other man.
Every two-enemy rep of the self-test ("test_other") is timed so.

A slow win's one big result names the pre-aim miss when that was the cause (idea 1797866339-4; review 1797866339: "SLOW
0.59" didn't say why, and on 5 of the 9 slow Topof Mid reps the crosshair started 5.5 to 9.2° to one side): with the
bot's head YAW_DEG or more to one side of his crosshair at first sight (sight_dyaw, + the head LEFT, coach.peeksight)
"hud_result" is "LEFT 9°" or "RIGHT 6°", else "LATE 0.12", his shot less the killer's first; trigger_s and his
console keep the sight to shot seconds.

The self-test: no rep is slow (TEST_MAX_S) except one staged once every other staging was played (before the later laps, the clock is a cap), with TEST_SLOW_MAX_S
(every win of it is slow, the killer having fired or not: LATE 0.00 without); its row says "test_trigger".
"""
from __future__ import annotations

from statistics import median

from coach.peekpool import AWAY

WON_TRIG = "won_slow_trigger"
MIN_S = 0.45            # PeekReplay.Trigger.cs TriggerMinS
TEST_MAX_S = 99.0       # TestTriggerMaxS: no rep of the self-test is slow...
TEST_SLOW_MAX_S = -1.0  # TestSlowMaxS: ...but the staged one
YAW_DEG = 4.0           # SlowYawDeg: a slow win whose head came this far to one side missed on the pre-aim
TOL = 0.03              # the plugin rounds game times to 3 places and the rep's times to 2
LOGGED = ("every rep logs trigger_s (null exactly when it had no sight or no shot, else his first shot less his "
          "first sight, not under 0) and trigger_max_s")
RULE = (f"a win was {WON_TRIG} exactly when the bot shot and trigger_s passed trigger_max_s (max({MIN_S} s, its first "
        "shot less his sight); the self-test's own limit), and a slow win never counted")
STAGED = f"the staged rep was won with a slow trigger: {WON_TRIG}, not counted"

WORD = (f"a {WON_TRIG}'s one result is LEFT or RIGHT and the degrees with the head {YAW_DEG:g}° or more to that side of his "
        "crosshair at first sight, else LATE and the seconds his shot came after the bot's first")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def medians(reps: list[dict]) -> dict[str, float]:
    """label -> median trigger_s over its reps with one, not an away rep."""
    by: dict[str, list[float]] = {}
    for r in reps:
        if r.get("result") not in AWAY and _num(r.get("trigger_s")):
            by.setdefault(r.get("label") or "", []).append(r["trigger_s"])
    return {k: round(median(v), 2) for k, v in by.items()}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """trigger_median_s over the rep rows inside the drill windows (all, if none)."""
    return {"trigger_median_s": medians([r for r in rs if "result" in r and (
        wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))])}


def line(med: dict[str, float]) -> str:
    """The drill's fact for a session: its spots' median trigger, slowest first (empty: none)."""
    return ("sight to first shot, median per spot: "
            + ", ".join(f"{k} {v:.2f} s" for k, v in sorted(med.items(), key=lambda x: -x[1]))) if med else ""


def _shot(r: dict) -> object:
    return r.get("killer_shot_gt" if r.get("trigger_on") == "killer" else "shot_gt")


def _gap(r: dict) -> float | None:
    s, t = r.get("sight_gt"), _shot(r)
    return max(0.0, t - s) if _num(s) and _num(t) else None


def _logged(r: dict) -> bool:
    if "trigger_s" not in r or not _num(r.get("trigger_max_s")):
        return False
    if (r.get("first_target") == "other" or r.get("test_other") is True) and r.get("trigger_on") != "killer":
        return False
    gap, t = _gap(r), r["trigger_s"]
    return t is None if gap is None else _num(t) and 0 <= t and abs(t - gap) <= TOL


def _limit(r: dict) -> bool:
    """trigger_max_s is the rule's: the self-test's, or max(MIN_S, bot shot less sight) from the row's own times."""
    m = r["trigger_max_s"]
    if "test_trigger" in r:
        return m == (TEST_SLOW_MAX_S if r["test_trigger"] else TEST_MAX_S)
    bot, rep, sight = r.get("bot_first_shot_t"), r.get("rep_gt"), r.get("sight_gt")
    want = max(MIN_S, bot + rep - sight) if _num(bot) and _num(rep) and _num(sight) else MIN_S
    return abs(m - want) <= TOL


def slow(r: dict) -> bool:
    t = r.get("trigger_s")
    fired = "test_trigger" in r or _num(r.get("bot_first_shot_t"))
    return fired and _num(t) and t > r["trigger_max_s"]


def late(r: dict) -> float:
    """His shot less the killer's first, seconds (0 at the least, and with either missing)."""
    shot, bot, rep = _shot(r), r.get("bot_first_shot_t"), r.get("rep_gt")
    return max(0.0, shot - rep - bot) if _num(shot) and _num(bot) and _num(rep) else 0.0


def _word(r: dict) -> bool:
    """A slow win's hud_result: the side and whole degrees of a pre-aim miss, else LATE and the seconds."""
    word, _, num = str(r.get("hud_result")).partition(" ")
    y = r.get("sight_dyaw")
    if not _num(y) or abs(y) < YAW_DEG:
        return word == "LATE" and num.replace(".", "", 1).isdigit() and abs(float(num) - late(r)) <= TOL
    return word == ("LEFT" if y > 0 else "RIGHT") and num[:-1].isdigit() and num[-1] == "°" and abs(int(num[:-1]) - abs(y)) <= 0.5


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    won = [r for r in reps if r.get("result") in ("won", WON_TRIG) and _logged(r)]
    return [(LOGGED, bool(reps) and all(map(_logged, reps))),
            (RULE, bool(won) and all((r["result"] == WON_TRIG) is bool(slow(r)) and _limit(r) for r in won)
             and all(r.get("counted") is False for r in reps if r.get("result") == WON_TRIG)),
            (STAGED, any(r.get("test_trigger") is True and r.get("result") == WON_TRIG and r.get("counted") is False
                         for r in reps))]


def words(reps: list[dict]) -> list[tuple[str, bool]]:
    """Every slow win's one result (run by coach.peekrecent, beside the HUD's one sentence)."""
    return [(WORD, bool(reps) and all(_word(r) for r in reps if r.get("result") == WON_TRIG))]
