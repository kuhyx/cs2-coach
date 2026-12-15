// Test-only builders: a small but complete /api/state, the Shell.astro page
// skeleton, and a fetch stub. Never imported by the app.
import { vi } from 'vitest'
import type { Drill, Evidence, Health, InputLog, Live, Match, Plan, Session, State } from '../lib/types'

export const drill = (id: string, o: Partial<Drill> = {}): Drill => ({
  id, name: `Drill ${id}`, how: `how ${id}`, where: `where ${id}`, minutes: 10, daily: true, gate: `gate ${id}`,
  metric: 'hits', target: 10, higher: true, score: 'self', min_shots: 0, launch: {}, ...o,
})

export const plan = (o: Partial<Plan> = {}): Plan => ({
  start_date: '2026-12-01',
  cycle_weeks: [
    { name: 'a', drills_h: 6, games_h: 3, review_h: 1 },
    { name: 'b', drills_h: 6, games_h: 3, review_h: 1 },
    { name: 'c', drills_h: 1.5, games_h: 7, review_h: 1.5 },
  ],
  phases: [
    { months: '1-3', name: 'Base', goal: 'g1', target: '10k' },
    { months: '4-12', name: 'Push', goal: 'g2', target: '20k' },
  ],
  milestones: [[0, 7000], [3, 10000], [12, 20000]],
  drills: [drill('strafe'), drill('spray', { daily: false, score: 'log', higher: false, target: 5 })],
  pass_streak: 3,
  ...o,
})

export const session = (d: string, date: string, value: number, o: Partial<Session> = {}): Session => ({ drill: d, date, value, ...o })

export const match = (id: string, date: string, o: Partial<Match> = {}): Match => ({
  _id: id, _date: date, demo: `${id}.dem`, map: 'de_mirage', rounds: 24, kills: 20, deaths: 15, assists: 4,
  kd: 1.33, adr: 85, hs_pct: 45, ...o,
})

export const input = (id: string, date: string, o: Partial<InputLog> = {}): InputLog => ({
  _id: id, _date: date, log: `${id}.log`, first_shots: 50, still_pct: 40, moving_pct: 20, counter_pct: 30,
  release_pct: 10, counter_of_moving_stops_pct: 60, median_stop_to_shot_ms: 120, ...o,
})

export const evidence = (o: Partial<Evidence> = {}): Evidence => ({
  elapsed_s: 125, on_map_min: 2, active_min: 2, need_min: 4, shots: 30, need_shots: 100, kills: 0, hs: 0,
  inputs: true, gsi: true, on_map: true, seen_map: true, cs2: true, ok_time: false, ok_shots: false,
  verified: false, score: null, ...o,
})

export const live = (o: Partial<Live> = {}): Live => ({
  drill: 'strafe', started: 1, date: '2026-12-15', map: 'aim_map', id: 123, mode: null, how: 'how',
  stage: 'run', cfg_sent: null, evidence: evidence(), ...o,
})

export const state = (o: Partial<State> = {}): State => ({
  plan: plan(),
  sessions: [],
  ratings: [],
  matches: [],
  inputs: [],
  targets: {
    match: { adr: { target: 80, higher: true, label: 'ADR' }, hs_pct: { target: 50, higher: true, label: 'HS %' } },
    input: {
      moving_pct: { target: 15, higher: false, label: 'Moving' },
      counter_of_moving_stops_pct: { target: 70, higher: true, label: 'Counter' },
    },
  },
  today: '2026-12-15',
  active: null,
  ...o,
})

export const health = (o: Partial<Health> = {}): Health => ({
  cs2: { present: true, ready: true, pct: 100 },
  units: { 'cs2-coach-inputrec.service': true, 'cs2-coach-ingest.path': false, 'cs2-coach-report.timer': true },
  demos: 7,
  last_match: null,
  releases: { active: false, recent: [] },
  steam: { token: 'ok', login: { state: 'idle' }, due: false, last: null },
  now: 0,
  ...o,
})

/** The ids Shell.astro gives every page. */
export function shell(page?: string): void {
  document.head.innerHTML = '<meta name="cs2c-token" content="tok-1">'
  document.body.innerHTML = `
    <a class="nav-link" data-key="2" href="#nav-2">2</a>
    <div id="cycle-badges"></div><div id="health-badges"></div>
    <button id="refresh" type="button"></button>
    <div id="toast" hidden></div>
    <section id="live-bar" hidden></section>
    <main id="main"${page ? ` data-page="${page}"` : ''}></main>
    <dialog id="log-dialog"></dialog>
    <div id="tip" hidden></div>`
}

export const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

export type Route = (url: string, init?: RequestInit) => Response | Promise<Response>

/** Replace fetch; every call goes to `route`, nothing leaves the process. */
export function stubFetch(route: Route) {
  const f = vi.fn(async (url: string | URL | Request, init?: RequestInit) => route(String(url), init))
  vi.stubGlobal('fetch', f)
  return f
}

export const $ = (sel: string, root: ParentNode = document): HTMLElement => {
  const el = root.querySelector<HTMLElement>(sel)
  if (!el) throw new Error(`no ${sel}`)
  return el
}

export const all = (sel: string, root: ParentNode = document): HTMLElement[] => [...root.querySelectorAll<HTMLElement>(sel)]

/** Let pending promise callbacks run. */
export const flush = async (): Promise<void> => {
  for (let i = 0; i < 5; i++) await Promise.resolve()
  await new Promise((r) => setTimeout(r, 0))
}

/** Button whose aria-label is the icon's spoken name. */
export const button = (spoken: string, root: ParentNode = document): HTMLButtonElement =>
  $(`button[aria-label="${spoken}"]`, root) as HTMLButtonElement
