"""Every test: the drill server's marker lives in a temp dir, so no test can stop kuhy's live
server. test_practice's abort ran the real peekserver.stop(): the marker existed while a drill
ran, so each commit and push (the hooks run the suite) killed it ("app id invalid" on join).
Nor can one write to his session history (coach.history.HISTORY) or phone minutes (coach.phoneminutes) or his reports (coach.review),
read his Steam token or reach Steam (coach.matchfetch: no token, so nothing to fetch), or click
his CS2's menu (coach.dmqueue: a DM start would queue him), nor play a sound or keep his DM
warning's, block's or console's state (coach.dmwarn, coach.dmrun, coach.dmblock, coach.dmconsole, coach.dmwatch, coach.dmrequeue), nor watch or restart his video (coach.dmvideo), nor press a key in his CS2 (coach.rmspawn), nor post a task to his
todoImplementer board (coach.ideas), nor ask his real lock what it is owed (coach.lockdays) or write its ledger (coach.ledger), nor
pop a notification on his desktop (coach.pluginready), nor note his time out of CS2 (coach.dmaway), nor rate or revert his changes (coach.changes, coach.changerevert), nor follow his Claude pause or live usage (coach.claudegate). Nor does a test's git
reach the real repo: a commit hook sets GIT_DIR, which wins over -C, so a test's `git init` in a temp dir made the shared
repo bare and committed to the branch being shipped (2026-12-22)."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from coach import (
    aborting,
    automatch,
    changerevert,
    changes,
    claudegate,
    cliplock,
    clipyield,
    dmaway,
    dmblock,
    dmconsole,
    dmdrill,
    dmrequeue,
    dmrun,
    dmvideo,
    dmwarn,
    dmwatch,
    earlycs2,
    excused,
    gsikeep,
    lanes,
    launch,
    ledger,
    dmqueue,
    history,
    ideamarks,
    ideas,
    lockdays,
    matchfetch,
    matchqueue,
    menujoin,
    nadedeaths,
    peekserver,
    phoneminutes,
    plan,
    pluginready,
    dmstripstart,
    practice,
    recording,
    rejoin,
    review,
    reviewask,
    reviewplan,
    rmactive,
    rmgun,
    rmladder,
    rmspawn,
    roundclips,
    roundreview,
    gui_data,
    heartbeat,
    keyrec,
    sessionreview,
    skipped,
    startstages,
    steamlogin,
)

for _k in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[_k]


@pytest.fixture(autouse=True)
def _no_live_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(peekserver, "MARK", tmp_path / "peekserver.json")
    monkeypatch.setattr(aborting, "STAMP", tmp_path / "aborted")  # nor abort his drill's start
    monkeypatch.setattr(aborting, "STARTING", tmp_path / "starting.lock")
    monkeypatch.setattr(aborting, "INPUTS", tmp_path / "abort_inputs")  # nor read his key log
    monkeypatch.setattr(aborting, "close", lambda started: None)  # nor close his CS2 (tests/test_aborting.py lifts it)
    monkeypatch.setattr(rejoin, "stop_joins", lambda: None)  # nor end his drill's join
    monkeypatch.setattr(rejoin, "ask_steam", lambda drill: None)  # nor ask his Steam for CS2
    monkeypatch.setattr(earlycs2, "cold", lambda: False)  # nor before a server boot (tests/test_earlycs2.py lifts it)
    monkeypatch.setattr(earlycs2, "FILE", tmp_path / "early_cs2")
    monkeypatch.setattr(gsikeep, "KEEP_S", 0.0)  # tests post at once, then fake the times: keep every post
    monkeypatch.setitem(sessionreview.WHY, "error", None)  # the last ask()'s error is module state
    monkeypatch.setattr(cliplock, "LOCK", tmp_path / "clips.lock")  # never his clip recorder's lock
    monkeypatch.setattr(clipyield, "clear", lambda wait=0: True)  # nor signal his clip CS2 (tests/test_clipyield.py lifts it)
    monkeypatch.setattr(roundclips, "CLIPS", tmp_path / "clips")  # nor his recorded clips or its work files
    monkeypatch.setattr(roundclips, "WORK", tmp_path / "clipwork")
    monkeypatch.setenv("CS2COACH_SERVER_HOME", str(tmp_path / "srv"))  # no plugin file on his server (played.json)
    monkeypatch.setattr(history, "HISTORY", tmp_path / "history.jsonl")
    monkeypatch.setattr(phoneminutes, "FILE", tmp_path / "phone_minutes.json")
    monkeypatch.setattr(startstages, "FILE", tmp_path / "start_stages.json")  # nor note a start of his
    monkeypatch.setattr(excused, "FILE", tmp_path / "excused.json")
    monkeypatch.setattr(dmstripstart, "launch", lambda: None)  # never his strip over CS2 (tests/test_dmstrip.py lifts it)
    monkeypatch.setattr(review, "REPORTS", tmp_path / "reports")
    # never move the drill server's demos (tests/test_recording.py lifts it)
    monkeypatch.setattr(recording, "_csgo", lambda: None)
    monkeypatch.setattr(dmdrill, "_logs_dir", lambda: None)  # his CS2's local game logs
    monkeypatch.setattr(rmladder, "log_files", lambda since: [])  # nor its spray lines (tests/test_rmladder.py)
    monkeypatch.setattr(rmgun, "PTR", tmp_path / "spray_ladder.json")  # nor his ladder pointers
    monkeypatch.setattr(rmactive, "samples", lambda: [])  # nor his live session's GSI samples (coach.rmactive)
    monkeypatch.setattr(rmspawn, "cfg_dir", lambda: None)  # nor his Recoil Master hook (tests/test_rmspawn.py)
    monkeypatch.setattr(rmspawn, "SPOT", tmp_path / "spray_spot.json")
    monkeypatch.setattr(rmspawn, "STATE", tmp_path / "rmspawn.json")
    monkeypatch.setattr(dmqueue, "run", lambda started, disconnect: "off")  # no clicks in his CS2
    monkeypatch.setattr(dmqueue, "_spawn", lambda cmd: None)  # nor from a detached queue
    monkeypatch.setattr(dmqueue, "STATE", tmp_path / "dmqueue.json")
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last_gsi.json")
    monkeypatch.setattr(menujoin, "started_at", lambda: None)  # nor when his CS2 started (tests/test_menujoin.py)
    monkeypatch.setattr(dmqueue, "SAMPLES", tmp_path / "active_samples.jsonl")
    monkeypatch.setattr(dmrequeue, "STATE", tmp_path / "dmrequeue.json")  # nor his queue's restarts
    monkeypatch.setattr(dmwarn, "STATE", tmp_path / "dmwarn.json")
    monkeypatch.setattr(dmwarn, "_play", lambda *a: None)  # no sound on his desktop
    monkeypatch.setattr(dmrun, "STATE", tmp_path / "dmrun.json")
    monkeypatch.setattr(dmblock, "STATE", tmp_path / "dmblock.json")  # the block's queue and nudges
    monkeypatch.setattr(dmconsole, "STATE", tmp_path / "dmconsole.json")  # nor write his DM console
    monkeypatch.setattr(dmconsole, "LOG", tmp_path / "dmstrip.log")
    monkeypatch.setattr(dmwatch, "STATE", tmp_path / "dmwatch.json")  # nor his strip's counts
    monkeypatch.setattr(dmwatch, "LOCK", tmp_path / "dmstrip.lock")  # nor look at his strip's lock
    monkeypatch.setattr(dmblock, "_send", lambda head, body: None)
    monkeypatch.setattr(dmaway, "front", lambda: True)  # not his X desktop
    monkeypatch.setattr(dmaway, "STATE", tmp_path / "dmaway.json")  # nor keep his time out of CS2
    monkeypatch.setattr(matchqueue, "read", lambda: None)  # nor his CS2's GO button
    monkeypatch.setattr(dmvideo, "STATE", tmp_path / "dmvideo.json")
    monkeypatch.setattr(dmvideo, "VIDEOS", tmp_path / "videos")  # not his videos
    monkeypatch.setattr(dmvideo.video, "restart", lambda: None)  # nor his recorder
    monkeypatch.setattr(rmspawn, "_press", lambda cmd: True)  # no key in his CS2 (tests/test_rmspawn.py lifts it)
    monkeypatch.setattr(claudegate, "PAUSE", tmp_path / "claude_pause.json")  # not his pause (coach.claudegate)
    monkeypatch.setattr(claudegate, "PROBE", tmp_path / "usage-probe.json")  # nor the board's live usage reading
    # no real review job (systemd-run, claude), no writes to his reviews and choices
    monkeypatch.setattr(sessionreview, "queue", lambda rec: False)
    monkeypatch.setattr(roundreview, "queue", lambda i: False)  # nor Claude's read of a round review
    monkeypatch.setattr(roundreview, "MATCHES", tmp_path / "matches")
    monkeypatch.setattr(reviewplan, "queue", lambda: False)  # nor the week's plan across them (coach.reviewplan)
    monkeypatch.setattr(reviewplan, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(gui_data, "DATA", tmp_path / "tracker.json")  # never his tracker (its round reviews)
    monkeypatch.setattr(ideas, "BOARD", "http://127.0.0.1:9")  # never his todoImplementer board
    monkeypatch.setattr(ideas, "TASK", tmp_path / "ideas_task.json")
    monkeypatch.setattr(ideamarks, "marks", dict)  # not his repo's commit marks
    monkeypatch.setattr(ideamarks, "unshipped", lambda done: {})  # nor its branches'
    monkeypatch.setattr(plan, "PLANS", tmp_path / "plans")  # nor his plans' ideas (coach.plan)
    for k in ("REVIEWS", "DECISIONS", "QUEUE"):
        monkeypatch.setattr(sessionreview, k, tmp_path / "reviews" / k.lower())
    monkeypatch.setattr(reviewask, "REVIEWS", tmp_path / "reviews" / "reviews")  # its inputs, failed.txt
    monkeypatch.setattr(lanes, "REVIEWS", tmp_path / "main" / "reviews")  # not his reviews (coach.lanes.count)
    monkeypatch.setattr(recording, "DRILL_DEMOS", tmp_path / "drill_demos")
    monkeypatch.setattr(matchfetch, "DATA", tmp_path / "mf")  # his Steam token, the fetch state
    for k in ("TOKEN", "STATE", "ACTIVE"):
        monkeypatch.setattr(matchfetch, k, tmp_path / "mf" / k.lower())
    monkeypatch.setattr(steamlogin, "_LOGIN", {"state": "idle"})
    monkeypatch.setattr(steamlogin, "_RUN", {"n": 0})
    monkeypatch.setattr(lockdays, "GUARD", [str(tmp_path / "no-guard")])  # the lock can't say
    monkeypatch.setattr(ledger, "LEDGER", tmp_path / "guard" / "ledger.json")  # never his lock's ledger
    monkeypatch.setattr(ledger, "KEY_FILE", tmp_path / "no-key")
    monkeypatch.setattr(lockdays, "_CACHE", {})
    monkeypatch.setattr(pluginready, "_send", lambda head, body: None)  # no notification on his desktop
    monkeypatch.setattr(heartbeat, "FILE", tmp_path / "inputrec_beat.json")  # nor his key recorder's heartbeat
    monkeypatch.setattr(keyrec, "_restart", lambda: None)  # nor its unit restarted (tests/test_keyrec.py lifts it)
    monkeypatch.setattr(launch, "map_weights", lambda: {})  # not his matches (tests/test_map_pick.py)
    # GSI's map as this process saw it: each test starts as a fresh coach (no map arrived yet)
    monkeypatch.setattr(automatch, "ARRIVED", {"posts": 0, "map": None, "t": None})
    monkeypatch.setattr(changes, "RATINGS", tmp_path / "change_ratings.json")  # never his ratings (coach.changes)
    monkeypatch.setattr(changes, "REJECTED", tmp_path / "rejected_changes.jsonl")
    from coach import chatideas
    monkeypatch.setattr(chatideas, "FILE", tmp_path / "chat_ideas.json")
    monkeypatch.setattr(changes, "_CACHE", {})
    monkeypatch.setattr(changes, "_log", lambda t: "")  # nor his repo's log
    monkeypatch.setattr(changerevert, "queue", lambda sha: False)  # nor a real revert and ship
    monkeypatch.setattr(changerevert, "WORK", tmp_path / "revert")
    monkeypatch.setattr(nadedeaths, "MATCHES", tmp_path / "matches")  # not his match reports (tests/test_nadedeaths.py)
    monkeypatch.setattr(skipped, "FILE", tmp_path / "skipped_spots.jsonl")  # nor his skipped spots (coach.skipped)
