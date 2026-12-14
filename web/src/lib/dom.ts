// Tiny DOM builders. Data always goes in as textContent, never as HTML.
import { icon, type IconId } from './icons'

type Child = Node | string | number | null | undefined | false
type Attrs = Record<string, string | number | boolean | null | undefined | EventListener>

export function h<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Attrs = {}, ...kids: Child[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag)
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue
    if (typeof v === 'function') el.addEventListener(k.replace(/^on/, ''), v)
    else el.setAttribute(k, v === true ? '' : String(v))
  }
  append(el, kids)
  return el
}

export function append(el: Element, kids: Child[]): void {
  for (const c of kids) {
    if (c === null || c === undefined || c === false) continue
    el.append(c instanceof Node ? c : String(c))
  }
}

/** A glyph with its spoken name as aria-label and tooltip. */
export function ico(id: IconId, cls = ''): HTMLSpanElement {
  const i = icon(id)
  return h('span', { class: `ico ${cls}`.trim(), role: 'img', 'aria-label': i.spoken, 'data-tip': i.spoken }, i.glyph)
}

/** An icon-only button. */
export function ibtn(id: IconId, onClick: EventListener, cls = 'btn btn-ghost'): HTMLButtonElement {
  const i = icon(id)
  return h('button', { type: 'button', class: `${cls} ibtn`, 'aria-label': i.spoken, 'data-tip': i.spoken, onclick: onClick }, i.glyph)
}

/** A boxed section headed by an icon. */
export function box(id: IconId, cls: string, ...kids: Child[]): HTMLElement {
  return h('section', { class: `box ${cls}`.trim(), 'aria-label': icon(id).spoken }, h('div', { class: 'box-head' }, ico(id, 'ico-lg')), ...kids)
}

export function stat(id: IconId, value: Child, cls = ''): HTMLElement {
  return h('div', { class: `stat ${cls}`.trim() }, ico(id), h('span', { class: 'stat-val' }, value))
}

export function empty(): HTMLElement {
  return h('p', { class: 'empty' }, ico('empty', 'ico-xl'))
}

export const fmt = (v: number | null | undefined, digits = 1): string =>
  v === null || v === undefined || !Number.isFinite(v) ? '–' : Number.isInteger(v) ? String(v) : v.toFixed(digits)

export const shortDate = (iso: string): string => iso.slice(5).replace('-', '.')

export function mount(root: HTMLElement, ...kids: Child[]): void {
  root.replaceChildren()
  append(root, kids)
}
