// Dashboard: today's drills, this week's hours, rating vs plan, gates, weak spots, last matches.
import { box, empty, fmt, h, ibtn, ico, mount, shortDate, stat } from '../lib/dom'
import { icon } from '../lib/icons'
import { cycleInfo, drillMinutes, expectedRating, gateStatus, mapCode, milestonePoints, todayPlan, weaknesses } from '../lib/logic'
import { lineChart, ring } from '../lib/svg'
import type { State } from '../lib/types'
import { drillGlyph, gapBar, gateIcon, openRating, rule, streakDots } from './common'
import { startButton } from './live'

function today(st: State): HTMLElement {
  const items = todayPlan(st.plan, st.sessions, st.today)
  const total = items.reduce((n, i) => n + i.minutes, 0)
  const done = items.filter((i) => i.done).length
  const rows = items.map((it) =>
    h('li', { class: `today-row ${it.done ? 'is-done' : ''} ${it.focus ? 'is-focus' : ''}` },
      ico(it.done ? 'done' : 'todo'),
      drillGlyph(it.drill),
      h('span', { class: 'grow ellipsis', 'data-tip': it.drill.how }, it.drill.name),
      it.focus ? ico('gate.focus') : it.maintenance ? ico('gate.warmup') : null,
      it.drill.score !== 'self' ? ico('auto') : null,
      h('span', { class: 'pill pill-neutral' }, `${it.minutes}′`),
      startButton(it.drill, st, 'btn btn-ghost')))
  return box('today', 'span-5',
    h('div', { class: 'box-aside' }, stat('minutes', `${total}′`), stat('done', `${done}/${items.length}`)),
    h('ul', { class: 'today-list' }, ...rows))
}

function week(st: State): HTMLElement {
  const c = cycleInfo(st.plan, st.today)
  const mins = drillMinutes(st.plan, st.sessions, c.weekStart, c.weekEnd)
  const target = c.week.drills_h * 60
  const games = st.matches.filter((m) => m._date >= c.weekStart && m._date <= c.weekEnd).length
  const wk = c.week.games_h > c.week.drills_h ? 'week.game' : 'week.drill'
  return box(wk, 'span-3 week-box',
    h('div', { class: 'rings' },
      h('div', { class: 'ring-cell', 'data-tip': icon('hours.drills').spoken }, ring(mins / target, `${fmt(mins / 60)}h`, icon('hours.drills').spoken), h('span', { class: 'muted' }, `/ ${c.week.drills_h}h`)),
      h('div', { class: 'ring-cell', 'data-tip': icon('cycle').spoken }, ring((c.cycleWeek + 1) / st.plan.cycle_weeks.length, `${c.cycleWeek + 1}/${st.plan.cycle_weeks.length}`, icon('cycle').spoken, 'ring-alt'), h('span', { class: 'muted' }, `#${c.cycle}`)),
      h('div', { class: 'ring-cell', 'data-tip': icon('month').spoken }, ring(c.yearShare, `${c.month}`, icon('month').spoken, 'ring-alt2'), h('span', { class: 'muted' }, '/12'))),
    h('div', { class: 'hours' },
      stat('hours.drills', `${c.week.drills_h}h`), stat('hours.games', `${c.week.games_h}h`), stat('hours.review', `${c.week.review_h}h`), stat('m.rounds', games)),
    h('div', { class: 'muted small' }, `${shortDate(c.weekStart)} – ${shortDate(c.weekEnd)}`))
}

