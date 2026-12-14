// Year plan: the drill → match → review loop, phases, the 3-week cycle, milestones, start date.
import { post } from '../lib/api'
import { box, h, ico, mount, shortDate, stat } from '../lib/dom'
import { icon, type IconId } from '../lib/icons'
import { cycleInfo, expectedRating, milestonePoints } from '../lib/logic'
import type { State } from '../lib/types'

const LOOP: IconId[] = ['nav.drills', 'gate.passed', 'nav.matches', 'health.demos', 'weak', 'rework']

function loop(): HTMLElement {
  const steps = LOOP.flatMap((id, i) => [h('span', { class: 'loop-step' }, ico(id, 'ico-lg')), i < LOOP.length - 1 ? h('span', { class: 'loop-arrow', 'aria-hidden': 'true' }, '→') : null])
  return box('cycle', 'span-12', h('div', { class: 'loop' }, ...steps, h('span', { class: 'loop-arrow back', 'aria-hidden': 'true' }, '↺')))
}

function phases(st: State, current: number): HTMLElement {
  return box('phase', 'span-12', h('ol', { class: 'phases' }, ...st.plan.phases.map((p, i) =>
    h('li', { class: `phase ${i === current ? 'current' : i < current ? 'past' : ''}` },
      h('div', { class: 'phase-head' }, h('span', { class: 'pill pill-neutral mono' }, p.months), h('strong', {}, p.name)),
      h('p', { class: 'muted' }, p.goal),
      h('div', { class: 'phase-target' }, ico('rating'), ' ', p.target)))))
}

function cycle(st: State, currentWeek: number): HTMLElement {
  const max = Math.max(...st.plan.cycle_weeks.map((w) => w.drills_h + w.games_h + w.review_h))
  const seg = (v: number, cls: string, id: IconId) => h('span', { class: `hseg ${cls}`, style: `width:${((v / max) * 100).toFixed(1)}%`, 'data-tip': `${icon(id).spoken} ${v}h` }, `${v}`)
  return box('cycle', 'span-6', h('div', { class: 'legend' }, h('span', { class: 'lg h-drills' }, ico('hours.drills')), h('span', { class: 'lg h-games' }, ico('hours.games')), h('span', { class: 'lg h-review' }, ico('hours.review'))),
    h('ol', { class: 'weeks' }, ...st.plan.cycle_weeks.map((w, i) =>
      h('li', { class: `week-row ${i === currentWeek ? 'current' : ''}` },
        ico(w.games_h > w.drills_h ? 'week.game' : 'week.drill'),
        h('span', { class: 'mono' }, String(i + 1)),
        h('span', { class: 'hbar' }, seg(w.drills_h, 'h-drills', 'hours.drills'), seg(w.games_h, 'h-games', 'hours.games'), seg(w.review_h, 'h-review', 'hours.review'))))))
}

function milestones(st: State): HTMLElement {
  const rows = milestonePoints(st.plan).map((m, i) => {
    const real = st.ratings.filter((r) => r.date <= m.date).at(-1)
    const past = m.date <= st.today
    return h('tr', { class: past ? 'past' : '' },
      h('td', { class: 'mono' }, `+${st.plan.milestones[i][0]}`),
      h('td', { class: 'mono' }, shortDate(m.date)),
      h('td', { class: 'num' }, m.rating.toLocaleString('en')),
      h('td', { class: `num ${real && past ? (real.rating >= m.rating ? 'text-success' : 'text-danger') : 'muted'}` }, real && past ? real.rating.toLocaleString('en') : '–'))
  })
  return box('goal', 'span-6', h('table', { class: 'table' },
    h('thead', {}, h('tr', {}, h('th', {}, ico('start')), h('th', {}, ico('field.date')), h('th', { class: 'num' }, ico('target')), h('th', { class: 'num' }, ico('rating')))),
    h('tbody', {}, ...rows)))
}

function start(st: State): HTMLElement {
  const input = h('input', { type: 'date', value: st.plan.start_date, class: 'input', 'aria-label': icon('start').spoken })
  const save = h('button', { type: 'button', class: 'btn btn-primary ibtn', 'aria-label': icon('act.save').spoken, 'data-tip': icon('act.save').spoken,
    onclick: () => void post('settings', { start_date: input.value }) }, icon('act.save').glyph)
  const c = cycleInfo(st.plan, st.today)
  return box('nav.plan', 'span-12 summary-box', h('div', { class: 'hours' },
    h('label', { class: 'field' }, ico('start'), input, save),
    stat('today', shortDate(st.today)),
    stat('cycle', `#${c.cycle}`),
    stat('month', `${c.month}/12`),
    stat('target', expectedRating(st.plan, st.today).toLocaleString('en'))))
}

export function renderPlan(root: HTMLElement, st: State): void {
  const c = cycleInfo(st.plan, st.today)
  mount(root, h('div', { class: 'grid' }, start(st), loop(), phases(st, c.phaseIndex), cycle(st, c.cycleWeek), milestones(st)))
}
