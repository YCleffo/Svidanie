import { defineConfig } from '@playwright/test'

const baseURL = process.env.E2E_BASE_URL || 'http://127.0.0.1:8077'
export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: {
    baseURL,
    channel: process.env.E2E_USE_SYSTEM_CHROME === '1' ? 'chrome' : undefined,
    trace: 'retain-on-failure',
    // Ordinary UI regressions start with necessary-only settings. Dedicated cookie tests clear them.
    storageState: { cookies: [{ name: 'loventra_cookie_choice_v1', value: 'essential', domain: new URL(baseURL).hostname, path: '/', expires: -1, httpOnly: false, secure: new URL(baseURL).protocol === 'https:', sameSite: 'Lax' }], origins: [] },
  },
})
