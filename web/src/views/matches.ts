// Matches: metric trend vs target, averages vs target, per-match table with rounds to watch.
import { post } from '../lib/api'
import { box, empty, fmt, h, ibtn, ico, mount, shortDate, stat } from '../lib/dom'
import { DRILL_ICON, icon, METRIC_ICON, type IconId } from '../lib/icons'
import { mapCode, passes, weaknesses } from '../lib/logic'
import { lineChart, targetText } from '../lib/svg'
import type { Match, State, Target, Verdict } from '../lib/types'
import { gapBar } from './common'

let metric = 'moving_first_shots_pct'

/** What each metric's y axis measures, and its unit for the target. */
const AXIS: Record<string, [string, string]> = {
  moving_first_shots_pct: ['% of first shots fired moving', ' %'],
  deaths_traded_pct: ['% of your deaths traded', ' %'],
  untraded_deaths_with_team: ['untraded deaths per match', ''],
  opening_win_pct: ['% of opening duels won', ' %'],
  adr: ['damage per round (ADR)', ''],
  hs_pct: ['% of kills by headshot', ' %'],
  util_dmg_per_round: ['utility damage per round', ''],
  enemies_flashed_per_round: ['enemies flashed per round', ''],
}
const open = new Set<string>()

const COLS: { key: string; icon: IconId; digits?: number }[] = [
  { key: 'kd', icon: 'm.kd', digits: 2 },
  { key: 'adr', icon: 'm.adr', digits: 0 },
  { key: 'hs_pct', icon: 'm.hs', digits: 0 },
  { key: 'moving_first_shots_pct', icon: 'm.moving', digits: 0 },
  { key: 'deaths_traded_pct', icon: 'm.traded', digits: 0 },
  { key: 'opening_win_pct', icon: 'm.opening', digits: 0 },
  { key: 'util_dmg_per_round', icon: 'm.util' },
  { key: 'enemies_flashed_per_round', icon: 'm.flash', digits: 2 },
]

function cell(m: Match, key: string, t: Target | undefined, digits = 1): HTMLElement {
  const v = m[key]
  if (typeof v !== 'number') return h('td', { class: 'num muted' }, '–')
  const cls = t ? (passes(t, v) ? 'text-success' : 'text-danger') : ''
  return h('td', { class: `num ${cls}` }, fmt(v, digits))
}

function copy(text: string, btn: HTMLButtonElement): void {
  void navigator.clipboard.writeText(text).then(() => {
    btn.classList.add('flash')
    window.setTimeout(() => btn.classList.remove('flash'), 600)
  })
}

function verdictView(v: Verdict, drills: State['plan']['drills']): HTMLElement {
  const name = (id: string) => drills.find((d) => d.id === id)?.name ?? id
  return h('div', { class: 'verdict' },
    h('p', { class: 'verdict-summary' }, h('strong', {}, v.summary)),
    h('ul', { class: 'verdict-list' },
      ...v.good.map((t) => h('li', { class: 'text-success' }, '✓ ', t)),
      ...v.bad.map((b) => h('li', {}, h('span', { class: 'text-danger' }, '✗ '), b.text, ' ',
        h('span', { class: 'pill pill-accent', 'data-tip': 'Drill for this' }, `${DRILL_ICON[b.drill] ?? ''} ${name(b.drill)}`)))))
}

function detail(m: Match, st: State): HTMLElement {
  const rounds = (m.flagged_rounds ?? []).map((f) => {
    const b = ibtn('act.copy', () => copy(f.cmd, b), 'btn btn-ghost btn-sm')
    return h('li', { class: 'flag-row' }, h('span', { class: 'pill pill-neutral mono' }, `R${f.round}`), h('span', {}, f.place),
      h('span', { class: 'muted grow' }, f.why), h('code', {}, f.cmd), b)
  })
  const places = Object.entries(m.death_places ?? {}).sort((a, b) => b[1] - a[1])
  return h('div', { class: 'match-detail' },
    m.verdict ? verdictView(m.verdict, st.plan.drills) : null,
    rounds.length ? h('div', {}, ico('m.flagged'), h('ul', { class: 'flag-list' }, ...rounds)) : null,
    places.length ? h('div', { class: 'tags' }, ico('m.deaths'), ...places.map(([p, n]) => h('span', { class: 'pill pill-danger' }, `${p} ×${n}`))) : null)
}

