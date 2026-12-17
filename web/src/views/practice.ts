// Practice inputs: what the keyboard recorder saw at each first shot (counter-strafe quality).
import { box, empty, fmt, h, ico, mount, shortDate, stat } from '../lib/dom'
import { icon } from '../lib/icons'
import { mean, passes } from '../lib/logic'
import { lineChart, stack, targetText } from '../lib/svg'
import type { InputLog, State } from '../lib/types'

const PARTS = [
  { key: 'still_pct', cls: 'p-still', icon: 'in.still' },
  { key: 'counter_pct', cls: 'p-counter', icon: 'in.counter' },
  { key: 'release_pct', cls: 'p-release', icon: 'in.release' },
  { key: 'moving_pct', cls: 'p-moving', icon: 'in.moving' },
] as const

function bar(l: InputLog): SVGSVGElement {
  return stack(PARTS.map((p) => ({ v: l[p.key], cls: p.cls, tip: `${icon(p.icon).spoken} ${fmt(l[p.key])}%` })), l.log)
}

function legend(): HTMLElement {
  return h('div', { class: 'legend' }, ...PARTS.map((p) => h('span', { class: `lg ${p.cls}` }, ico(p.icon))))
}

export function renderPractice(root: HTMLElement, st: State): void {
  const logs = st.inputs
  if (!logs.length) {
    mount(root, box('nav.practice', '', empty()))
    return
  }
  const tm = st.targets.input.moving_pct
  const tc = st.targets.input.counter_of_moving_stops_pct
  const last5 = logs.slice(-5)
  const avg = (k: keyof InputLog) => mean(last5.map((l) => l[k]).filter((v): v is number => typeof v === 'number'))
  const am = avg('moving_pct')
  const ac = avg('counter_of_moving_stops_pct')
  const color = (t: typeof tm, v: number | null) => (v === null || !t ? '' : passes(t, v) ? 'text-success' : 'text-danger')
  const pts = (k: keyof InputLog) => logs.filter((l) => typeof l[k] === 'number').map((l) => ({ date: l._date, y: l[k] as number }))
  const rows = logs.slice().reverse().map((l) =>
    h('tr', {},
      h('td', { class: 'mono' }, shortDate(l._date)),
      h('td', { class: 'num' }, l.first_shots),
      h('td', { class: 'stack-cell' }, bar(l)),
      h('td', { class: `num ${color(tm, l.moving_pct)}` }, fmt(l.moving_pct)),
      h('td', { class: `num ${color(tc, l.counter_of_moving_stops_pct)}` }, fmt(l.counter_of_moving_stops_pct)),
      h('td', { class: 'num' }, fmt(l.median_stop_to_shot_ms, 0))))
  mount(root, h('div', { class: 'grid' },
    box('nav.practice', 'span-12 summary-box', h('div', { class: 'hours' },
      stat('in.moving', h('span', { class: color(tm, am) }, `${fmt(am)}%`)),
      stat('in.counter', h('span', { class: color(tc, ac) }, `${fmt(ac)}%`)),
      stat('in.stopshot', fmt(avg('median_stop_to_shot_ms'), 0)),
      stat('in.shots', logs.reduce((n, l) => n + l.first_shots, 0)))),
    box('in.moving', 'span-6', lineChart({ label: tm?.label ?? '', series: [{ points: pts('moving_pct'), cls: 's-main', name: 'you' }], target: tm?.target, higher: tm?.higher, targetName: targetText(tm, ' %'), yMin: 0, seq: true, yTitle: '% of first shots, move key held', xTitle: 'practice log (number, date)', width: 480, height: 240 })),
    box('in.counter', 'span-6', lineChart({ label: tc?.label ?? '', series: [{ points: pts('counter_of_moving_stops_pct'), cls: 's-alt', name: 'you' }], target: tc?.target, higher: tc?.higher, targetName: targetText(tc, ' %'), yMin: 0, yMax: 100, seq: true, yTitle: '% of stops counter-strafed', xTitle: 'practice log (number, date)', width: 480, height: 240 })),
    h('section', { class: 'box span-12' }, legend(), h('div', { class: 'table-wrap' }, h('table', { class: 'table' },
      h('thead', {}, h('tr', {}, h('th', {}, ico('field.date')), h('th', { class: 'num' }, ico('in.shots')), h('th', {}, ico('in.counter')),
        h('th', { class: 'num' }, ico('in.moving')), h('th', { class: 'num' }, ico('in.counter')), h('th', { class: 'num' }, ico('in.stopshot')))),
      h('tbody', {}, ...rows))))))
}
