import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SteamStatus } from '../lib/types'
import { $, health, json, shell, stubFetch } from '../test/fixtures'
import { connect, Dialog, POLL_MS, steamButton, why } from './steam'

type Login = SteamStatus['login']
const steam = (o: Partial<SteamStatus> = {}): SteamStatus => ({ token: 'missing', login: { state: 'idle' }, due: false, last: null, ...o })
const dlg = (): HTMLDialogElement => $('#log-dialog') as HTMLDialogElement
const text = (): string => dlg().textContent ?? ''
const input = (sel: string): HTMLInputElement => $(sel, dlg()) as HTMLInputElement
const submit = (sel = 'form'): void => void ($(sel, dlg()) as HTMLFormElement).requestSubmit()
const step = async (ms = POLL_MS): Promise<void> => { await vi.advanceTimersByTimeAsync(ms) }

/** The coach: health serves `logins` in turn (the last one stays); posts as `posts` say. */
function coach(logins: (Login | 'fail')[], posts: Record<string, number> = {}) {
  return stubFetch((url, init) => {
    const action = url.replace('/api/', '')
    if (action === 'health') {
      const l = logins.length > 1 ? logins.shift()! : logins[0]
      if (l === 'fail') return json({}, 500)
      return json(health({ steam: steam({ login: l, token: l.state === 'ok' ? 'ok' : 'missing' }) }))
    }
    return json({ ok: true, body: init?.body }, posts[action] ?? 200)
  })
}
const posted = (f: ReturnType<typeof coach>) =>
  f.mock.calls.filter(([, i]) => i?.method === 'POST').map(([u, i]) => [String(u).replace('/api/', ''), JSON.parse(String(i!.body))])

beforeEach(() => {
  shell()
  dlg().showModal = vi.fn(function (this: HTMLDialogElement) { this.open = true })
  dlg().close = function () { this.open = false }
  vi.useFakeTimers({ toFake: ['setTimeout'] })
})
afterEach(() => vi.useRealTimers())

describe('steamButton', () => {
  it('shows only while the token is missing or expired, and opens the form', () => {
    expect(steamButton(undefined)).toEqual([])
    expect(steamButton(steam({ token: 'ok' }))).toEqual([])
    const [b] = steamButton(steam())
    expect(b.textContent).toContain('Connect Steam for match demos')
    expect(b.dataset.tip).toMatch(/come in by themselves/)
    expect(steamButton(steam({ token: 'expired' }))[0].dataset.tip).toMatch(/expired/)
    b.click()
    expect(dlg().open).toBe(true)
    expect(input('input[type=password]').autocomplete).toBe('current-password')
    expect(document.activeElement).toBe(input('input[name=username]'))
    expect(text()).toContain('never stored')
  })
})

describe('why', () => {
  it('puts Steam errors in words', () => {
    expect(why(undefined)).toBe('?')
    expect(why('InvalidPassword')).toMatch(/wrong account name or password/)
    expect(why('RateLimitExceeded')).toMatch(/too many tries/)
    expect(why('InvalidLoginAuthCode')).toBe('wrong code')
    expect(why('timeout')).toBe('timeout')
  })
})

