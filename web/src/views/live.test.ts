import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { $, all, button, drill, evidence, flush, json, live, plan, shell, state, stubFetch } from '../test/fixtures'
import { openResult, renderLive, startButton, watchLive } from './live'
import type { Evidence } from '../lib/types'

const st = state({ plan: plan({ drills: [drill('strafe'), drill('dm', { score: 'kills_10min' }), drill('spray', { score: 'log' })] }) })
const toast = () => $('#toast')
const bar = () => $('#live-bar')
const dlg = () => $('#log-dialog') as HTMLDialogElement
const body = (call: unknown[]) => JSON.parse(String((call[1] as RequestInit).body))

beforeEach(() => shell())
afterEach(() => vi.useRealTimers())

describe('startButton', () => {
  it('is disabled while a session runs', () => {
    expect(startButton(drill('a'), state({ active: live() })).disabled).toBe(true)
    const b = startButton(drill('a'), st, 'x')
    expect(b.disabled).toBe(false)
    expect(b.className).toBe('x ibtn')
  })

  it('starts the drill and confirms with a toast', async () => {
    const f = stubFetch(() => json({}))
    const b = startButton(drill('strafe'), st)
    b.click()
    expect(b.disabled).toBe(true)
    await flush()
    expect(f.mock.calls[0][0]).toBe('/api/start')
    expect(body(f.mock.calls[0])).toEqual({ drill: 'strafe' })
    expect(b.disabled).toBe(false)
    expect(toast().hidden).toBe(false)
    expect(toast().className).toBe('toast ok')
    expect($('.toast-tip', toast()).textContent).toBe('Start in CS2')
  })

  it('explains known server refusals, falls back for anything else', async () => {
    stubFetch(() => json({ error: 'subscribe' }, 409))
    startButton(drill('strafe'), st).click()
    await flush()
    expect(toast().className).toBe('toast bad')
    expect($('.toast-tip', toast()).textContent).toBe('Subscribe to the map in Steam, then start again')

    stubFetch(() => json({ error: 'weird' }, 500))
    startButton(drill('strafe'), st).click()
    await flush()
    expect($('.toast-tip', toast()).textContent).toBe('That did not go through: reload the page and try again')

    stubFetch(() => Promise.reject(new TypeError('offline')))
    startButton(drill('strafe'), st).click()
    await flush()
    expect($('.toast-tip', toast()).textContent).toBe('That did not go through: reload the page and try again')
  })

  it('the toast hides itself, a newer toast restarts the clock', async () => {
    vi.useFakeTimers()
    stubFetch(() => json({}))
    startButton(drill('strafe'), st).click()
    await vi.advanceTimersByTimeAsync(3000)
    startButton(drill('strafe'), st).click()
    await vi.advanceTimersByTimeAsync(3000)
    expect(toast().hidden).toBe(false)
    await vi.advanceTimersByTimeAsync(1000)
    expect(toast().hidden).toBe(true)
  })
})

