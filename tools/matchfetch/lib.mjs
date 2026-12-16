// Steam side of coach/matchfetch.py. Talks JSON lines: requests on stdin (the refresh token
// never goes on the command line), one JSON object per line on stdout. The libraries come in
// as arguments (helper.mjs passes the real ones), so the tests drive fakes.
//
//   login    {"qr": true} or {"account", "password"}  -> {"qr"}, {"scanned"}, {"need"}, {"token"} | {"error"}
//   matches  {"token", "share"?}                      -> {"busy"} | {"matches": [...]} | {"error", "expired"}
//
// "matches" logs in as a second session (its own logonID: the desktop client keeps his), and
// only asks the game coordinator when Steam says no game of his runs anywhere (playingState):
// playing CS2 here while his client plays it would kick his game.

export const LOGON_ID = 0x63326366 // "c2cf": any fixed id but the desktop client's (its private IP)
export const LOGIN_TIMEOUT_MS = 180_000
export const GC_TIMEOUT_MS = 60_000
export const STATE_WAIT_MS = 5_000
const CS2 = 730

/** One GC match as matchfetch.py needs it: the demo URL sits in the last round's `map`. */
export function matchRow(m) {
  const last = (m.roundstatsall ?? []).at(-1) ?? {}
  return {
    matchid: String(m.matchid ?? ''),
    reservation: String(last.reservationid ?? ''),
    url: typeof last.map === 'string' ? last.map : '',
    time: Number(m.matchtime ?? 0),
  }
}

/** Expired or revoked refresh token: the GUI asks for a new login. */
export function isExpired(err) {
  const r = err?.eresult
  const text = String(err?.message ?? err)
  return [5, 26, 84, 89].includes(r) || /AccessDenied|Revoked|Expired|InvalidPassword|not valid/i.test(text)
}

const say = (out, obj) => out.write(JSON.stringify(obj) + '\n')

/**
 * Log in once: a QR code he approves in the Steam app (one tap), or account + password with
 * the app's approval (or a Steam Guard code read from `lines`). Resolves with the exit code.
 * `session` is a steam-session LoginSession for the SteamClient platform.
 */
export async function login(session, req, out, lines) {
  session.loginTimeout = LOGIN_TIMEOUT_MS
  return new Promise((resolve) => {
    const done = (obj, code) => {
      say(out, obj)
      resolve(code)
    }
    session.on('remoteInteraction', () => say(out, { scanned: true }))
    session.on('authenticated', () => done({ token: session.refreshToken, account: session.accountName }, 0))
    session.on('timeout', () => done({ error: 'timeout' }, 1))
    session.on('error', (e) => done({ error: String(e?.message ?? e) }, 1))
    // Steam renews the QR challenge while it waits: show the new one.
    session.on('debug', (what, poll) => {
      if (what === 'poll response' && poll?.newChallengeUrl) say(out, { qr: poll.newChallengeUrl })
    })
    const start = req.qr
      ? session.startWithQR().then((r) => say(out, { qr: r.qrChallengeUrl }))
      : session.startWithCredentials({ accountName: req.account, password: req.password }).then(async (r) => {
          if (!r.actionRequired) return
          const acts = r.validActions ?? []
          const kinds = acts.map((a) => a.type)
          if (kinds.includes(4)) return say(out, { need: 'approve' }) // DeviceConfirmation: tap in the app
          // No app (kuhy, 2026-12-16): EmailCode (2) mails a code; DeviceCode (3) is the app's code.
          const mail = acts.find((a) => a.type === 2)
          if (!mail && kinds.includes(5)) return say(out, { need: 'link' }) // EmailConfirmation: a link in the mail
          const need = mail ? { need: 'code', email: mail.detail || true } : { need: 'code' }
          for (;;) {
            say(out, need)
            const code = await lines.next()
            try {
              return await session.submitSteamGuardCode(String(code.value ?? '').trim())
            } catch (e) {
              // A mistyped code: ask again (InvalidLoginAuthCode 65, TwoFactorCodeMismatch 88).
              if (code.done || ![65, 88].includes(e?.eresult)) throw e
              need.retry = true
            }
          }
        })
    start.catch((e) => done({ error: String(e?.message ?? e) }, 1))
  })
}

/**
 * His recent matches (or the one from a share code) from the GC. `user` is a steam-user
 * SteamUser, `makeGC(user)` a globaloffensive client for it. Resolves with the exit code.
 */
export async function matches(user, makeGC, req, out, timers = { gc: GC_TIMEOUT_MS, state: STATE_WAIT_MS }) {
  const gc = makeGC(user)
  return new Promise((resolve) => {
    let finished = false
    let asked = false
    let stateTimer = null
    const killer = setTimeout(() => end({ error: 'gc timeout' }, 1), timers.gc)
    function end(obj, code) {
      if (finished) return
      finished = true
      clearTimeout(killer)
      clearTimeout(stateTimer)
      say(out, obj)
      user.logOff()
      resolve(code)
    }
    const play = () => {
      if (asked) return
      asked = true
      user.gamesPlayed([CS2])
    }
    user.on('refreshToken', (t) => say(out, { token: t }))
    user.on('error', (e) => end({ error: String(e?.message ?? e), expired: isExpired(e) }, 1))
    user.on('playingState', (blocked, app) => {
      if (blocked) return end({ busy: app || true }, 0) // he plays somewhere: not now
      clearTimeout(stateTimer)
      play()
    })
    user.on('loggedOn', () => {
      stateTimer = setTimeout(play, timers.state) // no playingState from Steam: nobody plays
    })
    gc.on('connectedToGC', () => {
      if (req.share) gc.requestGame(req.share)
      else gc.requestRecentGames(user.steamID)
    })
    gc.on('matchList', (list) => end({ matches: (list ?? []).map(matchRow) }, 0))
    user.logOn({ refreshToken: req.token, logonID: LOGON_ID })
  })
}

/** Async iterator over the lines of a readable stream. */
export async function* readLines(stream) {
  let buf = ''
  for await (const chunk of stream) {
    buf += chunk
    let i
    while ((i = buf.indexOf('\n')) >= 0) {
      yield buf.slice(0, i)
      buf = buf.slice(i + 1)
    }
  }
  if (buf) yield buf
}

/** Entry: `cmd` from argv, the request as the first stdin line. */
export async function main(cmd, input, out, deps) {
  const lines = readLines(input)
  let req
  try {
    req = JSON.parse((await lines.next()).value ?? '')
  } catch {
    say(out, { error: 'bad request' })
    return 2
  }
  if (cmd === 'login') return login(deps.session(), req, out, lines)
  if (cmd === 'matches') return matches(deps.user(), deps.gc, req, out)
  say(out, { error: `unknown command ${cmd}` })
  return 2
}
