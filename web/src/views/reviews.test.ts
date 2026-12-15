import { beforeEach, describe, expect, it } from 'vitest'
import type { DrillChange, Review, State } from '../lib/types'
import { $, all, button, flush, json, shell, state, stubFetch } from '../test/fixtures'
import { renderReviews } from './reviews'

let root: HTMLElement
const render = (st: State) => {
  renderReviews(root, st)
  return root
}

beforeEach(() => {
  shell('reviews')
  root = $('#main')
})

const change = (id: string, extra: Partial<DrillChange> = {}): DrillChange => ({
  id, drill: 'spray', title: `title ${id}`, why: `why ${id}`, change: `change ${id}`, ...extra,
})

const done = (): Review => ({
  id: '20261215_2100', drill: 'spray', date: '2026-12-15', status: 'done',
  review: {
    summary: 'Good pulls, early releases.',
    right: ['first ten on target'], wrong: ['let go at 20'], improve: ['hold to the end'],
    drills: [{ drill: 'xhair', why: 'head level' }],
    drill_changes: [change('a'), change('b', { choice: 'change', note: 'only on spot 1' }), change('c', { choice: 'skip' })],
  },
})

describe('no reviews', () => {
  it('one box with the empty marker, also without the key', () => {
    render(state({ reviews: [] }))
    expect(all('section.box', root)).toHaveLength(1)
    expect($('section.box', root).getAttribute('aria-label')).toBe('Session reviews')
    expect($('.empty', root)).toBeTruthy()
    render(state())
    expect($('.empty', root)).toBeTruthy()
  })
})

describe('not done', () => {
  it('pending says Claude is on it, failed says so', () => {
    render(state({ reviews: [
      { id: 'p', drill: 'xhair', date: '2026-12-15', status: 'pending' },
      { id: 'f', drill: 'strafe', date: '2026-12-14', status: 'failed', review: null },
    ] }))
    expect($('#rp h2', root).textContent).toBe('2026-12-15 · xhair')
    expect($('#rp p', root).textContent).toContain('reviewing')
    expect($('#rf p', root).textContent).toBe('The review failed.')
    expect(root.querySelector('.drill-change')).toBeNull()
  })
})

describe('done', () => {
  it('summary, the four lists and one card per drill change with his pick shown', () => {
    render(state({ reviews: [done()] }))
    const r = $('#r20261215_2100', root)
    expect($('p', r).textContent).toBe('Good pulls, early releases.')
    expect(all('.review-list h3', r).map((x) => x.textContent)).toEqual(['Right', 'Wrong', 'Improve', 'Drills next'])
    expect(all('.review-list li', r).map((x) => x.textContent)).toEqual(
      ['first ten on target', 'let go at 20', 'hold to the end', 'xhair: head level'])
    const cards = all('.drill-change', r)
    expect(cards.map((c) => c.id)).toEqual(['a', 'b', 'c'])
    expect(cards.map((c) => c.className)).toEqual(['drill-change', 'drill-change picked-change', 'drill-change picked-skip'])
    expect($('h4', cards[0]).textContent).toBe('spray: title a')
    expect(($('textarea', cards[0]) as HTMLTextAreaElement).value).toBe('')
    expect(($('textarea', cards[1]) as HTMLTextAreaElement).value).toBe('only on spot 1')
    expect(button('Implement with my changes', cards[1]).className).toContain('btn-primary')
    expect(button('Implement', cards[1]).className).toContain('btn-ghost')
    expect(button('Do not implement', cards[2]).className).toContain('btn-primary')
  })

  it('each button posts his pick with the note to /api/suggestion', async () => {
    const f = stubFetch(() => json({ ok: true }))
    const st = state({ reviews: [done()] })
    st.reviews![0].review!.drill_changes[0].choice = 'implement'
    render(st)
    const card = $('#a', root)
    ;($('textarea', card) as HTMLTextAreaElement).value = 'slower'
    for (const b of ['Implement', 'Implement with my changes', 'Do not implement']) {
      const changed = new Promise((r) => document.addEventListener('cs2c:changed', r, { once: true }))
      button(b, card).click()
      await flush()
      await changed
    }
    expect(f.mock.calls.map(([url]) => url)).toEqual(['/api/suggestion', '/api/suggestion', '/api/suggestion'])
    expect(f.mock.calls.map(([, init]) => JSON.parse(String(init?.body)))).toEqual([
      { id: 'a', choice: 'implement', note: 'slower' },
      { id: 'a', choice: 'change', note: 'slower' },
      { id: 'a', choice: 'skip', note: 'slower' },
    ])
  })
})
