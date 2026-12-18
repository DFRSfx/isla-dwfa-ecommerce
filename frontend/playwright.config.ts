import { defineConfig, devices } from '@playwright/test'

/**
 * Testes E2E contra a stack de produção local (compose.prod.yaml).
 * Por omissão aponta para http://localhost (Nginx a servir SPA + API na mesma origem).
 * Pode ser sobreposto com BASE_URL=http://localhost:8080 npm run test:e2e
 */
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  timeout: 60_000,
  expect: {
    timeout: 15_000,
  },
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
})
