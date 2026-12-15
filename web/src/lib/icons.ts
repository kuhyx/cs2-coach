// Every icon the UI paints: glyph plus the spoken name screen readers and
// tooltips use. The UI shows glyphs, numbers and charts, not prose.

export interface Icon {
  glyph: string
  spoken: string
}

export const ICONS = {
  'nav.dashboard': { glyph: '🏠', spoken: 'Dashboard' },
  'nav.drills': { glyph: '🎯', spoken: 'Drills' },
  'nav.matches': { glyph: '🎮', spoken: 'Matches' },
  'nav.practice': { glyph: '⌨️', spoken: 'Practice inputs' },
  'nav.plan': { glyph: '🗺️', spoken: 'Year plan' },
  'nav.reviews': { glyph: '🧑‍🏫', spoken: 'Session reviews' },

  'week.drill': { glyph: '🎯', spoken: 'Drill week' },
  'week.game': { glyph: '🎮', spoken: 'Game week' },
  'phase': { glyph: '🧭', spoken: 'Phase' },
  'cycle': { glyph: '🔁', spoken: 'Cycle' },
  'month': { glyph: '📅', spoken: 'Month' },
  'start': { glyph: '🚩', spoken: 'Start date' },
  'rating': { glyph: '🏆', spoken: 'Premier rating' },
  'goal': { glyph: '🦅', spoken: 'Goal rating' },
  'today': { glyph: '☀️', spoken: 'Today' },
  'hours.drills': { glyph: '🎯', spoken: 'Drill hours' },
  'hours.games': { glyph: '🎮', spoken: 'Match hours' },
  'hours.review': { glyph: '🎬', spoken: 'Review hours' },
  'weak': { glyph: '🩹', spoken: 'Weak spots' },
  'gates': { glyph: '🚧', spoken: 'Drill gates' },
  'rework': { glyph: '🛠️', spoken: 'Rework drills' },

  'gate.passed': { glyph: '✅', spoken: 'Gate passed' },
  'gate.focus': { glyph: '🔥', spoken: 'Current focus' },
  'gate.open': { glyph: '⏳', spoken: 'Not passed yet' },
  'gate.warmup': { glyph: '♨️', spoken: 'Warm-up only' },
  'done': { glyph: '✔️', spoken: 'Done today' },
  'todo': { glyph: '◻️', spoken: 'Not done today' },
  'auto': { glyph: '🤖', spoken: 'Logged automatically' },
  'daily': { glyph: '📆', spoken: 'Every day' },
  'rotating': { glyph: '🔄', spoken: 'Rotates' },
  'minutes': { glyph: '⏱️', spoken: 'Minutes' },
  'where': { glyph: '📍', spoken: 'Where' },
  'how': { glyph: '📋', spoken: 'How' },
  'target': { glyph: '🎚️', spoken: 'Target' },
  'best': { glyph: '⭐', spoken: 'Best' },
  'last': { glyph: '🕘', spoken: 'Last' },
  'streak': { glyph: '🔗', spoken: 'Streak' },
  'up': { glyph: '▲', spoken: 'Better than before' },
  'down': { glyph: '▼', spoken: 'Worse than before' },

  'act.start': { glyph: '▶️', spoken: 'Start in CS2' },
  'act.finish': { glyph: '⏹️', spoken: 'Finish and log' },
  'act.abort': { glyph: '🗑️', spoken: 'Drop this session' },
  'verified': { glyph: '🛡️', spoken: 'Verified by the game' },
  'live.cs2': { glyph: '🔫', spoken: 'CS2 running' },
  'live.gsi': { glyph: '📡', spoken: 'Game link' },
  'live.map': { glyph: '🗺️', spoken: 'On the drill map' },
  'live.input': { glyph: '⌨️', spoken: 'Key logger silent: active minutes and shots cannot count' },
  'live.active': { glyph: '⏱️', spoken: 'Active minutes on the map' },
  'live.shots': { glyph: '🔫', spoken: 'Shots' },
  'live.kills': { glyph: '💀', spoken: 'Kills' },
  'live.rule': { glyph: '📏', spoken: 'Rule kept' },
  'live.score': { glyph: '🔢', spoken: 'Measured result' },
  'err.subscribe': { glyph: '📥', spoken: 'Subscribe to the map in Steam, then start again' },
  'err.downloading': { glyph: '⏬', spoken: 'Map still downloading' },
  'err.restart': { glyph: '🔁', spoken: 'CS2 would not close; the coach could not move it to the drill' },
  'err.busy': { glyph: '⏳', spoken: 'A drill is already running' },
  'err.unverified': { glyph: '🚫', spoken: 'Not verified yet' },
  'err.failed': { glyph: '⚠️', spoken: 'That did not go through: reload the page and try again' },
  'err.noscore': { glyph: '🤷', spoken: 'Too few shots to measure' },
  'err.nocfg': { glyph: '🗺️', spoken: 'No peek spots yet: download a Premier demo (Watch > Your Matches) and scan it' },
  'act.rating': { glyph: '🏆', spoken: 'Add rating' },
  'act.delete': { glyph: '🗑️', spoken: 'Delete' },
  'act.ingest': { glyph: '📥', spoken: 'Scan for new demos' },
  'act.copy': { glyph: '📋', spoken: 'Copy console command' },
  'act.refresh': { glyph: '🔃', spoken: 'Refresh' },
  'act.save': { glyph: '💾', spoken: 'Save' },
  'act.cancel': { glyph: '✖️', spoken: 'Cancel' },
  'act.implement': { glyph: '✅', spoken: 'Implement' },
  'act.change': { glyph: '✏️', spoken: 'Implement with my changes' },
  'act.skip': { glyph: '🚫', spoken: 'Do not implement' },
  'field.value': { glyph: '🔢', spoken: 'Result' },
  'field.date': { glyph: '📅', spoken: 'Date' },
  'field.note': { glyph: '🗒️', spoken: 'Note' },

  'health.cs2': { glyph: '🔫', spoken: 'CS2 install' },
  'health.inputrec': { glyph: '⌨️', spoken: 'Input recorder' },
  'health.ingest': { glyph: '📥', spoken: 'Demo watcher' },
  'health.report': { glyph: '📰', spoken: 'Weekly report timer' },
  'health.demos': { glyph: '📼', spoken: 'Demos' },
  'health.release': { glyph: '🔓', spoken: 'Lock released for a Claude test' },

  'm.kd': { glyph: '⚔️', spoken: 'Kills per death' },
  'm.score': { glyph: '📊', spoken: 'Kills, deaths, assists' },
  'm.map': { glyph: '🗺️', spoken: 'Map' },
  'm.adr': { glyph: '💥', spoken: 'Damage per round' },
  'm.hs': { glyph: '🎯', spoken: 'Headshot percent' },
  'm.moving': { glyph: '🏃', spoken: 'First shots while moving' },
  'm.traded': { glyph: '🤝', spoken: 'Deaths traded' },
  'm.opening': { glyph: '🚪', spoken: 'Opening duels won' },
  'm.util': { glyph: '💣', spoken: 'Utility damage per round' },
  'm.flash': { glyph: '⚡', spoken: 'Enemies flashed per round' },
  'm.rounds': { glyph: '🔢', spoken: 'Rounds' },
  'm.flagged': { glyph: '🚩', spoken: 'Rounds to watch' },
  'm.verdict': { glyph: '🧠', spoken: 'Last match in plain words' },
  'm.deaths': { glyph: '💀', spoken: 'Death spots' },

  'in.still': { glyph: '🧍', spoken: 'Still' },
  'in.counter': { glyph: '↔️', spoken: 'Counter-strafed' },
  'in.release': { glyph: '🫳', spoken: 'Key released' },
  'in.moving': { glyph: '🏃', spoken: 'Moving' },
  'in.stopshot': { glyph: '⏲️', spoken: 'Stop to shot, ms' },
  'in.shots': { glyph: '🔫', spoken: 'First shots' },

  'empty': { glyph: '🫙', spoken: 'No data yet' },
} as const satisfies Record<string, Icon>

export type IconId = keyof typeof ICONS

export const icon = (id: IconId): Icon => ICONS[id]

/** Icon per match metric key from coach/report.py. */
export const METRIC_ICON: Record<string, IconId> = {
  moving_first_shots_pct: 'm.moving',
  deaths_traded_pct: 'm.traded',
  untraded_deaths_with_team: 'm.deaths',
  opening_win_pct: 'm.opening',
  adr: 'm.adr',
  hs_pct: 'm.hs',
  util_dmg_per_round: 'm.util',
  enemies_flashed_per_round: 'm.flash',
  moving_pct: 'in.moving',
  counter_of_moving_stops_pct: 'in.counter',
}

/** Icon per drill id (drills/drills.json). */
export const DRILL_ICON: Record<string, string> = {
  strafe: '↔️',
  xhair: '➕',
  spray: '🌧️',
  dm: '💀',
  nades: '💣',
  timings: '⏱️',
  peeks: '👀',
}
