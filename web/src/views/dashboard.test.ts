import { beforeEach, describe, expect, it } from 'vitest'
import type { State } from '../lib/types'
import { $, all, button, match, session, shell, state } from '../test/fixtures'
import { renderDashboard } from './dashboard'

const box = (root: HTMLElement, label: string) => all(`section.box[aria-label="${label}"]`, root)

let root: HTMLElement
const render = (st: State) => {
  renderDashboard(root, st)
  return root
}

beforeEach(() => {
  shell('dashboard')
  root = $('#main')
})

const busy = () => state({
  sessions: [
    session('strafe', '2026-12-13', 11), session('strafe', '2026-12-14', 12), session('strafe', '2026-12-15', 13),
    session('spray', '2026-12-10', 9),
  ],
  ratings: [{ date: '2026-12-01', rating: 9000, _i: 0 }, { date: '2026-12-10', rating: 9400, _i: 1 }],
  matches: [
    match('m1', '2026-12-10', { kd: 0.8, adr: 60, hs_pct: 30, map: 'de_inferno' }),
    match('m2', '2026-12-16', { kd: 1.2, adr: 90.4, hs_pct: 60 }),
  ],
})

describe('today', () => {
  it('lists drills with done, focus, warm-up and auto markers', () => {
    const r = render(busy())
    const today = box(r, 'Today')[0]
    const rows = all('.today-row', today)
    expect(rows.map((x) => x.querySelector('.grow')?.textContent)).toEqual(['Drill strafe', 'Drill spray'])
    expect(rows[0].className).toBe('today-row is-done ')
    expect(rows[0].querySelector('[aria-label="Done today"]')).not.toBeNull()
    expect(rows[0].querySelector('[aria-label="Warm-up only"]')).not.toBeNull()
    expect(rows[0].querySelector('[aria-label="Logged automatically"]')).toBeNull()
    expect($('.pill', rows[0]).textContent).toBe('5′')
    expect(rows[1].className).toBe('today-row  is-focus')
    expect(rows[1].querySelector('[aria-label="Not done today"]')).not.toBeNull()
    expect(rows[1].querySelector('[aria-label="Current focus"]')).not.toBeNull()
    expect(rows[1].querySelector('[aria-label="Logged automatically"]')).not.toBeNull()
    expect(all('.box-aside .stat-val', today).map((x) => x.textContent)).toEqual(['15′', '1/2'])
    expect(button('Start in CS2', rows[0]).className).toBe('btn btn-ghost ibtn')
  })

  it('a plain unpassed daily drill gets neither focus nor warm-up once another drill is focus', () => {
    const r = render(state({ plan: { ...state().plan, drills: [state().plan.drills[1], state().plan.drills[0]] } }))
    const rows = all('.today-row', box(r, 'Today')[0])
    expect(rows[1].querySelector('[aria-label="Current focus"], [aria-label="Warm-up only"]')).toBeNull()
  })
})

describe('week', () => {
  it('a game week: rings, hours, matches this week and the date range', () => {
    const r = render(busy())
    const wk = box(r, 'Game week')[0]
    expect(all('svg.ring', wk)).toHaveLength(3)
    expect(all('.ring-text', wk).map((t) => t.textContent)).toEqual(['0.2h', '3/3', '1'])
    expect(all('.hours .stat-val', wk).map((t) => t.textContent)).toEqual(['1.5h', '7h', '1.5h', '1'])
    expect($('.small', wk).textContent).toBe('12.15 – 12.21')
  })

  it('a drill week', () => {
    const r = render(state({ today: '2026-12-02' }))
    expect(box(r, 'Drill week')).toHaveLength(1)
    expect(box(r, 'Game week')).toHaveLength(0)
  })
})

