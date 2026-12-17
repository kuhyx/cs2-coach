// Shapes of /api/state and /api/health (coach/gui_data.py).

export interface CycleWeek {
  name: string
  drills_h: number
  games_h: number
  review_h: number
}

export interface Phase {
  months: string
  name: string
  goal: string
  target: string
}

export interface Drill {
  id: string
  name: string
  how: string
  where: string
  minutes: number
  daily: boolean
  gate: string
  metric: string
  target: number
  higher: boolean
  /** How the result is measured: key log, Deathmatch kills (game link), CS2's server log
   *  (hits, kills, nade bursts), or typed after verification. */
  score: 'input' | 'kills_10min' | 'dm' | 'log' | 'self'
  min_shots: number
  launch: {
    workshop?: { id: number; map?: string }[]
    maps?: string[]
    mode?: string
    exec?: string
  }
}

export interface Plan {
  start_date: string
  cycle_weeks: CycleWeek[]
  phases: Phase[]
  /** [month offset from start, rating] */
  milestones: [number, number][]
  drills: Drill[]
  pass_streak: number
}

export interface Session {
  drill: string
  date: string
  value: number
  note?: string
  /** True when the game confirmed the session (coach/practice.py). */
  verified?: boolean
  map?: string
  evidence?: { on_map_min: number; active_min: number; shots: number; kills: number; hs: number }
  /** Index in tracker.json. */
  _i?: number
}

export interface Evidence {
  /** Ask for a typed result: self-scored drills, or a log-scored one whose game log stayed empty. */
  ask_score?: boolean
  elapsed_s: number
  on_map_min: number
  active_min: number
  need_min: number
  shots: number
  need_shots: number
  kills: number
  hs: number
  inputs: boolean
  gsi: boolean
  on_map: boolean
  seen_map: boolean
  cs2: boolean
  ok_time: boolean
  ok_shots: boolean
  verified: boolean
  score: number | null
  /** Official deathmatch (coach.dmdrill.judge): the rule and each check, kept or not. */
  rules?: Rules
}

export interface RuleCheck {
  what: string
  value: number | null
  limit: number
  higher: boolean
  ok: boolean | null
}

export interface Rules {
  rule: string
  kills: number
  counted: number
  checks: RuleCheck[]
  kept: boolean | null
}

/** The running drill session (/api/live). stage "score": verified, waiting for the typed result. */
export interface Live {
  drill: string
  started: number
  date: string
  map: string | null
  id: number | null
  mode: string | null
  how: string
  stage: 'run' | 'score'
  cfg_sent: number | null
  evidence: Evidence
  /** What he has to do now (DM in the menu: queue), from coach.dmdrill.hint. */
  hint?: string | null
}

export interface Rating {
  date: string
  rating: number
  _i: number
}

export interface FlaggedRound {
  tick: number
  round: number
  place: string
  killer_weapon?: string
  why: string
  cmd: string
}

/** coach/verdict.py: the match in plain words. */
export interface Verdict {
  summary: string
  good: string[]
  bad: { text: string; drill: string }[]
}

export interface Match {
  _id: string
  _date: string
  demo: string
  map: string
  rounds: number
  kills: number
  deaths: number
  assists: number
  kd: number
  adr: number
  hs_pct: number
  flagged_rounds?: FlaggedRound[]
  death_places?: Record<string, number>
  verdict?: Verdict
  [metric: string]: unknown
}

export interface InputLog {
  _id: string
  _date: string
  log: string
  first_shots: number
  still_pct: number
  moving_pct: number
  counter_pct: number
  release_pct: number
  counter_of_moving_stops_pct: number
  median_stop_to_shot_ms: number | null
}

export interface Target {
  target: number
  higher: boolean
  label: string
}

export interface State {
  plan: Plan
  sessions: Session[]
  ratings: Rating[]
  matches: Match[]
  inputs: InputLog[]
  targets: { match: Record<string, Target>; input: Record<string, Target> }
  today: string
  active: Live | null
  reviews?: Review[]
}

/** One of Claude's drill changes from a session review, with kuhy's pick (coach/sessionreview.py). */
export interface DrillChange {
  id: string
  drill: string
  title: string
  why: string
  change: string
  choice?: 'implement' | 'change' | 'skip'
  note?: string
}

/** Claude's review of one session (data/reviews/<id>.json). */
export interface Review {
  id: string
  drill: string
  date: string
  status: 'pending' | 'done' | 'failed'
  video?: string | null
  review?: {
    summary: string
    right: string[]
    wrong: string[]
    improve: string[]
    drills: { drill: string; why: string }[]
    drill_changes: DrillChange[]
  } | null
}

export interface AgentRelease {
  event: 'start' | 'end' | 'refused'
  at: string
  text: string
}

/** coach/matchfetch.py: the Steam login behind Valve's match demos. */
export interface SteamStatus {
  token: 'ok' | 'missing' | 'expired'
  // coach/steamlogin.py: code = type the mailed code (email: its domain), link = click the mail's link
  login: {
    state: 'idle' | 'starting' | 'waiting' | 'scanned' | 'approve' | 'code' | 'checking' | 'link' | 'ok' | 'error'
    how?: 'qr' | 'password'; qr?: string; email?: string | boolean; retry?: boolean; error?: string; since?: number
  }
  due: boolean
  last: Record<string, unknown> | null
}

export interface Health {
  cs2: { present: boolean; ready: boolean; pct: number }
  units: Record<string, boolean>
  demos: number
  last_match: number | null
  /** gatelock's agent releases: a lock stepped back for a Claude test run. */
  releases: { active: boolean; recent: AgentRelease[] }
  steam: SteamStatus
  now: number
}
