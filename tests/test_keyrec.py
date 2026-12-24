"""coach.heartbeat and coach.keyrec: was the key recorder running (idea 1798138088-1)? No real X display, unit,
notification or data: conftest points them elsewhere, the recorder here reads a fake display on a fake clock."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import cs2ctl, dmblock, heartbeat, history, keyrec, matchnudge, pluginready, video
from coach import inputrec as IR
from coach import practice as P
from coach import sessionreview as S
from tests.test_ctl_inputrec import FakeDisplay, raw

ROOT = Path(__file__).parents[1]
RESTART = keyrec._restart  # the real one (conftest stubs it for every test)
T0 = float(time.time() // 60 * 60 - 1200)
WINS = [(T0, T0 + 600)]
ON = {"on_map": True, "gsi": True, "cs2": True}


class Clock:
    """Time that passes only in the recorder's sleeps, 1 s each."""

    def __init__(self, now: float) -> None:
        self.now = now

    def time(self) -> float:
        return self.now

    monotonic = time

    def sleep(self, _s: float) -> None:
        self.now += 1


def run(folder: Path, monkeypatch: pytest.MonkeyPatch, lo: float, hi: float, events: list | None = None) -> Path | None:
    """coach.inputrec.record for real from `lo` to `hi`, idle but for `events` at its start."""
    clock, disp = Clock(lo), FakeDisplay(events or [])
    monkeypatch.setattr(IR, "INPUTS", folder)
    monkeypatch.setattr(IR, "time", clock)
    monkeypatch.setattr(IR.display, "Display", lambda: disp)
    return IR.record(lambda: clock.now >= hi)


