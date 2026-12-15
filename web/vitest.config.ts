import { defineConfig } from 'vitest/config'

// Unit tests run in happy-dom; fetch is always stubbed, nothing reaches the
// coach server. `pnpm test` fails unless every line and statement is covered.
export default defineConfig({
  test: {
    environment: 'happy-dom',
    include: ['src/**/*.test.ts'],
    restoreMocks: true,
    unstubGlobals: true,
    coverage: {
      provider: 'v8',
      include: ['src/**/*.ts'],
      // types.ts holds interfaces only: no runtime code to cover.
      exclude: ['src/**/*.test.ts', 'src/**/*.d.ts', 'src/test/**', 'src/lib/types.ts'],
      reporter: ['text', 'html'],
      reportsDirectory: 'coverage',
      thresholds: { lines: 100, statements: 100 },
    },
  },
})
