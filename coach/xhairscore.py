"""The xhair drill's score from the XhairReplay plugin's rep rows (coach.xhairreplay has the rows'
shape and the session file).

A run is RUN_LEN reps in a row (the session's run_len, in each row), and it is clean when every
rep was won, every hit was on the head and the height and angle were kept. The gate counts test
laps, not those runs (idea 1797519772-5: the weighted rotation put a weak spot in almost every
block, 0 of 32 clean): after TEST_AFTER_S of training the plugin plays up to TEST_LAPS laps of
run_len different spots drawn evenly (rows "test", "test_rep", "test_len"); a lap is clean when
it played all its test_len reps and each was clean. The gate
(kuhy's picks 1797509004-4, 1797509079-4, 2026-12-17: one clean run in 15 min was too easy while
four spots sat at about 20 %): `gate_runs` counts the clean test laps only when every spot played won
at least half of its last 6 reps and the median degrees off at first sight is at most 3 over at
least 20 measured reps; else 0. A rep in view from its start ("start_visible") measures the
match's view, not his: it stays out of the median. A rep seen in its first 0.1 s (kind "flick",
idea 1797519772-2) tests a flick, not placement: it stays out of the spots' last 6 too, and a spot
with only flick reps is not held to SPOT_PCT ("last_pct" None). An angle spot with a decoy is
held to both its ways in too (coach.xhairside.spot_sides, idea 1797710123230-0): its "sides" must say
"ok", each side at SIDE_PCT % or better over its last SIDE_LAST reps.

A spray kill is no win (idea 1797519772-4: spot 1's three wins took 17, 5 and 16 shots): a kill
counts as won only in SPRAY_SHOTS shots or fewer with the first hit on his head. The plugin logs
any other kill as "won_spray", "won" false; won() judges older rows the same way by their
"shots" and head_hits (no head hit at all: the first was not), for the score and the spots'
recent lists (coach.xhairreplay.weigh). A kill in one AWP or Scout shot is won wherever it hit
(idea 1797771641-0: all 14 AWP kills of review 1797771641 were one body shot, each "won_spray",
spot 5 went 0 for 14): one_shot(); won() rescores the older "won_spray" rows of one sniper shot.

A dead rep ends early (idea 1797519772-6: Mirage spot 6 ran 9 time-outs of 7.45 s, mostly shots
at a box): once seen, his head out of sight HIDDEN_SHOT_S after his first shot (timed from the
later of the last sight and that shot) ends it "timeout_missed", HIDDEN_NOSHOT_S with no shot
"timeout_noshot"; the 6 s cap past contact stays for the rest. Rows log that dead clock at the
rep's end as "hidden_s" (null: never seen).
"""
from __future__ import annotations

from coach import xhairmoving
from coach.xhairscope import SNIPERS
from coach.xhairside import sides, spot_sides
from coach.xhairvoid import VOID, counted

RUN_LEN = 5           # reps per run
HEIGHT_TOL = 12.0     # units above or below the head his crosshair may sit when judged
SIDE_TOL = 15.0       # degrees to the side: further, the height does not count
MIN_REPS = 5          # reps with a measure before a median counts (unless the session ended)
SPOT_LAST = 6         # every spot: at least SPOT_PCT % won over its last 6 reps
SPOT_PCT = 50.0
GATE_DEG = 3.0        # median degrees off at most this ...
GATE_SEEN = 20        # ... over at least this many measured reps
SPRAY_SHOTS = 3       # a kill in more shots than this is a spray, no win
TEST_AFTER_S = 660    # active seconds of weighted training before the test laps
TEST_LAPS = 3         # test laps a session at most
HIDDEN_SHOT_S = 1.0   # seen, then his head out of sight this long after a shot: "timeout_missed"
HIDDEN_NOSHOT_S = 2.0  # ... this long with no shot: "timeout_noshot"


def median(vals: list[float]) -> float | None:
    vals = sorted(vals)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else round((vals[mid - 1] + vals[mid]) / 2, 1)


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def height_kept(r: dict) -> bool:
    """Height within HEIGHT_TOL and his view within SIDE_TOL sideways when judged (or not
    judged: older rows, never seen)."""
    if r.get("result") in ("height", "angle"):
        return False
    h, side = r.get("height_off"), r.get("side_off")
    lo, hi = r.get("tol_lo"), r.get("tol_hi")  # the band the plugin judged by (wider at range, lower for a sniper)
    lo, hi = (lo, hi) if _num(lo) and _num(hi) else (-HEIGHT_TOL, HEIGHT_TOL)
    return not _num(h) or (lo <= h <= hi and not (_num(side) and abs(side) > SIDE_TOL))


