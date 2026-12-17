This is `guard/` in the cs2-coach repo (merged from the old cs2-guard repo on 2026-12-14). It runs on the system python 3.14 (gatelock), not the coach's `.venv`, so it keeps its own `pyproject.toml`. Run every command below from `guard/`.

## Commands

- run: `python3 -m cs2_guard status [--at 2026-12-19T12:00]` (verdict, never locks); `python3 -m cs2_guard lock` (demo: local grab and a ✕; only on a private Xvfb)
- test: `python3 scripts/test.py` (always under xvfb-run, never the live display: `tests/conftest.py` aborts on any DISPLAY that is not an xvfb-run one); it fails below 100 % line coverage of `cs2_guard`
- lint: n/a: like focus-guard (dropped by kuhy, 2026-11-27)
- deploy: `../run.sh` (all of cs2-coach) or `./install.sh` (the lock alone) (pip --user -e as kuhy, systemd user units)

## Invariants

- Rule (kuhy, 2026-12-14): every day from `JUDGE_FROM` (2026-12-15), from 09:00, locked until the verified CS2 minutes of the day reach `quota_for(day)`: 40 Tue-Thu, 80 Mon/Fri, 130 Sat/Sun (the tutor's 15/30/50 proportions, 540 min = the plan's 9 verifiable hours a week). Free or sick day: open.
- Bank (kuhy, 2026-12-17: drills done ahead pay the days ahead, like book-guard's and tutor's banks): `_bank.balance` derives it from the signed ledger on every call, never stored. From `BANK_FROM` (2026-12-17), day by day: minutes over a day's quota are banked, a short day draws its gap, the balance stays in 0..`BANK_CAP` (540, one week). A free or sick day asks 0 (all its minutes bank). Today opens when its own minutes + the bank at midnight reach the quota ("paid ahead"). The coach's play-ahead (`coach.today.slot`) marks the drill done on its plan day; the minutes stay on the day played.
- Verified minutes: the sum of `detail.active_min` over HMAC-signed `credit` rows for the day in `~/.local/share/cs2_guard/ledger.json`, written only by cs2-coach (`coach/ledger.py`) once the game saw the session on its map/mode with its min_shots fired (GSI + input minutes; kuhy 2026-12-17: a session ended short still pays its minutes, rows marked `detail.short`), then as top-ups while the player stays on. Key `/etc/workout-locker/hmac.key`. Unreadable ledger or no key: LOCKED (fail closed). Forged rows are skipped.
- No typed override. ▶ asks the coach (`~/src/cs2-coach/.venv/bin/python -m coach.practice --start ID`, `match` for a Premier match) on a worker thread; the Tk loop never waits on the coach.
- Play phase (`_play.judge`, pure): the lock returns and the coach session is aborted when CS2 is gone > 90 s, the map is not reached in 5 min (15 min for a match), off the map > 2 min, no new active minute on the map for 4 min, CS2 not the focused window for 2 min (xdotool; unknown focus is not held against him), or the typed result is not entered in 5 min. A session ended by the coach: re-judge.
- Coach refusals `subscribe`/`downloading`/`restart` need the desktop: the lock lets go for 5 min (`run_setup`), then re-judges. Other refusals stay locked with the reason in red.
- The corner strip shows only while the game is not in front, and only on an output the visible CS2 window does not cover (a secondary one first, since CS2 opens on the primary): CS2 stays on top of everything. No free output: no strip.
- Rank 120: the last lock (`DOCS-lock-order.md`, copied in every guard repo; `test_lock_order.py`).
- Agent releases (gatelock 0.18.0, kuhy 2026-12-15): `python3 -m gatelock.agent_release` makes the lock that holds the grab step back for a Claude agent's own test run (cs2-coach's `tools/peekserver/release.py`). gatelock checks it runs under Claude Code, started after the lock, 20 min at most. No ledger is touched. Claude never lifts or weakens a lock because kuhy asks to use the PC, and never starts a release ahead of a lock or for anything but its own test.
- Test holds: `_standdown.active()` (`holds.covers("cs2")`) stands the gate down; the debt re-arms when the hold ends.
- Morning session carrot and tonight's night lockdown: the gate does not lock on that run (`_gate.gate_hold`).
