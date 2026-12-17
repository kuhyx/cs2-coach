import { beforeEach, describe, expect, it } from 'vitest'
import type { State } from '../lib/types'
import { $, all, button, flush, json, live, session, shell, state, stubFetch } from '../test/fixtures'
import { renderDrills } from './drills'

let root: HTMLElement
const render = (st: State) => {
  renderDrills(root, st)
  return root
}
const card = (id: string) => $(`article#${id}`, root)
const stats = (el: HTMLElement) => all(':scope > .drill-stats > .stat .stat-val', el).map((x) => x.textContent)

beforeEach(() => {
  shell('drills')
  root = $('#main')
})

// strafe: three passing days in a row -> gate passed on 12-12; spray (lower is better, target 5) open.
const busy = () => state({
  sessions: [
    session('strafe', '2026-12-12', 12, { _i: 2 }),
    session('strafe', '2026-12-10', 10, { _i: 0, note: 'warm', verified: true }),
    session('strafe', '2026-12-11', 11, { _i: 1 }),
    session('spray', '2026-12-14', 7),
  ],
})

describe('summary', () => {
  it('counts passed gates, the streak, daily minutes and sessions', () => {
    const r = render(busy())
    const sum = $('section.box.summary-box[aria-label="Drill gates"]', r)
    expect(all('.stat-val', sum).map((x) => x.textContent)).toEqual(['1/2', '× 3', '10′', '4'])
    expect(all('.stat > .ico', sum).map((x) => x.getAttribute('aria-label'))).toEqual(['Gate passed', 'Streak', 'Every day', 'Rounds'])
  })

  it('an empty tracker', () => {
    const r = render(state())
    expect(all('.summary-box .stat-val', r).map((x) => x.textContent)).toEqual(['0/2', '× 3', '10′', '0'])
  })
})

describe('cards', () => {
  it('one card per drill in plan order, the first unpassed one is the focus', () => {
    render(busy())
    expect(all('.drill-grid > article', root).map((a) => a.id)).toEqual(['strafe', 'spray'])
    expect(card('strafe').className).toBe('drill-card passed ')
    expect(card('spray').className).toBe('drill-card  is-focus')
    expect($('h2', card('strafe')).textContent).toBe('Drill strafe')
    const head = (id: string) => all('.drill-head > .ico', card(id)).map((x) => x.getAttribute('aria-label'))
    expect(head('strafe')).toEqual(['Gate passed', 'Every day'])
    expect(head('spray')).toEqual(['Current focus', 'Rotates', 'Logged automatically'])
  })

  it('an open gate that is not the focus', () => {
    render(state())
    expect(card('strafe').className).toBe('drill-card  is-focus')
    expect(card('spray').className).toBe('drill-card  ')
    expect(card('spray').querySelector('.drill-head [aria-label="Not passed yet"]')).not.toBeNull()
  })

  it('facts: how, where, gate and the pass rule', () => {
    render(busy())
    expect(all('.drill-facts dd', card('spray')).map((x) => x.textContent)).toEqual(['how spray', 'where spray', 'gate spray hits ≤ 5'])
    expect($('.drill-facts .pill', card('strafe')).textContent).toBe('hits ≥ 10')
  })

  it('stats: streak dots, minutes, last, best, sessions and the pass date', () => {
    render(busy())
    expect(stats(card('strafe'))).toEqual(['10′', '12', '12', '3', '12.12'])
    expect($('.dots', card('strafe')).getAttribute('aria-label')).toBe('Streak 3/3')
    expect($('.drill-stats .stat:nth-of-type(2) .stat-val > span', card('strafe')).className).toBe('text-success')
    expect(stats(card('spray'))).toEqual(['10′', '7', '7', '1'])
    expect($('.drill-stats .stat:nth-of-type(2) .stat-val > span', card('spray')).className).toBe('text-danger')
  })

  it('no sessions: dashes, no chart and no history', () => {
    render(state())
    expect(stats(card('strafe'))).toEqual(['10′', '–', '–', '0'])
    expect(card('strafe').querySelector('svg.chart')).toBeNull()
    expect(card('strafe').querySelector('table')).toBeNull()
  })

  it('a chart of the sessions in order, axes titled, dots against the gate', () => {
    render(busy())
    const sp = $('svg.chart', card('strafe'))
    expect(sp.getAttribute('aria-label')).toBe('Drill strafe')
    expect(all('circle', sp).map((c) => c.getAttribute('class'))).toEqual(['ok', 'ok', 'ok'])
    expect(all('.axis-title', sp).map((t) => t.textContent)).toEqual([expect.any(String), 'session (number, date)'])
    expect(all('.chart-key text', sp).map((t) => t.textContent)).toContain('you')
  })
})

describe('history', () => {
  it('up to five sessions: a plain table, newest first', () => {
    render(busy())
    const t = $('table.table', card('strafe'))
    expect(t.parentElement).toBe(card('strafe'))
    const rows = all('tbody tr', t)
    expect(rows.map((r) => r.querySelector('.mono')?.textContent)).toEqual(['12.12', '12.11', '12.10'])
    expect(rows.map((r) => $('.note', r).textContent)).toEqual(['', '', 'warm'])
    expect(rows.map((r) => r.querySelector('[aria-label="Verified by the game"]') !== null)).toEqual([false, false, true])
    expect($('.num span', rows[0]).className).toBe('text-success')
  })

  it('more than five sessions fold into details with a count', () => {
    const days = ['01', '02', '03', '04', '05', '06']
    render(state({ sessions: days.map((d, i) => session('spray', `2026-12-${d}`, i, { _i: i })) }))
    const det = $('details.more', card('spray'))
    expect($('summary', det).getAttribute('aria-label')).toBe('Last')
    expect($('summary', det).textContent).toBe('🕘 6')
    expect(all('tbody tr', det)).toHaveLength(6)
  })

  it('the delete button posts the session index; rows without an index have none', async () => {
    const f = stubFetch(() => json({ ok: true }))
    render(busy())
    const rows = all('tbody tr', card('strafe'))
    button('Delete', rows[1]).click()
    await flush()
    expect(f).toHaveBeenCalledTimes(1)
    const [url, init] = f.mock.calls[0]
    expect(url).toBe('/api/delete')
    expect(JSON.parse(String(init?.body))).toEqual({ kind: 'session', index: 1 })
    expect(all('button[aria-label="Delete"]', card('spray'))).toHaveLength(0)
  })
})

describe('start buttons', () => {
  it('enabled when nothing runs', () => {
    render(busy())
    expect(button('Start in CS2', card('strafe')).disabled).toBe(false)
  })

  it('disabled while a drill is active', () => {
    render(state({ active: live() }))
    expect(all('button[aria-label="Start in CS2"]', root).map((b) => (b as HTMLButtonElement).disabled)).toEqual([true, true])
  })
})
