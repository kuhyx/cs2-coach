import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { SteamStatus } from '../lib/types'
import { $, flush, health, json, shell, stubFetch } from '../test/fixtures'
import { connect, POLL_MS, steamButton } from './steam'

const steam = (o: Partial<SteamStatus> = {}): SteamStatus => ({ token: 'missing', login: { state: 'idle' }, due: false, last: null, ...o })

beforeEach(() => {
  shell()
  const d = $('#log-dialog') as HTMLDialogElement
  d.showModal = function () { this.open = true }
  d.close = function () { this.open = false }
})

describe('steamButton', () => {
  it('shows only while the token is missing or expired', () => {
    expect(steamButton(undefined)).toEqual([])
    expect(steamButton(steam({ token: 'ok' }))).toEqual([])
    const [b] = steamButton(steam())
    expect(b.textContent).toContain('Connect Steam for match demos')
    expect(b.dataset.tip).toMatch(/come in by themselves/)
    expect(steamButton(steam({ token: 'expired' }))[0].dataset.tip).toMatch(/expired/)
  })
})

describe('connect', () => {
  it('starts the login, shows the QR, the scan, then done', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout'] })
    const seq: SteamStatus[] = [
      steam({ login: { state: 'starting' } }),
      steam({ login: { state: 'waiting', qr: 'data:image/svg+xml;base64,AA' } }),
      steam({ login: { state: 'scanned' } }),
      steam({ token: 'ok', login: { state: 'ok' } }),
    ]
    let fails = 1
    const f = stubFetch((url, init) => {
      if (url === '/api/steam_login') return json({ ok: true })
      if (url === '/api/health') return fails-- > 0 ? json({}, 500) : json(health({ steam: seq.shift() }))
      throw new Error(`unexpected ${url} ${init?.method}`)
    })
    const changed = vi.fn()
    document.addEventListener('cs2c:changed', changed)
    const [b] = steamButton(steam())
    b.click()
    await vi.advanceTimersByTimeAsync(0)
    const dlg = $('#log-dialog') as HTMLDialogElement
    expect(dlg.open).toBe(true)
    expect(f.mock.calls[0][0]).toBe('/api/steam_login')
    await vi.advanceTimersByTimeAsync(POLL_MS)  // the failed health read: tries again
    expect(dlg.textContent).toContain('Asking Steam')
    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(($('.steam-qr') as HTMLImageElement).src).toContain('data:image/svg+xml')
    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(dlg.textContent).toContain('Tap Approve')
    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(dlg.textContent).toContain('Connected')
    const calls = f.mock.calls.length
    await vi.advanceTimersByTimeAsync(POLL_MS * 3)
    expect(f.mock.calls.length).toBe(calls)  // done: no more polling
    expect(changed).toHaveBeenCalled()
    document.removeEventListener('cs2c:changed', changed)
    vi.useRealTimers()
  })

  it('shows an error with a retry, and stops once the dialog is closed', async () => {
    stubFetch((url) => (url === '/api/steam_login' ? json({ ok: true }) : json(health({ steam: steam({ login: { state: 'error', error: 'timeout' } }) }))))
    await connect()
    await flush()
    const dlg = $('#log-dialog') as HTMLDialogElement
    expect(dlg.textContent).toContain('Login failed: timeout')
    stubFetch((url) => (url === '/api/steam_login' ? json({ ok: true }) : json(health({ steam: steam({ login: { state: 'error' } }) }))))
    $('.steam-login button').click()
    await flush()
    expect(dlg.textContent).toContain('Login failed: ?')
    const f = stubFetch((url) => (url === '/api/steam_login' ? json({ ok: true }) : json(health({ steam: steam() }))))
    dlg.open = true
    const p = connect()
    dlg.open = false
    await p
    expect(f.mock.calls.map(([u]) => u)).toEqual(['/api/steam_login'])
  })

  it('says so when the coach does not answer', async () => {
    stubFetch(() => json({ error: 'x' }, 500))
    await connect()
    expect($('#log-dialog').textContent).toContain('the coach did not answer')
  })
})
