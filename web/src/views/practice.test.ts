import { beforeEach, describe, expect, it } from 'vitest'
import type { State } from '../lib/types'
import { $, all, input, shell, state } from '../test/fixtures'
import { renderPractice } from './practice'

let root: HTMLElement
const render = (st: State) => {
  renderPractice(root, st)
  return root
}

beforeEach(() => {
  shell('practice')
  root = $('#main')
})

// Six logs: the first is outside the last-five average.
const logs = () => [
  input('i1', '2026-12-01', { moving_pct: 30 }),
  input('i2', '2026-12-02', { moving_pct: 10 }),
  input('i3', '2026-12-03', { moving_pct: 10, median_stop_to_shot_ms: null }),
  input('i4', '2026-12-04', { moving_pct: 10 }),
  input('i5', '2026-12-05', { moving_pct: 10, counter_of_moving_stops_pct: 75.25 }),
  input('i6', '2026-12-06', { moving_pct: 20, first_shots: 25 }),
]
const busy = () => state({ inputs: logs() })

describe('no logs', () => {
  it('one practice box with the empty marker', () => {
    render(state())
    expect(all('section.box', root)).toHaveLength(1)
    expect($('section.box', root).getAttribute('aria-label')).toBe('Practice inputs')
    expect($('.empty .ico', root).getAttribute('aria-label')).toBe('No data yet')
    expect(root.querySelector('table')).toBeNull()
  })
})

describe('summary', () => {
  it('last-five averages coloured by target, stop-to-shot ignores nulls, total shots', () => {
    render(busy())
    const sum = $('section.summary-box[aria-label="Practice inputs"]', root)
    expect(all('.stat-val', sum).map((x) => x.textContent)).toEqual(['12%', '63.0%', '120', '275'])
    expect(all('.stat-val > span', sum).map((x) => x.className)).toEqual(['text-success', 'text-danger'])
    expect(all('.stat > .ico', sum).map((x) => x.getAttribute('aria-label'))).toEqual(
      ['Moving', 'Counter-strafed', 'Stop to shot, ms', 'First shots'])
  })
})

describe('charts', () => {
  it('moving and counter charts labelled from the targets, with target lines', () => {
    render(busy())
    const mv = $('section.span-6[aria-label="Moving"] svg.chart', root)
    const ct = $('section.span-6[aria-label="Counter-strafed"] svg.chart', root)
    expect(mv.getAttribute('aria-label')).toBe('Moving')
    expect(ct.getAttribute('aria-label')).toBe('Counter')
    expect(mv.getAttribute('viewBox')).toBe('0 0 480 200')
    expect(mv.querySelector('line.target')).not.toBeNull()
    expect(mv.querySelector('rect.pass-zone')).not.toBeNull()
    expect($('g.series', mv).getAttribute('class')).toBe('series s-main')
    expect($('g.series', ct).getAttribute('class')).toBe('series s-alt')
    expect(all('circle title', mv).map((t) => t.textContent)).toEqual([
      '2026-12-01: 30', '2026-12-02: 10', '2026-12-03: 10', '2026-12-04: 10', '2026-12-05: 10', '2026-12-06: 20'])
    // The counter chart always runs 0..100.
    expect(all('g.grid text', ct).map((t) => t.textContent).slice(0, 5)).toEqual(['0', '25', '50', '75', '100'])
  })

  it('without input targets: no colours, empty labels, no target line', () => {
    render(state({ inputs: logs(), targets: { match: {}, input: {} } }))
    const sum = $('section.summary-box', root)
    expect(all('.stat-val > span', sum).map((x) => x.className)).toEqual(['', ''])
    const charts = all('svg.chart', root)
    expect(charts.map((c) => c.getAttribute('aria-label'))).toEqual(['', ''])
    expect(charts.map((c) => c.querySelector('line.target'))).toEqual([null, null])
    expect(all('tbody tr', root).map((r) => all('td', r)[3].className)).toEqual(Array(6).fill('num '))
  })
})

describe('table', () => {
  it('rows newest first with shots, a split bar, moving, counter and stop-to-shot', () => {
    render(busy())
    const rows = all('tbody tr', root)
    const cells = (r: HTMLElement) => all('td', r).map((x) => x.textContent)
    expect(rows.map((r) => $('.mono', r).textContent)).toEqual(['12.06', '12.05', '12.04', '12.03', '12.02', '12.01'])
    expect(cells(rows[0]).filter((_, i) => i !== 2)).toEqual(['12.06', '25', '20', '60', '120'])
    expect(cells(rows[1])[4]).toBe('75.3')
    expect(cells(rows[3])[5]).toBe('–')
    expect(all('td', rows[0])[3].className).toBe('num text-danger')
    expect(all('td', rows[1])[3].className).toBe('num text-success')
    expect(all('td', rows[1])[4].className).toBe('num text-success')
    expect(all('td', rows[0])[4].className).toBe('num text-danger')
  })

  it('the split bar has one segment per key state, named by the log', () => {
    render(busy())
    const bar = $('tbody tr td.stack-cell svg.stack', root)
    expect(bar.getAttribute('aria-label')).toBe('i6.log')
    expect(all('rect', bar).map((r) => r.getAttribute('class'))).toEqual(['p-still', 'p-counter', 'p-release', 'p-moving'])
    expect(all('rect title', bar).map((t) => t.textContent)).toEqual(['Still 40%', 'Counter-strafed 30%', 'Key released 10%', 'Moving 20%'])
    expect(all('.legend .lg', root).map((x) => x.className)).toEqual(['lg p-still', 'lg p-counter', 'lg p-release', 'lg p-moving'])
  })
})
