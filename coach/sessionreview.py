"""After every practice session, Claude reviews it (kuhy: "after EACH training session I want
claude coach to ANALYZE the training session, figure out what I did correctly, what I did
wrong, what to improve, suggest drills, and crucially suggest ways of improving DRILLS (their
rules, maps and systems) themselves", then he picks per suggestion: implement, implement after
changes, or not).

queue(rec): the session end (coach.practice) starts `python -m coach.sessionreview <id>` as a
user unit of its own. The job waits for the video and the server to stop, gathers the session
(its history line with the plugin's rep rows, the key log's first shots, the demo's numbers,
frames of the video) and asks Claude headless, read-only (it may read the repo: the plugins'
rules), for a JSON review: data/reviews/<id>.json. decide() keeps his choice per drill change
in data/suggestions.json and data/implement_queue.md lists the accepted ones for Claude. Each new
change is accepted at once, never a repeat of an earlier one; one todoImplementer task works them all off (coach.ideas).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from coach import dmdemoread, drilldemo, drillchat, drillframes, drillplan, history, ideas, inputs, matchvideo, moments, peekserver, recording, reviewframes, roundreview, serverdrills, throwreview, video
from coach.inputrec import INPUTS
from coach.paths import ROOT, videos_dir

REVIEWS = ROOT / "data" / "reviews"
DECISIONS = ROOT / "data" / "suggestions.json"
QUEUE = ROOT / "data" / "implement_queue.md"
VIDEOS = videos_dir()
DRILLS = ROOT / "drills" / "drills.json"
CLAUDE = Path.home() / ".local" / "bin" / "claude"
MIN_S = 60          # a shorter session gets no review
WAIT_S = 90         # for the video and the server to stop
CLAUDE_S = 1200
CHOICES = ("implement", "change", "skip")
LIMIT = 15000       # bytes: the most a prompt sends (kuhy, 2026-12-20: "NO LONGER than 15 KB"); the rest goes to a file
LINE = 400          # characters a line of that file: Read cuts long lines
WHY: dict = {"error": None}  # why the last ask() got nothing
SHAPE = ('{"summary": str, "right": [str], "wrong": [str], "improve": [str], '
         '"drills": [{"drill": str, "why": str}], '
         '"drill_changes": [{"drill": str, "title": str, "why": str, "change": str}], '
         + moments.SHAPE + '}')


def sid(rec: dict) -> str:
    return str(int(rec.get("started") or 0))


def _stamped(f: Path, fmt: str, lo: float, hi: float, cut: slice) -> bool:
    try:
        t = time.mktime(time.strptime(f.stem[cut], fmt))
    except ValueError:
        return False
    return lo <= t <= hi


def find_video(rec: dict) -> Path | None:
    """The session's screen video: started from 2 min before to its end, its drill's first (review
    1797520982 took the next drill's video, started 0.2 s after its end, for its own 540 s one)."""
    lo, hi = rec["started"] - 120, rec["ended"] - 1
    hits = [f for f in sorted(VIDEOS.glob("*.mkv")) if _stamped(f, "%Y-%m-%d_%H%M%S", lo, hi, slice(0, 17))]
    hits = [f for f in hits if f.stem.endswith(f"_{rec.get('drill')}")] or hits
    return hits[-1] if hits else None


def find_demo(rec: dict) -> Path | None:
    """The session's GOTV demo, its drill's own (coach.drilldemo.find)."""
    return drilldemo.find(rec)


def demo_numbers(demo: Path | None) -> dict | None:
    """His shooting in the demo (coach.analyze), the parts a drill has; None if unreadable."""
    if demo is None:
        return None
    try:
        from coach import analyze, ingest
        a = analyze.analyze(demo, ingest.steamid64())
    except (Exception, SystemExit):  # noqa: BLE001  (a drill demo may lack what a match has; analyze exits
        return None                  # "player not found": review 1797611987 died there, pending since 12-18)
    keys = ("kills", "deaths", "hs_pct", "shots", "moving_shots_pct", "first_shots", "moving_first_shots_pct",
            "kill_weapons")
    return {k: a.get(k) for k in keys}


def _drill(drill: str) -> dict | None:
    try:
        return next((d for d in drillplan.read(DRILLS)["drills"] if d["id"] == drill), None)
    except (OSError, ValueError, KeyError):
        return None


def _logs(rec: dict) -> list[Path]:
    return sorted(f for f in INPUTS.glob("*.csv.gz") if f.stat().st_mtime >= rec["started"] - 60) \
        if INPUTS.exists() else []


def brief(rec: dict, firsts: list[tuple[float, str]] | None = None, stops: dict | None = None) -> dict:
    """Everything Claude gets about the session but its frames; `firsts` gets each first shot's
    (unix time, class), `stops` each stopped one's stop to shot ms, for the frames (reviewframes)."""
    logs = _logs(rec)
    same = [r for r in history.load() if r.get("drill") == rec.get("drill") and r.get("started") != rec.get("started")]
    demo = find_demo(rec)
    wins = (rec.get("evidence") or {}).get("wins")  # on the map (older records: the whole session)
    wins = [tuple(w) for w in wins] if isinstance(wins, list) else [(rec["started"], rec["ended"])]
    reps = serverdrills.rep_windows(rec.get("drill"), rec.get("rows") or [])  # live reps only (pick 1797509004-2)
    d = _drill(str(rec.get("drill")))
    knife = (d or {}).get("min_shots") == 0  # no shooting: a click is a knife swing (1797515461-6)
    grenade = throwreview.note(rec.get("drill"))  # grenade drills: clicks are throws and knife swings
    return {"session": rec, "drill": d,
            # menu and Steam clicks are no first shots (a DM never queued read as 100 % stopped)
            "first_shots": inputs.analyze_log_window(logs, reps or wins, firsts, stop_at=stops,  # DM's own cutoff (fc81917)
                                                     slide_ms=inputs.FAST_RELEASE_MS if rec.get("drill") == "dm" else None)
            if wins and not knife and not grenade else None,
            "first_shots_note": grenade if grenade else "not measured: he was never on the drill map" if not wins
            else "knife, not counted: a drill without shooting" if knife
            else "his reps only, not shots while loading or between reps" if reps else None,
            "demo": {"file": str(demo), "numbers": demo_numbers(demo),
                     "reps": drilldemo.reps(demo, rec.get("rows"))} if demo else None,
            "before": [{k: r.get(k) for k in ("date", "why", "minutes", "evidence")} for r in same[-5:]]} \
        | throwreview.brief(rec.get("drill"), rec.get("rows") or [])


def prompt(b: dict) -> str:
    return ("You are kuhy's CS2 coach. Review the practice session below. The rows are the drill "
            "plugin's reps; first_shots is his key log (moving vs stopped first shots); frames are "
            "stills of his screen video (file, t; at: the moment it shows, keys: movement keys he held, shot: the "
            "first shot nearest it, its class, stop to shot ms, gun (in a rep its row's), and whether a kill or death followed): Read them. You may read the repo (plugins/, coach/, drills/) "
            "to see how the drill works. Say what he did right, what he did wrong, what to improve, "
            "which drills to do next, and concrete changes to the DRILLS themselves (rules, maps, "
            "scoring, systems) that would train him better. Be specific, cite numbers. "
            + drillchat.REVIEW_ASK + moments.ASK + " Answer with "
            f"ONE JSON object only, no prose around it, shaped: {SHAPE}\n\nSESSION:\n"
            + json.dumps(b, default=str))


def fit(text: str) -> str:
    """`text` as a prompt of at most LIMIT bytes: a longer one keeps its start (the ask, the shape) and the whole
    of it goes to a file Claude reads (9 reviews failed 2026-12-17..19: a 155-163 KB prompt as one argument,
    over Linux's 128 KB, "Argument list too long", and the review just said "failed")."""
    raw = text.encode()
    if len(raw) <= LIMIT:
        return text
    (REVIEWS / "inputs").mkdir(parents=True, exist_ok=True)
    f = REVIEWS / "inputs" / f"{hashlib.sha1(raw).hexdigest()[:16]}.txt"
    lines = [ln[k:k + LINE] for ln in text.splitlines() for k in range(0, max(len(ln), 1), LINE)]
    f.write_text("\n".join(lines) + "\n")
    tail = (f"\n\n[CUT HERE. The whole input, this part too, is {f} ({len(raw)} bytes, {len(lines)} lines; long "
            "lines are broken every 400 characters). Read ALL of it, page by page (offset/limit), before you answer.]")
    return raw[:LIMIT - len(tail.encode()) - 8].decode("utf-8", "ignore") + tail


def ask(text: str) -> dict | None:
    """Claude headless, read-only; the JSON object of its answer, or None (why: WHY["error"]). The prompt goes
    on stdin, at most LIMIT bytes (fit)."""
    WHY["error"] = None
    try:
        out = subprocess.run([str(CLAUDE), "-p", "--output-format", "json",
                              "--allowedTools", "Read", "Glob", "Grep",
                              "--disallowedTools", "Edit", "Write", "Bash", "NotebookEdit"],
                             input=fit(text), cwd=ROOT, capture_output=True, text=True, timeout=CLAUDE_S, check=False)
        res = json.loads(out.stdout)["result"]
        r: dict = json.loads(res[res.index("{"):res.rindex("}") + 1])
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        WHY["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        return None
    return r  # "{...}" that parses is an object


def failed(i: str, what: str, error: str | None) -> dict | None:
    """A review that failed becomes an idea of its own (drill "review"), so the one todoImplementer task fixes it
    at once (kuhy, 2026-12-20: "if review EVER FAILS AGAIN this should be noted in todoImplementer and worked on
    immediately"); the new plan, or None when that failure is queued already."""
    from coach import plan
    f = REVIEWS / f"{i}.failed.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"source": f"{what} {i} failed", "drill_changes": [{
        "drill": plan.LANE, "title": f"{what} {i} failed: make it pass, then rerun it",
        "why": f"{what} {i} got no answer from Claude: {error or 'no reason recorded'}",
        "change": f"Find why {what} {i} failed (the error above), fix the cause with a test, and rerun it so it "
                  "is done."}]}))
    try:
        p = plan.add(f)
    except (OSError, ValueError):
        return None
    return p if p["drill_changes"] else None