describe('rating', () => {
  it('shows the latest rating, its change, the plan and the goal', () => {
    const r = render(busy())
    const rb = $('.rating-box', r)
    expect($('.big-num', rb).firstChild?.textContent).toBe('9,400')
    expect($('.delta', rb).className).toBe('text-success delta')
    expect($('.delta', rb).textContent).toBe('+400')
    expect(all('.hours .stat-val', rb).map((t) => t.textContent)).toEqual(['7,462', '20,000'])
    expect($('.pill', rb).className).toBe('pill pill-success')
    expect($('.pill', rb).textContent).toBe('+1938')
    expect($('.goal-fill', rb).getAttribute('style')).toBe('width:47.0%')
    expect($('.goal-expect', rb).getAttribute('style')).toBe('left:37.3%')
  })

  it('a drop and a deficit are shown in warning colours', () => {
    const r = render(state({ ratings: [{ date: '2026-12-01', rating: 7400, _i: 0 }, { date: '2026-12-10', rating: 7300, _i: 1 }] }))
    const rb = $('.rating-box', r)
    expect($('.delta', rb).className).toBe('text-danger delta')
    expect($('.delta', rb).textContent).toBe('-100')
    expect($('.pill', rb).className).toBe('pill pill-warning')
    expect($('.pill', rb).textContent).toBe('-162')
  })

  it('no ratings yet', () => {
    const r = render(state())
    const rb = $('.rating-box', r)
    expect($('.big-num', rb).textContent).toBe('–')
    expect(rb.querySelector('.pill')).toBeNull()
    expect($('.goal-fill', rb).getAttribute('style')).toBe('width:0.0%')
  })

  it('a single rating has no change badge; the button opens the rating dialog', () => {
    const r = render(state({ ratings: [{ date: '2026-12-01', rating: 30000, _i: 0 }] }))
    expect(r.querySelector('.delta')).toBeNull()
    expect($('.goal-fill', r).getAttribute('style')).toBe('width:100.0%')
    button('Add rating', r).click()
    expect(($('#log-dialog') as HTMLDialogElement).open).toBe(true)
  })

  it('the chart plots plan and ratings up to the last milestone', () => {
    const r = render(busy())
    const chart = $('section.span-12[aria-label="Premier rating"] svg.chart', r)
    expect(chart.getAttribute('aria-label')).toBe('Premier rating')
    expect(chart.getAttribute('viewBox')).toBe('0 0 960 300')
    expect(all('.s-plan circle', chart)).toHaveLength(3)
    expect(all('.s-main circle', chart)).toHaveLength(2)
    expect(chart.querySelector('line.target')).not.toBeNull()
    expect(chart.querySelector('line.mark')).not.toBeNull()
  })
})

describe('gates, weak spots, matches', () => {
  it('gates link to the drill cards with streaks', () => {
    const r = render(busy())
    const g = box(r, 'Drill gates')[0]
    const rows = all('a.gate-row', g)
    expect(rows.map((a) => a.getAttribute('href'))).toEqual(['/drills/#strafe', '/drills/#spray'])
    expect(rows[1].className).toBe('gate-row is-focus')
    expect(rows[0].querySelector('[aria-label="Gate passed"]')).not.toBeNull()
    expect($('.mono', rows[1]).textContent).toBe('≤ 5')
    expect($('.box-aside .stat-val', g).textContent).toBe('1/2')
  })

  it('weak spots ranked from the match metrics, furthest from target first', () => {
    const r = render(busy())
    const w = box(r, 'Weak spots')[0]
    expect(all('.gap-label', w).map((x) => x.textContent)).toEqual(['HS %', 'ADR'])
  })

  it('last matches, newest first, win or loss by K/D', () => {
    const r = render(busy())
    const cards = all('a.match-card', r)
    expect(cards.map((c) => c.getAttribute('href'))).toEqual(['/matches/#m2', '/matches/#m1'])
    expect(cards.map((c) => c.className)).toEqual(['match-card win', 'match-card loss'])
    expect(all('span', cards[1]).map((s) => s.textContent)).toEqual(['INF', '20-15-4', '60 ADR', '12.10'])
    expect(all('span', cards[0])[2].textContent).toBe('90 ADR')
  })

  it('empty weak spots and matches show the empty marker', () => {
    const r = render(state())
    expect(box(r, 'Weak spots')[0].querySelector('.empty')).not.toBeNull()
    expect(box(r, 'Matches')[0].querySelector('.empty')).not.toBeNull()
  })
})
