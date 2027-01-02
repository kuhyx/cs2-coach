"""The anti-rage skip's coach side (kuhy, 2026-12-19: "we need some anti rage measure for when claude comes up
with bullshit undoable drills, somethuing like "skip this specific subdrill ina drill" this shit happens in peek
drills and in trade yoru mate drills which have the bot just runnign awya from the player buty it might be
happening on toher drills too").

In game `!skip [why]` (or F9; plugins/DrillCore/Skip.cs) drops the spot he is on: no rep, no score. The plugin
names a spot by its key, session.json's "keys" (one per spot, `keys` below, in the plugin's list order), and
appends {t, drill, session, map, index, label, key, reason} to its own <plugin dir>/skipped.jsonl.
`take` copies those lines into data/skipped_spots.jsonl (the persistent list, once each) before the next session is
built; `read` leaves the skipped spots out of a drill's spot file, so the next best one takes the slot; `drop` takes
them out of a session body before the plugin gets it, so a skipped spot never comes back. Never every spot of a
session: a list that would be empty stays whole (the maps with none left are not picked: `read` in coach.peekreplay
and coach.tradepool). ASK is the session review's sentence on the skip rows.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from coach import paths

FILE = paths.main_root() / "data" / "skipped_spots.jsonl"
LISTS = ("spots", "routes")  # a session body's spot lists (flow has none)
MORE = ("spares", "previews")  # what NadeDrill appends to its spots later, in this order (Spare.cs, Preview.cs)
KEYS = ("nade", "me", "pos", "start", "target", "killer")  # what places a spot
SKIP_ME = " (skip me)"  # the label of the self-test's staged spot ends so (stage)
ONCE = ("probes", "decoy", "test_blind")  # staged on one spot only (coach.tradeswing); xhair alternates its angle spots' side

ASK = ("Rows with event \"skip\" are spots he skipped with !skip (reason: what he typed; \"label\"; \"key\"): he found "
       "them undoable or broken (a bot running away, no way to win). Never offer them again, and for each pattern "
       "(the same drill, the same kind of spot, the same reason) add a drill_change that fixes its cause. ")


def _name(s: object) -> dict:
    """What names a spot between sessions: a lineup's id, else where its people stand; never a gun, a helmet or a
    callout's name, which a later version may write another way."""
    s = s if isinstance(s, dict) else {}
    if s.get("id"):
        return {"id": s["id"]}
    at = {k: v.get("pos") if isinstance(v, dict) else v for k in KEYS if (v := s.get(k)) is not None}
    return {k: v for k, v in at.items() if v is not None} or {"label": s.get("label")}


def keys(spots: list) -> list[str]:
    """One stable key per spot."""
    return [hashlib.sha1(json.dumps(_name(s), sort_keys=True, default=str).encode()).hexdigest()[:12] for s in spots]  # nosemgrep: insecure-hash-algorithm-sha1 -- a content id or cache key, not security


def rows(path: Path | None = None) -> list[dict]:
    out = []
    try:
        lines = (path or FILE).read_text().splitlines()
    except OSError:
        return []
    for ln in lines:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def ingest(folder: Path, plugin: str, path: Path | None = None) -> list[dict]:
    """The plugin's new skipped.jsonl lines into the persistent list; the new ones."""
    have = {(r.get("plugin"), r.get("key"), r.get("t")) for r in rows(path)}
    new = [r | {"plugin": plugin} for r in rows(folder / "skipped.jsonl") if (plugin, r.get("key"), r.get("t")) not in have]
    if new:
        (path or FILE).parent.mkdir(parents=True, exist_ok=True)
        with (path or FILE).open("a") as f:
            f.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in new)
    return new


def take(folder: Path, plugin: str, mp: str, opts: dict) -> dict:
    """ingest(), and session()'s `opts`: after a crash (coach.history.resume) "start_spot" counts the crashed
    session's spots, so the ones he skipped in it (the new lines) before that spot come off it."""
    new = ingest(folder, plugin)
    at = opts.get("start_spot") or 0
    before = sum(r.get("map") == mp and r.get("index", at) < at - 1 for r in new)
    return opts | {"start_spot": at - before} if before else opts


def gone(plugin: str, mp: str, path: Path | None = None) -> set[str]:
    return {r["key"] for r in rows(path) if r.get("plugin") == plugin and r.get("map") == mp and r.get("key")}


def read(plugin: str, mp: str, f: Path) -> list[dict]:
    """The spots of the drill's spot file `f` less the skipped ones (maybe none); a staged file, not in data/ (a
    self-test's), whole."""
    spots = json.loads(f.read_text())
    away = gone(plugin, mp) if paths.ROOT / "data" in f.parents else set()
    return [s for s, k in zip(spots, keys(spots), strict=True) if k not in away] if away else spots


def stage(plugin: str, body: dict) -> dict:
    """A self-test's `body` with one more spot, a copy of a spot next to it: before the last one, so the session goes
    on after it (nades: the last, its other spots' staged throws go by their number). Its bot !skips it mid-rep, once
    the e2e's hot reload is over (DrillCore Skip.cs PollTestSkip); every other spot is played as ever."""
    name = next((n for n in LISTS if body.get(n)), None)
    if name is None:
        return dict(body)
    ss = body[name]
    at = len(ss) if plugin == "NadeDrill" else max(1, len(ss) - 1)
    of = ss[0] if plugin == "NadeDrill" else ss[-1 if plugin == "SprayDrill" else at - 1]  # spray's nearest is a blocked one
    me = {k: v for k, v in of.items() if k not in ONCE} | {"id": "e2e-skip", "label": f"{of.get('label', '')}{SKIP_ME}"}
    return body | {name: [*ss[:at], me, *ss[at:]]}


def drop(plugin: str, mp: str, body: dict, test: bool = False) -> dict:
    """`body` without the skipped spots, and its "keys" (what the plugin's skip rows name them by). A crashed
    session's plan (coach.naderesume) keeps its order for the plugin's state: "gone" lists the skipped (0-based)."""
    out, ks = stage(plugin, body) if test else dict(body), []
    away = set() if test else gone(plugin, mp)  # a self-test plays its staged spots
    for name in LISTS + MORE:
        if isinstance(spots := out.get(name), list):
            pairs = list(zip(keys(spots), spots, strict=True))
            left = pairs if body.get("resume_of") else [p for p in pairs if p[0] not in away]
            left = left or (pairs if name in LISTS else [])
            out[name] = [s for _, s in left]
            ks += [k for k, _ in left]
    at = sorted({*(body.get("gone") or []), *(i for i, k in enumerate(ks) if k in away)}) if body.get("resume_of") else []   # naderesume.fit's too
    return out | ({"keys": ks} if ks else {}) | ({"gone": at} if at else {})
