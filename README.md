# cs2-coach

Training + analysis tooling for the 12-month CS2 Premier plan (target: top 10 % / LE+).

**Install and open:** `./run.sh`. It installs missing tools with pacman (uv, Node, pnpm, notify-send), sets up Python 3.12/3.13 from `uv.lock`, builds the app's Linux version (`app/`, needs `flutter`) when it changed, installs and starts the services in `systemd/`, adds **CS2 Coach** to the app menu, installs the daily lock (`guard/`) and cs2-shield (`shield/`, needs sudo), and opens the app. You can run it again at any time; steps with nothing to do are skipped.

| Piece | What | Runs |
|---|---|---|
| `cfg/*.cfg` | autoexec (crosshair/viewmodel/radar), `exec prac`, `exec warmup` | copied into CS2 by `tools/deploy_cfg.sh` (first time: `tools/await_cs2.sh` waits for the download); `+exec autoexec` launch option |
| `coach/analyze.py` | per-match metrics from a demo (trades, openings, moving shots, ADR, utility, death spots, rounds to watch) | `python -m coach.analyze DEMO` |
| `coach/inputrec.py` | records keyboard/mouse (X11 raw events) only while CS2 runs; non-game keys stored as `other` | `cs2-coach-inputrec.service` |
| `coach/inputs.py` | counter-strafe analysis of input logs (still / moving / counter / release, stop→shot ms) | via ingest |
| `coach/matchfetch.py` + `tools/matchfetch/` | Valve's demos of your matches, fetched with a stored Steam refresh token (login: password + the code Steam mails, or a QR code); see Match demos below | via ingest and after each match; `python -m coach.matchfetch` |
| `coach/ingest.py` | pulls new `.dem`/`.dem.bz2` from CS2 + `~/Downloads`, analyzes demos and input logs | `cs2-coach-ingest.path` + 30-min timer |
| `coach/setups.py` | peek setups from your own lost duels: each death to an enemy's gun (from your demos) becomes a spot on the real map, the bot frozen where the killer stood, you where you stood. One cfg per map, `exec cs2coach_peeks_<map>` on an offline map; F7 next spot, F6 again. The `peeks` drill loads a map that has a cfg and scores the % of peeks whose first hit is on the head (CS2's own log) | via ingest (writes `data/peeks/`, copies into CS2); `python -m coach.setups --deploy` |
| `coach/peekreplay.py` + `coach/peekserver.py` | the peek drill, replayed: your lost duels with the 4 s before your death. You start where you stood, with your gun, at 1 HP and no armor (peek, crosshair, strafe: any hit kills). The bot is your killer, with his gun, and walks his path. When he shot you in the match, he fights for real. Win each spot twice to clear it; next spot comes by itself, once you move or shoot after a menu (a menu timeout is no rep). Scored: % of all duels (no hit counts) with the first hit on the head. No server (or an old one): the `coach/setups.py` cfg | ingest writes `data/peeks/replay_<map>.json`; the `peeks` drill starts the server as `cs2-coach-peekserver.service` (127.0.0.1:27115) and connects CS2 to it; stopped when the session ends |
| `tools/peekserver/` + `plugins/PeekReplay/` | a CS2 dedicated server of its own in `~/.local/share/cs2-coach/cs2-server` (~70 GB), never the Steam client's CS2, so VAC is not touched. Metamod + CounterStrikeSharp go into that server only. The PeekReplay plugin (C#) runs the duels and writes `results.jsonl`. The server runs as `cs2-peeksrv`, so `pgrep -x cs2` still means the game. Its game port is open on every network, so it has a password only the coach knows (`data/peekserver.secret`). CS2 joins through Steam's connect link. Server console: `cs2-server/game/csgo/addons/metamod/console.log` | `tools/peekserver/install.sh` (by `run.sh`; re-run to update after a CS2 patch, the coach also starts it when the server is behind) |
| `coach/xhairreplay.py` + `plugins/XhairReplay/` | the crosshair drill on our server. You start where you stood 1.5 s before a killer shot you, looking where you looked. The bot stands where the killer stood and waits. When you first see him, the plugin measures how far your crosshair is from his head, in degrees. Then he fights back. Scored as clean runs: 5 reps in a row, all won, every hit on the head. The degrees off are shown too | ingest writes `data/xhair/`; the `xhair` drill starts the server |
| `coach/strafeflow.py` + `plugins/StrafeFlow/` | counter-strafe flow, 5 min before strafe: no bots, no shooting. Hold A or D as cued; on STOP, stop dead. Clean: under the rifle's accurate speed within 0.15 s. Scored as % clean; the HUD shows the clean streak | the `flow` drill starts the server |
| `coach/tradedrill.py` + `plugins/TradeDrill/` | his trade chances: a mate drops, trade his killer at 1 HP within 5 s | `trade` |
| `coach/strafedrill.py` + `plugins/StrafeDrill/` | counter-strafe at your duel spots: while you strafe your killer comes and fights. Reads speed, A/D keys at your first shot (moving: how far over, ms early; 850+ u: where it hit; 2 close pistol moving in a row: speed trail, bot 1 s late); idle 3 s/Tab: pause. Scored as % counter-strafed (gate: also moving <= 10 %, released <= 20 %) | ingest writes `data/strafe/`; `strafe` |
| `coach/spraydrill.py` + `plugins/SprayDrill/` | the spray drill on our server. You stand at one of your duel spots with your gun. The bot stands where your killer stood, holds still and cannot die. Spray into him. The plugin counts how many of your first 10 bullets hit. Your magazine refills after each spray. Scored as the median hits of 10 | ingest writes `data/spray/`; the `spray` drill starts the server |
| `coach/nadedrill.py` + `plugins/NadeDrill/` | the lineup drill on our server: cs2util.com's lineups (`drills/lineups/`), each learned (stand ring, aim mark, landing ring), then aimed from memory, then on a call alone from spawn (`coach/nadeplan.py`). Only the first throw counts; F8 shows the angles (that throw doesn't count). Scored: first throws landed of 5 | ingest writes `data/nades/`; the `nades` drill starts the server |
| `coach/utildrill.py` + `plugins/UtilityDrill/` | the utility drill on our server. Your match flashes, HEs and molotovs, against frozen bots standing where the enemies stood when it burst, looking where they looked (`coach/throws.py` targets: enemies near each burst, and what the throw did in the match). You start where you threw, facing the burst, and may move. The plugin counts the bots' blind seconds or the damage on them, minus what hit you. A throw is useful at 2 s blind, 25 HP (HE) or 20 HP (molotov); the gate is 60 % of first throws useful. F6 again, F7 next spot. |
| `coach/dmdrill.py` | Valve's Deathmatch on official servers, against real people (you queue it; the coach starts CS2). One rule, picked from your matches: tap (stop, then at most 5 bullets) or headshot only (also at most 5 bullets), with your own guns. The coach judges it from the game-state link (kills and the gun in your hands, headshots) and your key log (first shots on the move, bursts past 5 bullets), shows each check live and keeps the report per session (`data/history.jsonl`, the review). Scored as kills with your guns (headshot kills under the headshot rule) per 10 minutes | ingest writes `data/dm/dm.json` (guns and rule) |
| `coach/timingsdrill.py` + `plugins/TimingsDrill/` | the timings drill on our server. You start at your spawn from a match round, frozen. After 3-2-1, run to a place where you often die. The clock stops when you get there. Par is your route at full speed. Scored as routes run on pace | ingest writes `data/timings/`; the `timings` drill starts the server |
| `coach/report.py` | weekly Markdown report in `reports/` + desktop notification | `cs2-coach-report.timer` (Sun 20:00) |
| `coach/practice.py` | ▶ on a drill starts CS2 on the drill map (Workshop map, our server or a pool map; for Deathmatch only CS2, you queue it) and runs its cfg; logs the session only if the game proves it was done (see below) | via the GUI; `python -m coach.practice --install-gsi` writes the game-state cfg into CS2 |
| `coach/cs2ctl.py` | CS2 control for drill sessions: game-state cfg and token, the drill-cfg hook (`listenserver.cfg`), Workshop map lookup | used by `coach/practice.py` |
| `app/` | the app, one Flutter codebase for the desktop and the phone: today, drills, gates, rating, matches (map replay, what went wrong), reviews (video with moments), plan, health | desktop: **CS2 Coach** in the app menu (`scripts/open_ui.sh` starts the Linux build `run.sh` put in `~/.local/share/cs2-coach/app`); phone: the APK from the app store or the GitHub release |
| `coach/gui.py` + `coach/gui_app.py` | the app's JSON API; writes need the app token (`data/app_token`) | `cs2-coach-gui.service` on 127.0.0.1:8765 (and the WireGuard/LAN addresses for the phone) |
| `guard/` | the daily lock: from 09:00 the PC stays locked until today's verified CS2 minutes are in (40 Tue–Thu, 80 Mon/Fri, 130 Sat/Sun); ▶ on the lock starts a drill through the coach. See `guard/README.md` | `cs2-guard.timer` (09:00, 09:30, 11:00, 13:00, 17:00) on the system python |
| `shield/` | while CS2 runs, CS2 gets the cores with the big L3 cache (0-5, 12-17 on the 7900X3D) plus protected memory, and the rest of your session (tests, builds, Steam, Discord) gets the other cores, so tests can run while you play. It also keeps CS2 off SCHED_IDLE (a CS2 started from an idle shell inherits it: mouse lag) and puts its cores on the `performance` energy preference. `ananicy-cs2.sh` sets CS2 to nice -15 with the best IO priority (a pacman hook keeps that after ananicy rule updates). Everything gets all cores back when CS2 exits | `cs2-shield.service`, a root service; `shield/install.sh` copies it to `/usr/local/lib/cs2-coach` |
| `tools/mousepoll/` | the Logitech M105 asks to be read every 10 ms; xHCI ignores usbhid's `mousepoll`, so a tiny kernel module lowers the endpoint's interval and resets the device: 1000 Hz instead of 125 Hz. A udev rule re-applies it on every plug-in and boot, and the module is rebuilt after a kernel update | `cs2-coach-mousepoll.service` (root, oneshot); `tools/mousepoll/install.sh` |
| `tools/steam_setup.py` | queue CS2 download + set launch options without clicking | manual |
| `tools/peekserver/e2e.py` | a server drill (`--drill peeks`, `xhair`, `strafe`, `spray`, `nades`, `dm` or `timings`) end to end with no player: a bot plays you (your recorded path, your gun), the plugin and the coach run for real (results, score, lock minutes, server stop); the coach's files go to a temp dir. It runs on its own server copy (`coach/testserver.py`), so it never waits for your session; `--deploy` installs the plugin on the live server after every check passes (hot reload, your spot and counts kept) | `uv run python tools/peekserver/e2e.py` (manual, ~5 min) |
| `tools/peekserver/e2e_client.py` | It runs the drill in the real game; its fake coach gives no time | `uv run python tools/peekserver/e2e_client.py` (by hand, when no one is at the PC) |
| `tools/peekserver/release.py` | It frees the desktop for the client test. The lock steps back for that run only and gives no minutes. The top bar shows each release. | used by `e2e_client.py` |
| `tools/coverage.sh` + `.githooks/` | all tests (coach, guard, matchfetch helper, app) at 100 % line coverage; a commit or push that fails it is refused | git hooks (`run.sh` sets `core.hooksPath`) |

