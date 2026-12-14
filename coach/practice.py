"""Drill sessions started by the app and verified by the game.

Flow: start(drill) launches CS2 straight into the drill (map + cfg) and opens a
session. While it runs, CS2's Game State Integration (GSI) posts map, mode and
kill counts to /api/gsi, and coach.inputrec keeps recording keyboard/mouse.
finish() checks the evidence and logs the session only if the game shows the
drill was really done:

  * the drill's map (or game mode) was loaded,
  * on it for >= MIN_SHARE of the drill's minutes, counting only minutes with
    keyboard/mouse input (no AFK),
  * at least the drill's min_shots first shots / clicks.

Scores: "input" (counter-strafe, from the key log of the session window),
"kills_10min" (Deathmatch kills per 10 min, from GSI), "self" (the player types
the result; the session is still only logged once verified).

Launch and console: coach.cs2ctl. Ledger rows for the lock: coach.ledger.
CLI: python -m coach.practice --install-gsi | --start DRILL | --live | --abort
"""
from __future__ import annotations

import argparse
import json
import subprocess
import threading
import time
from datetime import date
from pathlib import Path

from coach import cs2ctl, ledger, today
from coach.cs2ctl import NETCON_PORT, gsi_auth_ok, gsi_token, install_gsi  # noqa: F401  (re-exported)
from coach.inputrec import INPUTS
from coach.inputs import analyze_log_window, input_events
from coach.paths import ROOT

DATA = ROOT / "data"
ACTIVE = DATA / "active.json"
SAMPLES = DATA / "active_samples.jsonl"
MIN_SHARE = 0.8          # share of the drill's minutes that must be active on the drill map
SAMPLE_GAP = 30.0        # seconds; longer silence between GSI posts breaks "on map" time
GSI_ALIVE = 25.0         # GSI heartbeats every 10 s; older than this = game not reporting
MAX_SESSION = 3 * 3600   # abandon sessions left open longer than this
LOCK = threading.RLock()


class PracticeError(Exception):
    """Start/finish refused; .code goes to the UI, .detail is extra data."""

    def __init__(self, code: str, detail: object = None) -> None:
        super().__init__(code)
        self.code, self.detail = code, detail




def _sample(body: dict) -> dict:
    m, p, prov = body.get("map") or {}, body.get("player") or {}, body.get("provider") or {}
    st, ms = p.get("state") or {}, p.get("match_stats") or {}
    return {
        "t": time.time(), "map": m.get("name"), "mode": m.get("mode"), "phase": m.get("phase"),
        "me": bool(p.get("steamid")) and p.get("steamid") == prov.get("steamid"),
        "activity": p.get("activity"), "kills": ms.get("kills"), "deaths": ms.get("deaths"),
        "rk": st.get("round_kills"), "rhs": st.get("round_killhs"),
    }


def on_gsi(body: dict) -> None:
    """Store one GSI post while a session runs; run the drill cfg once its map is up."""
    with LOCK:
        a = _load_active()
        s = _sample(body)
        _LAST_GSI[0] = s
        if not a:
            return
        with SAMPLES.open("a") as f:
            f.write(json.dumps(s) + "\n")
        if not a.get("cfg_sent") and _on_target(a, s) and a.get("exec") and cs2ctl.netcon([f"exec {a['exec']}"]):
            a["cfg_sent"] = time.time()
            _save_active(a)


_LAST_GSI: list[dict | None] = [None]




def _sessions_of(drill: str) -> list[dict]:
    from coach.gui_data import load_tracker  # late: gui_data imports this module
    return [s for s in load_tracker()["sessions"] if s.get("drill") == drill]


def _pick(options: list, drill: str, key: str) -> object:
    """Rotate: the option used least often in this drill's sessions (ties: list order)."""
    used = [s.get(key) for s in _sessions_of(drill)]
    return min(options, key=lambda o: (used.count(o if key == "map" else o.get("id")), options.index(o)))


def _target(drill: dict) -> dict:
    """What to load and how to recognise it in GSI: {cmd, map, id, mode, exec, label}."""
    L = drill.get("launch") or {}
    t = {"exec": L.get("exec"), "mode": L.get("mode"), "map": None, "id": None, "cmd": None}
    if L.get("workshop"):
        w = _pick(L["workshop"], drill["id"], "workshop")
        ws = cs2ctl.workshop_state(w["id"])
        name = ws["map"] or w.get("map")
        if not ws["subscribed"] and not ws["map"]:
            cs2ctl.open_workshop_page(w["id"])
            raise PracticeError("subscribe", w["id"])
        if not name:
            raise PracticeError("downloading", w["id"])
        t |= {"map": name, "id": w["id"], "cmd": f"map_workshop {w['id']} {name}"}
    elif L.get("maps"):
        m = _pick(L["maps"], drill["id"], "map")
        t |= {"map": m, "cmd": f"map {m}"}
    return t


