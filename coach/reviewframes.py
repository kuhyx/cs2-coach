"""The stills of his screen video that Claude's session review reads, taken at his duels
(review 1797522104: 12 frames 37.5 s apart showed the menu, walking and respawns, and none of
the 27 moving first shots the review was about).

frames() takes them at moments from the input log and GSI, in tiers:
  0  a first shot fired while moving     LEAD_S (0.2 s) before it: the strafe key still down
  1  a counter-strafed first shot        at the shot
  1  a death (GSI: history's deaths_t)   just before the view after it, else DEATH_LEAD_S before the GSI
                                         post; half of them from his longest run without a kill (coach.framedead)
At most FRAMES: tier 0 first, then tier 1; a tier with more moments than frames left gets them
spread over the session, and a moment under GAP_S from a taken one shares its frame. events()'
moments with both tiers share the frames instead (review 1798639876: all 12 were moving shots, none
of 27 counter-strafes or 74 deaths): moving shots take at most MOVING in 12, the rest go 3 to 2 to
counter-strafed shots and deaths, and places one of the three cannot fill go to the others. Frames left
over go to times spread over the video, as before (a drill without shooting has no moments).
Moments are generic ({"u": unix time, "lead": s before it, "at": what it shows, "tier"}): a drill
can give its own instead of events() (the lineups drill: coach.nadeframes, release and burst);
one with "clear_s" is taken again later while white (coach.framewhite).

Each frame: {"file", "t": seconds into the video (Claude's moments cite it), "at": what it shows
(None: a spread frame), "u": the moment's unix time (the shot, the death; a spread frame's own),
"keys": the movement keys down then, from the input log ("" none, None no log), "shot": its first
shot (review 1797584299: the coach had to guess whether he was stopped, released or moving)}.
"shot" is the first shot nearest the frame's moment within NEAR_S: {"t": its second in the video,
"class": still / counter / release / moving, "stop_to_shot_ms" (stopped ones), "gun": in his hands,
"kill", "death": one followed within AFTER_S (None: not saved for this session)}; "no shot" if none
was; None without an input log or the video's start. A moment with "logged" (coach.repframes: the
row's own first shot) takes its press's keys and label, and without one the row's class. The gun: inside a rep, its row's "weapon"
(review 1797609737: GSI still said the AK-47 at two Under A shots taken with the USP-S its row
had), with "gun_gsi" GSI's when that differs; outside every rep, GSI's. A DM's early click (moving by
speed with the keys already up) adds "early": "after a tap" or "after letting go" (coach.dmfault). A DM's adds
"speed", his u/s at the shot, and "limit", over which its gun is moving: the strip in a still taken before
the shot still shows the previous one.
A video with pauses (a ▶ match's, CS2 not in front: coach.videogaps) has its seconds less the
pauses before them, and a moment inside a pause gets no frame.
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

from coach import dmaway, framedead, framewhite, inputs, videogaps

FRAMES = 12
LEAD_S = 0.2        
DEATH_LEAD_S = 0.3    # GSI posts its death a moment after it
GAP_S = 1.0           # two moments closer than this share a frame
SPREAD_GAP_S = 5.0    # a spread frame keeps this far from a moment's
START_SLACK_S = 3.0   # the recorder starts within this of its file name's stamp
KEYS_BACK_S = 60.0    # input log read before the first moment, for keys held into it
NEAR_S = 1.5          # a frame's first shot: the nearest one within this of its moment
AFTER_S = 2.0         # a kill or death this soon after the shot followed it
MOVING = 7          
SHOTS = {"moving": (LEAD_S, f"{LEAD_S} s before a first shot fired while moving", 0),
         "counter": (0.0, "a counter-strafed first shot", 1)}
KEPT = ("clear_s", "kind", "lead", "run")  # what coach.framewhite and coach.framedead read of a picked moment


def duration(mkv: Path) -> float | None:
    """The video's length in seconds (ffprobe); None if unreadable."""
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     str(mkv)], capture_output=True, text=True, timeout=60, check=False).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def video_start(mkv: Path, dur: float) -> float | None:
    """The unix time of the video's first frame: its file's last write less its length (the
    recorder starts 0.4-0.9 s after the stamp in its name) and its pauses, else that stamp; None without one."""
    try:
        stamp = time.mktime(time.strptime(mkv.name[:17], "%Y-%m-%d_%H%M%S"))
    except ValueError:
        return None
    try:
        s = mkv.stat().st_mtime - dur - videogaps.total(videogaps.read(mkv))
    except OSError:
        return stamp
    return s if stamp <= s <= stamp + START_SLACK_S else stamp


def events(firsts: list[tuple[float, str]], deaths: list) -> list[dict]:
    """The moments worth a frame: first shots ((unix time, class) from coach.inputs) and deaths."""
    out = [{"u": u, "lead": SHOTS[c][0], "at": SHOTS[c][1], "tier": SHOTS[c][2], "kind": c} for u, c in firsts if c in SHOTS]
    return out + [{"u": float(u), "lead": DEATH_LEAD_S, "at": "his death", "tier": 1, "kind": "death"} for u in deaths
                  if isinstance(u, (int, float)) and not isinstance(u, bool)]


