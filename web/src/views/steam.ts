// "Connect Steam for match demos": while the coach has no (or an expired) Steam token
// (coach/matchfetch.py), the top bar offers the login (coach/steamlogin.py). kuhy has no Steam
// app (2026-12-16), so: account + password, then the code Steam mails him. A QR code for the
// app is the second choice. The password goes to the coach once and is never kept; the coach
// keeps only Steam's refresh token.
import { getHealth, post } from '../lib/api'
import { h } from '../lib/dom'
import type { Health, SteamStatus } from '../lib/types'

export const POLL_MS = 2000
const LABEL = 'Connect Steam for match demos'
type Login = SteamStatus['login']

/** The top-bar button, or nothing while the token works. */
export function steamButton(s: SteamStatus | undefined): HTMLElement[] {
  if (!s || s.token === 'ok') return []
  const tip = s.token === 'expired' ? 'Steam login expired: Valve match demos stopped' : 'Valve match demos come in by themselves once Steam is connected'
  return [h('button', { type: 'button', class: 'btn btn-primary steam-connect', 'data-tip': tip, onclick: () => void connect() }, `🔗 ${LABEL}`)]
}

/** Steam's error names, in words. */
export function why(err: string | undefined): string {
  if (!err) return '?'
  if (/InvalidPassword/i.test(err)) return 'wrong account name or password'
  if (/RateLimit/i.test(err)) return 'too many tries: Steam wants a pause, try again in a while'
  if (/InvalidLoginAuthCode|TwoFactorCodeMismatch/i.test(err)) return 'wrong code'
  return err
}

const field = (label: string, input: HTMLInputElement): HTMLElement => h('label', { class: 'steam-field' }, h('span', {}, label), input)
const say = (text: string, cls = ''): HTMLElement => h('p', { class: cls }, text)

/** The dialog for one login: a form of his, then Steam's steps as the coach reports them. */
export class Dialog {
  readonly view = h('div', { class: 'steam-login' })
  private shown = ''
  private run = 0

  constructor(readonly dlg: HTMLDialogElement) {}

  form(): void {
    this.run++ // stops following an older login
    this.shown = 'form'
    const account = h('input', { class: 'input', name: 'username', autocomplete: 'username', required: true, autocapitalize: 'none', spellcheck: 'false' })
    const password = h('input', { class: 'input', type: 'password', name: 'password', autocomplete: 'current-password', required: true })
    const submit = (e: Event): void => {
      e.preventDefault()
      const body = { account: account.value.trim(), password: password.value }
      password.value = ''
      void this.start(body)
    }
    this.view.replaceChildren(
      h('form', { class: 'dialog-form steam-form', onsubmit: submit },
        field('Steam account name', account), field('Password', password),
        h('button', { type: 'submit', class: 'btn btn-primary' }, 'Log in')),
      say('Used once to log in, never stored. Steam then mails you a code.', 'muted'),
      h('button', { type: 'button', class: 'btn btn-ghost steam-qr-choice', onclick: () => void this.start({}) }, 'I have the Steam app: QR code instead'))
    account.focus()
  }

  async start(body: Record<string, string>): Promise<void> {
    const run = ++this.run
    this.show({ state: 'starting', how: body.password ? 'password' : 'qr' })
    try {
      await post('steam_login', body)
    } catch {
      this.show({ state: 'error', error: 'the coach did not answer' })
      return
    }
    await this.follow(run)
  }

  private async follow(run: number): Promise<void> {
    if (!this.dlg.open || run !== this.run) return
    let s: Health['steam']
    try {
      s = (await getHealth()).steam
    } catch {
      window.setTimeout(() => void this.follow(run), POLL_MS)
      return
    }
    if (run !== this.run) return
    this.show(s.login, s.token)
    if (s.login.state === 'ok' || s.login.state === 'error') {
      document.dispatchEvent(new CustomEvent('cs2c:changed'))
      return
    }
    window.setTimeout(() => void this.follow(run), POLL_MS)
  }

  /** Redraw only on a new step, so a half-typed code stays. */
  show(l: Login, token = 'missing'): void {
    const key = JSON.stringify([l.state, l.retry, l.email, l.qr, l.error, token])
    if (key === this.shown) return
    this.shown = key
    this.view.replaceChildren(...this.body(l, token))
  }

  private body(l: Login, token: string): HTMLElement[] {
    if (token === 'ok' && l.state === 'ok') return [say('✓ Connected. Match demos now download after each match, once CS2 is closed.', 'steam-ok')]
    if (l.state === 'error') return [say(`Login failed: ${why(l.error)}`, 'text-danger'),
      h('button', { type: 'button', class: 'btn btn-primary', onclick: () => this.form() }, 'Try again')]
    if (l.state === 'code') return this.code(l)
    if (l.state === 'checking') return [say('Checking the code…', 'muted')]
    if (l.state === 'link') return [say('Steam mailed you a link: open the mail and click it.')]
    if (l.state === 'approve' || l.state === 'scanned') return [say('Tap Approve in the Steam app.')]
    if (l.qr) return [h('img', { class: 'steam-qr', src: l.qr, alt: 'Steam login QR code', width: 240, height: 240 }),
      say('Steam app → Steam Guard (shield) → Scan a QR code → Approve.')]
    return [say(l.how === 'password' ? 'Logging in to Steam…' : 'Asking Steam for a QR code…', 'muted')]
  }

  private code(l: Login): HTMLElement[] {
    const where = typeof l.email === 'string' ? `to your ${l.email} address` : ''
    const input = h('input', { class: 'input input-big steam-code', autocomplete: 'one-time-code', autocapitalize: 'characters', spellcheck: 'false', required: true, maxlength: '8', 'aria-label': 'Steam Guard code' })
    const err = say('', 'text-danger')
    const submit = async (e: Event): Promise<void> => {
      e.preventDefault()
      try {
        await post('steam_code', { code: input.value })
      } catch {
        err.textContent = 'The coach did not take the code: start again.'
        return
      }
      this.show({ state: 'checking' })
    }
    const text = l.email ? `Steam mailed a code ${where}`.trim() + '. Type it here:' : 'Type the Steam Guard code:'
    window.setTimeout(() => input.focus(), 0)
    return [...(l.retry ? [say('Wrong code. Type the newest one again:', 'text-danger')] : []), say(text),
      h('form', { class: 'dialog-form steam-form', onsubmit: (e: Event) => void submit(e) }, input,
        h('button', { type: 'submit', class: 'btn btn-primary' }, 'Log in')), err]
  }
}

/** Open the dialog with the login form; it follows the login until done or closed. */
export function connect(): Dialog {
  const dlg = document.getElementById('log-dialog') as HTMLDialogElement
  const d = new Dialog(dlg)
  dlg.replaceChildren(h('div', { class: 'dialog-form' },
    h('div', { class: 'dialog-head' }, h('strong', {}, LABEL)), d.view,
    h('div', { class: 'dialog-actions' }, h('button', { type: 'button', class: 'btn btn-ghost', onclick: () => dlg.close() }, 'Close'))))
  if (!dlg.open) dlg.showModal()
  d.form()
  return d
}