function rating(st: State): HTMLElement {
  const last = st.ratings.at(-1)
  const expect = expectedRating(st.plan, st.today)
  const goal = st.plan.milestones.at(-1)?.[1] ?? 20000
  const delta = last ? last.rating - expect : null
  const prev = st.ratings.at(-2)
  return box('rating', 'span-4 rating-box',
    h('div', { class: 'box-aside' }, ibtn('act.rating', () => openRating(st))),
    h('div', { class: 'big-num' }, last ? last.rating.toLocaleString('en') : '–',
      prev && last ? h('span', { class: last.rating >= prev.rating ? 'text-success delta' : 'text-danger delta' }, `${last.rating >= prev.rating ? '+' : ''}${last.rating - prev.rating}`) : null),
    h('div', { class: 'hours' },
      stat('target', expect.toLocaleString('en')),
      stat('goal', goal.toLocaleString('en')),
      delta === null ? null : h('span', { class: `pill ${delta >= 0 ? 'pill-success' : 'pill-warning'}` }, `${delta >= 0 ? '+' : ''}${delta}`)),
    h('div', { class: 'goal-bar', 'data-tip': icon('goal').spoken },
      h('span', { class: 'goal-fill', style: `width:${Math.min(100, ((last?.rating ?? 0) / goal) * 100).toFixed(1)}%` }),
      h('span', { class: 'goal-expect', style: `left:${Math.min(100, (expect / goal) * 100).toFixed(1)}%` })))
}

function ratingChart(st: State): HTMLElement {
  const ms = milestonePoints(st.plan)
  const chart = lineChart({
    label: icon('rating').spoken,
    series: [
      { points: ms.map((m) => ({ date: m.date, y: m.rating })), cls: 's-plan', dots: true, name: 'plan (milestones)' },
      { points: st.ratings.map((r) => ({ date: r.date, y: r.rating })), cls: 's-main', area: true, name: 'you' },
    ],
    targetName: `goal ${(st.plan.milestones.at(-1)?.[1] ?? 0).toLocaleString('en')}`,
    yTitle: 'Premier rating',
    xTitle: 'month (dotted line: today)',
    yMin: 0,
    yMax: Math.max(25000, ...st.ratings.map((r) => r.rating)),
    xFrom: st.plan.start_date,
    xTo: ms.at(-1)?.date,
    mark: st.today,
    target: st.plan.milestones.at(-1)?.[1],
    width: 960,
    height: 300,
  })
  return box('rating', 'span-12', chart)
}

function gates(st: State): HTMLElement {
  const focusId = st.plan.drills.find((d) => !gateStatus(d, st.sessions, st.plan.pass_streak).passed)?.id
  const rows = st.plan.drills.map((d) => {
    const g = gateStatus(d, st.sessions, st.plan.pass_streak)
    return h('a', { class: `gate-row ${d.id === focusId ? 'is-focus' : ''}`, href: `/drills/#${d.id}` },
      gateIcon(g, d.id === focusId), drillGlyph(d), h('span', { class: 'grow ellipsis' }, d.name),
      h('span', { class: 'muted mono' }, rule(d)), streakDots(g, st.plan.pass_streak))
  })
  const passed = st.plan.drills.filter((d) => gateStatus(d, st.sessions, st.plan.pass_streak).passed).length
  return box('gates', 'span-6', h('div', { class: 'box-aside' }, stat('gate.passed', `${passed}/${st.plan.drills.length}`)), h('div', { class: 'gate-list' }, ...rows))
}

function weak(st: State): HTMLElement {
  const w = weaknesses(st.matches, st.targets.match).slice(0, 5)
  return box('weak', 'span-6', w.length ? h('div', { class: 'gap-list' }, ...w.map(gapBar)) : empty())
}

function lastMatches(st: State): HTMLElement {
  const ms = st.matches.slice(-6).reverse()
  return box('nav.matches', 'span-12', ms.length
    ? h('div', { class: 'match-strip' }, ...ms.map((m) =>
        h('a', { class: `match-card ${m.kd >= 1 ? 'win' : 'loss'}`, href: `/matches/#${m._id}` },
          h('span', { class: 'map-code' }, mapCode(m.map)),
          h('span', { class: 'mono' }, `${m.kills}-${m.deaths}-${m.assists}`),
          h('span', { class: 'muted small' }, `${fmt(m.adr, 0)} ADR`),
          h('span', { class: 'muted small' }, shortDate(m._date)))))
    : empty())
}

export function renderDashboard(root: HTMLElement, st: State): void {
  mount(root, h('div', { class: 'grid' }, today(st), week(st), rating(st), ratingChart(st), gates(st), weak(st), lastMatches(st)))
}
