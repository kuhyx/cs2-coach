import { EventEmitter } from 'node:events'
import { Readable } from 'node:stream'
import test from 'node:test'
import assert from 'node:assert/strict'
import { isExpired, login, LOGON_ID, main, matches, matchRow, readLines } from './lib.mjs'

const sink = () => {
  const rows = []
  return { rows, write: (s) => rows.push(JSON.parse(s)) }
}
const tick = () => new Promise((r) => setImmediate(r))

class Session extends EventEmitter {
  constructor(start) {
    super()
    this.start = start
    this.codes = []
    this.fails = []
  }
  startWithQR() { return this.start() }
  startWithCredentials(d) { this.creds = d; return this.start() }
  async submitSteamGuardCode(c) {
    this.codes.push(c)
    const e = this.fails.shift()
    if (e) throw e
  }
}

const wrong = (eresult) => Object.assign(new Error('InvalidLoginAuthCode'), { eresult })

test('login without the app: the mailed code, a mistyped one asked again', async () => {
  const s = new Session(async () => ({ actionRequired: true, validActions: [{ type: 2, detail: 'gmail.com' }] }))
  s.fails = [wrong(65), wrong(88)]
  const out = sink()
  const p = login(s, { account: 'kuhy', password: 'pw' }, out, readLines(Readable.from(['1\n2\n3\n'])))
  for (let i = 0; i < 9; i++) await tick()
  s.emit('authenticated')
  assert.equal(await p, 0)
  assert.deepEqual(s.codes, ['1', '2', '3'])
  assert.deepEqual(out.rows.slice(0, 3), [
    { need: 'code', email: 'gmail.com' },
    { need: 'code', email: 'gmail.com', retry: true },
    { need: 'code', email: 'gmail.com', retry: true },
  ])
})

test('login without the app: other code errors end it; a mailed link; no domain', async () => {
  let s = new Session(async () => ({ actionRequired: true, validActions: [{ type: 2 }] }))
  s.fails = [wrong(84)]
  let out = sink()
  assert.equal(await login(s, { account: 'k', password: 'p' }, out, readLines(Readable.from(['1\n']))), 1)
  assert.deepEqual(out.rows, [{ need: 'code', email: true }, { error: 'InvalidLoginAuthCode' }])

  s = new Session(async () => ({ actionRequired: true, validActions: [{ type: 2 }] }))
  s.fails = [wrong(65)]
  out = sink()
  assert.equal(await login(s, { account: 'k', password: 'p' }, out, readLines(Readable.from([]))), 1)
  assert.equal(out.rows.at(-1).error, 'InvalidLoginAuthCode')

  s = new Session(async () => ({ actionRequired: true, validActions: [{ type: 5 }] }))
  out = sink()
  const p = login(s, { account: 'k', password: 'p' }, out, null)
  await tick()
  s.emit('authenticated')
  assert.equal(await p, 0)
  assert.deepEqual(out.rows[0], { need: 'link' })
})

test('matchRow takes the demo URL and reservation from the last round', () => {
  const m = { matchid: '3230642215713767580', matchtime: 1700000000,
    roundstatsall: [{ reservationid: '1', map: 'x' }, { reservationid: '3230647599455273103', map: 'http://replay129.valve.net/730/a_b.dem.bz2' }] }
  assert.deepEqual(matchRow(m), { matchid: '3230642215713767580', reservation: '3230647599455273103',
    url: 'http://replay129.valve.net/730/a_b.dem.bz2', time: 1700000000 })
  assert.deepEqual(matchRow({}), { matchid: '', reservation: '', url: '', time: 0 })
  assert.equal(matchRow({ roundstatsall: [{ map: null }] }).url, '')
})

test('isExpired: revoked or expired tokens, not network trouble', () => {
  assert.equal(isExpired({ eresult: 5 }), true)
  assert.equal(isExpired(new Error('AccessDenied')), true)
  assert.equal(isExpired(new Error('ETIMEDOUT')), false)
  assert.equal(isExpired('Token Expired'), true)
  assert.equal(isExpired(null), false)
})

