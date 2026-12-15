// Page boot: fetch state + health, paint the top bar, render the page view,
// and re-render after every write (cs2c:changed) or on R / the refresh button.
import '@kuhyx/kuhy-credit'
import { getHealth, getState } from '../lib/api'
import { h, ico, mount } from '../lib/dom'
import { icon } from '../lib/icons'
import { cycleInfo } from '../lib/logic'
import type { Health, State } from '../lib/types'
import { renderDashboard } from '../views/dashboard'
import { renderDrills } from '../views/drills'
import { renderMatches } from '../views/matches'
import { renderPlan } from '../views/plan'
import { renderPractice } from '../views/practice'
import { renderReviews } from '../views/reviews'
import { watchLive } from '../views/live'
import { steamButton } from '../views/steam'

export type View = (root: HTMLElement, st: State) => void

const VIEWS: Record<string, View> = {
  dashboard: renderDashboard,
  drills: renderDrills,
  matches: renderMatches,
  practice: renderPractice,
  plan: renderPlan,
  reviews: renderReviews,
}

const $ = (id: string) => document.getElementById(id) as HTMLElement

function badge(glyph: string, spoken: string, value: string, cls = ''): HTMLElement {
  return h('span', { class: `badge ${cls}`.trim(), 'aria-label': `${spoken} ${value}`, 'data-tip': spoken },
    h('span', { 'aria-hidden': 'true' }, glyph), h('span', { 'aria-hidden': 'true', class: 'badge-val' }, value))
}

function cycleBadges(st: State): void {
  const c = cycleInfo(st.plan, st.today)
  const wk = c.week.games_h > c.week.drills_h ? icon('week.game') : icon('week.drill')
  const kids = c.started
    ? [
        badge(wk.glyph, wk.spoken, `${c.cycleWeek + 1}/${st.plan.cycle_weeks.length}`, 'badge-accent'),
        badge(icon('cycle').glyph, icon('cycle').spoken, `#${c.cycle}`),
        badge(icon('phase').glyph, icon('phase').spoken, `${c.phaseIndex + 1}/${st.plan.phases.length}`),
        badge(icon('month').glyph, icon('month').spoken, `${c.month}/12`),
      ]
    : [badge(icon('start').glyph, icon('start').spoken, `−${c.daysToStart}d`, 'badge-accent')]
  mount($('cycle-badges'), ...kids)
}

function healthBadges(hl: Health): void {
  const u = hl.units
  const dot = (ok: boolean) => (ok ? 'ok' : 'bad')
  const cs2 = icon('health.cs2')
  mount($('health-badges'),
    badge(cs2.glyph, cs2.spoken, hl.cs2.ready ? '✓' : `${hl.cs2.pct}%`, hl.cs2.ready ? 'ok' : 'warn'),
    badge(icon('health.inputrec').glyph, icon('health.inputrec').spoken, '●', dot(u['cs2-coach-inputrec.service'])),
    badge(icon('health.ingest').glyph, icon('health.ingest').spoken, '●', dot(u['cs2-coach-ingest.path'])),
    badge(icon('health.report').glyph, icon('health.report').spoken, '●', dot(u['cs2-coach-report.timer'])),
    badge(icon('health.demos').glyph, icon('health.demos').spoken, String(hl.demos)),
    ...releaseBadge(hl.releases),
    ...steamButton(hl.steam))
}

// gatelock's agent releases: shown only once there is one; "now" while a lock steps back.
function releaseBadge(r: Health['releases']): HTMLElement[] {
  const last = r.recent.at(-1)
  if (!last) return []
  const ico = icon('health.release')
  const starts = r.recent.filter((x) => x.event === 'start').length
  return [badge(ico.glyph, `${ico.spoken} (last: ${last.text})`, r.active ? 'now' : String(starts), r.active ? 'warn' : '')]
}

let busy = false
let last: State | null = null
let first = true

function render(st: State): void {
  const main = $('main')
  const y = window.scrollY
  VIEWS[main.dataset.page ?? 'dashboard'](main, st)
  if (first && location.hash) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView({ block: 'center' })
  else window.scrollTo(0, y)
  first = false
}

async function load(): Promise<void> {
  if (busy) return
  busy = true
  const main = $('main')
  try {
    const [st, hl] = await Promise.all([getState(), getHealth()])
    cycleBadges(st)
    healthBadges(hl)
    last = st
    render(st)
    watchLive(st, () => void load())
  } catch {
    mount(main, h('p', { class: 'empty text-danger' }, ico('empty', 'ico-xl'), ' ⚠️'))
  } finally {
    busy = false
  }
}

function tooltips(): void {
  const tip = $('tip')
  const show = (e: Event) => {
    const el = (e.target as Element).closest<HTMLElement>('[data-tip]')
    if (!el) return
    tip.textContent = el.dataset.tip ?? ''
    tip.hidden = false
    const r = el.getBoundingClientRect()
    const w = tip.offsetWidth
    tip.style.left = `${Math.max(4, Math.min(window.innerWidth - w - 4, r.left + r.width / 2 - w / 2))}px`
    tip.style.top = `${r.bottom + 6}px`
  }
  const hide = () => (tip.hidden = true)
  document.addEventListener('pointerover', show)
  document.addEventListener('focusin', show)
  document.addEventListener('pointerout', hide)
  document.addEventListener('focusout', hide)
  document.addEventListener('scroll', hide, true)
}

function keys(): void {
  document.addEventListener('keydown', (e) => {
    const typing = (e.target as HTMLElement).closest('input, textarea, select, dialog')
    if (e.altKey && /^[1-9]$/.test(e.key)) {
      const a = document.querySelector<HTMLAnchorElement>(`.nav-link[data-key="${e.key}"]`)
      if (a) {
        e.preventDefault()
        a.click()
      }
    } else if (!typing && !e.ctrlKey && !e.metaKey && !e.altKey && e.key.toLowerCase() === 'r') {
      void load()
    }
  })
}

$('refresh').addEventListener('click', () => void load())
document.addEventListener('cs2c:changed', () => void load())
document.addEventListener('cs2c:rerender', () => last && render(last))
// Pick up new demos the ingest service analysed while the window was open.
document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && void load())
window.setInterval(() => document.visibilityState === 'visible' && void load(), 60_000)
tooltips()
keys()
void load()