describe('renderLive', () => {
  it('hides the bar without a session or for an unknown drill', () => {
    bar().hidden = false
    bar().textContent = 'stale'
    renderLive(st, null)
    expect(bar().hidden).toBe(true)
    expect(bar().textContent).toBe('')
    bar().hidden = false
    renderLive(st, live({ drill: 'gone' }))
    expect(bar().hidden).toBe(true)
  })

  it('shows the key logger only when CS2 runs without a key log for 30 s', () => {
    const warns = (e: Partial<Evidence>) => {
      renderLive(st, live({ evidence: evidence(e) }))
      return bar().querySelectorAll('.live-warn').length
    }
    expect(warns({ cs2: true, inputs: false, elapsed_s: 30 })).toBe(1)
    expect(warns({ cs2: true, inputs: false, elapsed_s: 29 })).toBe(0)
    expect(warns({ cs2: false, inputs: false, elapsed_s: 300 })).toBe(0)
    expect(warns({ cs2: true, inputs: true, elapsed_s: 300 })).toBe(0)
  })

  it('shows the drill, clock, checks, meter and counters', () => {
    renderLive(st, live({ evidence: evidence({ cs2: true, gsi: false, on_map: true, inputs: false }) }))
    expect(bar().hidden).toBe(false)
    expect(bar().classList.contains('is-verified')).toBe(false)
    expect($('.live-head strong', bar()).textContent).toBe('Drill strafe')
    expect($('.live-head .pill', bar()).textContent).toBe('aim_map')
    expect($('.live-clock', bar()).textContent).toBe('2:05')
    expect(all('.live-check', bar()).map((c) => c.getAttribute('aria-label'))).toEqual(['CS2 running ✓', 'Game link ✗', 'On the drill map ✓', 'Key logger silent: active minutes and shots cannot count'])
    expect($('.live-fill', bar()).getAttribute('style')).toBe('width:50.0%')
    expect($('.live-meter .mono', bar()).textContent).toBe('2/4′')
    expect($('.live-stats', bar()).textContent).toContain('30/100')
    expect(bar().querySelector('[aria-label="Kills"]')).toBeNull()
    expect(bar().querySelector('[aria-label="Measured result"]')).toBeNull()
    expect(bar().querySelector('[aria-label="Not verified yet"]')).not.toBeNull()
    expect(button('Finish and log', bar()).className).toBe('btn btn-ghost ibtn')
  })

  it('verified kills drill with a score and no time requirement', () => {
    const ev = evidence({ verified: true, ok_time: true, ok_shots: true, need_min: 0, kills: 12, score: 12.5 })
    renderLive(st, live({ drill: 'dm', mode: 'deathmatch', evidence: ev }))
    expect(bar().classList.contains('is-verified')).toBe(true)
    expect($('.live-head .pill', bar()).textContent).toBe('deathmatch')
    expect($('.live-fill', bar()).className).toBe('live-fill ok')
    expect($('.live-fill', bar()).getAttribute('style')).toBe('width:100.0%')
    expect($('.live-stats .text-success', bar()).textContent).toContain('30/100')
    expect($('.live-stats', bar()).textContent).toContain('12')
    expect($('.live-stats', bar()).textContent).toContain('12.5')
    expect(bar().querySelector('[aria-label="Verified by the game"]')).not.toBeNull()
    expect(button('Finish and log', bar()).className).toBe('btn btn-primary ibtn')
  })

  it('official deathmatch shows its kills and each rule check measured so far', () => {
    const dmSt = state({ plan: plan({ drills: [drill('dm', { score: 'dm' })] }) })
    const checks = [
      { what: 'your guns (% of kills)', value: 90, limit: 80, higher: true, ok: true },
      { what: 'bursts past 5 bullets (%)', value: 25, limit: 10, higher: false, ok: false },
      { what: 'first shots on the move (%)', value: null, limit: 15, higher: false, ok: null },
    ]
    const rules = { rule: 'tap', kills: 10, counted: 9, checks, kept: false }
    renderLive(dmSt, live({ drill: 'dm', mode: 'deathmatch', evidence: evidence({ kills: 10, rules }) }))
    expect(bar().querySelector('[aria-label="Kills"]')).not.toBeNull()
    const chips = [...bar().querySelectorAll('.live-rules .live-check')]
    expect(chips.map((c) => c.className)).toEqual(['live-check ok', 'live-check off'])
    expect(chips[0].getAttribute('data-tip')).toBe('your guns (% of kills): 90 (≥ 80)')
    expect(chips[1].getAttribute('aria-label')).toBe('bursts past 5 bullets (%): 25 (≤ 10) ✗')
    expect($('.live-rules .mono', bar()).textContent).toBe('9/10')
    expect($('.live-rules .ico', bar()).className).toBe('ico text-danger')
    for (const [kept, cls] of [[true, 'ico text-success'], [null, 'ico muted']] as const) {
      renderLive(dmSt, live({ drill: 'dm', evidence: evidence({ rules: { ...rules, kept } }) }))
      expect($('.live-rules .ico', bar()).className).toBe(cls)
    }
    renderLive(st, live({ drill: 'strafe' }))
    expect(bar().querySelector('.live-rules')).toBeNull()
  })

  it('shows the coach\'s hint (DM in the menu: queue) only when there is one', () => {
    renderLive(st, live({ hint: 'Queue now in CS2: PLAY > Deathmatch' }))
    expect($('.live-hint', bar()).textContent).toBe('Queue now in CS2: PLAY > Deathmatch')
    renderLive(st, live({ hint: null }))
    expect(bar().querySelector('.live-hint')).toBeNull()
  })

  it('no map and no mode leaves the target empty', () => {
    renderLive(st, live({ map: null, mode: null }))
    expect($('.live-head .pill', bar()).textContent).toBe('')
  })

  it('stage "score" opens the result dialog once per session', () => {
    renderLive(st, live({ started: 500, stage: 'score' }))
    expect(dlg().open).toBe(true)
    dlg().close()
    renderLive(st, live({ started: 500, stage: 'score' }))
    expect(dlg().open).toBe(false)
  })
})