def _write(i: str, body: dict) -> Path:
    REVIEWS.mkdir(parents=True, exist_ok=True)
    f = REVIEWS / f"{i}.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(body, separators=(",", ":")))
    tmp.replace(f)
    return f


def video_problem(rec: dict, dur: float | None) -> str | None:
    """Why the video cannot show the session (under MIN_S, or under half his minutes on the map:
    pick 1797509079-6, a 4.6 s video of CS2's menu), else None."""
    on_map = ((rec.get("evidence") or {}).get("on_map_min") or 0) * 60
    if (dur or 0) < max(MIN_S, on_map / 2):
        return f"video rejected: {dur or 0:.0f} s of video for {on_map / 60:.1f} min on the map"
    return None


def review(rec: dict) -> Path:
    i = sid(rec)
    mkv, gone = matchvideo.unkept(rec, find_video(rec))  # a match off its map: none (1797685834)
    dur = reviewframes.duration(mkv) if mkv else None
    bad = gone or (video_problem(rec, dur) if mkv else None)
    mkv = None if bad else mkv
    firsts: list[tuple[float, str]] = []
    stops: dict[float, int] = {}
    dmdemoread.attach(rec, _logs(rec))  # each DM map's POV demo into rules["maps"] (review 1797584299)
    b = brief(rec, firsts, stops) | ({"video_note": bad} if bad else {})
    ev, p = rec.get("evidence") or {}, drillframes.plan(rec, firsts)  # at his duels (review 1797522104), with its shot (1797584299)
    b["frames"] = reviewframes.frames(mkv, REVIEWS / i, dur, firsts, p.pop("deaths"), _logs(rec), stops=stops,
                                      kills=ev.get("kills_t"), guns=ev.get("guns_t"), **p) if mkv else []  # in reps (1797601184)
    b["frames_gun_mismatch"] = drillframes.mismatch(b["frames"])  # shots whose rep row's gun GSI lagged (1797609737)
    prior = ideas.earlier(load(), _done(), skip=i)  # no repeats of earlier ideas, none against them
    r = ask(prompt(b) + ideas.context(prior) + roundreview.context())
    if r is not None:  # each drill change gets an id his pick refers to
        new = ideas.dedupe([c for c in r.get("drill_changes") or [] if isinstance(c, dict)], prior)
        r["drill_changes"] = [c | {"id": f"{i}-{n}"} for n, c in enumerate(new)]
        r["moments"] = moments.clean(r.get("moments"), dur) if mkv else []
    head = {"id": i, "drill": rec.get("drill"), "date": rec.get("date"), "started": rec.get("started"),
            "video": str(mkv) if mkv else None, "video_s": dur, "video_note": bad, "demo": str(find_demo(rec) or "") or None, "made": time.time()}
    f = _write(i, head | ({"status": "done", "review": r} if r else {"status": "failed", "error": WHY["error"]}))
    if r is None:
        failed(i, "Session review", WHY["error"])
    ideas.ensure()  # he accepts them all: the one board task works them off
    return f


