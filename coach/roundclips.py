"""POV clips of his flagged rounds, recorded from the demo by a hidden headless CS2 (kuhy, 2026-12-19:
"make it so it can do it even when I am at pc without intervening with my work and not waiting me").

The clip CS2 runs inside `gamescope --backend headless` (its own Xwayland and PipeWire node, nothing
on :0), niced to 19, started as `+exec cs2coachclip` so coach.cs2procs / the shield tell it from his.
Keys go by xdotool to that nested DISPLAY only (read from the CS2 process, never empty, never :0):
the launch cfg plays the demo and binds F7 resume, F8 pause, F9 goto, F10 first person, F11 demo bar.
One gst -> ffmpeg consumer records the whole launch (a second PipeWire consumer crashed gamescope), all the
matches on that one launch (F6 plays the next demo), each clip at demo_timescale `speed` (coach.clipcut slows
it back to real time, drops the clips with too few distinct frames, and main records those again at the next
slower speed of clipcut.LADDER): 6 s before his death to 2 s after, into reports/clips/<id>/<tick>.mkv.

It never runs while his CS2 or a drill session is up and stops at once, leaving nothing, when he
starts CS2 meanwhile. data/clips.lock (coach.cliplock) makes the GSI receiver ignore the instance's
posts. The instance is SIGKILLed so CS2 never rewrites his userdata, whose files are restored anyway."""
from __future__ import annotations

import json
import re
import signal
from pathlib import Path

from coach import cliplock, clipcut, clipstatus, clipwait, cs2procs  # noqa: F401 - cs2procs: tests patch it here
from coach.clipcfg import CFGS, write_cfgs
from coach.clipio import Gone, Io, Yield  # noqa: F401 - Gone: tests and callers took it from here
from coach.clipjob import KEY_NAP, PAD, RENICE, TAIL, Job  # noqa: F401 - Job and its numbers lived here
from coach.clipwait import refuse
from coach.clipuser import restore, snapshot
from coach.paths import DEMOS, MATCHES, REPORTS, cs2_dir, main_root

ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
CLIPS = REPORTS / "clips"
WORK = main_root() / "data" / "clips"  # session.mkv, gamescope.log, fails.json
TPS, BEFORE, AFTER, DEATH_LAG = 64, 6, 2, 320  # the flag is 5 s (320 ticks) before the death
MAX_TRIES = 3  # failed launches per match before it is left alone


def clip_file(mid: str, tick) -> Path | None:
    if not ID.match(mid) or mid.startswith(".") or not str(tick).isdigit():
        return None
    f = CLIPS / mid / f"{tick}.mkv"
    return f if f.is_file() else None


def clip_url(mid: str, flag: dict) -> str | None:
    """The "clip" field of a flagged round: its mkv's URL, or None while it is not recorded."""
    return f"/api/clip/{mid}/{flag['tick']}" if clip_file(mid, flag["tick"]) else None


def start_tick(flag: dict) -> int:
    return max((flag.get("death_tick") or flag["tick"] + DEATH_LAG) - BEFORE * TPS, 0)


def _fails() -> dict:
    try:
        return json.loads((WORK / "fails.json").read_text())
    except (OSError, ValueError):
        return {}


def _bump(mid: str, n: int | None = None) -> None:
    f = _fails()
    f[mid] = f.get(mid, 0) + 1 if n is None else n
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "fails.json").write_text(json.dumps(f))


