// Widgets shared by several views, and the log / rating dialogs.
import { post } from '../lib/api'
import { fmt, h, ibtn, ico } from '../lib/dom'
import { DRILL_ICON, icon, type IconId } from '../lib/icons'
import { gap, passes, type GateStatus, type Weakness } from '../lib/logic'
import type { Drill, State } from '../lib/types'

export const drillGlyph = (d: Drill): HTMLElement =>
  h('span', { class: 'drill-glyph', role: 'img', 'aria-label': d.name }, DRILL_ICON[d.id] ?? '🎯')

export function gateIcon(g: GateStatus, focus: boolean): HTMLElement {
  const id: IconId = g.passed ? 'gate.passed' : focus ? 'gate.focus' : 'gate.open'
  return ico(id)
}

/** ●●○ streak dots toward the pass streak. */
export function streakDots(g: GateStatus, need: number): HTMLElement {
  const n = g.passed ? need : Math.min(g.streak, need)
  const dots = Array.from({ length: need }, (_, i) => h('span', { class: i < n ? 'dot on' : 'dot' }))
  return h('span', { class: `dots ${g.passed ? 'passed' : ''}`, role: 'img', 'aria-label': `${icon('streak').spoken} ${n}/${need}`, 'data-tip': `${icon('streak').spoken} ${n}/${need}` }, ...dots)
}

/** "≥ 25" / "≤ 10": the pass rule as a symbol and a number. */
export const rule = (d: Pick<Drill, 'higher' | 'target'>): string => `${d.higher ? '≥' : '≤'} ${fmt(d.target)}`

export function valueCell(d: Pick<Drill, 'higher' | 'target'>, v: number | null): HTMLElement {
  if (v === null) return h('span', { class: 'muted' }, '–')
  return h('span', { class: passes(d, v) ? 'text-success' : 'text-danger' }, fmt(v))
}

/** Bar from 0 to 2× the target, target tick in the middle. */
export function gapBar(w: Weakness): HTMLElement {
  const share = Math.max(0, Math.min(1, w.value / (2 * w.target.target)))
  const cls = w.gap <= 0 ? 'ok' : w.gap < 0.25 ? 'warn' : 'bad'
  const trend = w.before === null ? null : w.value === w.before ? null : (w.value > w.before) === w.target.higher ? ico('up', 'text-success') : ico('down', 'text-danger')
  return h('div', { class: 'gap-row', 'aria-label': w.label },
    h('span', { class: 'gap-label', 'data-tip': w.label }, w.label),
    h('span', { class: 'gap-bar' }, h('span', { class: `gap-fill ${cls}`, style: `width:${(share * 100).toFixed(1)}%` }), h('span', { class: 'gap-target' })),
    h('span', { class: `gap-val ${cls}` }, fmt(w.value)),
    h('span', { class: 'muted gap-goal' }, `${w.target.higher ? '≥' : '≤'} ${fmt(w.target.target)}`),
    trend ?? h('span'))
}

export const gapOf = (d: Drill, v: number): number => gap(v, d)

function field(id: IconId, input: HTMLInputElement): HTMLElement {
  input.setAttribute('aria-label', icon(id).spoken)
  return h('label', { class: 'field', 'data-tip': icon(id).spoken }, ico(id), input)
}

function dialog(): HTMLDialogElement {
  const d = document.getElementById('log-dialog') as HTMLDialogElement
  d.replaceChildren()
  return d
}

async function submit(dlg: HTMLDialogElement, action: string, body: Record<string, unknown>, form: HTMLFormElement): Promise<void> {
  form.classList.remove('shake')
  try {
    await post(action, body)
    dlg.close()
  } catch {
    void form.offsetWidth
    form.classList.add('shake')
  }
}

export function openLog(d: Drill, st: State): void {
  const dlg = dialog()
  const value = h('input', { type: 'number', step: 'any', required: true, inputmode: 'decimal', class: 'input input-big' })
  const date = h('input', { type: 'date', value: st.today, max: st.today, class: 'input' })
  const note = h('input', { type: 'text', maxlength: 200, class: 'input' })
  const form = h('form', { method: 'dialog', class: 'dialog-form' },
    h('div', { class: 'dialog-head' }, drillGlyph(d), h('strong', {}, d.name), h('span', { class: 'pill pill-accent', 'data-tip': d.gate }, rule(d))),
    h('p', { class: 'muted dialog-gate' }, ico('target'), ' ', d.gate),
    field('field.value', value), field('field.date', date), field('field.note', note),
    h('div', { class: 'dialog-actions' }, ibtn('act.cancel', () => dlg.close(), 'btn btn-ghost'),
      h('button', { type: 'submit', class: 'btn btn-primary ibtn', 'aria-label': icon('act.save').spoken, 'data-tip': icon('act.save').spoken }, icon('act.save').glyph)))
  form.addEventListener('submit', (e) => {
    e.preventDefault()
    void submit(dlg, 'session', { drill: d.id, value: value.valueAsNumber, date: date.value, note: note.value }, form)
  })
  dlg.append(form)
  dlg.showModal()
  value.focus()
}

export function openRating(st: State): void {
  const dlg = dialog()
  const last = st.ratings.at(-1)?.rating
  const rating = h('input', { type: 'number', min: 0, max: 40000, step: 1, required: true, class: 'input input-big', value: last ?? '' })
  const date = h('input', { type: 'date', value: st.today, max: st.today, class: 'input' })
  const form = h('form', { method: 'dialog', class: 'dialog-form' },
    h('div', { class: 'dialog-head' }, ico('rating', 'ico-lg')),
    field('rating', rating), field('field.date', date),
    h('div', { class: 'dialog-actions' }, ibtn('act.cancel', () => dlg.close(), 'btn btn-ghost'),
      h('button', { type: 'submit', class: 'btn btn-primary ibtn', 'aria-label': icon('act.save').spoken, 'data-tip': icon('act.save').spoken }, icon('act.save').glyph)))
  form.addEventListener('submit', (e) => {
    e.preventDefault()
    void submit(dlg, 'rating', { rating: rating.valueAsNumber, date: date.value }, form)
  })
  dlg.append(form)
  dlg.showModal()
  rating.select()
}

export async function remove(kind: 'session' | 'rating', index: number): Promise<void> {
  await post('delete', { kind, index })
}
