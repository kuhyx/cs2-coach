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
  auto?: 'input'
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
  auto?: boolean
  /** Index in tracker.json; absent for sessions read from input logs. */
  _i?: number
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
}

export interface Health {
  cs2: { present: boolean; ready: boolean; pct: number }
  units: Record<string, boolean>
  demos: number
  last_match: number | null
  now: number
}
