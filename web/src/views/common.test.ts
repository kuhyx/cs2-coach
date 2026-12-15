import { beforeEach, describe, expect, it } from 'vitest'
import type { GateStatus, Weakness } from '../lib/logic'
import { $, all, button, drill, flush, json, shell, state, stubFetch } from '../test/fixtures'
import { drillGlyph, gapBar, gapOf, gateIcon, openRating, remove, rule, streakDots, valueCell } from './common'

const gate = (o: Partial<GateStatus> = {}): GateStatus => ({ sessions: [], streak: 0, passed: false, passedOn: null, last: null, best: null, ...o })

const weak = (value: number, before: number | null, higher = true): Weakness => {
  const target = { target: 50, higher, label: 'HS %' }
  return { key: 'hs_pct', label: 'HS %', value, before, target, gap: higher ? (50 - value) / 50 : (value - 50) / 50 }
}

beforeEach(() => shell())

describe('small widgets', () => {
  it('drillGlyph uses the drill icon, a target for unknown drills', () => {
    expect(drillGlyph(drill('spray')).textContent).toBe('🌧️')
    const g = drillGlyph(drill('new'))
    expect(g.textContent).toBe('🎯')
    expect(g.getAttribute('aria-label')).toBe('Drill new')
  })

  it('gateIcon: passed beats focus beats open', () => {
    expect(gateIcon(gate({ passed: true }), true).getAttribute('aria-label')).toBe('Gate passed')
    expect(gateIcon(gate(), true).getAttribute('aria-label')).toBe('Current focus')
    expect(gateIcon(gate(), false).getAttribute('aria-label')).toBe('Not passed yet')
  })

  it('streakDots fills up to the streak, all when passed', () => {
    const d = streakDots(gate({ streak: 5 }), 3)
    expect(all('.dot.on', d)).toHaveLength(3)
    expect(d.className).toBe('dots ')
    const one = streakDots(gate({ streak: 1 }), 3)
    expect(all('.dot', one)).toHaveLength(3)
    expect(all('.dot.on', one)).toHaveLength(1)
    expect(one.getAttribute('aria-label')).toMatch(/ 1\/3$/)
    const p = streakDots(gate({ passed: true, streak: 0 }), 3)
    expect(all('.dot.on', p)).toHaveLength(3)
    expect(p.className).toBe('dots passed')
  })

  it('rule and valueCell', () => {
    expect(rule({ higher: true, target: 25 })).toBe('≥ 25')
    expect(rule({ higher: false, target: 2.5 })).toBe('≤ 2.5')
    expect(valueCell({ higher: true, target: 10 }, null).textContent).toBe('–')
    expect(valueCell({ higher: true, target: 10 }, 12).className).toBe('text-success')
    expect(valueCell({ higher: true, target: 10 }, 8).className).toBe('text-danger')
  })

  it('gapOf is the relative distance to the drill target', () => {
    expect(gapOf(drill('a', { target: 10, higher: true }), 5)).toBeCloseTo(0.5)
  })
})

describe('gapBar', () => {
  it('ok / warn / bad by distance, with trend arrows', () => {
    const ok = gapBar(weak(60, 40))
    expect($('.gap-fill', ok).className).toBe('gap-fill ok')
    expect($('.gap-fill', ok).getAttribute('style')).toBe('width:60.0%')
    expect($('.gap-val', ok).textContent).toBe('60')
    expect($('.gap-goal', ok).textContent).toBe('≥ 50')
    expect(ok.querySelector('.text-success[aria-label="Better than before"]')).not.toBeNull()

    const warn = gapBar(weak(45, 48))
    expect($('.gap-fill', warn).className).toBe('gap-fill warn')
    expect(warn.querySelector('.text-danger[aria-label="Worse than before"]')).not.toBeNull()

    const bad = gapBar(weak(10, null))
    expect($('.gap-fill', bad).className).toBe('gap-fill bad')
    expect(bad.querySelector('.ico')).toBeNull()

    const flat = gapBar(weak(10, 10))
    expect(flat.querySelector('.ico')).toBeNull()
    expect(flat.lastElementChild?.tagName).toBe('SPAN')
  })

  it('lower-is-better targets flip the trend and the sign', () => {
    const w = gapBar(weak(40, 60, false))
    expect($('.gap-goal', w).textContent).toBe('≤ 50')
    expect(w.querySelector('[aria-label="Better than before"]')).not.toBeNull()
    expect($('.gap-fill', gapBar(weak(200, null))).getAttribute('style')).toBe('width:100.0%')
  })
})

describe('rating dialog', () => {
  it('prefills the last rating and today, posts on save and closes', async () => {
    const f = stubFetch(() => json({}))
    openRating(state({ ratings: [{ date: '2026-12-01', rating: 9100, _i: 0 }] }))
    const dlg = $('#log-dialog') as HTMLDialogElement
    expect(dlg.open).toBe(true)
    const [rating, date] = all('input', dlg) as HTMLInputElement[]
    expect(rating.value).toBe('9100')
    expect(date.value).toBe('2026-12-15')
    expect(date.max).toBe('2026-12-15')
    expect(rating.getAttribute('aria-label')).toBe('Premier rating')
    rating.value = '9500'
    date.value = '2026-12-14'
    $('form', dlg).dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(f).toHaveBeenCalledOnce()
    expect(f.mock.calls[0][0]).toBe('/api/rating')
    expect(JSON.parse(String(f.mock.calls[0][1]?.body))).toEqual({ rating: 9500, date: '2026-12-14' })
    expect(dlg.open).toBe(false)
  })

  it('shakes and stays open when the save fails', async () => {
    stubFetch(() => json({ error: 'bad' }, 400))
    openRating(state())
    const dlg = $('#log-dialog') as HTMLDialogElement
    expect((dlg.querySelector('input') as HTMLInputElement).value).toBe('')
    const form = $('form', dlg)
    form.dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(form.classList.contains('shake')).toBe(true)
    expect(dlg.open).toBe(true)
  })

  it('cancel closes without posting, reopening starts fresh', () => {
    const f = stubFetch(() => json({}))
    openRating(state())
    openRating(state())
    const dlg = $('#log-dialog') as HTMLDialogElement
    expect(all('form', dlg)).toHaveLength(1)
    button('Cancel', dlg).click()
    expect(dlg.open).toBe(false)
    expect(f).not.toHaveBeenCalled()
  })
})

it('remove posts a delete for the row index', async () => {
  const f = stubFetch(() => json({}))
  await remove('session', 4)
  expect(f.mock.calls[0][0]).toBe('/api/delete')
  expect(JSON.parse(String(f.mock.calls[0][1]?.body))).toEqual({ kind: 'session', index: 4 })
})
