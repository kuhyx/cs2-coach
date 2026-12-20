"""The changes made to a drill since he last played it, and his rating of each (kuhy, 2026-12-20: "I would like
an option to see all changes implemented since I last played the drill. I should then rate those changes
'neutral' and 'thumbs up' should be KEPT, negative one + my negative feedback should be reverted IMMEDIATELY right
inside the tutor itself"; agents implement the reviews' ideas and some are wrong, as 7d31048, idea 1797593309-7,
the flash take-back "TOO FAST: think first", undone by hand in c882342 and 2f98274).

A drill's changes: the commits on origin/main since the start of his session before his last one (a session with
active minutes; his only one when he played it once), so he sees what is new since then and what he just played
with, until he rates it. A commit is the drill's when it touches its plugin (coach.serverdrills.DRILLS), DrillCore,
its coach modules (PREFIX) or its drills/drill/<id>.json; "infra:", "Skip" and "Revert" commits are not his to
rate. The app lists them on the Today drill row ("N new"); a tap shows the whole message (/api/change/<sha>).
His rating goes to data/change_ratings.json {sha: {"rating", "note", "t", "drill", "title", "state", "why"}}: up
and neutral keep it; down needs his words, goes to data/rejected_changes.jsonl (every review's prompt reads it:
rejected()) and starts its revert at once (coach.changerevert: state "reverting", then "live" or "failed").
"""
from __future__ import annotations

import json
import re
import subprocess
import time

from coach import history, serverdrills
from coach.paths import ROOT, main_root

DATA = main_root() / "data"
RATINGS = DATA / "change_ratings.json"
REJECTED = DATA / "rejected_changes.jsonl"
RATES = ("neutral", "up", "down")
NOT_HIS = ("infra:", "Skip", "Revert")
NADES = ("coach/nade", "coach/throw", "coach/lineup", "drills/lineups/")
PREFIX = {"peeks": ("coach/peek",), "xhair": ("coach/xhair",), "strafe": ("coach/strafe",), "spray": ("coach/spray",),
          "util": ("coach/util",), "timings": ("coach/timings",), "flow": ("coach/strafeflow",),
          "trade": ("coach/trade",), "dm": ("coach/dm",), "nades": NADES, "smokes": NADES, "flashes": NADES,
          "mollies": NADES}
BODY = 4000         # characters of a message the app shows
TITLE = 120         # characters of a title
AREA = 30           # characters of a subject's area ("Flash lineups drill: ...")
REJECT_MAX = 1500   # bytes of his rejections in a review's prompt
IDEA = re.compile(r"\[(\d+-\d+)\]")
_CACHE: dict = {}


def ratings() -> dict[str, dict]:
    try:
        r = json.loads(RATINGS.read_text())
    except (OSError, ValueError):
        return {}
    return r if isinstance(r, dict) else {}


def _save(r: dict) -> None:
    RATINGS.parent.mkdir(parents=True, exist_ok=True)
    tmp = RATINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(r, indent=1))
    tmp.replace(RATINGS)


def mark(sha: str, **kw: object) -> None:
    """Set fields of `sha`'s rating (coach.changerevert's state and why)."""
    r = ratings()
    r[sha] = r.get(sha, {}) | kw
    _save(r)


def since() -> dict[str, float]:
    """drill -> the start of his session before his last one (his only one), sessions with active minutes."""
    starts: dict[str, list[float]] = {}
    for r in history.load():
        d, t = str(r.get("drill")), r.get("started")
        if d in PREFIX and isinstance(t, (int, float)) and ((r.get("evidence") or {}).get("active_min") or 0) > 0:
            starts.setdefault(d, []).append(float(t))
    return {d: sorted(ts)[-2:][0] for d, ts in starts.items()}


def mine(drill: str, files: list[str]) -> bool:
    """A commit touching these files changes `drill`."""
    sd = serverdrills.DRILLS.get(drill)
    plugin = (f"plugins/{sd.plugin}/", "plugins/DrillCore/") if sd else ()
    if plugin and any(f.startswith("plugins/") for f in files) and not any(f.startswith(plugin) for f in files):
        return False  # another drill's plugin change that touches a shared module (a peeks change in strafepeek.py)
    own = PREFIX[drill] + (f"drills/drill/{drill}.json",) + plugin
    return any(f.startswith(own) and not (drill == "strafe" and f.startswith("coach/strafeflow")) for f in files)


def _log(t: float) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "log", "origin/main", f"--since=@{int(t)}",
                               "--format=%x1e%H%x00%ct%x00%s%x00%B%x00", "--name-only"],
                              capture_output=True, text=True, check=False, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def commits(t: float) -> list[dict]:
    """The commits since `t`, newest first: {"sha", "t", "subject", "body", "files"}."""
    out = []
    for c in _log(t).split("\x1e")[1:]:
        parts = c.split("\x00", 4)
        if len(parts) == 5 and parts[1].isdigit():
            out.append({"sha": parts[0], "t": int(parts[1]), "subject": parts[2], "body": parts[3].strip(),
                        "files": parts[4].split()})
    return out


