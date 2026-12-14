// Pure training logic: no DOM, no fetch. Everything the pages compute lives here.
import type { CycleWeek, Drill, Match, Phase, Plan, Session, Target } from './types'

const DAY = 86_400_000
const MONTH_DAYS = 30.44

export function dayNumber(iso: string): number {
  return Math.round(Date.parse(`${iso}T00:00:00Z`) / DAY)
}

export function isoFromDay(n: number): string {
  return new Date(n * DAY).toISOString().slice(0, 10)
}

export function daysBetween(from: string, to: string): number {
  return dayNumber(to) - dayNumber(from)
}

export interface CycleInfo {
  started: boolean
  daysToStart: number
  day: number
  /** 1-based cycle count. */
  cycle: number
  /** 0-based week inside the cycle. */
  cycleWeek: number
  week: CycleWeek
  weekStart: string
  weekEnd: string
  /** 1..12, clamped. */
  month: number
  phaseIndex: number
  phase: Phase
  /** 0..1 share of the year done. */
  yearShare: number
}

export function phaseIndexForMonth(phases: Phase[], month: number): number {
  const i = phases.findIndex((p) => {
    const [a, b] = p.months.split('-').map(Number)
    return month >= a && month <= (b ?? a)
  })
  return i < 0 ? phases.length - 1 : i
}

export function cycleInfo(plan: Plan, today: string): CycleInfo {
  const raw = daysBetween(plan.start_date, today)
  const day = Math.max(0, raw)
  const weeks = plan.cycle_weeks.length
  const weekNo = Math.floor(day / 7)
  const cycleWeek = weekNo % weeks
  const start = dayNumber(plan.start_date) + weekNo * 7
  const month = Math.min(12, Math.floor(day / MONTH_DAYS) + 1)
  const phaseIndex = phaseIndexForMonth(plan.phases, month)
  return {
    started: raw >= 0,
    daysToStart: Math.max(0, -raw),
    day,
    cycle: Math.floor(weekNo / weeks) + 1,
    cycleWeek,
    week: plan.cycle_weeks[cycleWeek],
    weekStart: isoFromDay(start),
    weekEnd: isoFromDay(start + 6),
    month,
    phaseIndex,
    phase: plan.phases[phaseIndex],
    yearShare: Math.min(1, day / 365),
  }
}

export const passes = (d: Pick<Drill, 'target' | 'higher'>, v: number): boolean =>
  d.higher ? v >= d.target : v <= d.target

export interface GateStatus {
  sessions: Session[]
  streak: number
  passed: boolean
  passedOn: string | null
  last: number | null
  best: number | null
}

export function gateStatus(drill: Drill, sessions: Session[], need: number): GateStatus {
  const mine = sessions.filter((s) => s.drill === drill.id).sort((a, b) => a.date.localeCompare(b.date))
  let streak = 0
  let passedOn: string | null = null
  for (const s of mine) {
    streak = passes(drill, s.value) ? streak + 1 : 0
    if (streak >= need && passedOn === null) passedOn = s.date
  }
  const vals = mine.map((s) => s.value)
  return {
    sessions: mine,
    streak,
    passed: passedOn !== null,
    passedOn,
    last: vals.length ? vals[vals.length - 1] : null,
    best: vals.length ? (drill.higher ? Math.max(...vals) : Math.min(...vals)) : null,
  }
}

export interface TodayItem {
  drill: Drill
  /** First drill in plan order that has not passed its gate yet. */
  focus: boolean
  /** Passed: keep it as a short warm-up. */
  maintenance: boolean
  minutes: number
  done: boolean
}

/** Daily drills plus one rotating non-daily drill; passed drills shrink to a 5-minute warm-up. */
export function todayPlan(plan: Plan, sessions: Session[], today: string): TodayItem[] {
  const status = new Map(plan.drills.map((d) => [d.id, gateStatus(d, sessions, plan.pass_streak)]))
  const focus = plan.drills.find((d) => !status.get(d.id)?.passed)
  const rotating = plan.drills.filter((d) => !d.daily)
  const rot = rotating.length ? rotating[Math.max(0, daysBetween(plan.start_date, today)) % rotating.length] : undefined
  return plan.drills
    .filter((d) => d.daily || d === rot || d === focus)
    .map((d) => {
      const maintenance = Boolean(status.get(d.id)?.passed)
      return {
        drill: d,
        focus: d === focus,
        maintenance,
        minutes: maintenance ? Math.min(5, d.minutes) : d.minutes,
        done: sessions.some((s) => s.drill === d.id && s.date === today),
      }
    })
}

/** Drill minutes logged inside [from, to], counted from manual and auto sessions. */
export function drillMinutes(plan: Plan, sessions: Session[], from: string, to: string): number {
  const mins = new Map(plan.drills.map((d) => [d.id, d.minutes]))
  return sessions.filter((s) => s.date >= from && s.date <= to).reduce((n, s) => n + (mins.get(s.drill) ?? 0), 0)
}

export function mean(xs: number[]): number | null {
  return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null
}

export function metricValues(rows: Record<string, unknown>[], key: string): number[] {
  return rows.map((r) => r[key]).filter((v): v is number => typeof v === 'number' && Number.isFinite(v))
}

/** Relative distance to target; > 0 means short of it (same as coach/report.py). */
export function gap(value: number, t: Pick<Target, 'target' | 'higher'>): number {
  return t.higher ? (t.target - value) / t.target : (value - t.target) / t.target
}

export interface Weakness {
  key: string
  label: string
  value: number
  before: number | null
  target: Target
  gap: number
}

export function weaknesses(matches: Match[], targets: Record<string, Target>, window = 10): Weakness[] {
  const recent = matches.slice(-window)
  const prev = matches.slice(-2 * window, -window)
  const out: Weakness[] = []
  for (const [key, t] of Object.entries(targets)) {
    const value = mean(metricValues(recent, key))
    if (value === null) continue
    out.push({ key, label: t.label, value, before: mean(metricValues(prev, key)), target: t, gap: gap(value, t) })
  }
  return out.sort((a, b) => b.gap - a.gap)
}

/** Milestones as dated points: month offset → start date + offset months. */
export function milestonePoints(plan: Plan): { date: string; rating: number }[] {
  const start = dayNumber(plan.start_date)
  return plan.milestones.map(([m, r]) => ({ date: isoFromDay(Math.round(start + m * MONTH_DAYS)), rating: r }))
}

/** Rating the plan expects on a given day (linear between milestones). */
export function expectedRating(plan: Plan, iso: string): number {
  const pts = milestonePoints(plan).map((p) => ({ x: dayNumber(p.date), y: p.rating }))
  const x = dayNumber(iso)
  if (x <= pts[0].x) return pts[0].y
  for (let i = 1; i < pts.length; i++) {
    if (x <= pts[i].x) {
      const a = pts[i - 1]
      const b = pts[i]
      return Math.round(a.y + ((b.y - a.y) * (x - a.x)) / (b.x - a.x))
    }
  }
  return pts[pts.length - 1].y
}

export function mapCode(map: string): string {
  return map.replace(/^(de|cs|ar)_/, '').slice(0, 3).toUpperCase()
}
