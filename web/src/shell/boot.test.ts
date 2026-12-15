// boot.ts wires itself up on import (document listeners, a 60 s interval, the
// first load), so it is imported once and the tests below run in order.
import { afterAll, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Health, State } from '../lib/types'
import { $, all, flush, health, json, live, shell, state, stubFetch } from '../test/fixtures'

vi.mock('@kuhyx/kuhy-credit', () => ({}))

let st: State = state()
let hl: Health = health()
let fail = false
let f: ReturnType<typeof stubFetch>
let vis: DocumentVisibilityState = 'visible'
Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => vis })

const loads = () => f.mock.calls.filter(([u]) => u === '/api/state').length
const badges = (id: string) => all(`#${id} .badge`).map((b) => [b.getAttribute('aria-label'), b.className])
const key = (init: KeyboardEventInit, target: Element = document.body) => {
  const e = new KeyboardEvent('keydown', { bubbles: true, cancelable: true, ...init })
  target.dispatchEvent(e)
  return e
}

beforeEach(() => {
  vis = 'visible'
  fail = false
  f = stubFetch((url) => {
    if (url === '/api/state') return fail ? json({ error: 'x' }, 500) : json(st)
    if (url === '/api/health') return json(hl)
    if (url === '/api/live') return json(null)
    throw new Error(`unexpected ${url}`)
  })
})

afterAll(() => {
  vi.useRealTimers()
})

describe('first load', () => {
  it('fetches state and health, paints badges, renders the page and scrolls to the hash', async () => {
    shell('drills')
    location.hash = '#spray'
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    const into = vi.spyOn(HTMLElement.prototype, 'scrollIntoView')
    const to = vi.spyOn(window, 'scrollTo')
    await import('./boot')
    await flush()
    expect(f.mock.calls.map(([u]) => u)).toEqual(['/api/state', '/api/health'])
    expect(all('#main article.drill-card').map((a) => a.id)).toEqual(['strafe', 'spray'])
    expect(into).toHaveBeenCalledTimes(1)
    expect(into.mock.contexts[0]).toBe($('#spray'))
    expect(into).toHaveBeenCalledWith({ block: 'center' })
    expect(to).not.toHaveBeenCalled()
    // 2026-12-15 is week 3 of the cycle, a game week, in cycle 1, phase 1, month 1.
    expect(badges('cycle-badges')).toEqual([
      ['Game week 3/3', 'badge badge-accent'], ['Cycle #1', 'badge'], ['Phase 1/2', 'badge'], ['Month 1/12', 'badge'],
    ])
    expect(all('#cycle-badges .badge-val').map((b) => b.textContent)).toEqual(['3/3', '#1', '1/2', '1/12'])
    expect($('#cycle-badges .badge').dataset.tip).toBe('Game week')
    expect(badges('health-badges')).toEqual([
      ['CS2 install ✓', 'badge ok'], ['Input recorder ●', 'badge ok'], ['Demo watcher ●', 'badge bad'],
      ['Weekly report timer ●', 'badge ok'], ['Demos 7', 'badge'],
    ])
    expect($('#live-bar').hidden).toBe(true)
  })
})

describe('re-rendering', () => {
  it('cs2c:rerender repaints from the last state without fetching and keeps the scroll', () => {
    const to = vi.spyOn(window, 'scrollTo')
    $('#main').replaceChildren()
    document.dispatchEvent(new CustomEvent('cs2c:rerender'))
    expect(f).not.toHaveBeenCalled()
    expect(all('#main article.drill-card')).toHaveLength(2)
    expect(to).toHaveBeenCalledWith(0, 0)
  })

  it('a page without data-page falls back to the dashboard', () => {
    delete $('#main').dataset.page
    document.dispatchEvent(new CustomEvent('cs2c:rerender'))
    expect($('#main').querySelector('.today-row')).not.toBeNull()
    expect($('#main').querySelector('article.drill-card')).toBeNull()
    $('#main').dataset.page = 'drills'
  })

  it('cs2c:changed reloads and paints the new state', async () => {
    st = state({ today: '2026-12-02' })
    hl = health({ cs2: { present: true, ready: false, pct: 42 }, demos: 9, units: { 'cs2-coach-inputrec.service': false, 'cs2-coach-ingest.path': true, 'cs2-coach-report.timer': false } })
    document.dispatchEvent(new CustomEvent('cs2c:changed'))
    await flush()
    expect(loads()).toBe(1)
    expect(badges('cycle-badges')[0]).toEqual(['Drill week 1/3', 'badge badge-accent'])
    expect(badges('health-badges')).toEqual([
      ['CS2 install 42%', 'badge warn'], ['Input recorder ●', 'badge bad'], ['Demo watcher ●', 'badge ok'],
      ['Weekly report timer ●', 'badge bad'], ['Demos 9', 'badge'],
    ])
  })

  it('agent releases add a badge: "now" while one runs, else how many started', async () => {
    const row = (event: 'start' | 'end' | 'refused', text: string) => ({ event, at: '2026-12-15T12:00:00+00:00', text })
    hl = health({ releases: { active: true, recent: [row('end', 'back'), row('start', 'leetcode_guard steps back')] } })
    $('#refresh').click()
    await flush()
    expect(badges('health-badges').at(-1)).toEqual([
      'Lock released for a Claude test (last: leetcode_guard steps back) now', 'badge warn'])
    hl = health({ releases: { active: false, recent: [row('start', 'a'), row('end', 'lock is back')] } })
    $('#refresh').click()
    await flush()
    expect(badges('health-badges').at(-1)).toEqual(['Lock released for a Claude test (last: lock is back) 1', 'badge'])
    hl = health()
  })

  it('before the start date only the countdown badge shows', async () => {
    st = state({ today: '2026-11-20' })
    $('#refresh').click()
    await flush()
    expect(loads()).toBe(1)
    expect(badges('cycle-badges')).toEqual([['Start date −11d', 'badge badge-accent']])
  })

  it('a second load while one runs is dropped', async () => {
    document.dispatchEvent(new CustomEvent('cs2c:changed'))
    document.dispatchEvent(new CustomEvent('cs2c:changed'))
    await flush()
    expect(loads()).toBe(1)
  })

  it('a failed load shows the warning, and the next load works again', async () => {
    fail = true
    $('#refresh').click()
    await flush()
    expect($('#main .empty.text-danger').textContent).toBe('🫙 ⚠️')
    fail = false
    $('#refresh').click()
    await flush()
    expect(loads()).toBe(2)
    expect(all('#main article.drill-card')).toHaveLength(2)
  })
})