def _free(t: float, taken: list[dict], gap: float) -> bool:
    return all(abs(t - m["t"]) >= gap for m in taken)


def _fit(evs: list[dict], taken: list[dict], start: float, dur: float, gap: float,
         gaps: videogaps.Gaps) -> list[dict]:
    """pick()'s frames of these events: inside the video, not paused, apart from the taken ones and each other."""
    cand: list[dict] = []
    for e in sorted(evs, key=lambda e: e["u"]):
        t = videogaps.video_t(e["u"] - e["lead"], start, gaps)
        if 0 <= t <= dur and not videogaps.paused(e["u"], gaps) and _free(t, taken + cand, gap):
            more = KEPT if "clear_s" in e or e.get("kind") == "death" else ()
            cand.append({"t": round(t, 2), "at": e["at"], "u": e["u"]}  # exact: keys read at it
                        | {k: e[k] for k in ("logged", *more) if k in e})
    return cand


def _thin(cand: list[dict], k: int) -> list[dict]:
    """At most k of them, spread over the session."""
    return cand if len(cand) <= k else [cand[int((j + 0.5) * len(cand) / k)] for j in range(k)]


def _shares(kinds: dict[str, list[dict]], n: int, *video) -> list[dict]:
    """events()' moments of both tiers in n frames (see the module); `video`: _fit's start, dur, gap, gaps."""
    moving = _fit(kinds["moving"], [], *video)
    keep = max(n - len(_fit(kinds["counter"] + kinds["death"], [], *video)), round(n * MOVING / FRAMES))
    while True:
        taken = _thin(moving, keep)
        left = n - len(taken)
        counters = _fit(kinds["counter"], taken, *video)
        dead = min(len(_fit(kinds["death"], taken, *video)), max(round(left * 0.4), left - len(counters)))
        counters = _thin(counters, left - dead)
        taken += counters
        taken += framedead.first(_fit(kinds["death"], taken, *video), n - len(taken), _thin)
        if len(taken) >= n or keep >= len(moving):
            return taken
        keep += n - len(taken)  # moments sharing frames left places over: back to the moving shots


def pick(evs: list[dict], start: float | None, dur: float, n: int = FRAMES, spread: bool = True,
         gap: float = GAP_S, gaps: videogaps.Gaps = ()) -> list[dict]:
    """Up to n moments [{"t", "at", "u": unix time, exact}] inside the video, in time order (see the module); no
    start (the video's unix time unknown): spread ones only. `spread` False: no spread ones (coach.repframes);
    `gap`: moments closer share a frame (the trade drill's cue and shot: coach.tradeframes); `gaps`: its pauses."""
    taken: list[dict] = []
    kinds = {k: [e for e in evs if e.get("kind") == k] for k in ("moving", "counter", "death")}
    if start is not None and kinds["moving"] and (kinds["counter"] or kinds["death"]):
        taken = _shares(kinds, n, start, dur, gap, gaps)
    else:
        for tier in sorted({e["tier"] for e in evs}) if start is not None else []:
            tiered = [e for e in evs if e["tier"] == tier]
            taken += _thin(_fit(tiered, taken, start, dur, gap, gaps), n - len(taken))
    for k in range(n if spread else 0):
        t = round((k + 0.5) * dur / n, 1)
        if len(taken) < n and _free(t, taken, SPREAD_GAP_S):
            taken.append({"t": t, "at": None, "u": videogaps.unix(t, start, gaps) if start is not None else None})
    return sorted(taken, key=lambda m: m["t"])


def held(logs: list[Path], times: list[float]) -> list[str]:
    """The movement keys (w a s d) down at each unix time, from the input logs. A time that is a
    first shot's (exact, as coach.inputs computes it) reads them at its click, with the keys
    pressed or released before it in the same millisecond, as the shot's class does."""
    order = sorted(range(len(times)), key=times.__getitem__)
    out = [""] * len(times)
    down: set[str] = set()
    i = 0
    lo, hi = (times[order[0]] - KEYS_BACK_S, times[order[-1]]) if times else (0.0, -1.0)
    for t, kind, code in inputs.input_events(logs, lo, hi):
        while i < len(order) and (times[order[i]] < t or times[order[i]] == t and (kind, code) == ("b+", "1")):
            out[order[i]], i = "".join(sorted(down)), i + 1
        if code in inputs.MOVE and kind in ("k+", "k-"):
            (down.add if kind == "k+" else down.discard)(code)
    for j in order[i:]:
        out[j] = "".join(sorted(down))
    return out


def _after(u: float, times: list | None) -> bool | None:
    return None if times is None else any(u < x <= u + AFTER_S for x in times)