## Match demos (no clicking)

The coach fetches Valve's demos of your matches itself (`coach/matchfetch.py` + `tools/matchfetch/`).
Connect Steam once: click **Connect Steam for match demos** in the app's top bar, type your
account name and password, then the code Steam mails you (no Steam app needed). With the Steam
app, **QR code instead** shows a code to scan (Steam Guard → Scan a QR code → Approve). The CLI
does the same: `uv run python -m coach.matchfetch login --password` (or `login` for the QR code;
`coach/steamlogin.py`). The coach keeps only the refresh token, never the password
(`data/steam_refresh_token`, mode 0600, gitignored). When the token is missing or expired, the
button shows again; nothing else breaks.

When a match ends (the game reports `gameover`), its demo is due. Once CS2 is closed, the coach
logs in as a second Steam session (your desktop client stays logged in) and asks CS2's game
coordinator for your recent matches. While you play, it never asks: that would kick your game.
Demos you lack go into `demos/`, and ingest analyzes them as usual. The 30-min ingest timer also
fetches, at most every 20 minutes. One match by share code:
`uv run python -m coach.matchfetch code CSGO-xxxxx-xxxxx-xxxxx-xxxxx-xxxxx`. Status:
`... matchfetch status`. Demos from Watch → Your Matches → Download or `~/Downloads` are still
picked up too.