def _launch(t: dict) -> str:
    """Get CS2 onto the target. Returns how: 'launched' or 'netcon'."""
    cmds = [t["cmd"]] if t["cmd"] else []
    if cs2ctl.cs2_running():
        if not cmds:
            return "netcon" if cs2ctl.netcon_bind() else "running"
        if cs2ctl.netcon(cmds):
            return "netcon"
        raise PracticeError("restart")  # CS2 open without netcon: it must be closed first
    args = ["steam", "-applaunch", "730", "-netconport", str(NETCON_PORT)]
    if t.get("exec") and cmds:
        cmds.append(f"exec {t['exec']}")  # fallback; netcon runs it again once the map is up
    for c in cmds:
        args += ["+" + c.split()[0], *c.split()[1:]]
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return "launched"


# ---- session state

def _load_active() -> dict | None:
    try:
        return json.loads(ACTIVE.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _save_active(a: dict | None) -> None:
    DATA.mkdir(exist_ok=True)
    if a is None:
        ACTIVE.unlink(missing_ok=True)
        SAMPLES.unlink(missing_ok=True)
        return
    tmp = ACTIVE.with_suffix(".tmp")
    tmp.write_text(json.dumps(a, indent=1))
    tmp.replace(ACTIVE)


def _samples() -> list[dict]:
    if not SAMPLES.exists():
        return []
    out = []
    for ln in SAMPLES.read_text().splitlines():
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def _on_target(a: dict, s: dict) -> bool:
    if a.get("mode"):
        return s.get("mode") == a["mode"]
    want, got = a.get("map"), str(s.get("map") or "")
    if not want or not got:
        return False
    return got == want or got.endswith("/" + want) or (a.get("id") is not None and str(a["id"]) in got)


def _drill(drill_id: str) -> dict:
    from coach.gui_data import plan
    for d in plan()["drills"]:
        if d["id"] == drill_id:
            return d
    raise PracticeError("drill")


def start(drill_id: str) -> dict:
    with LOCK:
        a = _load_active()
        if a:
            raise PracticeError("busy", a["drill"])
        d = _drill(drill_id)
        t = _target(d)
        how = _launch(t)
        a = {"drill": d["id"], "started": time.time(), "date": date.today().isoformat(), "how": how,
             "map": t["map"], "id": t["id"], "mode": t["mode"], "exec": t["exec"], "stage": "run",
             "minutes": today.minutes_for(d["id"]) or d["minutes"]}
        _save_active(a)
        SAMPLES.write_text("")
        if how == "netcon" and t["exec"] and not t["cmd"]:
            a["cfg_sent"] = time.time() if cs2ctl.netcon([f"exec {t['exec']}"]) else None
            _save_active(a)
        return a


def abort() -> None:
    with LOCK:
        _save_active(None)


# ---- evidence

def _windows(a: dict, samples: list[dict], now: float) -> list[tuple[float, float]]:
    """Time spans on the drill map, from consecutive on-target GSI samples."""
    out: list[tuple[float, float]] = []
    prev: dict | None = None
    for s in samples:
        if prev and _on_target(a, prev) and s["t"] - prev["t"] <= SAMPLE_GAP:
            end = s["t"]
            if out and abs(out[-1][1] - prev["t"]) < 1e-6:
                out[-1] = (out[-1][0], end)
            else:
                out.append((prev["t"], end))
        prev = s
    if prev and _on_target(a, prev):  # still there: count up to the heartbeat window
        end = min(now, prev["t"] + SAMPLE_GAP)
        if out and abs(out[-1][1] - prev["t"]) < 1e-6:
            out[-1] = (out[-1][0], end)
        elif end > prev["t"]:
            out.append((prev["t"], end))
    return out


def _input_logs(since: float) -> list[Path]:
    if not INPUTS.exists():
        return []
    return sorted(p for p in INPUTS.glob("*.csv.gz") if p.stat().st_mtime >= since)


def _inside(t: float, wins: list[tuple[float, float]]) -> bool:
    return any(a <= t <= b for a, b in wins)


def _kill_counts(a: dict, samples: list[dict]) -> tuple[int, int]:
    """Kills and headshot kills on target: sum of positive steps (counters reset per match/round)."""
    kills = hs = 0
    prev_k = prev_hs = None
    for s in samples:
        if not s.get("me") or not _on_target(a, s):
            prev_k = prev_hs = None
            continue
        k, h = s.get("kills"), s.get("rhs")
        if isinstance(k, int) and isinstance(prev_k, int) and k > prev_k:
            kills += k - prev_k
        if isinstance(h, int) and isinstance(prev_hs, int) and h > prev_hs:
            hs += h - prev_hs
        prev_k, prev_hs = k, h
    return kills, hs


def evidence(a: dict, now: float | None = None) -> dict:
    now = now or time.time()
    d = _drill(a["drill"])
    samples = _samples()
    wins = _windows(a, samples, now)
    on_map_s = sum(b - x for x, b in wins)
    logs = _input_logs(a["started"] - 60)
    minutes: set[int] = set()
    shots = 0
    for t, kind, code in input_events(logs, a["started"], now):
        if not _inside(t, wins):
            continue
        minutes.add(int(t // 60))
        if kind == "b+" and code == "1":
            shots += 1
    kills, hs = _kill_counts(a, samples)
    need_min = round((a.get("minutes") or d["minutes"]) * MIN_SHARE, 1)
    active_min = len(minutes)
    last = samples[-1] if samples else None
    ev = {
        "elapsed_s": round(now - a["started"]), "on_map_min": round(on_map_s / 60, 1),
        "active_min": active_min, "need_min": need_min, "shots": shots, "need_shots": d.get("min_shots", 0),
        "kills": kills, "hs": hs, "inputs": bool(logs),
        "gsi": bool(last) and now - last["t"] <= GSI_ALIVE, "on_map": bool(last) and _on_target(a, last),
        "seen_map": any(_on_target(a, s) for s in samples), "cs2": cs2ctl.cs2_running(),
    }
    ev["ok_time"] = active_min >= need_min
    ev["ok_shots"] = shots >= ev["need_shots"]
    ev["verified"] = ev["seen_map"] and ev["ok_time"] and ev["ok_shots"]
    ev["score"] = _score(d, a, logs, wins, on_map_s, kills)
    return ev


def _score(d: dict, a: dict, logs: list[Path], wins: list[tuple[float, float]], on_map_s: float, kills: int) -> float | None:
    kind = d.get("score", "self")
    if kind == "kills_10min":
        return round(kills * 600 / on_map_s, 1) if on_map_s >= 60 else None
    if kind == "input":
        r = analyze_log_window(logs, wins)
        return r.get(d["metric"]) if r and r.get("first_shots", 0) >= d.get("min_first_shots", 30) else None
    return None


# ---- finish

def _credit(a: dict, ev: dict) -> None:
    """Signed ledger row for the lock, once per session, as soon as it is verified."""
    if not a.get("credited") and ledger.credit(a, ev):
        a["credited"] = time.time()
        _save_active(a)


def finish(value: object = None) -> dict:
    """Log the running session if verified. Self-scored drills need `value` once verified."""
    from coach.gui_data import BadRequest, load_tracker, save_tracker
    with LOCK:
        a = _load_active()
        if not a:
            raise PracticeError("none")
        d = _drill(a["drill"])
        ev = a["evidence"] if a.get("stage") == "score" else evidence(a)
        if not ev["verified"]:
            raise PracticeError("unverified", ev)
        _credit(a, ev)
        score = ev["score"]
        if d.get("score", "self") == "self":
            if value in (None, ""):
                a["stage"], a["evidence"] = "score", ev  # freeze the evidence, wait for the number
                _save_active(a)
                raise PracticeError("score", ev)
            try:
                score = float(value)  # type: ignore[arg-type]
            except (TypeError, ValueError) as e:
                raise BadRequest("value") from e
        if score is None:
            raise PracticeError("noscore", ev)
        t = load_tracker()
        keep = ("on_map_min", "active_min", "shots", "kills", "hs")
        t["sessions"].append({"drill": d["id"], "date": a["date"], "value": score, "verified": True,
                              "map": a.get("map") or a.get("mode"), "workshop": a.get("id"),
                              "evidence": {k: ev[k] for k in keep}})
        save_tracker(t)
        _save_active(None)
        return {"logged": score, "evidence": ev}


def live() -> dict | None:
    with LOCK:
        a = _load_active()
        if not a:
            return None
        ev = a["evidence"] if a.get("stage") == "score" else evidence(a)
        return {k: a.get(k) for k in ("drill", "started", "date", "map", "id", "mode", "how", "stage", "cfg_sent")} | {"evidence": ev}


def tick() -> None:
    """Background upkeep: auto-log finished auto-scored sessions, drop stale ones."""
    with LOCK:
        a = _load_active()
        if not a or a.get("stage") == "score":
            return
        if time.time() - a["started"] > MAX_SESSION:
            _save_active(None)
            return
        ev = evidence(a)
        if ev["verified"]:
            _credit(a, ev)  # the lock opens now, not when the player leaves the map
        left = ev["seen_map"] and not ev["on_map"]  # was on the drill map, now elsewhere or closed
        if ev["verified"] and left:
            try:
                finish()
            except PracticeError:
                pass  # self-scored: now waits for the typed result; no score: left for the player


def main() -> None:
    """CLI for the lock (cs2-guard): prints JSON; exit 3 with {"error", "detail"} when refused."""
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--install-gsi", action="store_true")
    g.add_argument("--start", metavar="DRILL")
    g.add_argument("--live", action="store_true")
    g.add_argument("--abort", action="store_true")
    a = ap.parse_args()
    if a.install_gsi:
        p = install_gsi()
        print(f"GSI cfg: {p}" if p else "CS2 not installed yet")
        return
    try:
        out = start(a.start) if a.start else live() if a.live else abort()
    except PracticeError as e:
        print(json.dumps({"error": e.code, "detail": e.detail}))
        raise SystemExit(3) from None
    print(json.dumps(out))


if __name__ == "__main__":
    main()
