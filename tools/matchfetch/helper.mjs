// Entry for coach/matchfetch.py: node tools/matchfetch/helper.mjs login|matches (request on stdin).
// The logic and its tests are in lib.mjs; this file only wires the real libraries in.
import GlobalOffensive from 'globaloffensive'
import { EAuthTokenPlatformType, LoginSession } from 'steam-session'
import SteamUser from 'steam-user'
import { main } from './lib.mjs'

process.stdin.setEncoding('utf8')
const deps = {
  // SteamClient tokens are the ones steam-user can log on with.
  session: () => new LoginSession(EAuthTokenPlatformType.SteamClient),
  // No files of its own, no reconnects; renewed tokens come back as {"token"} lines.
  user: () => new SteamUser({ dataDirectory: null, autoRelogin: false, renewRefreshTokens: true }),
  gc: (user) => new GlobalOffensive(user),
}
process.exit(await main(process.argv[2], process.stdin, process.stdout, deps))