def one_shot(r: dict) -> bool:
    """A kill in one AWP or Scout shot: a body shot kills, so it is a win and clean, head or not."""
    return r.get("weapon") in SNIPERS and r.get("shots") == 1


def spray(r: dict) -> bool:
    """A kill in more than SPRAY_SHOTS shots or with its first hit off the head: no win (one_shot: never)."""
    if one_shot(r):
        return False
    if r.get("result") != "won":
        return r.get("result") == "won_spray"
    first = r.get("first_head", not (r.get("hits", 0) > 0 and r.get("head_hits") == 0))
    return (_num(r.get("shots")) and r["shots"] > SPRAY_SHOTS) or first is not True


def won(r: dict) -> bool:
    """A rep he won: a kill, and no spray (an older "won_spray" row of one sniper shot too)."""
    return (bool(r.get("won")) or (r.get("result") == "won_spray" and one_shot(r))) and not spray(r)


def kills_ok(reps: list[dict]) -> bool:
    """The self-test's check: every rep logs its shots and whether its first hit was on the head
    (None exactly when he never hit), and a kill is "won" exactly when it took SPRAY_SHOTS shots
    or fewer with the first hit on his head, or one sniper shot (else "won_spray", won false). A bot run may have no
    kill at all, so the rule holds for every kill there is."""
    rs = [r for r in reps if "result" in r]
    return bool(rs) and all("first_head" in r and _num(r.get("shots")) and (r["first_head"] is None) == (not r.get("hits"))
                            and bool(r.get("won")) == (r["result"] == "won")
                            and (r["result"] not in ("won", "won_spray")
                                 or (r["result"] == "won") == (one_shot(r) or (r["shots"] <= SPRAY_SHOTS and r["first_head"] is True)))
                            for r in rs)


def drawn_ok(reps: list[dict]) -> bool:
    """The self-test's check: every rep logged its draw, each one ended by the gun coming out, not
    the cap (4 s)."""
    ds = [r.get("draw_s") for r in reps if "result" in r]
    return bool(ds) and all(_num(d) and d < 4 for d in ds)


def dead_ok(reps: list[dict]) -> bool:
    """The self-test's check: a rep he saw logs its dead clock "hidden_s" (one never seen: none),
    and no rep went on with his head out of sight past HIDDEN_SHOT_S after a shot, HIDDEN_NOSHOT_S
    with none (a tick's slack). A bot run may lose sight of the head never, so it demands no
    early end, only a seen rep."""
    rs = [r for r in reps if "result" in r]
    return any(_num(r.get("seen_t")) for r in rs) and all(map(_dead_row_ok, rs))


def _dead_row_ok(r: dict) -> bool:
    h = r.get("hidden_s", "")
    if not _num(r.get("seen_t")):
        return h is None
    return _num(h) and 0 <= h <= (HIDDEN_SHOT_S if r.get("shots") else HIDDEN_NOSHOT_S) + 0.1


def clean(r: dict) -> bool:
    """A rep he won with every hit on the head (one_shot: anywhere) and the height and angle kept."""
    return won(r) and r.get("hits", 0) > 0 and (r.get("head_hits") == r.get("hits") or one_shot(r)) and height_kept(r)


def laps(reps: list[dict]) -> list[list[dict]]:
    """The test laps' rows, lap by lap (by session and lap number), in order."""
    by: dict[tuple, list[dict]] = {}
    for r in reps:
        if _num(r.get("test")):
            by.setdefault((r.get("session"), r["test"]), []).append(r)
    return list(by.values())


def lap_clean(lap: list[dict]) -> bool:
    """Every one of the lap's test_len reps played, each clean."""
    return len(lap) == lap[0].get("test_len") and all(map(clean, lap))


def laps_ok(reps: list[dict]) -> bool:
    """The self-test's check: a test lap was played, and every lap is at most TEST_LAPS, its spots
    all different, its reps numbered 1..test_len in order, a full lap played (the self-test's
    session ends after a lap, not inside one)."""
    ls = laps(reps)
    return bool(ls) and all(
        len({r.get("spot") for r in lap}) == len(lap) == lap[0].get("test_len")
        and [r.get("test_rep") for r in lap] == list(range(1, len(lap) + 1)) and 1 <= lap[0]["test"] <= TEST_LAPS
        for lap in ls)


