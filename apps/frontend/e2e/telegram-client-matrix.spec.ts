import { expect, test } from '@playwright/test'

for (const variant of [
  { platform: 'android', version: '8.0', width: 390, height: 844, fullscreen: 1 },
  { platform: 'ios', version: '8.0', width: 393, height: 852, fullscreen: 1 },
  { platform: 'tdesktop', version: '8.0', width: 1024, height: 768, fullscreen: 0 },
  { platform: 'weba', version: '7.0', width: 800, height: 700, fullscreen: 0 },
]) {
  test('SDK compatibility: ' + variant.platform, async ({ page }) => {
    await page.setViewportSize({ width: variant.width, height: variant.height })
    await page.route('**/api/identity/miniapp', route => route.fulfill({ status: 204 }))
    await page.addInitScript(profile => {
      const state = { ready: 0, fullscreen: 0, expanded: 0 }
      Object.assign(window, { telegramTestState: state, Telegram: { WebApp: {
        initData: 'synthetic-sdk-fixture', initDataUnsafe: { start_param: 'create' },
        platform: profile.platform, version: profile.version,
        isVersionAtLeast: (v: string) => Number(profile.version) >= Number(v),
        ready: () => state.ready++, expand: () => state.expanded++,
        requestFullscreen: () => state.fullscreen++,
        viewportHeight: profile.height, safeAreaInset: { top: 20, bottom: 10, left: 0, right: 0 },
        contentSafeAreaInset: { top: 30, bottom: 0, left: 0, right: 0 },
        onEvent: () => {}, offEvent: () => {},
        BackButton: { show: () => {}, hide: () => {}, onClick: () => {}, offClick: () => {} },
      } } })
    }, variant)
    await page.goto('/')
    await expect(page).toHaveURL(/\/constructor$/)
    await expect(page.locator('html')).toHaveAttribute('data-telegram', 'true')
    await expect.poll(() => page.evaluate(() => (window as unknown as { telegramTestState: { fullscreen: number } }).telegramTestState.fullscreen)).toBe(variant.fullscreen)
    await expect.poll(() => page.locator('html').evaluate(el => (el as HTMLElement).style.getPropertyValue('--lovrenta-tg-top'))).toBe('50px')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(variant.width)
  })
}

test('SDK failure keeps Mini App in authentication error instead of browser login', async ({ page }) => {
  await page.route('https://telegram.org/js/telegram-web-app.js', route => route.abort())
  await page.route('**/api/identity/status', route => route.fulfill({ json: { telegram_enabled: true } }))
  await page.goto('/account#tgWebAppData=synthetic')
  await expect(page.getByRole('button', { name: 'Повторить загрузку' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Войти через Telegram', exact: true })).toHaveCount(0)
})
