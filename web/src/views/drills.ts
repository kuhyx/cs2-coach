// Drills: one card per drill with its gate, streak, trend and session history.
import { box, h, ibtn, ico, mount, shortDate, stat } from '../lib/dom'
import { icon } from '../lib/icons'
import { gateStatus } from '../lib/logic'
import { lineChart, targetText } from '../lib/svg'
import type { Drill, Session, State } from '../lib/types'
import { drillGlyph, gateIcon, remove, rule, streakDots, valueCell } from './common'
import { startButton } from './live'

function history(d: Drill, rows: Session[]): HTMLElement {
  const body = rows.slice().reverse().map((s) =>
    h('tr', {},
      h('td', { class: 'mono' }, shortDate(s.date)),
      h('td', { class: 'num' }, valueCell(d, s.value)),
      h('td', { class: 'muted ellipsis note' }, s.note ?? ''),
      h('td', {}, s.verified ? ico('verified', 'text-success') : null),
      h('td', { class: 'act' }, s._i !== undefined ? ibtn('act.delete', () => void remove('session', s._i as number), 'btn btn-ghost btn-sm') : null)))
  const table = h('table', { class: 'table' }, h('tbody', {}, ...body))
  if (rows.length <= 5) return table
  return h('details', { class: 'more' }, h('summary', { 'aria-label': icon('last').spoken }, ico('last'), ` ${rows.length}`), table)
}

function card(d: Drill, st: State, focus: boolean): HTMLElement {
  const g = gateStatus(d, st.sessions, st.plan.pass_streak)
  const last = g.sessions.slice(-20)
  return h('article', { id: d.id, class: `drill-card ${g.passed ? 'passed' : ''} ${focus ? 'is-focus' : ''}` },
    h('header', { class: 'drill-head' },
      drillGlyph(d),
      h('h2', { class: 'grow' }, d.name),
      gateIcon(g, focus),
      ico(d.daily ? 'daily' : 'rotating'),
      d.score !== 'self' ? ico('auto') : null,
      startButton(d, st)),
    h('dl', { class: 'drill-facts' },
      h('dt', {}, ico('how')), h('dd', {}, d.how),
      h('dt', {}, ico('where')), h('dd', {}, d.where),
      h('dt', {}, ico('target')), h('dd', {}, d.gate, ' ', h('span', { class: 'pill pill-accent mono' }, `${d.metric} ${rule(d)}`))),
    h('div', { class: 'drill-stats' },
      streakDots(g, st.plan.pass_streak),
      stat('minutes', `${d.minutes}′`),
      stat('last', valueCell(d, g.last)),
      stat('best', valueCell(d, g.best)),
      stat('m.rounds', g.sessions.length),
      g.passedOn ? stat('gate.passed', shortDate(g.passedOn)) : null),
    last.length ? lineChart({ label: d.name, series: [{ points: last.map((s) => ({ date: s.date, y: s.value, cls: (d.higher ? s.value >= d.target : s.value <= d.target) ? 'ok' : 'bad' })), cls: 's-main', name: 'you' }],
      target: d.target, higher: d.higher, targetName: targetText(d), seq: true, yTitle: d.metric.replaceAll('_', ' ').replace(/\bpct\b/, '%'), xTitle: 'session (number, date)', width: 480, height: 200 }) : null,
    g.sessions.length ? history(d, g.sessions) : null)
}

export function renderDrills(root: HTMLElement, st: State): void {
  const focusId = st.plan.drills.find((d) => !gateStatus(d, st.sessions, st.plan.pass_streak).passed)?.id
  const passed = st.plan.drills.filter((d) => gateStatus(d, st.sessions, st.plan.pass_streak).passed).length
  const minutes = st.plan.drills.filter((d) => d.daily).reduce((n, d) => n + d.minutes, 0)
  mount(root,
    box('gates', 'summary-box',
      h('div', { class: 'hours' },
        stat('gate.passed', `${passed}/${st.plan.drills.length}`),
        stat('streak', `× ${st.plan.pass_streak}`),
        stat('daily', `${minutes}′`),
        stat('m.rounds', st.sessions.length))),
    h('div', { class: 'drill-grid' }, ...st.plan.drills.map((d) => card(d, st, d.id === focusId))))
}
