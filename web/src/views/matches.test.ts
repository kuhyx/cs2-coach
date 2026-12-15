import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Match, State } from '../lib/types'
import { $, all, button, json, match, shell, state, stubFetch } from '../test/fixtures'
import { renderMatches } from './matches'

// renderMatches keeps the chosen metric and the open rows in module state, so
// tests below run in order and close what they open.
let root: HTMLElement
let current: State
let rerenders = 0
const render = (st: State) => {
  current = st
  renderMatches(root, st)
  return root
}
const onRerender = () => {
  rerenders++
  render(current)
}
const section = (label: string) => all(`section.box[aria-label="${label}"]`, root)

beforeEach(() => {
  shell('matches')
  root = $('#main')
  rerenders = 0
  document.addEventListener('cs2c:rerender', onRerender)
})

afterEach(() => {
  document.removeEventListener('cs2c:rerender', onRerender)
  vi.useRealTimers()
})

const m2 = (): Match => match('m2', '2026-12-14', {
  kd: 1.2, adr: 90.4, hs_pct: 55, moving_first_shots_pct: 12,
  flagged_rounds: [
    { tick: 100, round: 4, place: 'Banana', why: 'dry peek', cmd: 'demo_gototick 100' },
    { tick: 900, round: 11, place: 'CT', why: 'no trade', cmd: 'demo_gototick 900' },
  ],
  death_places: { B: 1, Mid: 3 },
  verdict: { summary: 'Solid game', good: ['aim'], bad: [{ text: 'wide peeks', drill: 'strafe' }, { text: 'odd', drill: 'ghost' }] },
})
const busy = () => state({ matches: [match('m1', '2026-12-10', { kd: 0.8, adr: 60, hs_pct: 30, map: 'de_inferno' }), m2()] })
const row = (id: string) => $(`tr#${id}`, root)

describe('summary', () => {
  it('match count, average K/D of the last ten, flagged rounds and the last verdict', () => {
    render(busy())
    const sum = section('Matches')[0]
    expect(all('.stat-val', sum).map((x) => x.textContent)).toEqual(['2', '1', '2'])
    const v = section('Last match in plain words')[0]
    expect($('.verdict-summary', v).textContent).toBe('Solid game')
    expect(all('.verdict-list li', v).map((x) => x.textContent)).toEqual(['✓ aim', '✗ wide peeks ↔️ Drill strafe', '✗ odd  ghost'])
  })

  it('no matches: empty chart and weak spots, no table and no verdict', () => {
    render(state())
    expect(all('.stat-val', section('Matches')[0]).map((x) => x.textContent)).toEqual(['0', '–', '0'])
    expect(section('Last match in plain words')).toHaveLength(0)
    expect($('.empty', section('Rounds')[0])).toBeTruthy()
    expect($('.empty', section('Weak spots')[0])).toBeTruthy()
    expect(root.querySelector('table')).toBeNull()
  })

  it('a last match without a verdict gets no verdict box', () => {
    render(state({ matches: [match('m1', '2026-12-10')] }))
    expect(section('Last match in plain words')).toHaveLength(0)
  })
})

describe('trend', () => {
  it('defaults to moving first shots, which has no target here', () => {
    render(busy())
    const tr = section('Rounds')[0]
    expect($('.chart-title', tr).textContent).toBe('moving_first_shots_pct')
    const chart = $('svg.chart', tr)
    expect(chart.getAttribute('aria-label')).toBe('moving_first_shots_pct')
    expect(chart.querySelector('line.target')).toBeNull()
    expect(all('circle title', chart).map((t) => t.textContent)).toEqual(['2026-12-14 MIR: 12'])
    const tabs = all('[role="tab"]', tr)
    expect(tabs.map((b) => b.getAttribute('aria-label'))).toEqual(['ADR', 'HS %'])
    expect(tabs.map((b) => b.getAttribute('aria-selected'))).toEqual(['false', 'false'])
    expect(tabs.map((b) => b.textContent)).toEqual(['💥', '🎯'])
  })

  it('no match carries the metric: empty chart', () => {
    render(state({ matches: [match('m1', '2026-12-10')] }))
    expect($('.empty', section('Rounds')[0])).toBeTruthy()
  })

  it('the picker switches the metric and asks for a re-render', () => {
    render(busy())
    button('ADR', root).click()
    expect(rerenders).toBe(1)
    const tr = section('Rounds')[0]
    expect($('.chart-title', tr).textContent).toBe('ADR')
    expect(button('ADR', tr).className).toBe('seg-btn active')
    expect(button('ADR', tr).getAttribute('aria-selected')).toBe('true')
    expect(button('HS %', tr).className).toBe('seg-btn ')
    expect($('svg.chart', tr).querySelector('line.target')).not.toBeNull()
    expect(all('svg.chart circle title', tr).map((t) => t.textContent)).toEqual(['2026-12-10 INF: 60', '2026-12-14 MIR: 90.4'])
  })

  it('a metric without its own icon gets the target glyph', () => {
    const st = busy()
    st.targets.match.odd = { target: 1, higher: true, label: 'Odd' }
    render(st)
    expect(button('Odd', root).textContent).toBe('🎚️')
  })
})

