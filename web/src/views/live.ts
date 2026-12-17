// The running drill: start button, live bar (on every page) and the result dialog.
// The server (coach/practice.py) launches CS2, watches the game link and the key
// log, and only logs a session the game confirmed.
import { ApiError, getLive, post } from '../lib/api'
import { fmt, h, ibtn, ico, mount } from '../lib/dom'
import { icon, type IconId } from '../lib/icons'
import type { Drill, Evidence, Live, State } from '../lib/types'
import { drillGlyph, rule } from './common'

const ERR: Record<string, IconId> = {
  subscribe: 'err.subscribe',
  downloading: 'err.downloading',
  restart: 'err.restart',
  busy: 'err.busy',
  unverified: 'err.unverified',
  noscore: 'err.noscore',
  nocfg: 'err.nocfg',
}

/** Toast with a glyph and its spoken meaning (tooltip and screen reader). */
function notify(id: IconId, cls = 'warn'): void {
  const t = document.getElementById('toast') as HTMLElement
  const i = icon(id)
  t.className = `toast ${cls}`
  t.replaceChildren(h('span', { 'aria-hidden': 'true' }, i.glyph), h('span', { class: 'toast-tip' }, i.spoken))
  t.hidden = false
  window.clearTimeout(Number(t.dataset.timer))
  t.dataset.timer = String(window.setTimeout(() => (t.hidden = true), 4000))
}

function fail(e: unknown): void {
  const code = e instanceof ApiError ? e.code : ''
  notify(ERR[code] ?? 'err.failed', 'bad')
}

export function startButton(d: Drill, st: State, cls = 'btn btn-primary'): HTMLButtonElement {
  const b = ibtn('act.start', () => {
    b.disabled = true
    post('start', { drill: d.id }).then(() => notify('act.start', 'ok'), fail).finally(() => (b.disabled = false))
  }, cls)
  if (st.active) b.disabled = true
  return b
}

function check(id: IconId, ok: boolean): HTMLElement {
  return h('span', { class: `live-check ${ok ? 'ok' : 'off'}`, role: 'img', 'aria-label': `${icon(id).spoken} ${ok ? '✓' : '✗'}`, 'data-tip': icon(id).spoken }, icon(id).glyph)
}

function meter(ev: Evidence): HTMLElement {
  const share = Math.min(1, ev.need_min ? ev.active_min / ev.need_min : 1)
  return h('div', { class: 'live-meter', 'data-tip': icon('live.active').spoken },
    ico('live.active'),
    h('span', { class: 'live-track' }, h('span', { class: `live-fill ${ev.ok_time ? 'ok' : ''}`, style: `width:${(share * 100).toFixed(1)}%` })),
    h('span', { class: 'mono' }, `${ev.active_min}/${fmt(ev.need_min)}′`))
}

function clock(s: number): string {
  const m = Math.floor(s / 60)
  return `${m}:${String(s % 60).padStart(2, '0')}`
}

function finish(d: Drill, lv: Live): void {
  if ((lv.evidence.ask_score ?? d.score === 'self') && lv.evidence.verified) return openResult(d, lv.evidence)
  post('finish', {}).then(() => notify('verified', 'ok'), (e: unknown) => {
    if (e instanceof ApiError && e.code === 'score') openResult(d, e.detail as Evidence)
    else fail(e)
  })
}

/** Verified self-scored drill: ask for the result once, with the game's evidence shown. */
export function openResult(d: Drill, ev: Evidence): void {
  const dlg = document.getElementById('log-dialog') as HTMLDialogElement
  if (dlg.open) return
  const value = h('input', { type: 'number', step: 'any', required: true, inputmode: 'decimal', class: 'input input-big', 'aria-label': icon('field.value').spoken })
  const form = h('form', { method: 'dialog', class: 'dialog-form' },
    h('div', { class: 'dialog-head' }, drillGlyph(d), h('strong', {}, d.name), ico('verified', 'text-success'), h('span', { class: 'pill pill-accent' }, rule(d))),
    h('p', { class: 'muted dialog-gate' }, ico('target'), ' ', d.gate),
    h('div', { class: 'hours' },
      h('span', { class: 'stat' }, ico('live.active'), h('span', { class: 'stat-val' }, `${ev.active_min}′`)),
      h('span', { class: 'stat' }, ico('live.shots'), h('span', { class: 'stat-val' }, ev.shots)),
      ev.kills ? h('span', { class: 'stat' }, ico('live.kills'), h('span', { class: 'stat-val' }, ev.kills)) : null),
    h('label', { class: 'field', 'data-tip': icon('field.value').spoken }, ico('field.value'), value),
    h('div', { class: 'dialog-actions' }, ibtn('act.cancel', () => dlg.close(), 'btn btn-ghost'),
      h('button', { type: 'submit', class: 'btn btn-primary ibtn', 'aria-label': icon('act.save').spoken, 'data-tip': icon('act.save').spoken }, icon('act.save').glyph)))
  form.addEventListener('submit', (e) => {
    e.preventDefault()
    form.classList.remove('shake')
    post('finish', { value: value.valueAsNumber }).then(() => {
      dlg.close()
      notify('verified', 'ok')
    }, () => {
      void form.offsetWidth
      form.classList.add('shake')
    })
  })
  dlg.replaceChildren(form)
  dlg.showModal()
  value.focus()
}