def wanted() -> list[dict]:
    """Matches with a demo on disk and flagged rounds still without a clip, newest first."""
    out, fails = [], _fails()
    for p in sorted(MATCHES.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            m = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        flags = {f["tick"]: f for f in m.get("flagged_rounds") or []}  # one clip per flag tick
        todo = [(t, start_tick(f)) for t, f in sorted(flags.items()) if not (CLIPS / p.stem / f"{t}.mkv").exists() or (CLIPS / p.stem / f"{t}.rough").exists()]
        dem = DEMOS / f"{p.stem}.dem"
        if todo and dem.is_file() and (fails.get(p.stem, 0) < MAX_TRIES or clipstatus.rested(p.stem)):
            out.append({"id": p.stem, "dem": dem, "name": re.sub(r'["\\;\n]', "", m.get("name") or ""), "clips": todo})
    first = clipstatus.priority()  # the app's "Record now" match leads
    return sorted(out, key=lambda m: m["id"] != first)


def run_batch(io: Io, todo: list[dict], cs2: Path, speed: int = clipcut.SPEED) -> tuple[int, int]:
    """Record every match's missing clips on one launch at `speed` x, cut them all at once and drop the jumpy
    ones; (the clips kept, the clips dropped)."""
    job, snap, got, started = Job(io, cs2, speed), snapshot(), [], False
    n = len(todo)  # steps: the launch (with its first demo), each further demo, each clip, the cutting
    job.prog = prog = clipstatus.Tracker([m["id"] for m in todo], 1 + (n - 1) + sum(len(m["clips"]) for m in todo) + 1)
    again = "" if speed == clipcut.LADDER[0] else f"Again at {speed}x, a clip was jumpy: "
    try:
        for i, m in enumerate(todo):
            job.where = again + (f"Match {i + 1} of {n}: " if n > 1 else "")
            if i and (why := refuse()):
                print(f"clips: stopped, {why}")
                break
            try:
                if i:
                    job.switch(m)
                else:
                    write_cfgs(job.cfg, m)
                    job.launch()
                    started = True
                    job.start_rec(job.up())
                    prog.say(f"{job.where}Capture running", True)
                got.append((m, marks := []))
                job.record(m, marks)
            except Yield:
                raise
            except Exception as e:  # noqa: BLE001 - a dead gamescope, a missing tool: no more clips this time
                print(f"clips: {m['id']}: no clips, {type(e).__name__}: {e}")
                clipstatus.note(m["id"], f"no clips, {e}")
                _bump(m["id"])
                break
        if started and job.ff:
            prog.say("Stopping the capture")
            job.stop_rec()
    finally:
        job.close()
        for n in CFGS:
            (job.cfg / f"{n}.cfg").unlink(missing_ok=True)
        restore(snap)
    cuts = [(off, CLIPS / m["id"] / f"{tick}.mkv") for m, marks in got for tick, off in marks]
    prog.say(f"{again}Cutting {len(cuts)} clips out of the recording (encoding)")
    kept, rough = clipcut.finish(io.popen, job.sess, cuts, speed, lambda t: prog.say(f"{again}{t}"))
    prog.end(f"{len(kept)} of {len(cuts)} clips recorded" + (f", {len(rough)} too jumpy" if rough else ""))
    for m, marks in got:
        files = [CLIPS / m["id"] / f"{t}.mkv" for t, _ in marks]
        n, bad = sum(f in kept for f in files), sum(f in rough for f in files)
        print(f"clips: {m['id']}: {n} of {len(m['clips'])} clips at {speed}x" + (f", {bad} too jumpy" if bad else ""))
        clipstatus.note(m["id"], f"{n} of {len(m['clips'])} clips" + (f", {bad} too jumpy" if bad else ""))
        _bump(m["id"], None if (bad and speed == 1) or not (n or bad) else 0)
    return len(kept), len(rough)


def _term(*_) -> None:
    raise SystemExit(143)  # systemctl stop: unwind through run_batch's finally (kill CS2, restore his files)


def main(io: Io | None = None) -> int:
    io = io or Io()
    signal.signal(signal.SIGTERM, _term)
    cs2 = cs2_dir()
    todo = wanted()
    if not todo or not cs2 or not (cs2.parent / "SteamLinuxRuntime_sniper").is_dir():
        clipstatus.note_pass("nothing to record" if not todo else "no CS2 install")
        clipstatus.end_pass("Nothing to record" if not todo else "No CS2 install found")
        clipstatus.clear_priority()
        return 0
    if why := refuse():
        print(f"clips: skipped, {why}")
        clipstatus.note_pass(f"aside, {why}")
        clipstatus.end_pass(f"Not now, {why}")
        clipstatus.clear_priority()
        return 0
    if not cliplock.take():
        print("clips: skipped, another recorder runs")
        clipstatus.note_pass("another recorder runs")
        clipstatus.end_pass("Another recorder runs")
        clipstatus.clear_priority()
        return 0
    try:
        for speed in clipcut.LADDER:  # a jumpy clip is recorded again, slower, on a quiet machine
            clipstatus.Tracker([m["id"] for m in todo], 1, "Waiting for a quiet machine")
            clipwait.calm(io)
            if not run_batch(io, todo, cs2, speed)[1] or not (todo := wanted()):
                break
        clipstatus.note_pass("recorded")
    except Yield as e:
        print(f"clips: {e}, left for later")
        clipstatus.note_pass(f"stopped, {e}")
        clipstatus.end_pass(f"Stopped, {e}")
    except Exception as e:  # noqa: BLE001 - a missing tool, a stuck recorder: no clips this time
        print(f"clips: no clips, {type(e).__name__}: {e}")
        clipstatus.note(todo[0]["id"], f"no clips, {e}")
        clipstatus.note_pass(f"failed, {e}")
        clipstatus.end_pass(f"Failed, {e}")
        _bump(todo[0]["id"])
    finally:
        clipstatus.end_pass("Stopped")  # a no-op when the pass closed its own record
        cliplock.drop()
        clipstatus.clear_priority()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