def test_an_idle_recorder_still_beats(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    beats: list[tuple] = []
    real = heartbeat.beat
    monkeypatch.setattr(heartbeat, "beat", lambda *a: (beats.append(a), real(*a)))
    assert run(tmp_path / "inputs", monkeypatch, T0, T0 + 60) is None  # no event: no log kept
    assert not list((tmp_path / "inputs").iterdir())
    assert [b[2] - T0 for b in beats] == [*range(0, 60, 5), 60]
    assert json.loads(heartbeat.FILE.read_text()) == {"t": T0 + 60, "start": T0, "n": 0, "up": [[T0, T0 + 60]]}


def test_a_stopped_recorder_closes_its_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """systemctl restart mid-match: main's SIGTERM handler ends record() by SystemExit."""
    was = signal.getsignal(signal.SIGTERM)
    monkeypatch.setattr(IR, "cs2_running", lambda: True)
    monkeypatch.setattr("sys.argv", ["inputrec"])
    monkeypatch.setattr(IR, "INPUTS", tmp_path / "inputs")
    monkeypatch.setattr(IR.display, "Display", lambda: FakeDisplay([raw(IR.RAW_KEY_PRESS, 5, 38)]))
    monkeypatch.setattr(FakeDisplay, "sync", lambda self: signal.setitimer(signal.ITIMER_REAL, 0.2))
    alarm = signal.signal(signal.SIGALRM, lambda *_: os.kill(os.getpid(), signal.SIGTERM))
    try:
        with pytest.raises(SystemExit):
            IR.main()
    finally:
        signal.signal(signal.SIGALRM, alarm)
        signal.signal(signal.SIGTERM, was)
    (log,) = (tmp_path / "inputs").glob("*.csv.gz")
    assert subprocess.run(["gzip", "-t", str(log)], check=False).returncode == 0
    assert json.loads(heartbeat.FILE.read_text())["n"] == 1


def test_beats_make_spans(monkeypatch: pytest.MonkeyPatch) -> None:
    assert heartbeat.spans() == []
    for t in (0, 5, 40, 45, 43):  # 35 s without one: a new span; a clock set back a little: the same one
        heartbeat.beat(0, 0, t)
    assert heartbeat.spans() == [[0, 5], [40, 45]]
    heartbeat.beat(0, 0, 2 * heartbeat.KEEP_S)  # the last one before it stays, however old
    assert heartbeat.spans() == [[40, 45], [2 * heartbeat.KEEP_S] * 2]
    heartbeat.FILE.write_text("{")
    assert heartbeat.spans() == []
    monkeypatch.setattr(heartbeat, "FILE", heartbeat.FILE / "no" / "beat.json")  # no folder to write to
    heartbeat.beat(0, 0, 1)


@pytest.mark.parametrize(("up", "minute", "want"), [
    ([(-60, 600)], 1, "ok"), ([(-60, 600)], None, "silent"),
    ([(-60, 100), (131, 600)], 1, "down"),   # a gap early in the match, long over
    ([(-60, 100), (129, 600)], 1, "ok"),     # a restart: under 30 s
    ([(-60, 571)], 1, "ok"),                 # he quit CS2: its map time runs on up to 30 s
    ([(-60, 500)], 1, "down"), ([(-900, -800)], None, "down"), ([(20, 600)], None, "silent"),
    ([(300, 600)], 1, "ok"), ([(300, 600)], None, "down"),  # the first beat ever: input before it, an old recorder
    ([], None, "down"), ([], 1, "ok"),
])
def test_state(up: list, minute: int | None, want: str) -> None:
    minutes = set() if minute is None else {int(T0 // 60) + minute}
    assert keyrec.state([[T0 + a, T0 + b] for a, b in up], WINS, minutes) == want


def test_state_is_not_known_off_the_map() -> None:
    assert keyrec.state([[T0, T0 + 9]], [], set()) is None and keyrec.state([], [(T0, T0 + 20)], set()) is None
    assert keyrec.evidence([], [], set()) == {"inputs": False}


def test_warns_and_restarts_once(monkeypatch: pytest.MonkeyPatch) -> None:
    did: list = []
    monkeypatch.setattr(keyrec, "_restart", lambda: did.append("restart"))
    monkeypatch.setattr(pluginready, "_send", lambda head, body: did.append(head))
    now = time.time()
    ev = ON | {"wins": [[now - 300, now]]}
    a = {"drill": "match"}

    def warn(a: dict, ev: dict = ev) -> bool:
        return keyrec.warn(a, ev, lambda a: did.append("save"))
    monkeypatch.setattr(keyrec, "BOOT", now - 5)
    assert not warn(a)  # no beat yet, this coach just started mid-match
    heartbeat.beat(now - 400, 0, now - 200)
    heartbeat.beat(now - 10, 0, now - 10)
    assert not warn(a)  # a gap it came back from
    heartbeat.FILE.unlink()
    heartbeat.beat(now - 400, 0, now - 40)
    assert not warn(a, ev | {"wins": [[now - 20, now]]})  # 20 s on the map
    assert not warn({"drill": "dm"}) and not any(warn(a, ev | {k: False}) for k in ON)
    assert did == []
    assert warn(a) and not warn(a)
    assert did == ["save", "restart", keyrec.OFF] and a["recorder_t"] >= now
    heartbeat.FILE.unlink()
    monkeypatch.setattr(keyrec, "BOOT", now - 60)
    assert warn({"drill": "match"})  # it never beat at all


def test_the_restart_is_its_units(monkeypatch: pytest.MonkeyPatch) -> None:
    with mock.patch.object(video.subprocess, "Popen") as run_:
        RESTART()
    assert run_.call_args.args[0] == ["systemctl", "--user", "restart", "--no-block", "cs2-coach-inputrec.service"]


@pytest.fixture
def match(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An auto match, 10 min on Dust2 up to now, no key pressed."""
    for k, v in {"DATA": tmp_path, "ACTIVE": tmp_path / "active.json", "SAMPLES": tmp_path / "s.jsonl", "INPUTS": tmp_path / "inputs"}.items():
        monkeypatch.setattr(P, k, v)
    monkeypatch.setattr(S, "INPUTS", tmp_path / "inputs")
    monkeypatch.setattr(S, "VIDEOS", tmp_path / "videos")
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: True)
    now = time.time()
    P.ACTIVE.write_text(json.dumps({"drill": "match", "auto": True, "started": now - 600, "date": "2026-12-24", "stage": "run",
                                    "map": "de_dust2", "modes": ["competitive"], "minutes": 20}))
    P.SAMPLES.write_text("".join(json.dumps({"t": now - 600 + i * 10, "map": "de_dust2", "mode": "competitive", "me": True,
                                              "hp": 100, "phase": "live", "round": "live"}) + "\n" for i in range(61)))
    return tmp_path


@pytest.mark.parametrize(("beats", "key", "state", "why", "note"), [
    (600, False, "silent", "no_input", "no clicks"), (600, True, "silent", "no_input", "no clicks"),
    (300, False, "down", "no_key_log", "key recorder down"), (300, True, "down", "no_key_log", "key recorder down")])
def test_from_the_recorder_to_the_history_and_the_review(match: Path, monkeypatch: pytest.MonkeyPatch, beats: int, key: bool,
                                                         state: str, why: str, note: str) -> None:
    """The recorder's own value through practice.evidence, matchnudge (idle_s) and matchidle (why). `key`: one press in
    the menu before the match, so a key log is there: both follow "recorder", not "inputs"."""
    now = time.time()
    run(match / "inputs", monkeypatch, now - 620, now - 600 + beats, [raw(IR.RAW_KEY_PRESS, 5, 38)] if key else [])
    row = history.record(P.ACTIVE, "dropped", P.evidence)
    ev = row["evidence"]
    assert (ev["recorder"], ev["inputs"], ev["shots"], row["why"]) == (state, key, 0, why)
    assert ev.get("idle_s") == (pytest.approx(600, abs=2) if state == "silent" else None)
    b = S.brief(history.load()[-1])
    assert (b["first_shots"], b["first_shots_note"]) == (None, note)


@pytest.mark.parametrize(("beats", "told"), [(600, matchnudge.HEAD), (300, keyrec.OFF)])
def test_the_upkeep_tells_him_in_an_auto_match(match: Path, monkeypatch: pytest.MonkeyPatch, beats: int, told: str) -> None:
    """No input with the recorder running: he is idle. With it off: only that it is off."""
    sent: list[str] = []
    monkeypatch.setattr(pluginready, "_send", lambda head, body: sent.append(head))
    monkeypatch.setattr(dmblock, "_send", lambda head, body: sent.append(head))
    run(match / "inputs", monkeypatch, time.time() - 620, time.time() - 600 + beats)
    P._tick()
    P._tick()
    assert sent == [told] and ("recorder_t" in P._load_active()) == (told == keyrec.OFF)


def test_why() -> None:
    assert keyrec.why({}) is None and keyrec.why({"evidence": {"shots": 0}}) is None  # an older record
    assert keyrec.why({"evidence": {"recorder": "ok", "shots": 3}}) is None


def test_run_sh_restarts_the_recorder_for_its_new_code_only(tmp_path: Path) -> None:
    for f in ("coach/inputrec.py", "coach/heartbeat.py", "coach/cs2procs.py", "coach/paths.py", "systemd/cs2-coach-inputrec.service", "coach/keyrec.py"):
        (tmp_path / f).parent.mkdir(exist_ok=True)
        (tmp_path / f).touch()
        os.utime(tmp_path / f, (1, 1))

    def step() -> str:
        return subprocess.run(["bash", "-euc", 'systemctl() { echo "$*"; }; source "$1/scripts/stamps.sh"; source "$1/scripts/keyrec_step.sh"; restart_keyrec',
                               "_", str(ROOT)], env={"PATH": os.environ["PATH"], "REPO": str(tmp_path), "STAMPS": str(tmp_path / "st")},
                              capture_output=True, text=True, check=True).stdout
    restarted = "--user restart cs2-coach-inputrec.service\nrestarted the key recorder\n"
    assert step() == restarted and step() == ""
    later = time.time() + 5
    os.utime(tmp_path / "coach/keyrec.py", (later, later))
    assert step() == ""
    os.utime(tmp_path / "coach/heartbeat.py", (later, later))
    assert step() == restarted
    assert (ROOT / "run.sh").read_text().index("\n    restart_keyrec\n") < (ROOT / "run.sh").read_text().index("restart cs2-coach-gui.service")