def queue(rec: dict | None) -> bool:
    """Start the review job of a session that just ended (long enough). False if none."""
    if not rec or (rec.get("ended") or 0) - (rec.get("started") or 0) < MIN_S:
        return False
    i = sid(rec)
    _write(i, {"id": i, "drill": rec.get("drill"), "date": rec.get("date"), "started": rec.get("started"),
               "status": "pending"})
    cmd = ["systemd-run", "--user", f"--unit=cs2-coach-review-{i}", "--collect", "--quiet",
           f"--working-directory={ROOT}", "--property=Nice=19", "uv", "run", "--frozen",
           "python", "-m", "coach.sessionreview", i]
    return subprocess.run(cmd, capture_output=True, check=False).returncode == 0


def settle(wait: float = WAIT_S, poll: float = 2.0) -> None:
    """Until the video unit and the drill server are down (or `wait`), then collect the demo."""
    end = time.time() + wait
    while time.time() < end and (peekserver.running() or subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", video.UNIT], check=False).returncode == 0):
        time.sleep(poll)
    time.sleep(min(poll, wait))
    recording.collect(peekserver.running(), time.time() + recording.SETTLE_S)


def load(folder: Path | None = None) -> list[dict]:
    """Every review (of `folder`, else REVIEWS), newest first, each drill change with his choice."""
    dec, folder = decisions(), folder or REVIEWS
    out = []
    for f in sorted(folder.glob("*.json"), reverse=True) if folder.exists() else []:
        try:
            r = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        for c in ((r.get("review") or {}).get("drill_changes") or []):
            c |= dec.get(c.get("id"), {})
        out.append(r)
    return out


def decisions() -> dict:
    try:
        d = json.loads(DECISIONS.read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def decide(sug: str, choice: str, note: str = "") -> None:
    """His pick for drill change `sug`; the queue for Claude follows. ValueError if unknown."""
    if choice not in CHOICES:
        raise ValueError("choice")
    if not any(c.get("id") == sug for r in load() for c in ((r.get("review") or {}).get("drill_changes") or [])):
        raise ValueError("suggestion")
    d = decisions()
    d[sug] = {"choice": choice, "note": note.strip()[:2000], "t": time.time()}
    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    DECISIONS.write_text(json.dumps(d, indent=1))
    write_queue()


def _done() -> dict[str, str]:
    """The 'Done: ...' or 'Skipped ...' line Claude wrote under each entry of the queue, by suggestion id."""
    out, sug = {}, None
    for ln in QUEUE.read_text().splitlines() if QUEUE.exists() else []:
        if ln.startswith("## ["):
            sug = ln[4:ln.find("]")]
        elif ln.startswith(("Done:", "Skipped")) and sug:
            out[sug] = ln
    return ideas.marks() | out  # a commit naming [<id>] marks it too


def write_queue() -> Path:
    """data/implement_queue.md: the drill changes he accepted, oldest review first; an entry's
    'Done: ...' or 'Skipped ...' line (Claude marks it so) survives a rewrite, and a finished
    entry keeps only its title and that line (the file stays under the 15000-byte cap)."""
    done = _done()
    lines = ["# Drill changes kuhy accepted (coach.sessionreview): implement each, then mark it done here", ""]
    for r in reversed(load()):
        for c in ((r.get("review") or {}).get("drill_changes") or []):
            if c.get("choice") in ("implement", "change"):
                lines.append(f"## [{c['id']}] {c.get('drill')}: {c.get('title')}")
                if c["id"] in done:
                    lines += [done[c["id"]], ""]
                    continue
                lines += [f"Change: {c.get('change')}", f"Why: {c.get('why')}"]
                lines += [f"kuhy's changes: {c['note']}"] if c["choice"] == "change" and c.get("note") else []
                lines.append("")
    QUEUE.write_text("\n".join(lines))
    return QUEUE


def main(argv: list[str] | None = None) -> int:
    i = (argv if argv is not None else sys.argv[1:])[0]
    rec = next((r for r in reversed(history.load()) if sid(r) == i), None)
    if rec is None:
        return 1
    settle()
    review(rec)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