def _mean(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 1) if vals else None


def spots(reps: list[dict]) -> dict[str, dict]:
    """Per spot: reps, wins, % won over its last 6 placement reps (None: flicks only), bias (mean height_off, + too high), the
    median trigger time (on his head to the shot), each way in's recent win rate ("sides", None: no decoy),
    the last 6 reps moving on his head ("moving_on", coach.xhairmoving)."""
    by: dict[str, list[dict]] = {}
    for r in reps:
        by.setdefault(str(r.get("spot")), []).append(r)
    out = {}
    for k, rs in by.items():
        last = [r for r in rs if r.get("kind") != "flick"][-SPOT_LAST:]
        out[k] = {"label": rs[-1].get("label"), "reps": len(rs), "won": sum(map(won, rs)),
                  "last_pct": round(100 * sum(map(won, last)) / len(last), 1) if last else None,
                  "bias": _mean([r["height_off"] for r in rs if _num(r.get("height_off"))]),
                  "trigger_s": median([r["trigger_s"] for r in rs if _num(r.get("trigger_s"))]),
                  "stopped_ms": median([r["stopped_ms"] for r in rs if _num(r.get("stopped_ms"))]), "sides": spot_sides(rs),
                  "moving_on": xhairmoving.rate(rs[-SPOT_LAST:], clean)}  # idea 1797771641-1
    return out


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0,
          run_len: int = RUN_LEN) -> dict:
    """Clean runs, the gate's runs, median degrees off at first sight, the match baseline for the
    same reps, the spots and why reps failed."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if counted(r) and inside(r)]  # a void rep counts nowhere (coach.xhairvoid)
    void = sum(r.get("result") == VOID and inside(r) for r in rs)
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    run_len = next((r["run_len"] for r in reversed(reps) if _num(r.get("run_len"))), run_len)
    runs = [reps[i:i + run_len] for i in range(0, len(reps) - run_len + 1, run_len)]
    seen = [r for r in reps if _num(r.get("off_deg")) and not r.get("start_visible")]
    deg = median([r["off_deg"] for r in seen])
    hits = sum(r.get("hits", 0) for r in reps)
    head = sum(r.get("head_hits", 0) for r in reps)
    wins = sum(map(won, reps))
    judged = [r for r in reps if _num(r.get("height_off")) or r.get("result") in ("height", "angle")]
    clean_runs = sum(all(clean(r) for r in run) for run in runs) if reps else None
    tests = laps(reps)
    clean_laps = sum(map(lap_clean, tests))
    per = spots(reps)
    spots_ok = bool(per) and all((s["last_pct"] is None or s["last_pct"] >= SPOT_PCT)
                                 and (s["sides"] is None or s["sides"]["ok"]) for s in per.values())
    deg_ok = deg is not None and len(seen) >= GATE_SEEN and deg <= GATE_DEG
    results = [str("won" if one_shot(r) and won(r) else r.get("result")) for r in reps]  # an old one-shot "won_spray": won
    return {
        "reps": len(reps), "won": wins, "won_pct": round(100 * wins / len(reps), 1) if reps else None,
        "runs": len(runs), "run_len": run_len, "clean_runs": clean_runs,
        "test_laps": len(tests), "clean_laps": clean_laps,
        "gate_runs": (clean_laps if spots_ok and deg_ok else 0) if reps else None,
        "spots_ok": spots_ok, "deg_ok": deg_ok, "spots": per, "from": sides(reps),
        "fails": {k: results.count(k) for k in sorted(set(results)) if k != "won"},
        "void": void,
        "head_pct": round(100 * head / hits, 1) if hits else None,
        "height_pct": round(100 * sum(map(height_kept, judged)) / len(judged), 1) if judged else None,
        "seen": len(seen), "xhair_deg": deg if len(seen) >= MIN_REPS or end else None,
        "match_deg": median([r["match_deg"] for r in seen if _num(r.get("match_deg"))]),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


def flick_ok(r: dict) -> bool:
    """kind "flick" exactly when seen before 0.1 s, its grace 0.25 s + 1 s per 120 degrees off."""
    st, off, flick = r.get("seen_t"), r.get("start_off"), r.get("kind") == "flick"
    if not (isinstance(st, (int, float)) and st < 0.1):
        return not flick
    return flick and isinstance(off, (int, float)) and r.get("grace", 0) >= round(0.25 + off / 120, 2) - 0.01
