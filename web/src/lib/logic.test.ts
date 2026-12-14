import { describe, expect, it } from 'vitest'
import {
  cycleInfo,
  daysBetween,
  drillMinutes,
  expectedRating,
  gap,
  gateStatus,
  mapCode,
  milestonePoints,
  todayPlan,
  weaknesses,
} from './logic'
import type { Drill, Match, Plan, Session } from './types'

const drill = (id: string, o: Partial<Drill> = {}): Drill => ({
  id, name: id, how: '', where: '', minutes: 10, daily: true, gate: '', metric: 'm', target: 10, higher: true,
  score: 'self', min_shots: 0, launch: {}, ...o,
})

const plan: Plan = {
  start_date: '2026-12-15',
  cycle_weeks: [
    { name: 'a', drills_h: 6, games_h: 3, review_h: 1 },
    { name: 'b', drills_h: 6, games_h: 3, review_h: 1 },
    { name: 'c', drills_h: 1.5, games_h: 7, review_h: 1.5 },
  ],
  phases: [
    { months: '1-3', name: 'p1', goal: '', target: '' },
    { months: '4-6', name: 'p2', goal: '', target: '' },
    { months: '7-9', name: 'p3', goal: '', target: '' },
    { months: '10-12', name: 'p4', goal: '', target: '' },
  ],
  milestones: [[0, 7000], [3, 10000], [12, 20000]],
  drills: [drill('a'), drill('low', { higher: false, target: 10 }), drill('r1', { daily: false }), drill('r2', { daily: false })],
  pass_streak: 3,
}

const s = (d: string, date: string, value: number): Session => ({ drill: d, date, value })

describe('dates and cycle', () => {
  it('counts days', () => expect(daysBetween('2026-12-15', '2027-01-01')).toBe(17))

  it('before the start date', () => {
    const c = cycleInfo(plan, '2026-12-14')
    expect(c.started).toBe(false)
    expect(c.daysToStart).toBe(1)
    expect(c.cycleWeek).toBe(0)
  })

  it('walks the 3-week cycle', () => {
    expect(cycleInfo(plan, '2026-12-28').cycleWeek).toBe(1)
    const c = cycleInfo(plan, '2027-01-01')
    expect(c.cycleWeek).toBe(2)
    expect(c.week.name).toBe('c')
    expect(c.weekStart).toBe('2026-12-29')
    expect(c.weekEnd).toBe('2027-01-04')
    expect(cycleInfo(plan, '2027-01-05')).toMatchObject({ cycle: 2, cycleWeek: 0 })
  })

  it('maps months to phases and clamps at 12', () => {
    expect(cycleInfo(plan, '2027-04-01').phaseIndex).toBe(1)
    expect(cycleInfo(plan, '2029-01-01')).toMatchObject({ month: 12, phaseIndex: 3, yearShare: 1 })
  })
})

describe('gates', () => {
  it('needs the streak in a row and remembers the pass', () => {
    const g = gateStatus(plan.drills[0], [s('a', '1', 10), s('a', '2', 9), s('a', '3', 11), s('a', '4', 12), s('a', '5', 13), s('a', '6', 1)], 3)
    expect(g).toMatchObject({ passed: true, passedOn: '5', streak: 0, last: 1, best: 13 })
  })

  it('lower is better', () => {
    const g = gateStatus(plan.drills[1], [s('low', '1', 8), s('low', '2', 12)], 3)
    expect(g).toMatchObject({ passed: false, streak: 0, best: 8 })
  })

  it('empty', () => expect(gateStatus(plan.drills[0], [], 3)).toMatchObject({ last: null, best: null, streak: 0 }))
})

describe('today', () => {
  it('daily drills, one rotating drill, first unpassed is focus', () => {
    const t = todayPlan(plan, [s('a', '2026-12-15', 50)], '2026-12-15')
    expect(t.map((x) => x.drill.id)).toEqual(['a', 'low', 'r1'])
    expect(t[0]).toMatchObject({ focus: true, done: true, minutes: 10 })
    expect(todayPlan(plan, [], '2026-12-16').map((x) => x.drill.id)).toContain('r2')
  })

  it('passed drills become a 5-minute warm-up', () => {
    const passed = [1, 2, 3].map((d) => s('a', `2026-12-0${d}`, 99))
    const t = todayPlan(plan, passed, '2026-12-15')
    expect(t[0]).toMatchObject({ maintenance: true, minutes: 5, focus: false })
    expect(t[1].focus).toBe(true)
  })

  it('sums drill minutes in a window', () => {
    expect(drillMinutes(plan, [s('a', '2026-12-15', 1), s('r1', '2026-12-16', 1), s('a', '2026-12-30', 1)], '2026-12-15', '2026-12-21')).toBe(20)
  })
})

describe('matches', () => {
  const m = (adr: number): Match => ({ _id: '', _date: '', demo: '', map: 'de_mirage', rounds: 1, kills: 0, deaths: 0, assists: 0, kd: 0, adr, hs_pct: 0 })
  const targets = { adr: { target: 80, higher: true, label: 'ADR' }, hs_pct: { target: 40, higher: true, label: 'HS' }, none: { target: 1, higher: false, label: 'x' } }

  it('gap sign', () => {
    expect(gap(60, { target: 80, higher: true })).toBeCloseTo(0.25)
    expect(gap(20, { target: 10, higher: false })).toBeCloseTo(1)
  })

  it('ranks weaknesses and compares windows', () => {
    const rows = [...Array(10).fill(m(100)), ...Array(10).fill(m(60))]
    const w = weaknesses(rows, targets)
    expect(w.map((x) => x.key)).toEqual(['hs_pct', 'adr'])
    expect(w[1]).toMatchObject({ value: 60, before: 100 })
  })

  it('map code', () => expect(mapCode('de_inferno')).toBe('INF'))
})

describe('milestones', () => {
  it('dates and interpolation', () => {
    expect(milestonePoints(plan)[0]).toEqual({ date: '2026-12-15', rating: 7000 })
    expect(expectedRating(plan, '2026-01-01')).toBe(7000)
    expect(expectedRating(plan, '2028-01-01')).toBe(20000)
    const mid = expectedRating(plan, '2027-01-29')
    expect(mid).toBeGreaterThan(7000)
    expect(mid).toBeLessThan(10000)
  })
})