def _titles() -> dict[str, str]:
    """idea id -> its title (the session reviews', the plans')."""
    from coach import plan, sessionreview
    cs = [c for r in sessionreview.load() for c in ((r.get("review") or {}).get("drill_changes") or [])]
    return {str(c.get("id")): str(c.get("title")) for c in cs + plan.changes() if c.get("id") and c.get("title")}


def title(subject: str, titles: dict[str, str]) -> str:
    """The idea's own title when the commit names one, else its subject without the area, to its first stop."""
    ids = [i for i in IDEA.findall(subject) if i in titles]
    if ids:
        return titles[ids[0]][:TITLE]
    area, sep, rest = subject.partition(": ")
    s = IDEA.sub("", rest if sep and len(area) <= AREA and '"' not in area else subject).strip()
    s = re.split(r"\. | \(|: ", s, maxsplit=1)[0].strip()
    return s if len(s) <= TITLE else s[:TITLE - 1].rstrip() + "…"


def _head() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "origin/main"], capture_output=True, text=True,
                              check=False, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _built(starts: dict[str, float]) -> dict[str, list[dict]]:
    """drill -> its changes since its start in `starts`, newest first (no rating applied)."""
    if not starts:
        return {}
    cs = commits(min(starts.values()))
    titles = _titles() if any(IDEA.search(c["subject"]) for c in cs) else {}
    out = {}
    for d, t in starts.items():
        out[d] = [{"sha": c["sha"], "t": c["t"], "title": title(c["subject"], titles), "body": c["body"][:BODY]}
                  for c in cs if c["t"] >= t and not c["subject"].startswith(NOT_HIS) and mine(d, c["files"])]
    return out


def built() -> dict[str, list[dict]]:
    """_built, once per origin/main and his last starts (the app polls the state every few seconds)."""
    starts = since()
    key = (_head(), tuple(sorted(starts.items())))
    if _CACHE.get("key") != key:
        _CACHE.update(key=key, val=_built(starts))
    return _CACHE["val"]


def _day(t: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t))


def state() -> dict[str, dict]:
    """drill -> {"since", "items"}: his changes to rate (no body: body()), and those he rated down with their
    revert's state (reverting, live, failed and why)."""
    rated, starts, out = ratings(), since(), {}
    for d, cs in built().items():
        items = []
        for c in cs:
            r = rated.get(c["sha"])
            if r and r.get("rating") != "down":
                continue
            items.append({"sha": c["sha"], "title": c["title"], "date": _day(c["t"])} | (
                {"rating": "down", "state": r.get("state") or "reverting", "why": r.get("why") or ""} if r else {}))
        if items:
            out[d] = {"since": _day(starts[d]), "items": items}
    return out


def body(sha: str) -> str | None:
    """The whole message of one of his changes (a tap in the app), None when it is none of them."""
    return next((c["body"] for cs in built().values() for c in cs if c["sha"] == sha), None)


def _find(sha: str) -> tuple[str, dict] | None:
    return next(((d, c) for d, cs in built().items() for c in cs if c["sha"] == sha), None)


def rate(sha: str, rating: str, note: str = "") -> None:
    """His rating of change `sha`: up and neutral keep it, down (with his words) reverts it at once."""
    from coach import changerevert
    note = note.strip()[:2000]
    if rating not in RATES:
        raise ValueError(f"rating: one of {', '.join(RATES)}")
    if rating == "down" and not note:
        raise ValueError("a thumbs down needs your words: what is wrong with it")
    found = _find(sha)
    if found is None:
        raise ValueError("no such change")
    drill, c = found
    row = {"rating": rating, "note": note, "t": time.time(), "drill": drill, "title": c["title"]}
    if rating == "down":
        row |= {"state": "reverting", "why": ""}
        REJECTED.parent.mkdir(parents=True, exist_ok=True)
        with REJECTED.open("a") as f:
            f.write(json.dumps({"title": c["title"], "note": note, "sha": sha, "drill": drill,
                                "date": time.strftime("%Y-%m-%d")}) + "\n")
    mark(sha, **row)
    if rating == "down" and not changerevert.queue(sha):
        mark(sha, state="failed", why="the revert job did not start")


def rejected() -> str:
    """His thumbs-down changes for a review's prompt, newest first, at most REJECT_MAX bytes ("" for none)."""
    try:
        rows = [json.loads(ln) for ln in REJECTED.read_text().splitlines() if ln.strip()]
    except (OSError, ValueError):
        return ""
    lines, size = [], 0
    for r in reversed(rows):
        ln = f"\n- {r.get('drill')}: {r.get('title')} - {r.get('note')}"
        if size + len(ln.encode()) > REJECT_MAX:
            break
        lines.append(ln)
        size += len(ln.encode())
    return "\n\nREJECTED BY KUHY: he rated these changes down and they were reverted; never suggest them, or " \
           "anything like them, again:" + "".join(lines) if lines else ""

