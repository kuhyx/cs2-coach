import { beforeEach, describe, expect, it } from 'vitest'
import type { State } from '../lib/types'
import { $, all, button, flush, json, shell, state, stubFetch } from '../test/fixtures'
import { renderPlan } from './plan'

let root: HTMLElement
const render = (st: State) => {
  renderPlan(root, st)
  return root
}
const section = (label: string) => all(`section.box[aria-label="${label}"]`, root)

beforeEach(() => {
  shell('plan')
  root = $('#main')
})

describe('start date', () => {
  it('shows the start date, today, cycle, month and the expected rating', () => {
    render(state())
    const top = section('Year plan')[0]
    expect(top.className).toBe('box span-12 summary-box')
    const input = $('input[type="date"]', top) as HTMLInputElement
    expect(input.value).toBe('2026-12-01')
    expect(input.getAttribute('aria-label')).toBe('Start date')
    expect(all('.stat-val', top).map((x) => x.textContent)).toEqual(['12.15', '#1', '1/12', '7,462'])
  })

  it('save posts the edited date to /api/settings', async () => {
    const f = stubFetch(() => json({ ok: true }))
    const changed = new Promise((r) => document.addEventListener('cs2c:changed', r, { once: true }))
    render(state())
    const input = $('input[type="date"]', root) as HTMLInputElement
    input.value = '2027-01-04'
    button('Save', root).click()
    await flush()
    await changed
    expect(f).toHaveBeenCalledTimes(1)
    const [url, init] = f.mock.calls[0]
    expect(url).toBe('/api/settings')
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({ start_date: '2027-01-04' })
  })
})

describe('loop', () => {
  it('six steps joined by arrows and a loop-back arrow', () => {
    render(state())
    const lp = $('.loop', root)
    expect(all('.loop-step .ico', lp).map((x) => x.getAttribute('aria-label'))).toEqual(
      ['Drills', 'Gate passed', 'Matches', 'Demos', 'Weak spots', 'Rework drills'])
    expect(all('.loop-arrow', lp).map((x) => x.textContent)).toEqual(['→', '→', '→', '→', '→', '↺'])
    expect([...lp.children].map((x) => x.className)).toEqual([
      'loop-step', 'loop-arrow', 'loop-step', 'loop-arrow', 'loop-step', 'loop-arrow',
      'loop-step', 'loop-arrow', 'loop-step', 'loop-arrow', 'loop-step', 'loop-arrow back'])
  })
})

describe('phases', () => {
  it('the current phase and a later one', () => {
    render(state())
    const ph = all('.phases > li', root)
    expect(ph.map((x) => x.className)).toEqual(['phase current', 'phase '])
    expect(ph.map((x) => x.textContent)).toEqual(['1-3Baseg1🏆 10k', '4-12Pushg2🏆 20k'])
  })

  it('an earlier phase is past', () => {
    render(state({ today: '2027-05-01' }))
    expect(all('.phases > li', root).map((x) => x.className)).toEqual(['phase past', 'phase current'])
  })
})

describe('cycle', () => {
  it('one row per week, the current one marked, bars scaled to the longest week', () => {
    render(state())
    const rows = all('.weeks > .week-row', root)
    expect(rows.map((x) => x.className)).toEqual(['week-row ', 'week-row ', 'week-row current'])
    expect(rows.map((x) => $('.ico', x).getAttribute('aria-label'))).toEqual(['Drill week', 'Drill week', 'Game week'])
    expect(rows.map((x) => $('.mono', x).textContent)).toEqual(['1', '2', '3'])
    const segs = all('.hseg', rows[2])
    expect(segs.map((x) => x.className)).toEqual(['hseg h-drills', 'hseg h-games', 'hseg h-review'])
    expect(segs.map((x) => x.getAttribute('style'))).toEqual(['width:15.0%', 'width:70.0%', 'width:15.0%'])
    expect(segs.map((x) => x.dataset.tip)).toEqual(['Drill hours 1.5h', 'Match hours 7h', 'Review hours 1.5h'])
    expect(segs.map((x) => x.textContent)).toEqual(['1.5', '7', '1.5'])
    expect(all('.legend .ico', root).map((x) => x.getAttribute('aria-label'))).toEqual(['Drill hours', 'Match hours', 'Review hours'])
  })
})

describe('milestones', () => {
  const rows = () => all('section[aria-label="Goal rating"] tbody tr', root)
  const cells = (r: HTMLElement) => all('td', r).map((x) => x.textContent)

  it('past milestones compare the real rating with the plan, future ones show a dash', () => {
    render(state({
      today: '2027-05-01',
      ratings: [{ date: '2026-11-30', rating: 7100, _i: 0 }, { date: '2027-02-01', rating: 9000, _i: 1 }, { date: '2027-04-01', rating: 9900, _i: 2 }],
    }))
    const r = rows()
    expect(r.map((x) => x.className)).toEqual(['past', 'past', ''])
    expect(r.map(cells)).toEqual([
      ['+0', '12.01', '7,000', '7,100'],
      ['+3', '03.02', '10,000', '9,000'],
      ['+12', '12.01', '20,000', '–'],
    ])
    expect(r.map((x) => all('td', x)[3].className)).toEqual(['num text-success', 'num text-danger', 'num muted'])
  })

  it('a past milestone without any rating yet', () => {
    render(state())
    const r = rows()
    expect(cells(r[0])).toEqual(['+0', '12.01', '7,000', '–'])
    expect(all('td', r[0])[3].className).toBe('num muted')
  })
})