test('login by QR: the code, the scan, then the refresh token', async () => {
  const s = new Session(async () => ({ qrChallengeUrl: 'https://s.team/q/1/1' }))
  const out = sink()
  const p = login(s, { qr: true }, out, null)
  await tick()
  s.emit('debug', 'poll response', { newChallengeUrl: 'https://s.team/q/1/2' })
  s.emit('debug', 'poll response', {})
  s.emit('debug', 'other')
  s.emit('remoteInteraction')
  s.refreshToken = 'tok'
  s.accountName = 'kuhy'
  s.emit('authenticated')
  assert.equal(await p, 0)
  assert.equal(s.loginTimeout, 180000)
  assert.deepEqual(out.rows, [{ qr: 'https://s.team/q/1/1' }, { qr: 'https://s.team/q/1/2' }, { scanned: true }, { token: 'tok', account: 'kuhy' }])
})

test('login: timeout, errors and a failed start end with code 1', async () => {
  for (const [ev, arg, want] of [['timeout', undefined, 'timeout'], ['error', new Error('denied'), 'denied'], ['error', 'plain', 'plain']]) {
    const s = new Session(async () => ({ qrChallengeUrl: 'u' }))
    const out = sink()
    const p = login(s, { qr: true }, out, null)
    await tick()
    s.emit(ev, arg)
    assert.equal(await p, 1)
    assert.deepEqual(out.rows.at(-1), { error: want })
  }
  for (const err of [new Error('RateLimitExceeded'), 'nope']) {
    const out = sink()
    assert.equal(await login(new Session(() => Promise.reject(err)), { qr: true }, out, null), 1)
    assert.match(out.rows[0].error, /RateLimit|nope/)
  }
})

test('login with a password: the app approval, a typed code, or none needed', async () => {
  const approve = new Session(async () => ({ actionRequired: true, validActions: [{ type: 3 }, { type: 4 }] }))
  let out = sink()
  let p = login(approve, { account: 'kuhy', password: 'pw' }, out, null)
  await tick()
  approve.emit('authenticated')
  await p
  assert.deepEqual(approve.creds, { accountName: 'kuhy', password: 'pw' })
  assert.deepEqual(out.rows[0], { need: 'approve' })

  const code = new Session(async () => ({ actionRequired: true, validActions: [{ type: 3 }] }))
  out = sink()
  const lines = readLines(Readable.from([' AB12C\n']))
  p = login(code, { account: 'kuhy', password: 'pw' }, out, lines)
  await tick(); await tick(); await tick()
  code.emit('authenticated')
  await p
  assert.deepEqual(code.codes, ['AB12C'])
  assert.deepEqual(out.rows[0], { need: 'code' })

  const empty = new Session(async () => ({ actionRequired: true }))
  p = login(empty, { account: 'k', password: 'p' }, sink(), readLines(Readable.from([])))
  await tick(); await tick(); await tick()
  empty.emit('authenticated')
  await p
  assert.deepEqual(empty.codes, [''])

  const none = new Session(async () => ({ actionRequired: false }))
  out = sink()
  p = login(none, { account: 'k', password: 'p' }, out, null)
  await tick()
  none.emit('authenticated')
  await p
  assert.equal(out.rows.length, 1)
})

class User extends EventEmitter {
  constructor() {
    super()
    this.steamID = 'sid'
    this.played = []
    this.off = 0
  }
  logOn(d) { this.details = d }
  logOff() { this.off++ }
  gamesPlayed(a) { this.played.push(a) }
}
class GC extends EventEmitter {
  requestRecentGames(s) { this.recent = s }
  requestGame(c) { this.game = c }
}

function run(req, timers = { gc: 1000, state: 1000 }) {
  const user = new User()
  const gc = new GC()
  const out = sink()
  const p = matches(user, () => gc, req, out, timers)
  return { user, gc, out, p }
}

