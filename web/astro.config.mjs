import { defineConfig } from 'astro/config'

// Static pages, one directory per section (dist/drills/index.html), served by
// coach.gui, which adds the per-launch token to every page. In dev, /api is
// proxied to that server (CS2C_PORT, default 8765) posing as its own origin
// so its Host and Origin checks pass.
const apiOrigin = `http://127.0.0.1:${process.env.CS2C_PORT ?? '8765'}`

export default defineConfig({
  output: 'static',
  build: { format: 'directory', assets: 'assets' },
  trailingSlash: 'ignore',
  devToolbar: { enabled: false },
  vite: {
    server: { proxy: { '/api': { target: apiOrigin, changeOrigin: true, headers: { Origin: apiOrigin } } } },
  },
})
