// "Connect Steam for match demos": while the coach has no (or an expired) Steam token
// (coach/matchfetch.py), the top bar offers the login. One QR code; kuhy scans it with the
// Steam app and taps Approve; the coach keeps only the refresh token, never a password.
import { getHealth, post } from '../lib/api'
import { h } from '../lib/dom'
import type { Health, SteamStatus } from '../lib/types'

export const POLL_MS = 2000
const LABEL = 'Connect Steam for match demos'

/** The top-bar button, or nothing while the token works. */
export function steamButton(s: SteamStatus | undefined): HTMLElement[] {
  if (!s || s.token === 'ok') return []
  const tip = s.token === 'expired' ? 'Steam login expired: Valve match demos stopped' : 'Valve match demos come in by themselves once Steam is connected'
  return [h('button', { type: 'button', class: 'btn btn-primary steam-connect', 'data-tip': tip, onclick: () => void connect() }, `🔗 ${LABEL}`)]
}

function body(s: SteamStatus): HTMLElement[] {
  const l = s.login
  if (s.token === 'ok' && l.state === 'ok') return [h('p', { class: 'steam-ok' }, '✓ Connected. Match demos now download after each match, once CS2 is closed.')]
  if (l.state === 'error') return [h('p', { class: 'text-danger' }, `Login failed: ${l.error ?? '?'}`),
    h('button', { type: 'button', class: 'btn btn-primary', onclick: () => void connect() }, 'Try again')]
  if (l.state === 'scanned') return [h('p', {}, 'Scanned. Tap Approve in the Steam app.')]
  if (l.qr) return [h('img', { class: 'steam-qr', src: l.qr, alt: 'Steam login QR code', width: 240, height: 240 }),
    h('p', {}, 'Steam app → Steam Guard (shield) → Scan a QR code → Approve.')]
  return [h('p', { class: 'muted' }, 'Asking Steam for a QR code…')]
}

/** Start the login and follow it in the dialog until it is done or the dialog closes. */
export async function connect(): Promise<void> {
  const dlg = document.getElementById('log-dialog') as HTMLDialogElement
  const view = h('div', { class: 'steam-login' })
  dlg.replaceChildren(h('form', { method: 'dialog', class: 'dialog-form' },
    h('div', { class: 'dialog-head' }, h('strong', {}, LABEL)), view,
    h('div', { class: 'dialog-actions' }, h('button', { type: 'submit', class: 'btn btn-ghost' }, 'Close'))))
  if (!dlg.open) dlg.showModal()
  view.replaceChildren(...body({ token: 'missing', login: { state: 'starting' }, due: false, last: null }))
  try {
    await post('steam_login', {})
  } catch {
    view.replaceChildren(...body({ token: 'missing', login: { state: 'error', error: 'the coach did not answer' }, due: false, last: null }))
    return
  }
  const tick = async (): Promise<void> => {
    if (!dlg.open) return
    let s: Health['steam']
    try {
      s = (await getHealth()).steam
    } catch {
      window.setTimeout(() => void tick(), POLL_MS)
      return
    }
    view.replaceChildren(...body(s))
    if (s.login.state === 'ok' || s.login.state === 'error') {
      document.dispatchEvent(new CustomEvent('cs2c:changed'))
      return
    }
    window.setTimeout(() => void tick(), POLL_MS)
  }
  await tick()
}