def weapons(rows: list[dict]) -> list[tuple[float, float, str]]:
    """(cue, end, gun) of each rep row with its "weapon": [t - secs, t] (the duel and trade drills)."""
    num = (int, float)
    return [(r["t"] - r["secs"], r["t"], r["weapon"]) for r in rows if isinstance(r.get("weapon"), str)
            and isinstance(r.get("t"), num) and isinstance(r.get("secs"), num)]


def shot(u: float, start: float, firsts: list[tuple[float, str]], stops: dict, kills: list | None,
         deaths: list | None, guns: list | None, reps: list | None = None,
         gaps: videogaps.Gaps = (), early: list | None = None, logged: dict | None = None, speeds: list | None = None) -> dict | str:
    """The first shot nearest u (unix time) within NEAR_S, labelled (module), or "no shot";
    `reps`: weapons(), a shot's gun; `gaps`: video pauses; `early`: a DM's early
    clicks [(time, words)] (dmfault); `speeds`: a DM's [(time, u/s, limit)] (dmshots);
    `logged`: repframes.logged(), whose press is the
    shot, or with none its row's."""
    unpressed = logged is not None and logged["press"] is None
    if logged:
        u = logged["u"] if unpressed else logged["press"]
    near = (u, logged["stop"]) if unpressed else min((f for f in firsts if abs(f[0] - u) <= NEAR_S),
                                                     key=lambda f: abs(f[0] - u), default=None)
    if near is None:
        return "no shot"
    s, c = near
    gun = [g for t, g in guns or [] if t <= s]
    gsi = gun[-1] if gun else None
    row = next((w for a, b, w in reps or [] if a <= s <= b), None)
    return {"t": round(videogaps.video_t(s, start, gaps), 2), "class": c, "stop_to_shot_ms": logged["stop_ms"] if unpressed else stops.get(s), "gun": row or gsi,
            "kill": _after(s, kills), "death": _after(s, deaths)} | ({"gun_gsi": gsi} if row and gsi != row else {}) \
        | ({"early": how} if (how := dict(early or []).get(s)) else {}) \
        | next(({"speed": v, "limit": top} for t, v, top in speeds or [] if t == s), {})


def grab(mkv: Path, t: float, f: Path) -> bool:
    """One frame at t seconds, 960 px wide, into f."""
    try:  # -ss before -i: a keyframe seek, no decoding of the whole video
        subprocess.run(["nice", "-n", "19", "ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(mkv),
                        "-frames:v", "1", "-vf", "scale=960:-1", str(f)], capture_output=True, timeout=120,
                       check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return f.is_file()


def frames(mkv: Path, out: Path, dur: float | None, firsts: list[tuple[float, str]] | None = None,
           deaths: list | None = None, logs: list[Path] | None = None, n: int = FRAMES,
           stops: dict | None = None, kills: list | None = None, guns: list | None = None,
           evs: list[dict] | None = None, spread: bool = True, gap: float = GAP_S,
           reps: list | None = None, away: list | None = None, early: list | None = None,
           speeds: list | None = None) -> list[dict]:
    """The review's frames of the video (see the module); [] without its length. `stops`: each
    stopped first shot's stop to shot ms by its time; `kills`, `guns`: GSI's (history's kills_t,
    guns_t; None: not saved); `evs`: the drill's own moments, in place of events(); `spread` False: no
    frames spread over the video (a duel drill's: coach.repframes); `gap`: see pick(); `reps`: weapons();
    `away`: a DM's time out of CS2, no frame from it (coach.dmaway); `early`, `speeds`: see shot()."""
    if not dur:
        return []
    start, gaps = video_start(mkv, dur), videogaps.read(mkv)
    evs = events(firsts or [], deaths or []) if evs is None else evs
    evs = framedead.run([e for e in evs if not dmaway.inside(e["u"], away or [])], kills)
    picks = [m for m in pick(evs, start, dur, n, spread, gap, gaps) if m["u"] is None or not dmaway.inside(m["u"], away or [])]
    picks = sorted((framedead.living(mkv, m) for m in picks), key=lambda m: m["t"])  # deaths: before the red view
    keys: list = held(logs, [(m.get("logged") or {}).get("press") or m["u"] for m in picks]) if logs and start is not None else [None] * len(picks)
    out.mkdir(parents=True, exist_ok=True)
    shots = []
    for k, (m, ks) in enumerate(zip(picks, keys)):
        f = out / f"f{k + 1:02d}.jpg"
        if grab(mkv, m["t"], f):
            m = framewhite.clear(mkv, m, f, grab)  # a whited-out landing view, again later (review 1797758181)
            own = m.get("logged")  # a row's own: no input log needed
            label = (shot(m["u"], start, firsts or [], stops or {}, kills, deaths, guns, reps, gaps, early, own, speeds)
                     if start is not None and (ks is not None or own) else None)
            u = round(m["u"], 2) if m["u"] is not None else None
            shots.append({"file": str(f), "t": m["t"], "at": m["at"], "u": u, "keys": ks, "shot": label})
    return shots
