import { describe, expect, it, vi } from 'vitest'
import { append, box, empty, fmt, h, ibtn, ico, mount, shortDate, stat } from './dom'

describe('h', () => {
  it('sets attributes, skips empty ones, binds listeners', () => {
    const click = vi.fn()
    const el = h('button', { class: 'b', tabindex: 0, 'data-on': true, hidden: false, title: null, alt: undefined, onclick: click })
    expect(el.tagName).toBe('BUTTON')
    expect(el.getAttribute('class')).toBe('b')
    expect(el.getAttribute('tabindex')).toBe('0')
    expect(el.getAttribute('data-on')).toBe('')
    expect(el.hasAttribute('hidden')).toBe(false)
    expect(el.hasAttribute('title')).toBe(false)
    expect(el.hasAttribute('alt')).toBe(false)
    expect(el.hasAttribute('onclick')).toBe(false)
    el.click()
    expect(click).toHaveBeenCalledOnce()
  })

  it('appends nodes, strings and numbers as text, drops empty children', () => {
    const el = h('p', undefined, 'a', 1, null, undefined, false, h('b', {}, '<i>x</i>'))
    expect(el.textContent).toBe('a1<i>x</i>')
    expect(el.querySelector('i')).toBeNull()
    expect(el.querySelector('b')?.textContent).toBe('<i>x</i>')
  })

  it('append adds to an existing element', () => {
    const el = h('div')
    append(el, [0, 'z'])
    expect(el.textContent).toBe('0z')
  })
})

describe('icon widgets', () => {
  it('ico carries the spoken name', () => {
    const i = ico('done')
    expect(i.className).toBe('ico')
    expect(i.getAttribute('role')).toBe('img')
    expect(i.getAttribute('aria-label')).toBe('Done today')
    expect(i.dataset.tip).toBe('Done today')
    expect(i.textContent).toBe('✔️')
    expect(ico('done', 'big').className).toBe('ico big')
  })

  it('ibtn is a labelled button with a click handler', () => {
    const fn = vi.fn()
    const b = ibtn('act.save', fn)
    expect(b.type).toBe('button')
    expect(b.className).toBe('btn btn-ghost ibtn')
    expect(b.getAttribute('aria-label')).toBe('Save')
    expect(b.textContent).toBe('💾')
    b.click()
    expect(fn).toHaveBeenCalledOnce()
    expect(ibtn('act.save', fn, 'x').className).toBe('x ibtn')
  })

  it('box, stat and empty', () => {
    const b = box('weak', '', 'body')
    expect(b.tagName).toBe('SECTION')
    expect(b.className).toBe('box')
    expect(b.getAttribute('aria-label')).toBe('Weak spots')
    expect(b.querySelector('.box-head .ico-lg')?.textContent).toBe('🩹')
    expect(b.textContent).toContain('body')
    expect(box('weak', 'span-6').className).toBe('box span-6')

    const s = stat('minutes', 5, 'wide')
    expect(s.className).toBe('stat wide')
    expect(s.querySelector('.stat-val')?.textContent).toBe('5')
    expect(stat('minutes', 'x').className).toBe('stat')

    const e = empty()
    expect(e.className).toBe('empty')
    expect(e.querySelector('[aria-label="No data yet"]')).not.toBeNull()
  })
})

describe('formatting', () => {
  it('fmt', () => {
    expect(fmt(null)).toBe('–')
    expect(fmt(undefined)).toBe('–')
    expect(fmt(Number.NaN)).toBe('–')
    expect(fmt(Infinity)).toBe('–')
    expect(fmt(3)).toBe('3')
    expect(fmt(3.14159)).toBe('3.1')
    expect(fmt(3.14159, 2)).toBe('3.14')
  })

  it('shortDate', () => expect(shortDate('2026-12-05')).toBe('12.05'))

  it('mount replaces children', () => {
    const root = h('div', {}, 'old')
    mount(root, 'new', null, h('span', {}, '!'))
    expect(root.textContent).toBe('new!')
  })
})
