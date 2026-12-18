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

import json
import subprocess
import sys
import time
from pathlib import Path

from coach import history, ideas, inputs, moments, peekserver, recording, serverdrills, video
from coach.inputrec import INPUTS
from coach.paths import ROOT, videos_dir

REVIEWS = ROOT / "data" / "reviews"
DECISIONS = ROOT / "data" / "suggestions.json"
QUEUE = ROOT / "data" / "implement_queue.md"
VIDEOS = videos_dir()
DRILLS = ROOT / "drills" / "drills.json"
CLAUDE = Path.home() / ".local" / "bin" / "claude"
MIN_S = 60          # a shorter session gets no review
FRAMES = 12
WAIT_S = 90         # for the video and the server to stop
CLAUDE_S = 1200
CHOICES = ("implement", "change", "skip")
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
    """The session's screen video: started from 2 min before to its end."""
    lo, hi = rec["started"] - 120, rec["ended"] + 5
    hits = [f for f in sorted(VIDEOS.glob("*.mkv")) if _stamped(f, "%Y-%m-%d_%H%M%S", lo, hi, slice(0, 17))]
    return hits[-1] if hits else None


def find_demo(rec: dict) -> Path | None:
    """The session's GOTV demo in demos/drills/ (cs2coach_<plugin>_<YYYYmmdd_HHMMSS>.dem);
    None (and deleted) if he played no rep (recording.kept)."""
    lo, hi = rec["started"] - 120, rec["ended"] + 5
    hits = [f for f in sorted(recording.DRILL_DEMOS.glob("cs2coach_*.dem"))
            if _stamped(f, "%Y%m%d_%H%M%S", lo, hi, slice(-15, None))]
    return recording.kept(rec, hits[-1]) if hits else None


def duration(mkv: Path) -> float | None:
    """The video's length in seconds (ffprobe); None if unreadable."""
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     str(mkv)], capture_output=True, text=True, timeout=60, check=False).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def frames(mkv: Path, out: Path, n: int = FRAMES) -> list[dict]:
    """n frames spread over the video, 960 px wide, each with its time:
    [{"file", "t": seconds into the video}] (Claude's moments cite these t)."""
    dur = duration(mkv)
    if not dur:
        return []
    out.mkdir(parents=True, exist_ok=True)
    shots = []
    for k in range(n):
        t, f = round((k + 0.5) * dur / n, 1), out / f"f{k + 1:02d}.jpg"
        try:  # -ss before -i: a keyframe seek, no decoding of the whole video
            subprocess.run(["nice", "-n", "19", "ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(mkv),
                            "-frames:v", "1", "-vf", "scale=960:-1", str(f)], capture_output=True, timeout=120,
                           check=False)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if f.is_file():
            shots.append({"file": str(f), "t": t})
    return shots


def demo_numbers(demo: Path | None) -> dict | None:
    """His shooting in the demo (coach.analyze), the parts a drill has; None if unreadable."""
    if demo is None:
        return None
    try:
        from coach import analyze, ingest
        a = analyze.analyze(demo, ingest.steamid64())
    except Exception:  # noqa: BLE001  (a drill demo may lack what a match has)
        return None
    keys = ("kills", "deaths", "hs_pct", "shots", "moving_shots_pct", "first_shots", "moving_first_shots_pct",
            "kill_weapons")
    return {k: a.get(k) for k in keys}


def _drill(drill: str) -> dict | None:
    try:
        return next((d for d in json.loads(DRILLS.read_text())["drills"] if d["id"] == drill), None)
    except (OSError, ValueError, KeyError):
        return None


