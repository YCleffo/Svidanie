import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'

test('Telegram SDK launch authenticates globally, navigates and survives reload', async ({ page, browser, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  test.skip(!['svidanie-identity-test', 'svidanie-ci'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token', 'Requires isolated synthetic identity')
  if (!baseURL || !token) throw new Error('Missing isolated identity settings')
  const params = new URLSearchParams({
    auth_date: String(Math.floor(Date.now() / 1000)),
    query_id: 'miniapp-' + Date.now(),
    user: JSON.stringify({ id: 784523412, first_name: 'Mini App Test' }),
    start_param: 'create',
  })
  params.sort()
  const data = Array.from(params.entries()).map(([key, value]) => key + '=' + value).join('\n')
  params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token).digest()).update(data).digest('hex'))
  const raw = params.toString()
  await page.addInitScript(initData => {
    const root = window as unknown as { Telegram: object; telegramTest: { ready: number; fullscreen: number; back?: () => void } }
    root.telegramTest = { ready: 0, fullscreen: 0 }
    root.Telegram = { WebApp: {
      initData, initDataUnsafe: { start_param: 'create' }, platform: 'android',
      isVersionAtLeast: () => true, viewportHeight: 650,
      safeAreaInset: { top: 20, bottom: 10, left: 0, right: 0 },
      contentSafeAreaInset: { top: 30, bottom: 0, left: 0, right: 0 },
      ready: () => root.telegramTest.ready++, expand: () => {},
      requestFullscreen: () => root.telegramTest.fullscreen++,
      onEvent: () => {}, offEvent: () => {},
      BackButton: { show: () => {}, hide: () => {}, onClick: (fn: () => void) => { root.telegramTest.back = fn }, offClick: () => {} },
    } }
  }, raw)
  await page.goto('/')
  await expect(page).toHaveURL(/\/constructor$/)
  await expect(page.locator('html')).toHaveAttribute('data-telegram', 'true')
  await expect.poll(() => page.locator('html').evaluate(el => (el as HTMLElement).style.getPropertyValue('--loventra-tg-top'))).toBe('50px')
  expect((await page.request.get('/api/identity/me')).status()).toBe(200)
  await page.goto('/account')
  await expect(page.getByText('Здравствуйте, Mini App Test!')).toBeVisible()
  await page.reload()
  await expect(page.getByText('Здравствуйте, Mini App Test!')).toBeVisible()
  const context = await browser.newContext({ baseURL })
  try {
    expect((await context.request.post('/api/identity/miniapp', { headers: { Origin: baseURL }, data: { init_data: raw } })).status()).toBe(409)
    expect((await context.request.get('/api/identity/me')).status()).toBe(401)
  } finally { await context.close() }
  await page.getByRole('button', { name: 'Отключить уведомления' }).click()
  await expect(page.getByRole('button', { name: 'Включить уведомления' })).toBeVisible()
})