function table(st: State): HTMLElement {
  const t = st.targets.match
  const head = h('tr', {}, h('th', {}, ico('field.date')), h('th', {}, ico('m.map')), h('th', {}, ico('m.score')),
    ...COLS.map((c) => h('th', { class: 'num' }, ico(c.icon))), h('th', { class: 'num' }, ico('m.flagged')))
  const rows = st.matches.slice().reverse().flatMap((m) => {
    const tr = h('tr', { id: m._id, class: `click ${open.has(m._id) ? 'open' : ''}`, tabindex: 0 },
      h('td', { class: 'mono' }, shortDate(m._date)),
      h('td', {}, h('span', { class: 'map-code', 'data-tip': m.map }, mapCode(m.map))),
      h('td', { class: 'mono' }, `${m.kills}-${m.deaths}-${m.assists}`),
      ...COLS.map((c) => cell(m, c.key, t[c.key], c.digits)),
      h('td', { class: 'num' }, String(m.flagged_rounds?.length ?? 0)))
    const toggle = () => {
      if (open.has(m._id)) open.delete(m._id)
      else open.add(m._id)
      document.dispatchEvent(new CustomEvent('cs2c:rerender'))
    }
    tr.addEventListener('click', toggle)
    tr.addEventListener('keydown', (e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), toggle()))
    return open.has(m._id) ? [tr, h('tr', { class: 'detail-row' }, h('td', { colspan: COLS.length + 4 }, detail(m, st)))] : [tr]
  })
  return h('div', { class: 'table-wrap' }, h('table', { class: 'table matches' }, h('thead', {}, head), h('tbody', {}, ...rows)))
}

function trend(st: State): HTMLElement {
  const t = st.targets.match[metric]
  const pts = st.matches.filter((m) => typeof m[metric] === 'number').map((m) => ({ date: m._date, y: m[metric] as number, tip: `${m._date} ${mapCode(m.map)}: ${fmt(m[metric] as number)}` }))
  const picker = h('div', { class: 'seg', role: 'tablist' }, ...Object.keys(st.targets.match).map((k) => {
    const id = METRIC_ICON[k] ?? 'target'
    return h('button', { type: 'button', role: 'tab', class: `seg-btn ${k === metric ? 'active' : ''}`, 'aria-selected': k === metric ? 'true' : 'false', 'aria-label': st.targets.match[k].label, 'data-tip': st.targets.match[k].label,
      onclick: () => { metric = k; document.dispatchEvent(new CustomEvent('cs2c:rerender')) } }, icon(id).glyph)
  }))
  const chart = pts.length
    ? lineChart({ label: t?.label ?? metric, series: [{ points: pts, cls: 's-main', name: 'you, each match' }], target: t?.target, higher: t?.higher,
      targetName: targetText(t, AXIS[metric]?.[1]), yMin: 0, seq: true, yTitle: AXIS[metric]?.[0] ?? t?.label, xTitle: 'match, oldest to newest (number, date played)', width: 960, height: 280 })
    : empty()
  return box('m.rounds', 'span-12', h('div', { class: 'box-aside' }, picker), h('div', { class: 'chart-title' }, t?.label ?? metric), chart)
}

export function renderMatches(root: HTMLElement, st: State): void {
  const ingest = ibtn('act.ingest', () => {
    ingest.disabled = true
    void post('ingest', {}).finally(() => window.setTimeout(() => (ingest.disabled = false), 5000))
  }, 'btn btn-primary')
  const w = weaknesses(st.matches, st.targets.match)
  const last = st.matches.length ? st.matches[st.matches.length - 1] : undefined
  mount(root, h('div', { class: 'grid' },
    box('nav.matches', 'span-12 summary-box',
      h('div', { class: 'box-aside' }, ingest),
      h('div', { class: 'hours' },
        stat('m.rounds', st.matches.length),
        stat('m.kd', fmt(st.matches.length ? st.matches.slice(-10).reduce((a, m) => a + m.kd, 0) / Math.min(10, st.matches.length) : null, 2)),
        stat('m.flagged', st.matches.slice(-10).reduce((a, m) => a + (m.flagged_rounds?.length ?? 0), 0)))),
    last?.verdict ? box('m.verdict', 'span-12', verdictView(last.verdict, st.plan.drills)) : null,
    trend(st),
    box('weak', 'span-12', w.length ? h('div', { class: 'gap-list' }, ...w.map(gapBar)) : empty()),
    st.matches.length ? h('section', { class: 'box span-12' }, table(st)) : null))
}