def brief(rec: dict, shots: list[dict]) -> dict:
    """Everything Claude gets about the session."""
    logs = sorted(f for f in INPUTS.glob("*.csv.gz") if f.stat().st_mtime >= rec["started"] - 60) \
        if INPUTS.exists() else []
    same = [r for r in history.load() if r.get("drill") == rec.get("drill") and r.get("started") != rec.get("started")]
    demo = find_demo(rec)
    wins = (rec.get("evidence") or {}).get("wins")  # on the map (older records: the whole session)
    wins = [tuple(w) for w in wins] if isinstance(wins, list) else [(rec["started"], rec["ended"])]
    reps = serverdrills.rep_windows(rec.get("drill"), rec.get("rows") or [])  # live reps only (pick 1797509004-2)
    d = _drill(str(rec.get("drill")))
    knife = (d or {}).get("min_shots") == 0  # no shooting: a click is a knife swing (1797515461-6)
    return {"session": rec, "drill": d,
            # menu and Steam clicks are no first shots (a DM never queued read as 100 % stopped)
            "first_shots": inputs.analyze_log_window(logs, reps or wins) if wins and not knife else None,
            "first_shots_note": "not measured: he was never on the drill map" if not wins
            else "knife, not counted: a drill without shooting" if knife
            else "his reps only, not shots while loading or between reps" if reps else None,
            "demo": {"file": str(demo), "numbers": demo_numbers(demo)} if demo else None,
            "frames": shots,
            "before": [{k: r.get(k) for k in ("date", "why", "minutes", "evidence")} for r in same[-5:]]}


def prompt(b: dict) -> str:
    return ("You are kuhy's CS2 coach. Review the practice session below. The rows are the drill "
            "plugin's reps; first_shots is his key log (moving vs stopped first shots); frames are "
            "stills of his screen video (file, t): Read them. You may read the repo (plugins/, coach/, drills/) "
            "to see how the drill works. Say what he did right, what he did wrong, what to improve, "
            "which drills to do next, and concrete changes to the DRILLS themselves (rules, maps, "
            "scoring, systems) that would train him better. Be specific, cite numbers. "
            + moments.ASK + " Answer with "
            f"ONE JSON object only, no prose around it, shaped: {SHAPE}\n\nSESSION:\n"
            + json.dumps(b, default=str))


def ask(text: str) -> dict | None:
    """Claude headless, read-only; the JSON object of its answer, or None."""
    try:
        out = subprocess.run([str(CLAUDE), "-p", text, "--output-format", "json",
                              "--allowedTools", "Read", "Glob", "Grep",
                              "--disallowedTools", "Edit", "Write", "Bash", "NotebookEdit"],
                             cwd=ROOT, capture_output=True, text=True, timeout=CLAUDE_S, check=False)
        res = json.loads(out.stdout)["result"]
        r = json.loads(res[res.index("{"):res.rindex("}") + 1])
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None
    return r if isinstance(r, dict) else None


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
    mkv = find_video(rec)
    dur = duration(mkv) if mkv else None
    bad = video_problem(rec, dur) if mkv else None
    mkv = None if bad else mkv
    shots = frames(mkv, REVIEWS / i) if mkv else []
    prior = ideas.earlier(load(), _done(), skip=i)  # no repeats of earlier ideas, none against them
    r = ask(prompt(brief(rec, shots) | ({"video_note": bad} if bad else {})) + ideas.context(prior))
    if r is not None:  # each drill change gets an id his pick refers to
        new = ideas.dedupe([c for c in r.get("drill_changes") or [] if isinstance(c, dict)], prior)
        r["drill_changes"] = [c | {"id": f"{i}-{n}"} for n, c in enumerate(new)]
        r["moments"] = moments.clean(r.get("moments"), dur) if mkv else []
    head = {"id": i, "drill": rec.get("drill"), "date": rec.get("date"), "started": rec.get("started"),
            "video": str(mkv) if mkv else None, "video_s": dur, "video_note": bad, "demo": str(find_demo(rec) or "") or None, "made": time.time()}
    f = _write(i, head | ({"status": "done", "review": r} if r else {"status": "failed"}))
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


def load() -> list[dict]:
    """Every review, newest first, each drill change with his choice ("choice", "note")."""
    dec = decisions()
    out = []
    for f in sorted(REVIEWS.glob("*.json"), reverse=True) if REVIEWS.exists() else []:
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
