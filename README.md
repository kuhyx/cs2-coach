# cs2-coach

Training + analysis tooling for the 12-month CS2 Premier plan (target: top 10 % / LE+).

| Piece | What | Runs |
|---|---|---|
| `cfg/*.cfg` | autoexec (crosshair/viewmodel/radar), `exec prac`, `exec warmup` | copied into CS2 by `tools/deploy_cfg.sh`; `+exec autoexec` launch option |
| `coach/analyze.py` | per-match metrics from a demo (trades, openings, moving shots, ADR, utility, death spots, rounds to watch) | `python -m coach.analyze DEMO` |
| `coach/inputrec.py` | records keyboard/mouse (X11 raw events) only while CS2 runs; non-game keys stored as `other` | `cs2-coach-inputrec.service` |
| `coach/inputs.py` | counter-strafe analysis of input logs (still / moving / counter / release, stop→shot ms) | via ingest |
| `coach/ingest.py` | pulls new `.dem`/`.dem.bz2` from CS2 + `~/Downloads`, analyzes demos and input logs | `cs2-coach-ingest.path` + 30-min timer |
| `coach/report.py` | weekly Markdown report in `reports/` + desktop notification | `cs2-coach-report.timer` (Sun 20:00) |
| `tools/steam_setup.py` | queue CS2 download + set launch options without clicking | manual |

Demos: CS2 → Watch → Your Matches → Download. They are picked up automatically.