describe('weak spots', () => {
  it('one gap bar per target metric, worst first', () => {
    render(busy())
    expect(all('.gap-list .gap-row', section('Weak spots')[0]).map((x) => x.getAttribute('aria-label'))).toEqual(['HS %', 'ADR'])
  })
})

describe('table', () => {
  it('rows newest first with date, map, score, metric cells and flagged count', () => {
    render(busy())
    expect(all('tbody tr', root).map((r) => r.id)).toEqual(['m2', 'm1'])
    const cells = all('td', row('m2'))
    expect(cells.map((c) => c.textContent)).toEqual(['12.14', 'MIR', '20-15-4', '1.20', '90', '55', '12', '–', '–', '–', '–', '2'])
    expect($('.map-code', row('m2')).dataset.tip).toBe('de_mirage')
    expect(cells[3].className).toBe('num ')
    expect(cells[4].className).toBe('num text-success')
    expect(cells[5].className).toBe('num text-success')
    expect(cells[7].className).toBe('num muted')
    const old = all('td', row('m1'))
    expect(old.map((c) => c.textContent)[11]).toBe('0')
    expect(old[4].className).toBe('num text-danger')
    expect(old[6].textContent).toBe('–')
    expect(row('m1').className).toBe('click ')
    expect(row('m1').getAttribute('tabindex')).toBe('0')
  })

  it('a click opens the detail row and a second click closes it', () => {
    render(busy())
    row('m2').click()
    expect(rerenders).toBe(1)
    expect(row('m2').className).toBe('click open')
    const det = row('m2').nextElementSibling as HTMLElement
    expect(det.className).toBe('detail-row')
    expect($('td', det).getAttribute('colspan')).toBe('12')
    expect($('.verdict-summary', det).textContent).toBe('Solid game')
    const flags = all('.flag-list .flag-row', det)
    expect(flags.map((f) => [...f.children].slice(0, 4).map((c) => c.textContent))).toEqual([
      ['R4', 'Banana', 'dry peek', 'demo_gototick 100'],
      ['R11', 'CT', 'no trade', 'demo_gototick 900'],
    ])
    expect(all('.tags .pill', det).map((p) => p.textContent)).toEqual(['Mid ×3', 'B ×1'])
    row('m2').click()
    expect(rerenders).toBe(2)
    expect(all('.detail-row', root)).toHaveLength(0)
  })

  it('Enter and Space toggle, other keys do nothing', () => {
    render(busy())
    const key = (k: string) => {
      const e = new KeyboardEvent('keydown', { key: k, cancelable: true })
      row('m1').dispatchEvent(e)
      return e
    }
    expect(key('Enter').defaultPrevented).toBe(true)
    expect(row('m1').className).toBe('click open')
    expect(key('a').defaultPrevented).toBe(false)
    expect(rerenders).toBe(1)
    expect(row('m1').className).toBe('click open')
    expect(key(' ').defaultPrevented).toBe(true)
    expect(rerenders).toBe(2)
    expect(row('m1').className).toBe('click ')
  })

  it('a match with nothing to show opens an empty detail', () => {
    render(busy())
    row('m1').click()
    const det = $('.match-detail', root)
    expect(det.children).toHaveLength(0)
    row('m1').click()
  })

  it('the copy button copies the console command and flashes for 600 ms', async () => {
    vi.useFakeTimers()
    const write = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue(undefined)
    render(busy())
    row('m2').click()
    const btn = button('Copy console command', all('.flag-row', root)[1])
    btn.click()
    expect(write).toHaveBeenCalledWith('demo_gototick 900')
    await vi.advanceTimersByTimeAsync(0)
    expect(btn.classList.contains('flash')).toBe(true)
    await vi.advanceTimersByTimeAsync(599)
    expect(btn.classList.contains('flash')).toBe(true)
    await vi.advanceTimersByTimeAsync(1)
    expect(btn.classList.contains('flash')).toBe(false)
    row('m2').click()
  })
})

describe('ingest', () => {
  it('posts /api/ingest and stays disabled for five seconds', async () => {
    vi.useFakeTimers()
    const f = stubFetch(() => json({ ok: true }))
    render(busy())
    const btn = button('Scan for new demos', root)
    btn.click()
    expect(btn.disabled).toBe(true)
    await vi.advanceTimersByTimeAsync(0)
    expect(f).toHaveBeenCalledTimes(1)
    const [url, init] = f.mock.calls[0]
    expect(url).toBe('/api/ingest')
    expect(JSON.parse(String(init?.body))).toEqual({})
    await vi.advanceTimersByTimeAsync(4999)
    expect(btn.disabled).toBe(true)
    await vi.advanceTimersByTimeAsync(1)
    expect(btn.disabled).toBe(false)
  })
})
