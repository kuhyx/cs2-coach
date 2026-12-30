# cs2-coach: rules for Claude

## Drills on our own server (kuhy, 2026-12-15)

- Every drill gets its own map setup on the local server (`tools/peekserver/`, a plugin in `plugins/`).
  Except deathmatch (kuhy, 2026-12-15): Valve's official DM against people, his rules read from
  GSI and the input log (`coach/dmdrill.py`), no bots, no server. Except crosshair height (kuhy, 2026-12-30: "just
  use existing "map prefire" maps"): Workshop maps in his own CS2, scored from its log (`coach/xhaircourse.py`).
- Build each one from kuhy's own data: his demos, his deaths, his guns, his input logs.
  Except lineups (kuhy, 2026-12-18: "would it not be better to learn good ones? My nade throws
  are basically random"; "can't you put ALL good lineups there are?"): every curated cs2util.com
  lineup first (`drills/lineups/` from `tools/lineups_import.py`, with cs2util's recorded
  bursts), each learned -> aimed from memory -> thrown on a call alone (`coach/nadeplan.py`);
  his own throws are not offered (kuhy: "my own throws are silly ... I want to learn good ones").
- The plugin scores him in game, so no drill needs a typed score.
- Claude builds and tests these maps itself, mostly while kuhy is out.
- Test 1, no player: a bot plays kuhy (`tools/peekserver/e2e.py`).
- Test 2, his real game: `tools/peekserver/e2e_client.py` (a fake coach, no lock time).
- Claude may send keys to his desktop only while kuhy is out.
- A test never writes to his real ledger, tracker or input logs.
- Never wait for kuhy to close CS2 (kuhy, 2026-12-15). Plugin builds and the bot e2e run while he
  plays: idle CPU and disk, his game untouched. Only the client e2e needs his CS2 (it drives it).
- Never block on anything for longer than a minute (kuhy, 2026-12-18: "YOU SHOULD NEVER wait for
  ANYTHING longer than 1 minute"): a long job (a calibration, an e2e) runs in the background and
  its end is picked up from its notification, never by a foreground wait loop.
- Never wait for his drill session to end either (kuhy, 2026-12-17: "it all works seamlessly").
  The bot e2e runs on its own server (`coach/testserver.py`: cs2-server-test/, ports 27125 and
  27030, its own plugin builds; one per parallel idea, slot n on +10n ports, 1-1.4 GB each), any time, even while he drills on the live one.
- A plugin reaches the live server only through `e2e.py --drill <d> --deploy`, after every check
  passes. It hot reloads mid-session and keeps his clock, spot and counts (DrillCore/Keep.cs).
- A commit and its bot e2e always run at the same time, never one after the other (kuhy, 2026-12-18:
  "make them always run at the same time"): `.venv/bin/python tools/ship.py -m MSG [--deploy]` (in the
  background) commits what is staged while the e2e of every drill whose plugin it touches runs, and
  pushes only once all passed. No drill touched: `uv run --frozen python -m tools.shipcoach` with the same
  flags skips the PC's build queue. Several ideas on one plugin at once: each agent ends with one tested local
  commit, `.venv/bin/python tools/shiptrain.py --deploy HASH ...` ships them with one e2e and one deploy.
  Never `uv run` for these or an e2e: it holds one of the PC's build slots for the whole run (`coach/e2eslot.py` refuses it).
  No `.venv` in the worktree yet: `uv sync --frozen`.
- run.sh (new code, a rebuild) never waits for his session either (kuhy, 2026-12-17: "resilient to
  being rebuilt even in the middle of drill"). The coach's stop waits for a drill start or log in
  flight, the session lives on disk; the DM queue runs in its own scope; each app build gets its own
  folder (scripts/app_builds.sh), an open window keeps its own; no window opens over CS2.
- kuhy's locks never block agent work (kuhy, 2026-12-15). The bot e2e runs under any lock.
  The client e2e needs the desktop: it takes gatelock's agent release (`tools/peekserver/release.py`).
  The lock that holds the grab steps back for this run only, and no minutes are credited.
- Releases are only for an agent's own test. Claude never lifts or weakens a lock because kuhy
  asks to use the PC, and never starts a release ahead of a lock.
- Never run `git stash`: other agents share the tree.
- One sentence on the HUD (kuhy, 2026-12-20: "Crosshair height prefire suffers from extensive slop in
  text, there should be at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size
  should be MUCH BIGGER, see how trade your mate managed that for example";
  2026-12-18: "I get easily confused when I run them"): in every drill the screen holds at most ONE short sentence at any moment (center text, HUD chat,
  ScreenText, flashes, menus during reps, start and end screens), big, as TradeDrill's (DrillCore
  BigHud + OneSentence, plugins/TradeDrill/TradeDrill.Big.cs). A result's sentence is one word + one
  number (COUNTER 90 ms, TRADED 0.4 s). One task per block, never mixed (the counter-strafe drill:
  PART 1 flow, PART 2 A-D, PART 3 W). Anything new he must see REPLACES that sentence, never adds a
  line, flash or menu; the detail goes to his console (Drill.Console), the rows and the review. Rows
  log hud_lines (exactly 1) and the drill's e2e fails above it (coach/tradebig.py). The review, round,
  weekly-plan and idea-task prompts carry this (`coach/hudrule.py`). `tools/onesentence.py`
  (pre-commit and the nightly run) fails a plugin without both flags or with a two-sentence string; DrillCore
  cuts a two-sentence flash or HudBody at run time (Sentence.cs).
- Nade throws are judged only by where they land, never by how fast he threw (kuhy, 2026-12-20: "the
  flashes are supposed to be thrown fast, who cares how much time I took to throw them if I did them
  correctly and hit the spot, same for all other nades"). No think-time, minimum-time or "too fast"
  rule in any nade drill; a throw that lands right is never taken back, flagged or commented on for
  its time. Only a MISS released within 1 s of reaching the spot and over 12° off is "rushed" (NadeDrill
  Rush.cs, kuhy 2026-12-20: "i dunno maybe 1 second at most"). The idea generator's prompts carry this (`coach/throwrule.py`: the session,
  round and weekly reviews and the board task).
- What he writes in game chat during a drill is always answered and noted (kuhy, 2026-12-18: "claude
  should always react and make a note of what I wrote in chat"): DrillCore Chat.cs -> chat_in.jsonl,
  `coach/drillchat.py` (a unit beside the server) replies in his chat and logs to data/chat.jsonl;
  the session review gets the chat rows and turns drill problems he names into drill_changes.
  One line, one reply (kuhy, 2026-12-19/20: "there should be exactly one claude session"): Chat.cs claims it,
  `coach/chatlock.py` locks (session, t, text) across watchers; a stale lock cannot exist (flock).

## One drill a day (kuhy, 2026-12-17)

- "too much context switching": each day is EXACTLY ONE drill, never a list. The drills
  whose gate is still open take turns (`coach/today.py` and its twin `app/lib/data/logic.dart`).
- Its length comes from the weekday (`day_minutes` in drills.json, Mon..Sun): weekends the
  longest, Mon/Fri shorter, Tue-Thu the shortest (the lock's quota tiers).
- Minutes played always pay the lock (kuhy, 2026-12-17: "I should get those 44/72 minutes"): a
  session short of its minutes (all active) still credits its measured minutes (`coach/practice.py`
  "countable"); Finish ends it as "partial", logs no drill, and its day stays open.
- A day is done once a verified session of any drill (not a warm-up) was for it: days played
  on the old lists, or before a passed gate moved the turns, stay done.
- A day played ahead for keeps that drill (kuhy, 2026-12-19: 85' of Peeks played for Saturday,
  then the lineup drills new from Saturday moved it to Smoke lineups): `pick` takes the last
  session "for" the day whose drill is a live rotation one; a weekly day keeps its own drill.
- ...and only once the lock owes nothing for it (kuhy, 2026-12-17: "did I already invest enough
  time to justify no drills on ... friday?"). The coach asks the lock itself (`cs2-guard owed`,
  `coach/lockdays.py`: quota, own minutes, bank run on past today), never a copy of its rules;
  the app gets it as state "lock". 5 minutes played ahead for Saturday don't make Saturday done.
  A day the lock calls paid IS done: only the week's missed drills start, today (`coach/catchup.py`,
  twin `catch_up.dart`).
- 7 drills, one a weekday, every week (kuhy, 2026-12-21: "every week will be consistent"), from Tue 22 Dec: Mon Smoke
  lineups, Tue Crosshair height, Wed Counter-strafe (the flow is its first part), Thu Flash, Molotov and HE lineups
  (never with smokes; `mollies` ended, `merged_into` flashes), Fri Spray control, Sat Peek your lost duels and trade
  your mate (Trade is its first half: `lead_in` trade, `lead_share` 0.5; the gate is the peeks'), Sun Rule DM.
  drills.json "weekly" {weekday, from} gives a drill its weekday and NO minutes: its day is the day's share of the
  week's hours (`day_minutes` = the lock's tiers 80/40/130, so the weekend is always the longest and no cap is a
  hardcoded number; "minutes" in "weekly" still fixes one). Minutes played over a day's cap are not lost: they fill the
  days AFTER that drill's last one, the earliest first (`coach/today.py` `_fill`, twin `_fill` in logic.dart; kuhy:
  130' of Spray on its Friday, "the extra 40 minutes ... moved to Saturday"). A first part's and a merged drill's
  minutes count for the drill. This replaces the fixed 90' below.
- Rule DM is every Sunday, 90 min, ALWAYS (kuhy, 2026-12-17: "EVERY WEEK ALWAYS ... not
  swapped/changed"): drills.json "weekly" {weekday, minutes} fixes a drill to its weekday, gate
  passed or not; the other drills take turns on the remaining days (`rotation_index`).
- Counter-strafe flow is no drill of its own but strafe's first part (kuhy: "merge it together
  with counter-strafe taps"): strafe's "lead_in": "flow" makes Start run the flow for its 5 min,
  then the taps for the rest of the day (`coach/leadin.py`, the session's "then").
- Rule DM starts with the flow too (review 1797520982, 2026-12-18: straight into DM at 4.3 %
  counter-strafes): its 40 stops, then DM for the rest of the 90 min. DM is never locked behind
  another session: one drill a day, DM every Sunday.
- A drill swapped in or out takes effect from a later day: drills.json "from" / "until" (ISO), so
  today's pick never moves under him. Nades are learned from good lineups, one kind per drill
  (kuhy, 2026-12-18: "right now in this utility I am just throwing random nades and not learning
  anything"): smokes, flashes, mollies (molotov + HE), all on the NadeDrill plugin
  (`coach/nadefresh.py` KINDS); "nades" (all kinds) and "util" (his match throws) ended 2026-12-18.

## Session reviews (kuhy, 2026-12-15)

- After each session `coach/sessionreview.py` has Claude review it (data/reviews/<id>.json):
  right, wrong, improve, drills, and changes to the drills themselves.
- kuhy picks per drill change in the app: implement, implement with his note, or skip.
- `data/implement_queue.md` lists the accepted ones. Claude implements them (his note wins)
  and marks each one done there.
- Since 2026-12-17 every drill change is accepted at once (`coach/ideas.py`). The review sees
  every earlier idea and its fate, so it doesn't repeat or contradict them, and repeats get
  dropped.
- ONE todoImplementer task (Opus 5.5) works them all off, never one task per idea. It loops:
  `python -m coach.ideas next` gives the oldest idea left, a fresh subagent implements it,
  then the next one. It stops only when none is left. Since 2026-12-18 (kuhy: "work on as many
  ideas in parallel as were most requested in one implement note") it runs that many at once:
  the most drill changes any one review has (`coach/lanes.py`, 9 now), one subagent and git
  worktree each, one lane per drill/plugin so no two change the same one, each rebasing before
  its push. New reviews add ideas while it works,
  and the task gets a note about them. If its card is closed, a new task takes over.
  `cs2-coach-ideas.timer` checks every 30 min, so a stopped task gets restarted without a
  review. It gets a keep-going note at most every 2 h.
- A commit naming `[<review>-<n>]` marks that idea done. A line `Skip [<id>]: why` skips it.
- Once a week, when every flagged round of the week has a round review Claude has read,
  `coach/reviewplan.py` (run by the same timer, as a unit of its own) writes the plan across them:
  `reports/review-plan-<date>.md` and its `.ideas.json`, then `coach.plan add` queues its items.

## One UI (kuhy, 2026-12-17)

- The Flutter app in `app/` is the only UI, on the phone (APK) and the desktop (its Linux build,
  `scripts/open_ui.sh`): "both cs2 desktop and mobile should use the same codebase". No web UI;
  a new view goes into `app/` once and shows on both (wide: places on top, never a side bar).
- `coach/gui.py` serves only the JSON API the app reads.
- The phone gets every app/ change: `scripts/phone_app.sh` (release APK, the shared kuhy key,
  onto kuhy's app store through ~/.claude/scripts/phone_deploy.sh; the phone installs it from there);
  run.sh runs it when app/ sources changed (`scripts/phone_step.sh`).
- Phone drills, without CS2 (kuhy, 2026-12-29: "they should count towards activity lock"): `app/lib/phone/`; answers
  pay the lock and the plan's minutes (`coach/phoneminutes.py`), never a score or a gate. Spray, peeks, DM and
  crosshair height have none: they open `PhoneDrill.own`.

## Limits

- Public browser version (`scripts/build_site_app.sh`, `--dart-define=SITE_APP=true`): `app/lib/site/` answers
  `/api` in the page. `app/test/site/` also runs with that define (tools/app_coverage.sh). `drills/` changed?
  Regenerate `app/lib/site/plan_data_*.dart` (test/site/plan_data_test.dart fails until then).
- Files stay at 15000 bytes or less (`tools/sizecheck.py`, run by `tools/coverage.sh`, checks the changed files).
- The plan is drills/drills.json with each drill in its own drills/drill/<id>.json (its "drills"
  list holds the ids, in order); read it only through `coach.drillplan.read()`.
- `tools/coverage.sh` must pass: every suite at 100 % line coverage.
- Never touch the Steam client's CS2 files outside `cfg/` (VAC). One exception (kuhy, 2026-12-22: "A"): the drill
  server hard-links its big files and copies the small ones (`coach/steamlink.py`), so there is no second 71 GB;
  nothing of the game is written, moved or deleted.

## Commands

- run: `./run.sh` (opens the app in under 1 s, always (kuhy, 2026-12-28); what changed installs in the background,
  `scripts/background.sh`: a new step with slow work calls `later` first)
- test: `uv run pytest -q`
- nightly: `pnpm -C tools/matchfetch install --frozen-lockfile && COVERAGE_ALL=1 tools/coverage.sh`
- test-changed: `scripts/test_changed.sh`
- lint: n/a: dropped (kuhy, 2026-11-27)
- coverage: n/a: dropped (kuhy, 2026-11-27)
- coverage-gaps: n/a: dropped (kuhy, 2026-11-27)