test('matches: a free account plays CS2 once, asks the GC, logs off', async () => {
  const { user, gc, out, p } = run({ token: 't' })
  assert.deepEqual(user.details, { refreshToken: 't', logonID: LOGON_ID })
  user.emit('loggedOn')
  user.emit('refreshToken', 'new')
  user.emit('playingState', false, 0)
  user.emit('playingState', false, 0)
  gc.emit('connectedToGC')
  assert.equal(gc.recent, 'sid')
  gc.emit('matchList', [{ matchid: '1', roundstatsall: [{ reservationid: '2', map: 'u' }] }])
  gc.emit('matchList', [])
  assert.equal(await p, 0)
  assert.deepEqual(user.played, [[730]])
  assert.equal(user.off, 1)
  assert.deepEqual(out.rows, [{ token: 'new' }, { matches: [{ matchid: '1', reservation: '2', url: 'u', time: 0 }] }])
})

test('matches: a share code asks for that game; an empty list is fine', async () => {
  const share = { matchId: '1', outcomeId: '2', token: '3' }
  const { user, gc, out, p } = run({ token: 't', share })
  user.emit('playingState', false, 0)
  gc.emit('connectedToGC')
  assert.deepEqual(gc.game, share)
  gc.emit('matchList', null)
  await p
  assert.deepEqual(out.rows, [{ matches: [] }])
})

test('matches: no playingState from Steam: plays after the wait', async () => {
  const { user, gc, p } = run({ token: 't' }, { gc: 1000, state: 5 })
  user.emit('loggedOn')
  await new Promise((r) => setTimeout(r, 20))
  assert.deepEqual(user.played, [[730]])
  gc.emit('matchList', [])
  await p
})

test('matches: he plays somewhere: busy, never plays', async () => {
  const { user, out, p } = run({ token: 't' })
  user.emit('loggedOn')
  user.emit('playingState', true, 730)
  assert.equal(await p, 0)
  assert.deepEqual(user.played, [])
  assert.deepEqual(out.rows, [{ busy: 730 }])
  const b = run({ token: 't' })
  b.user.emit('playingState', true, 0)
  await b.p
  assert.deepEqual(b.out.rows, [{ busy: true }])
})

test('matches: login error (expired) and a GC that never answers', async () => {
  const { user, out, p } = run({ token: 't' })
  user.emit('error', Object.assign(new Error('AccessDenied'), { eresult: 15 }))
  assert.equal(await p, 1)
  assert.deepEqual(out.rows, [{ error: 'AccessDenied', expired: true }])
  const e = run({ token: 't' })
  e.user.emit('error', 'boom')
  await e.p
  assert.deepEqual(e.out.rows, [{ error: 'boom', expired: false }])
  const slow = run({ token: 't' }, { gc: 5, state: 1000 })
  assert.equal(await slow.p, 1)
  assert.deepEqual(slow.out.rows, [{ error: 'gc timeout' }])
})

test('readLines splits chunks and keeps a last line without newline', async () => {
  const got = []
  for await (const l of readLines(Readable.from(['a\nb', 'c\nd']))) got.push(l)
  assert.deepEqual(got, ['a', 'bc', 'd'])
})

test('main routes commands and refuses bad requests', async () => {
  let out = sink()
  assert.equal(await main('login', Readable.from(['nope\n']), out, {}), 2)
  assert.deepEqual(out.rows, [{ error: 'bad request' }])
  out = sink()
  assert.equal(await main('login', Readable.from([]), out, {}), 2)
  out = sink()
  assert.equal(await main('x', Readable.from(['{}\n']), out, {}), 2)
  assert.deepEqual(out.rows, [{ error: 'unknown command x' }])
  const s = new Session(async () => ({ qrChallengeUrl: 'q' }))
  out = sink()
  const p = main('login', Readable.from(['{"qr": true}\n']), out, { session: () => s })
  await tick(); await tick()
  s.emit('timeout')
  assert.equal(await p, 1)
  const user = new User()
  const gc = new GC()
  out = sink()
  const q = main('matches', Readable.from(['{"token": "t"}\n']), out, { user: () => user, gc: () => gc })
  await tick(); await tick()
  user.emit('playingState', true, 730)
  assert.equal(await q, 0)
})
