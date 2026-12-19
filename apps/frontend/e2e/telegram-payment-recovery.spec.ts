import { expect, test, type Page } from '@playwright/test'
import type { PaymentOrder } from '../shared/types/payments'

const order: PaymentOrder = {
  id: '00000000-0000-4000-8000-000000000001', invitation_id: 'card-1',
  mode: 'telegram_stars', product: 'publication', status: 'pending', amount_minor: 50,
  label: 'Публикация', confirmation_url: 'https://t.me/$synthetic-invoice',
  extension_days: 0, edit_credits: 0, credits_used: 0, benefits_revoked: false,
  created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z',
}
type SdkState = { opens: number, callback?: (status: string) => void, activated?: () => void }
async function sdk(page: Page) {
  await page.addInitScript(() => {
    const state: SdkState = { opens: 0 }
    Object.assign(window, { r5Sdk: state, Telegram: { WebApp: {
      initData: 'synthetic-only', platform: 'android', version: '8.0',
      isVersionAtLeast: () => true, ready: () => {}, expand: () => {},
      viewportHeight: 844,
      onEvent: (event: string, callback: () => void) => { if (event === 'activated') state.activated = callback },
      offEvent: () => {},
      openInvoice: (_url: string, callback: (status: string) => void) => { state.opens++; state.callback = callback },
      BackButton: { show: () => {}, hide: () => {}, onClick: () => {}, offClick: () => {} },
    } } })
  })
  await page.route('**/api/identity/miniapp', route => route.fulfill({ status: 204 }))
  await page.route('**/api/identity/status', route => route.fulfill({ json: { telegram_enabled: true } }))
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: 'creator-1', display_name: 'Тест', username: null } }))
  await page.route('**/api/identity/notifications', route => route.fulfill({ json: { enabled: true } }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/config', route => route.fulfill({ json: { mode: 'disabled' } }))
  await page.route('**/api/payments/stars/config', route => route.fulfill({ json: { currency: 'XTR', available: true, refunds_available: false, tariffs: [{ product: 'publication', label: 'Публикация', amount_xtr: 50, enabled: true, revision: 1 }] } }))
}
async function finishInvoice(page: Page, status: string) {
  await page.evaluate(value => (window as unknown as { r5Sdk: SdkState }).r5Sdk.callback?.(value), status)
}
function card(published = false) {
  return { id: 'card-1', template_id: 'meeting', template_version: 1, revision: published ? 2 : 1,
    status: published ? 'published' : 'draft', token: published ? 'A'.repeat(43) : null,
    expires_at: published ? '2099-01-01T00:00:00Z' : null,
    snapshot: { category_id: 'meeting', category_label: 'Свидание', icon: 'heart', template: { title: 'Свидание' } },
    content: { recipient: 'Саша', message: '', theme: 'rose', mode: 'invitation' },
    attachments: [], pin_enabled: false, opens_at: null, opened_at: null, response: null,
    edit_credits: 0, pending_payment: !published,
  }
}
test('Stars callback does not publish; native invoice is locked until callback, resume reads server status', async ({ page }) => {
  await sdk(page)
  let settled = false
  let refreshes = 0
  await page.route('**/api/invitations', route => route.fulfill({ json: [card(settled)] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [{ ...order, status: settled ? 'succeeded' : 'pending' }] }))
  await page.route('**/api/payments/orders/*/refresh', route => { refreshes++; return route.fulfill({ json: order }) })
  await page.goto('/account')
  const pay = page.getByRole('button', { name: 'Оплатить Stars', exact: true })
  await pay.click()
  await expect(pay).toBeDisabled()
  await expect(page.getByText('Счёт открыт в Telegram. Дождитесь закрытия окна оплаты.')).toBeVisible()
  expect(await page.evaluate(() => (window as unknown as { r5Sdk: SdkState }).r5Sdk.opens)).toBe(1)
  await finishInvoice(page, 'cancelled')
  await expect(page.getByText(/Окно оплаты закрыто/)).toBeVisible()
  await expect(pay).toBeEnabled()
  await pay.click()
  await finishInvoice(page, 'paid')
  await expect(page.getByText(/Ожидаем подтверждение оплаты от сервера/)).toBeVisible()
  await expect(pay).toBeEnabled()
  await expect(page.getByText('Опубликовано', { exact: false })).toHaveCount(0)
  expect(refreshes).toBe(2)
  settled = true
  await page.evaluate(() => (window as unknown as { r5Sdk: SdkState }).r5Sdk.activated?.())
  await expect(page.getByText(/Опубликовано · Свидание/)).toBeVisible()
  await expect(pay).toHaveCount(0)
})

test('lost checkout response restores existing order without another checkout', async ({ page }) => {
  await sdk(page)
  let created = false
  let posts = 0
  await page.route('**/api/invitations', route => route.fulfill({ json: [{ ...card(), pending_payment: created }] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: created ? [order] : [] }))
  await page.route('**/api/payments/checkout', async route => { posts++; created = true; await route.abort('failed') })
  await page.goto('/account')
  await page.getByRole('button', { name: /Оплатить публикацию/ }).click()
  await page.getByRole('button', { name: 'Перейти к оплате', exact: true }).click()
  await expect(page.getByText(/Не удалось подтвердить создание заказа/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Оплатить Stars', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /Оплатить публикацию/ })).toHaveCount(0)
  expect(posts).toBe(1)
})

test('orders remain accessible if tariff service is unavailable', async ({ page }) => {
  await sdk(page)
  await page.route('**/api/invitations', route => route.fulfill({ json: [card()] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [order] }))
  await page.route('**/api/payments/stars/config', route => route.fulfill({ status: 503, json: {} }))
  await page.goto('/account')
  await expect(page.getByText(/Тарифы временно недоступны/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Проверить оплату', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /Оплатить публикацию/ })).toHaveCount(0)
})

test('Mini App with expired identity never falls back to browser challenge', async ({ page }) => {
  await sdk(page)
  await page.route('**/api/identity/me', route => route.fulfill({ status: 401, json: {} }))
  await page.goto('/account')
  await expect(page.getByRole('button', { name: 'Повторить загрузку' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Войти через Telegram', exact: true })).toHaveCount(0)
})

test('browser challenge remains recoverable after a failed poll', async ({ page }) => {
  let polls = 0
  await page.route('**/api/identity/status', route => route.fulfill({ json: { telegram_enabled: true } }))
  await page.route('**/api/identity/me', route => route.fulfill(polls >= 2 ? { json: { id: 'creator-1', display_name: 'Тест', username: null } } : { status: 401, json: {} }))
  await page.route('**/api/identity/notifications', route => route.fulfill({ json: { enabled: true } }))
  await page.route('**/api/identity/challenge', route => route.fulfill({ json: { url: 'https://t.me/synthetic_bot?start=test' } }))
  await page.route('**/api/identity/poll', route => { polls++; return polls === 1 ? route.abort('failed') : route.fulfill({ json: { status: 'authenticated' } }) })
  await page.route('**/api/invitations', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [] }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.goto('/account')
  await page.getByRole('button', { name: 'Войти через Telegram', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Открыть бота' })).toBeVisible()
  await page.getByRole('button', { name: 'Проверить вход', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: /Не удалось проверить вход/ })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Открыть бота' })).toBeVisible()
  await page.getByRole('button', { name: 'Проверить вход', exact: true }).click()
  await expect(page.getByText('Здравствуйте, Тест!')).toBeVisible()
})

test('missing invoice callback unlocks controls after timeout without creating an order', async ({ page }) => {
  await sdk(page)
  await page.clock.install()
  let posts = 0
  await page.route('**/api/invitations', route => route.fulfill({ json: [card()] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [order] }))
  await page.route('**/api/payments/checkout', route => { posts++; return route.fulfill({ json: order }) })
  await page.goto('/account')
  const pay = page.getByRole('button', { name: 'Оплатить Stars', exact: true })
  await pay.click()
  await expect(pay).toBeDisabled()
  await page.clock.fastForward(91000)
  await expect(page.getByText(/Telegram не вернул статус счёта/)).toBeVisible()
  await page.clock.fastForward(2000)
  await expect(pay).toBeEnabled()
  await finishInvoice(page, 'paid')
  await expect(page.getByText(/Telegram не вернул статус счёта/)).toBeVisible()
  expect(posts).toBe(0)
})

test('browser login returns from Telegram after a full page reload', async ({ page, context }) => {
  let confirmed = false
  let polls = 0
  await context.route('https://t.me/**', route => route.fulfill({ body: 'Telegram fixture' }))
  await page.route('**/api/identity/status', route => route.fulfill({ json: { telegram_enabled: true } }))
  await page.route('**/api/identity/me', route => route.fulfill(confirmed && polls ? { json: { id: 'creator-1', display_name: 'Тест', username: null } } : { status: 401, json: {} }))
  await page.route('**/api/identity/notifications', route => route.fulfill({ json: { enabled: true } }))
  await page.route('**/api/identity/challenge', route => route.fulfill({ json: { url: 'https://t.me/synthetic_bot?start=test', expires_in: 300 } }))
  await page.route('**/api/identity/poll', route => { if (confirmed) polls++; return route.fulfill({ json: { status: confirmed ? 'authenticated' : 'pending' } }) })
  await page.route('**/api/invitations', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [] }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.goto('/account')
  const opened = context.waitForEvent('page')
  await page.getByRole('button', { name: 'Войти через Telegram', exact: true }).click()
  const popup = await opened
  await popup.waitForURL('https://t.me/synthetic_bot?start=test')
  await expect(page.getByRole('link', { name: 'Открыть бота' })).toBeVisible()
  await popup.close()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Проверить вход', exact: true })).toBeVisible()
  confirmed = true
  await page.goto('/account?telegram=return')
  await expect(page.getByText('Здравствуйте, Тест!')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Выйти из аккаунта' })).toBeVisible()
  expect(polls).toBeGreaterThan(0)
  await expect.poll(() => page.evaluate(() => localStorage.getItem('loventra:telegram-login-until'))).toBeNull()
})
