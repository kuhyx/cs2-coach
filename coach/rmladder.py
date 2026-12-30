"""The spray drill's rung from Recoil Master's own chat lines (idea 1797775445-0).

The map's script prints every finished spray with `say`, and CS2's server log is on for every
game he hosts (coach.cs2ctl listenserver.cfg `log on`), so game/csgo/logs/*.log holds, on a
1 s clock (as long as the map's "chat" button is on):

  L 12/20/2026 - 15:13:34: "kuhy<0><[U:1:49383814]><CT>" say "[ CIRCLE TARGET ] Spray #1"
  L ... say "| Hits/Fired: 30/30 (100%) | SESS: 30/35 (85.7%)"
  L ... say "| Inner/Fired: 30/30 (100%)"
  L ... say "| Outer/Fired: 0/30 (0%)"

The map never prints its settings (ghosthair mode, dot size, impacts are lit buttons on its
board): a row's are None unless his key set them (coach.rmboard). The gun comes from GSI (ev["guns_t"]),
the bullet time from how long he held mouse1 (the input log): bullet time slows the gun's
cycle, so (fired - 1) x cycle / hold is it (a short spray: coach.rmlength.bullet_times). The board's buttons are pressed by shooting them:
a near miss is logged as a 0/1 or 0/2 "spray" (a tap), a button hit is not logged at all, but SESS
counts it (idea 1798651269-1): row["off"] = the bullets SESS rose by that no line shows since the
line before. off >= 1: he shot a button. (His video of 2026-12-30: 7 of 9 such stops changed mode or
dot size; the other 2 shot the desk's RESET, which looks the same here.) A line without SESS or with
no line before it has off None; there a short click while playing that the map did not log is the
button (board), and never where off is a number, so no press counts twice. A 31/30 line is no
exception: its hits are one too many, its bullets are right (at 18:34:46 the video shows the change).
The shots at the spray length's buttons are taken off "off" again (coach.rmlength).

The ladder (drills/drill/spray.json rules): each gun 30 rungs with hints then 30 without; each 30
is 5 bullet times x 6 steps. One bullet time on all three rifles before the next, in the order AK-47,
M4A4, M4A1-S (due, idea 1798652118-1; until 2026-12-30 all 60 of the AK first, but he played 50 % on
each: pointers 14, 12, 12, then 18, 18, 18, and his M4 minutes were off it). A clean full spray (every
bullet a hit, the whole magazine) on the rung's gun and bullet time clears it, once per
setting: the first of a session and the first after he shot the board (off >= 1, or a tap
with no hit; with off a number a short burst on the target is none). One clear per change: the
counter shows that he pressed, not what. Each gun keeps its own pointer (coach.rmgun, idea
1797775445-1); the score is the rungs cleared on all three: measured, never typed (kuhy,
2026-12-30: "data that could be recovered from the game data").
"""
from __future__ import annotations

import math
import re
import time
from pathlib import Path

from coach import gamelog
from coach.inputs import input_events

GUNS = (("ak47", "AK-47"), ("m4a1", "M4A4"), ("m4a1_silencer", "M4A1-S"))
BTS = (10, 25, 50, 75, 100)
STEPS = ("mode 3, dot 3, impacts on", "mode 3, dot 3, impacts off", "mode 3, dot 2",
         "mode 3, dot 1", "mode 2, dot 1", "mode 1, dot 1")
RUNGS = len(GUNS) * 2 * len(BTS) * len(STEPS)   # 180
PER = RUNGS // len(GUNS)                        # 60 a gun
CYCLE = {"m4a1": 0.09}                          # s between bullets; AK-47 and M4A1-S 0.1
MAG = {"ak47": 30, "m4a1": 30, "m4a1_silencer": 20}
TAP = 5                                         # fired below this: a board button, not a spray
CLICK_S = 0.3                                   # held shorter: a click, on the board
MATCH_S = 3.0                                   # a spray's release this close to its line (+0.5 s)
MAX_ROWS = 200