## Drill sessions

There is no manual logging. Press ▶ on a drill and the app:

1. starts CS2 straight on the drill map (`steam -applaunch 730 +map_workshop …`). The drill's cfg (bots, ammo, logging) runs on that map load: CS2 runs `listenserver.cfg` each time a local map loads, and ours runs `cs2coach_session.cfg`, which the app fills with the drill's cfg at start and empties at the end. On Linux CS2 never opens its `-netconport` console (it needs `-tools`, Windows only), so if CS2 is already open you get a "restart CS2" message: close it and press ▶ again. If a Workshop map isn't subscribed, its Steam page opens.
2. reads CS2's Game State Integration (`gamestate_integration_cs2coach.cfg`, posts to `/api/gsi` with a secret token) for map, mode and kills, and reads the input recorder for keys and clicks.
3. logs the session only when all of these hold: the drill map or mode was loaded, you were on it for at least 80 % of the drill's minutes counting only minutes with input (no AFK), and you fired at least the drill's `min_shots`.

Scores: counter-strafe comes from the key log, official Deathmatch from kills with your guns per 10 min plus its rule checks (`coach/dmdrill.py`). Crosshair prefire, spray and lineups come from CS2's own server log, which the drill cfgs switch on (`cfg/coachlog.cfg`; details in `coach/gamelog.py`):

- **Crosshair prefire:** runs of 5+ kills where every hit landed on the head.
- **Spray:** on Aim Botz, `cfg/spray.cfg` makes the bots stand still and take almost no damage. The score is the median number of head and torso hits among the first 10 bullets of each spray.
- **Lineups:** where each nade burst. The coach learns a lineup's spot from your last throw at it (`data/lineups.json`). After that, the first throw has to land there.

Only lurk and rotate timings is typed: it tests memory, and the game has nothing to check it against. If a log-scored session finds no log at all, it asks for the number too, and saves the session marked as typed. A bar at the top of every page shows the running session. Sessions with an automatic score are logged on their own once you leave the map.

After changing code, run `./run.sh` again. Tests: `tools/coverage.sh` (every suite, 100 % coverage); the git hooks run it before every commit, and before a push unless that tree already passed.