describe('the password login (no Steam app)', () => {
  it('account + password, the mailed code, a wrong one again, then connected', async () => {
    const f = coach([{ state: 'starting', how: 'password' }, 'fail', { state: 'code', email: 'gmail.com' },
      { state: 'code', email: 'gmail.com' }, { state: 'checking' }, { state: 'code', email: 'gmail.com', retry: true },
      { state: 'ok' }])
    const changed = vi.fn()
    document.addEventListener('cs2c:changed', changed)
    connect()
    input('input[name=username]').value = ' kuhy '
    const pw = input('input[type=password]')
    pw.value = 'pw'
    submit()
    expect(text()).toContain('Logging in to Steam')
    expect(pw.value).toBe('') // not kept in the page
    await step(0)
    expect(posted(f)).toEqual([['steam_login', { account: 'kuhy', password: 'pw' }]])
    await step() // the failed health read: tries again
    await step()
    expect(text()).toContain('Steam mailed a code to your gmail.com address. Type it here:')
    const code = input('.steam-code')
    code.value = 'ab12c'
    await step() // the same step again: the half-typed code stays
    expect(input('.steam-code')).toBe(code)
    submit()
    await step(0)
    expect(posted(f)[1]).toEqual(['steam_code', { code: 'ab12c' }])
    expect(text()).toContain('Checking the code')
    await step()
    await step()
    expect(text()).toContain('Wrong code. Type the newest one again')
    await step()
    expect(text()).toContain('✓ Connected')
    const calls = f.mock.calls.length
    await step(POLL_MS * 3)
    expect(f.mock.calls.length).toBe(calls) // done: no more polling
    expect(changed).toHaveBeenCalled()
    document.removeEventListener('cs2c:changed', changed)
  })

  it('the code is not taken; a code without a domain; the app code', async () => {
    coach([{ state: 'code', email: true }], { steam_code: 400 })
    const d = connect()
    void d.start({ account: 'k', password: 'p' })
    await step(0)
    expect(text()).toContain('Steam mailed a code. Type it here:')
    input('.steam-code').value = 'X'
    submit()
    await step(0)
    expect(text()).toContain('did not take the code')
    d.show({ state: 'code' })
    expect(text()).toContain('Type the Steam Guard code:')
  })

  it('every other step in words', () => {
    const d = connect()
    const said = (l: Login, token = 'missing'): string => (d.show(l, token), text())
    expect(said({ state: 'approve' })).toContain('Tap Approve')
    expect(said({ state: 'link' })).toContain('click it')
    expect(said({ state: 'starting' })).toContain('Asking Steam for a QR code')
    expect(said({ state: 'ok' })).not.toContain('Connected') // no token yet
    expect(said({ state: 'error', error: 'InvalidPassword' })).toContain('Login failed: wrong account name or password')
  })
})

describe('the QR code (with the Steam app)', () => {
  it('the second choice: the QR, the scan, then done', async () => {
    const f = coach([{ state: 'waiting', qr: 'data:image/svg+xml;base64,AA' }, { state: 'scanned' }, { state: 'ok' }])
    connect()
    $('.steam-qr-choice', dlg()).click()
    await step(0)
    expect(posted(f)).toEqual([['steam_login', {}]])
    expect(($('.steam-qr') as HTMLImageElement).src).toContain('data:image/svg+xml')
    await step()
    expect(text()).toContain('Tap Approve')
    await step()
    expect(text()).toContain('Connected')
  })
})

describe('errors and closing', () => {
  it('an error offers the form again, which stops following the old login', async () => {
    const f = coach([{ state: 'error' }])
    const d = connect()
    void d.start({})
    await step(0)
    expect(text()).toContain('Login failed: ?')
    $('.steam-login button', dlg()).click()
    expect(input('input[name=username]')).toBeTruthy()
    void d.start({})
    d.form() // while that start waits for the coach
    await step(0)
    expect(input('input[name=username]')).toBeTruthy()
    const calls = f.mock.calls.length
    await step(POLL_MS * 2)
    expect(f.mock.calls.length).toBe(calls)
  })

  it('a health read that ends after a new form is ignored', async () => {
    let answer: (r: Response) => void = () => {}
    stubFetch((url) => (url === '/api/health' ? new Promise<Response>((r) => { answer = r }) : json({ ok: true })))
    const d = connect()
    void d.start({})
    await step(0)
    d.form()
    answer(json(health({ steam: steam({ login: { state: 'link' } }) })))
    await step(0)
    expect(input('input[name=username]')).toBeTruthy()
  })

  it('says so when the coach does not answer; Close closes; a closed dialog stops', async () => {
    stubFetch(() => json({ error: 'x' }, 500))
    const d = connect()
    await d.start({})
    expect(text()).toContain('the coach did not answer')
    $('.dialog-actions button', dlg()).click()
    expect(dlg().open).toBe(false)
    const f = coach([{ state: 'starting' }])
    void d.start({})
    await step(0)
    expect(f.mock.calls.length).toBe(1) // only the post: no polling while closed
    dlg().open = true
    connect() // already open: no second showModal
    expect(dlg().showModal).toHaveBeenCalledTimes(1)
    expect(new Dialog(dlg()).view.className).toBe('steam-login')
  })
})