_SAY = re.compile(r'"(.*?)<(-?\d+)><([^>]*)><[^>]*>" say "(.*)"$')
_HITS = re.compile(r"\| Hits/Fired: (\d+)/(\d+)(?:.*\| SESS: \d+/(\d+))?")
_RING = re.compile(r"\| (Inner|Outer)/Fired: (\d+)/")
log_files = gamelog.log_files   # game/csgo/logs/*.log touched since (tests: none of his)


def rung(r: int) -> tuple[str, bool, int, int]:
    """Rung r (0..179): its gun, hints on, bullet time and step."""
    k = r % 60
    return GUNS[r // 60][0], k < 30, BTS[(k % 30) // 6], k % 6


def label(r: int) -> str | None:
    if r >= RUNGS:
        return None
    g, hints, bt, step = rung(r)
    return f"{dict(GUNS)[g]} {bt}% {STEPS[step]}" + ("" if hints else ", no hints")


def says(paths: list[Path], wins: list[tuple[float, float]], slack: float = 1.5) -> list[tuple[float, str]]:
    """(t, text) of every player's say line inside the windows (+-slack: the log's 1 s clock);
    a line in two files (X.log and X_001.log) once, as gamelog.events."""
    seen: set[tuple[str, int]] = set()
    out: list[tuple[float, str]] = []
    for p in paths:
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        nth: dict[str, int] = {}
        for ln in text.splitlines():
            nth[ln] = nth.get(ln, 0) + 1
            if (ln, nth[ln]) in seen:
                continue
            seen.add((ln, nth[ln]))
            m = gamelog._LINE.match(ln.strip())
            s = _SAY.search(m.group(7)) if m else None
            if m and s and not gamelog._is_bot(s.group(3), s.group(2)):
                mo, dd, yy, hh, mi, ss = (int(x) for x in m.groups()[:6])
                t = time.mktime((yy, mo, dd, hh, mi, ss, 0, 0, -1))
                if any(a - slack <= t <= b + slack for a, b in wins):
                    out.append((t, s.group(4)))
    return sorted(out, key=lambda x: x[0])


def holds(clicks: list[tuple[float, str, str]]) -> list[tuple[float, float]]:
    """(press, release) of each mouse1 hold."""
    out, down = [], None
    for t, kind, code in clicks:
        if code != "1":
            continue
        if kind == "b+":
            down = t
        elif down is not None:
            out.append((down, t))
            down = None
    return out


def gun_at(guns_t: list, t: float) -> str | None:
    g = None
    for gt, name in guns_t:
        if gt <= t:
            g = name
    return g.removeprefix("weapon_") if g else None


def bullet_time(fired: int, gun: str | None, hold_s: float | None) -> int | None:
    if not hold_s or fired < TAP:
        return None
    est = (fired - 1) * CYCLE.get(gun or "", 0.1) / hold_s * 100
    return min(BTS, key=lambda b: abs(math.log(b / est)))


def rows(lines: list[tuple[float, str]], hs: list[tuple[float, float]], guns_t: list) -> list[dict]:
    """One row per printed result, in time order; inner/outer from the lines after it."""
    out: list[dict] = []
    sess, seen = None, 0  # SESS fired at its last line, the bullets printed since
    used: set[int] = set()
    loads: set[int] = set()  # the rows that are the first of a new map load
    from coach import rmlength  # row["length"]; its buttons are no new setting (idea 1798652118-2)
    ln = rmlength.Length()
    for t, text in lines:
        if (r := _RING.match(text)) and out and t - out[-1]["t"] <= 2:
            out[-1][r.group(1).lower()] = int(r.group(2))
            continue
        if not (h := _HITS.match(text)):
            continue
        hit, fired = int(h.group(1)), int(h.group(2))
        off, seen = None, seen + fired
        if h.group(3):
            now = int(h.group(3))
            if sess is not None:
                off = now - (sess if now >= sess else 0) - seen  # fell: the map loaded again
            if now < (sess or 0):
                ln = rmlength.Length()
                loads.add(len(out))
            sess, seen = now, 0
        gun = gun_at(guns_t, t)
        least = (fired - 1) * CYCLE.get(gun or "", 0.1) * 0.8  # too short for that many bullets: a tap after it
        near = [(abs(b - t - 0.5), i) for i, (a, b) in enumerate(hs)
                if i not in used and b - a >= least and a <= t + 1 and abs(b - t - 0.5) <= MATCH_S]
        hold = None
        if near:
            i = min(near)[1]
            used.add(i)
            hold = round(hs[i][1] - hs[i][0], 2)
        out.append({"t": t, "gun": gun, "bt": bullet_time(fired, gun, hold), "mode": None, "size": None,
                    "impacts": None, "in": hit, "of": fired, "inner": None, "outer": None, "hold_s": hold,
                    "off": off if off is not None and off >= 0 else None,
                    "clean": hit >= fired >= MAG.get(gun or "", 20)})
        ln.see(out[-1])
    rmlength.bullet_times(out, loads)  # a short spray's hold reads low (idea 1798655993-1)
    return out


def board(hs: list[tuple[float, float]], rs: list[dict], wins: list[tuple[float, float]]) -> list[dict]:
    """rs with a tap for each short click while playing that the map did not log: a button of its board hit.
    None before a row whose "off" is a number: SESS counted it."""
    from coach import rmactive  # not a click in the Esc menu
    ac = rmactive.acts(rmactive.samples())
    logged = [r["t"] for r in rs if r["of"] < TAP]
    hits = [{"t": b, "of": 0} for a, b in hs if b - a < CLICK_S and any(lo <= a <= hi for lo, hi in wins)
            and rmactive.act_at(ac, a) == "playing" and not any(abs(b - t) <= 1.5 for t in logged)
            and next((r for r in rs if r["t"] >= b), {}).get("off") is None]
    return sorted(rs + hits, key=lambda r: r["t"])


def start(d: dict) -> int:
    """The rung pointer before the per-gun one (coach.rmgun): the last logged spray session on the
    map's workshop ids, else 0."""
    from coach.gui_data import load_tracker
    ids = {w.get("id") for w in (d.get("launch") or {}).get("workshop", [])}
    last = [s for s in load_tracker()["sessions"] if s.get("drill") == d.get("id") and s.get("workshop") in ids]
    return min(RUNGS, int(last[-1]["value"])) if last else 0


def at(g: str, c: int) -> int:
    """The global rung of gun g with c of its rungs cleared."""
    return [x for x, _ in GUNS].index(g) * PER + c


def due(cl: dict[str, int]) -> list[str]:
    """The guns whose next rung is at the lowest bullet time open, hints before no hints, in order."""
    lap = {g: cl.get(g, 0) // len(STEPS) for g, _ in GUNS if cl.get(g, 0) < PER}
    return [g for g, n in lap.items() if n == min(lap.values())]


def current(cl: dict[str, int]) -> str | None:
    """The ladder's gun: the first one due (None: all 180 cleared)."""
    return next(iter(due(cl)), None)


def arms(row: dict) -> bool:
    """He shot the map's board before this row, or this row is his shot at it: a setting may have changed."""
    off = row.get("off")
    return bool(off) or row["of"] < TAP and (off is None or not row["in"])


def walk(rs: list[dict], ptr: dict[str, int], any_bt: bool = False, length: dict | None = None) -> dict:
    """Each gun's own ladder from ptr (gun -> its rungs cleared, coach.rmgun): a clean spray at
    that gun's rung's bullet time clears it, armed once per setting (each gun's first, then the
    first after he shot the board: arms). A row is "ladder" when it is on a gun that is due, at its rung's or the next
    one's bullet time (any_bt: any, the pointer never set); an unread gun or bullet time is not
    held against him."""
    cl = {g: min(PER, max(0, int(ptr.get(g, 0)))) for g, _ in GUNS}
    p, armed, best, taps = sum(cl.values()), dict.fromkeys(cl, True), None, 0
    by: dict[str, dict] = {}
    from coach import rmboard, rmreal, rmshort, rmstall  # a stalled rung sends him one bullet time down (idea 1797797687-3)
    st, sh, rl = rmstall.Stall(), rmshort.Short(length), rmreal.Real()  # its spray length (idea 1798655993-2)
    for row in rs:
        taps += (row.get("off") or 0) + (row["of"] < TAP)
        if arms(row):
            armed = dict.fromkeys(cl, True)
        if row["of"] < TAP:
            continue
        real = rl.see(row, current(cl))  # idea 1798652118-4
        b = by.setdefault(f"{row['gun'] or '?'} {row['bt'] or '?'}%", {"sprays": 0, "clean": 0, "best": None})
        b["sprays"] += 1
        b["clean"] += row["clean"]
        hit = min(row["in"], row["of"])  # a 31/30 is no better than 30/30 (idea 1798652118-5)
        if b["best"] is None or hit / row["of"] > b["best"][0] / b["best"][1]:
            b["best"] = (hit, row["of"])
        cur, g = current(cl), row["gun"]
        row["ladder"] = real or cur is None or g is None or row["bt"] is None or g in due(cl) and (any_bt or row["bt"] in {
            rung(at(g, c))[2] for c in (cl[g], cl[g] + 1) if c < PER})
        if real:
            continue
        sh.see(row, cur, cl)
        st.see(row, cur, cl)
        if g not in cl or cl[g] >= PER or row["bt"] != rung(at(g, cl[g]))[2] or rmboard.other(row, rung(at(g, cl[g]))[3]):
            continue
        if row["clean"] and armed[g]:
            cl[g], armed[g], best = cl[g] + 1, False, None if g == cur else best
        elif g == cur and (best is None or hit / row["of"] > best[0] / best[1]):
            best = (hit, row["of"])
    for b in by.values():
        b["best"] = "{}/{}".format(*b["best"])
    r, cur = sum(cl.values()), current(cl)
    from coach import rmclean  # clean twice on one setting: the button to shoot (idea 1798651269-3)
    return {"sprays": [x for x in rs if x["of"] >= TAP][-MAX_ROWS:], "taps": taps, "from": p, "rung": r,
            "cleared": r - p, "next": label(at(cur, cl[cur])) if cur else None,
            "best": "{}/{}".format(*best) if best else None, "by": by, "ladder": cl, "gun": cur,
            "stuck": st.log(), "leave": rmclean.leave(rs, cur, cl), **sh.log(cur, cl), "real": rl.log()}


def score(d: dict, logs: list[Path], wins: list[tuple[float, float]], ev: dict) -> int | None:
    """The rung now (sets ev["log"]); without a printed spray (the map's chat button off) the one he had."""
    if not wins:
        return None
    lo, hi = min(a for a, _ in wins), max(b for _, b in wins)
    lines = says(log_files(lo - 60), wins)
    evs = list(input_events(logs, lo - 60, hi + 5))
    from coach import rmshots  # his rifle sprays are the shots, not his presses (idea 1797797687-2)
    rmshots.apply(ev, evs, wins)
    from coach import rmactive  # a rifle spray while playing, or the minute is paused (idea 1797775445-3)
    act = rmactive.mark(ev, evs, wins)
    hs = holds([(t, k, c) for t, k, c in evs if k in ("b+", "b-")])
    rs = board(hs, rows(lines, hs, ev.get("guns_t") or []), wins)
    from coach import rmboard  # his key's settings on the rows (idea 1798651269-4)
    rs = rmboard.fill(rs, hs, wins)
    from coach import rmgun  # the pointer per gun and the minutes off it (idea 1797775445-1)
    if not any(x["of"] >= TAP for x in rs):
        return sum(rmgun.load(d).values())
    had = rmgun.load(d)
    ev["log"] = walk(rs, had, not rmgun.known(d), rmgun.lengths())
    from coach import sprayholds  # the review's rungs before and after, board changes (idea 1798651269-5)
    ev["rungs"] = sprayholds.rungs(rs, had, ev["log"])
    from coach import rmreal
    rmreal.keep(ev)
    rmgun.off_ladder(ev, [t for t, _, _ in evs if int(t // 60) in act and any(a <= t <= b for a, b in wins)], rs)
    return ev["log"]["rung"]