describe('finish and abort', () => {
  it('a verified self-scored drill asks for the result straight away', () => {
    const f = stubFetch(() => json({}))
    renderLive(st, live({ evidence: evidence({ verified: true }) }))
    button('Finish and log', bar()).click()
    expect(dlg().open).toBe(true)
    expect(f).not.toHaveBeenCalled()
  })

  it('otherwise finishes on the server and confirms', async () => {
    const f = stubFetch(() => json({}))
    renderLive(st, live({ drill: 'spray', evidence: evidence({ verified: true }) }))
    button('Finish and log', bar()).click()
    await flush()
    expect(f.mock.calls[0][0]).toBe('/api/finish')
    expect(body(f.mock.calls[0])).toEqual({})
    expect($('.toast-tip', toast()).textContent).toBe('Verified by the game')
    expect(dlg().open).toBe(false)
  })

  it('asks for a typed score when the server needs one', async () => {
    stubFetch(() => json({ error: 'score', detail: evidence({ active_min: 7, shots: 3 }) }, 409))
    renderLive(st, live({ drill: 'spray' }))
    button('Finish and log', bar()).click()
    await flush()
    expect(dlg().open).toBe(true)
    expect(dlg().textContent).toContain('7′')
  })

  it('reports any other refusal', async () => {
    stubFetch(() => json({ error: 'unverified' }, 409))
    renderLive(st, live({ drill: 'spray' }))
    button('Finish and log', bar()).click()
    await flush()
    expect($('.toast-tip', toast()).textContent).toBe('Not verified yet')
  })

  it('abort drops the session, failures are reported', async () => {
    const f = stubFetch(() => json({}))
    renderLive(st, live())
    button('Drop this session', bar()).click()
    await flush()
    expect(f.mock.calls[0][0]).toBe('/api/abort')
    stubFetch(() => json({ error: 'nocfg' }, 409))
    button('Drop this session', bar()).click()
    await flush()
    expect($('.toast-tip', toast()).textContent).toMatch(/^No peek spots yet/)
  })
})

describe('openResult', () => {
  it('shows the evidence and saves the typed result', async () => {
    const f = stubFetch(() => json({}))
    openResult(drill('dm', { gate: 'twenty kills' }), evidence({ active_min: 9, shots: 44, kills: 3 }))
    expect(dlg().open).toBe(true)
    expect($('.dialog-head strong', dlg()).textContent).toBe('Drill dm')
    expect($('.dialog-head .pill', dlg()).textContent).toBe('≥ 10')
    expect($('.dialog-gate', dlg()).textContent).toContain('twenty kills')
    expect(all('.hours .stat-val', dlg()).map((s) => s.textContent)).toEqual(['9′', '44', '3'])
    const value = $('input', dlg()) as HTMLInputElement
    expect(document.activeElement).toBe(value)
    value.value = '21'
    $('form', dlg()).dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(body(f.mock.calls[0])).toEqual({ value: 21 })
    expect(dlg().open).toBe(false)
    expect($('.toast-tip', toast()).textContent).toBe('Verified by the game')
  })

  it('does not replace a dialog that is already open', () => {
    openResult(drill('a'), evidence())
    const form = $('form', dlg())
    openResult(drill('b'), evidence())
    expect($('form', dlg())).toBe(form)
    expect(all('.hours .stat', dlg())).toHaveLength(2)
  })

  it('shakes on failure, cancel closes', async () => {
    stubFetch(() => json({ error: 'bad' }, 400))
    openResult(drill('a'), evidence())
    const form = $('form', dlg())
    form.dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(form.classList.contains('shake')).toBe(true)
    button('Cancel', dlg()).click()
    expect(dlg().open).toBe(false)
  })
})

describe('watchLive', () => {
  it('only renders when nothing runs', () => {
    vi.useFakeTimers()
    const f = stubFetch(() => json(null))
    const reload = vi.fn()
    watchLive(st, reload)
    vi.advanceTimersByTime(10_000)
    expect(f).not.toHaveBeenCalled()
    expect(bar().hidden).toBe(true)
  })

  it('polls every 2 s, ignores errors, reloads once the session ends', async () => {
    vi.useFakeTimers()
    const reload = vi.fn()
    let answer: () => Response = () => json(live({ evidence: evidence({ elapsed_s: 61 }) }))
    const f = stubFetch(() => answer())
    watchLive(state({ ...st, active: live() }), reload)
    expect($('.live-clock', bar()).textContent).toBe('2:05')
    await vi.advanceTimersByTimeAsync(2000)
    expect(f).toHaveBeenCalledWith('/api/live', { cache: 'no-store' })
    expect($('.live-clock', bar()).textContent).toBe('1:01')
    answer = () => json({}, 500)
    await vi.advanceTimersByTimeAsync(2000)
    expect($('.live-clock', bar()).textContent).toBe('1:01')
    expect(reload).not.toHaveBeenCalled()
    answer = () => json(null)
    await vi.advanceTimersByTimeAsync(2000)
    expect(reload).toHaveBeenCalledOnce()
    await vi.advanceTimersByTimeAsync(10_000)
    expect(f).toHaveBeenCalledTimes(3)
  })
})
