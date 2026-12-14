# cs2-coach

Training + analysis tooling for the 12-month CS2 Premier plan (target: top 10 % / LE+).

**Install and open:** `./run.sh`. It installs missing tools with pacman (uv, Node, pnpm, Chromium, notify-send), sets up Python 3.12/3.13 from `uv.lock`, builds `web/` when it changed, installs and starts the services in `systemd/`, adds **CS2 Coach** to the app menu, and opens it. You can run it again at any time; steps with nothing to do are skipped.

| Piece | What | Runs |
|---|---|---|
| `cfg/*.cfg` | autoexec (crosshair/viewmodel/radar), `exec prac`, `exec warmup` | copied into CS2 by `tools/deploy_cfg.sh` (first time: `tools/await_cs2.sh` waits for the download); `+exec autoexec` launch option |
| `coach/analyze.py` | per-match metrics from a demo (trades, openings, moving shots, ADR, utility, death spots, rounds to watch) | `python -m coach.analyze DEMO` |
| `coach/inputrec.py` | records keyboard/mouse (X11 raw events) only while CS2 runs; non-game keys stored as `other` | `cs2-coach-inputrec.service` |
| `coach/inputs.py` | counter-strafe analysis of input logs (still / moving / counter / release, stop→shot ms) | via ingest |
| `coach/ingest.py` | pulls new `.dem`/`.dem.bz2` from CS2 + `~/Downloads`, analyzes demos and input logs | `cs2-coach-ingest.path` + 30-min timer |
| `coach/report.py` | weekly Markdown report in `reports/` + desktop notification | `cs2-coach-report.timer` (Sun 20:00) |
| `coach/gui.py` + `web/` | the app: drills, gates, rating, matches, plan (Astro build in `web/dist`) | `cs2-coach-gui.service` on 127.0.0.1:8765; open with **CS2 Coach** in the app menu |
| `tools/steam_setup.py` | queue CS2 download + set launch options without clicking | manual |

Demos: CS2 → Watch → Your Matches → Download. They are picked up automatically.

After changing code, run `./run.sh` again. Web tests: `pnpm -C web test`.