/** Official deathmatch: each rule check measured so far, kept (green) or broken. */
function rules(ev: Evidence): HTMLElement | null {
  const r = ev.rules
  if (!r) return null
  const chips = r.checks.filter((c) => c.value !== null).map((c) => {
    const tip = `${c.what}: ${fmt(c.value)} (${c.higher ? '≥' : '≤'} ${fmt(c.limit)})`
    return h('span', { class: `live-check ${c.ok ? 'ok' : 'off'}`, role: 'img', 'aria-label': `${tip} ${c.ok ? '✓' : '✗'}`, 'data-tip': tip }, fmt(c.value))
  })
  return h('div', { class: 'live-checks live-rules', 'data-tip': `${icon('live.rule').spoken}: ${r.rule}` },
    ico('live.rule', r.kept === false ? 'text-danger' : r.kept ? 'text-success' : 'muted'), h('span', { class: 'mono' }, `${r.counted}/${r.kills}`), ...chips)
}

export function renderLive(st: State, lv: Live | null): void {
  const bar = document.getElementById('live-bar') as HTMLElement
  const d = lv && st.plan.drills.find((x) => x.id === lv.drill)
  if (!lv || !d) {
    bar.hidden = true
    bar.replaceChildren()
    return
  }
  const ev = lv.evidence
  const target = lv.mode ?? lv.map ?? ''
  mount(bar,
    h('div', { class: 'live-head' },
      h('span', { class: 'live-dot', 'aria-hidden': 'true' }),
      drillGlyph(d),
      h('strong', {}, d.name),
      h('span', { class: 'pill pill-neutral mono' }, target),
      h('span', { class: 'mono live-clock' }, clock(ev.elapsed_s))),
    lv.hint ? h('div', { class: 'live-hint', role: 'status' }, lv.hint) : null,
    h('div', { class: 'live-checks' },
      check('live.cs2', ev.cs2), check('live.gsi', ev.gsi), check('live.map', ev.on_map),
      // the key logger only shows when it is the problem: CS2 runs but no key log came in 30 s
      ev.cs2 && !ev.inputs && ev.elapsed_s >= 30 ? h('span', { class: 'live-check off live-warn', role: 'img', 'aria-label': icon('live.input').spoken, 'data-tip': icon('live.input').spoken }, icon('live.input').glyph, ' ', icon('live.input').spoken) : null),
    meter(ev),
    h('div', { class: 'live-stats' },
      h('span', { class: `stat ${ev.ok_shots ? 'text-success' : ''}` }, ico('live.shots'), h('span', { class: 'stat-val mono' }, `${ev.shots}/${ev.need_shots}`)),
      d.score === 'kills_10min' || d.score === 'dm' ? h('span', { class: 'stat' }, ico('live.kills'), h('span', { class: 'stat-val mono' }, ev.kills)) : null,
      ev.score !== null ? h('span', { class: 'stat', 'data-tip': icon('live.score').spoken }, ico('live.score'), h('span', { class: 'stat-val mono' }, fmt(ev.score))) : null),
    rules(ev),
    h('div', { class: 'live-actions' },
      ev.verified ? ico('verified', 'text-success') : ico('err.unverified', 'muted'),
      ibtn('act.finish', () => finish(d, lv), `btn ${ev.verified ? 'btn-primary' : 'btn-ghost'}`),
      ibtn('act.abort', () => void post('abort', {}).catch(fail), 'btn btn-ghost')))
  bar.hidden = false
  bar.classList.toggle('is-verified', ev.verified)
  if (lv.stage === 'score' && asked !== lv.started) {
    asked = lv.started
    openResult(d, ev)
  }
}

/** Auto-open the result dialog once per session; afterwards ⏹️ reopens it. */
let asked = 0

let timer = 0

/** Poll /api/live every 2 s while a session runs; reload everything when it ends. */
export function watchLive(st: State, reload: () => void): void {
  window.clearInterval(timer)
  renderLive(st, st.active)
  if (!st.active) return
  timer = window.setInterval(() => {
    getLive().then((lv) => {
      if (!lv) {
        window.clearInterval(timer)
        reload()
        return
      }
      renderLive(st, lv)
    }, () => undefined)
  }, 2000)
}