describe('background reloads', () => {
  it('visibilitychange reloads only when the page is visible', async () => {
    vis = 'hidden'
    document.dispatchEvent(new Event('visibilitychange'))
    await flush()
    expect(loads()).toBe(0)
    vis = 'visible'
    document.dispatchEvent(new Event('visibilitychange'))
    await flush()
    expect(loads()).toBe(1)
  })

  it('every 60 s, only when visible', async () => {
    vis = 'hidden'
    vi.advanceTimersByTime(60_000)
    await flush()
    expect(loads()).toBe(0)
    vis = 'visible'
    vi.advanceTimersByTime(60_000)
    await flush()
    expect(loads()).toBe(1)
  })

  it('a running drill is watched; when it ends the page reloads', async () => {
    st = state({ active: live() })
    $('#refresh').click()
    await flush()
    expect($('#live-bar').hidden).toBe(false)
    st = state()
    vi.advanceTimersByTime(2000)
    await flush()
    expect(f.mock.calls.map(([u]) => u)).toEqual(['/api/state', '/api/health', '/api/live', '/api/state', '/api/health'])
    expect($('#live-bar').hidden).toBe(true)
  })
})

describe('tooltips', () => {
  it('pointerover on a [data-tip] shows and places the tip under it', () => {
    const badge = $('#health-badges .badge')
    vi.spyOn(badge, 'getBoundingClientRect').mockReturnValue({ left: 100, width: 20, bottom: 50 } as DOMRect)
    badge.firstElementChild?.dispatchEvent(new Event('pointerover', { bubbles: true }))
    const tip = $('#tip')
    expect(tip.hidden).toBe(false)
    expect(tip.textContent).toBe('CS2 install')
    expect(tip.style.left).toBe('110px')
    expect(tip.style.top).toBe('56px')
    document.body.dispatchEvent(new Event('pointerout', { bubbles: true }))
    expect(tip.hidden).toBe(true)
  })

  it('stays inside the window edges', () => {
    const badge = $('#health-badges .badge')
    vi.spyOn(badge, 'getBoundingClientRect').mockReturnValue({ left: -50, width: 0, bottom: 0 } as DOMRect)
    badge.dispatchEvent(new Event('pointerover', { bubbles: true }))
    expect($('#tip').style.left).toBe('4px')
    vi.spyOn(badge, 'getBoundingClientRect').mockReturnValue({ left: 5000, width: 0, bottom: 0 } as DOMRect)
    badge.dispatchEvent(new Event('focusin', { bubbles: true }))
    expect($('#tip').style.left).toBe(`${window.innerWidth - 4}px`)
  })

  it('focus shows it; focusout and scroll hide it; elements without a tip do nothing', () => {
    const tip = $('#tip')
    const badge = $('#health-badges .badge')
    badge.dispatchEvent(new Event('focusin', { bubbles: true }))
    expect(tip.hidden).toBe(false)
    badge.dispatchEvent(new Event('focusout', { bubbles: true }))
    expect(tip.hidden).toBe(true)
    badge.dispatchEvent(new Event('pointerover', { bubbles: true }))
    $('#main').dispatchEvent(new Event('scroll'))
    expect(tip.hidden).toBe(true)
    tip.textContent = 'old'
    $('#refresh').dispatchEvent(new Event('pointerover', { bubbles: true }))
    expect(tip.hidden).toBe(true)
    expect(tip.textContent).toBe('old')
  })
})

describe('keys', () => {
  it('Alt+digit follows the nav link with that key', () => {
    const a = $('a.nav-link[data-key="2"]')
    const click = vi.spyOn(a, 'click').mockImplementation(() => undefined)
    expect(key({ key: '2', altKey: true }).defaultPrevented).toBe(true)
    expect(click).toHaveBeenCalledTimes(1)
    expect(key({ key: '9', altKey: true }).defaultPrevented).toBe(false)
    expect(key({ key: 'r', altKey: true }).defaultPrevented).toBe(false)
    expect(click).toHaveBeenCalledTimes(1)
    expect(f).not.toHaveBeenCalled()
  })

  it('r and R reload', async () => {
    key({ key: 'r' })
    await flush()
    key({ key: 'R' })
    await flush()
    expect(loads()).toBe(2)
  })

  it('r while typing or with a modifier does not', async () => {
    const input = document.createElement('input')
    $('#main').append(input)
    key({ key: 'r' }, input)
    key({ key: 'r' }, $('#log-dialog'))
    key({ key: 'r', ctrlKey: true })
    key({ key: 'r', metaKey: true })
    key({ key: 'x' })
    await flush()
    expect(loads()).toBe(0)
  })
})
