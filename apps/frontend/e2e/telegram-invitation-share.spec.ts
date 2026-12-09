import { expect, test, type Page } from '@playwright/test'

const shareEndpoint = '**/api/invitations/card-1/telegram-share?*'
type ShareOutcome = 'sent' | 'USER_DECLINED' | 'MESSAGE_SEND_FAILED' | 'MESSAGE_EXPIRED'
type ShareCallback = (sent: boolean) => void
type ShareSdk = {
  ids: string[]
  listeners: () => number
  finish: (outcome: ShareOutcome) => void
}
declare global {
  interface Window { invitationShareSdk: ShareSdk }
}

async function mockAccount(page: Page) {
  const responses = {
    '/api/identity/status': { telegram_enabled: true },
    '/api/identity/me': { id: 'creator-1', display_name: 'Тест', username: null },
    '/api/identity/notifications': { enabled: true },
    '/api/community/me': { review: null, eligible: false, partner: null, has_referral: false },
    '/api/invitations': [{
      id: 'card-1', template_id: 'meeting', template_version: 1, revision: 2, status: 'published', token: 'A'.repeat(43),
      snapshot: { category_id: 'meeting', category_label: 'Свидание', icon: 'heart', template: { title: 'Свидание' } },
      content: { recipient: 'Саша', message: '', theme: 'rose', mode: 'invitation' },
      attachments: [], pin_enabled: false, opens_at: null, expires_at: null, response: null, pending_payment: false,
    }],
    '/api/media': [],
    '/api/payments/orders': [],
    '/api/payments/config': { mode: 'mock', tariff: { amount_minor: 50, revision: 1, enabled: false }, addons: [], available: false, validity_days: 30 },
  }
  for (const [path, json] of Object.entries(responses)) {
    await page.route('**' + path, route => route.fulfill({ json }))
  }
}

async function mockShareSdk(page: Page) {
  await page.route('**/api/identity/miniapp', route => route.fulfill({ status: 204 }))
  await page.addInitScript(() => {
    const failures = new Set<(event: { error: string }) => void>()
    let callback: ShareCallback | undefined
    const state: ShareSdk = {
      ids: [],
      listeners: () => failures.size,
      finish(outcome) {
        const respond = callback
        if (!respond) throw new Error('No pending share callback')
        callback = undefined
        // Telegram calls the callback before emitting the failure reason.
        respond(outcome === 'sent')
        if (outcome !== 'sent') for (const handler of failures) handler({ error: outcome })
      },
    }
    Object.assign(window, { invitationShareSdk: state, Telegram: { WebApp: {
      initData: 'synthetic-sdk-fixture', version: '8.0', platform: 'android',
      isVersionAtLeast: () => true, ready: () => {}, expand: () => {},
      onEvent(event: string, handler: (event: { error: string }) => void) { if (event === 'shareMessageFailed') failures.add(handler) },
      offEvent(event: string, handler: (event: { error: string }) => void) { if (event === 'shareMessageFailed') failures.delete(handler) },
      shareMessage(id: string, done: ShareCallback) {
        if (callback) throw new Error('Share message already open')
        state.ids.push(id)
        callback = done
      },
    } } })
  })
}

const receivedIds = (page: Page) => page.evaluate(() => window.invitationShareSdk.ids)
const failureListeners = (page: Page) => page.evaluate(() => window.invitationShareSdk.listeners())
const finish = (page: Page, outcome: ShareOutcome) => page.evaluate(value => window.invitationShareSdk.finish(value), outcome)

test('Telegram invitation keeps the draft on cancellation and reports only confirmed results', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await mockAccount(page)
  await mockShareSdk(page)
  const requests: unknown[] = []
  await page.route(shareEndpoint, route => {
    expect(new URL(route.request().url()).searchParams.get('format')).toBe('link')
    requests.push(route.request().postDataJSON())
    return route.fulfill({ json: { id: 'prepared-' + requests.length } })
  })
  await page.goto('/account')
  await page.getByRole('button', { name: 'Поделиться приглашением', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Поделиться приглашением' })
  const message = dialog.getByRole('textbox', { name: 'Текст сообщения' })
  const send = dialog.getByRole('button', { name: 'Отправить в Telegram', exact: true })
  const alert = dialog.getByRole('alert')
  const text = 'Моё личное приглашение'
  await message.fill(text)

  for (const [index, outcome] of (['USER_DECLINED', 'MESSAGE_SEND_FAILED', 'MESSAGE_EXPIRED', 'sent'] as const).entries()) {
    await send.click()
    await expect.poll(() => receivedIds(page)).toHaveLength(index + 1)
    await expect(send).toBeDisabled()
    await expect(dialog.locator('.ui-notice')).toHaveCount(0)
    await send.dispatchEvent('click')
    expect(requests).toHaveLength(index + 1)
    await finish(page, outcome)
    await expect(send).toBeEnabled()
    await expect(message).toHaveValue(text)
    expect(await failureListeners(page)).toBe(0)
    if (outcome === 'USER_DECLINED') await expect(dialog.locator('.ui-notice')).toHaveCount(0)
    if (outcome === 'MESSAGE_SEND_FAILED') await expect(alert).toContainText('Telegram не смог отправить сообщение')
    if (outcome === 'MESSAGE_EXPIRED') await expect(alert).toContainText('Срок действия подготовленного сообщения истёк')
    if (outcome === 'sent') await expect(dialog.getByRole('status')).toHaveText('Приглашение отправлено в Telegram.')
  }
  expect(requests).toEqual(Array.from({ length: 4 }, () => ({ text })))
})

test('Telegram QR errors stay in the QR dialog and the PNG remains available', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 780 })
  await mockAccount(page)
  await mockShareSdk(page)
  let preparations = 0
  await page.route(shareEndpoint, route => {
    expect(new URL(route.request().url()).searchParams.get('format')).toBe('qr')
    preparations++
    return preparations === 1 ? route.fulfill({ status: 503, json: {} }) : route.fulfill({ json: { id: 'qr-' + preparations } })
  })
  await page.goto('/account')
  await page.getByRole('button', { name: 'QR-код открытки', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Отправить QR-код' })
  const send = dialog.getByRole('button', { name: 'Отправить QR в Telegram' })
  const alert = dialog.getByRole('alert')
  await send.focus()
  await send.press('Enter')
  await expect(alert).toContainText('Не удалось подготовить QR в Telegram')
  expect(await receivedIds(page)).toEqual([])
  await expect(dialog.getByRole('link', { name: 'Скачать PNG', exact: true })).toBeVisible()

  await send.click()
  await expect.poll(() => receivedIds(page)).toEqual(['qr-2'])
  await expect(send).toBeDisabled()
  await finish(page, 'USER_DECLINED')
  await expect(send).toBeEnabled()
  await expect(dialog.locator('.ui-notice')).toHaveCount(0)

  await send.click()
  await expect.poll(() => receivedIds(page)).toEqual(['qr-2', 'qr-3'])
  await finish(page, 'MESSAGE_SEND_FAILED')
  await expect(alert).toContainText('Скачайте PNG и отправьте его как фото')
  await expect(dialog.getByRole('link', { name: 'Скачать PNG', exact: true })).toBeVisible()
  await send.click()
  await expect.poll(() => receivedIds(page)).toEqual(['qr-2', 'qr-3', 'qr-4'])
  await finish(page, 'sent')
  await expect(dialog.getByRole('status')).toHaveText('QR-код отправлен в Telegram.')
})

test('Telegram without a result unlocks the button without claiming success', async ({ page }) => {
  await mockAccount(page)
  await mockShareSdk(page)
  await page.clock.install()
  await page.route(shareEndpoint, route => route.fulfill({ json: { id: 'pending' } }))
  await page.goto('/account')
  await page.getByRole('button', { name: 'Поделиться приглашением', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Поделиться приглашением' })
  const send = dialog.getByRole('button', { name: 'Отправить в Telegram', exact: true })
  await send.click()
  await expect.poll(() => receivedIds(page)).toEqual(['pending'])
  await page.clock.fastForward(120_001)
  await expect(send).toBeEnabled()
  await expect(dialog.getByRole('status')).toContainText('Telegram не подтвердил отправку')
  expect(await failureListeners(page)).toBe(0)
  await finish(page, 'sent')
  await expect(dialog.getByRole('status')).toContainText('Telegram не подтвердил отправку')
})

test('browser invitation still sends to the author chat rather than starting native share', async ({ page }) => {
  await mockAccount(page)
  await page.route('**/api/invitations/card-1/telegram-share/chat', route => {
    expect(route.request().method()).toBe('POST')
    expect(route.request().postDataJSON()).toEqual({ text: 'Ссылка для пересылки' })
    return route.fulfill({ json: { bot_url: 'https://t.me/synthetic_test_bot' } })
  })
  await page.goto('/account')
  await page.getByRole('button', { name: 'Поделиться приглашением', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Поделиться приглашением' })
  await dialog.getByRole('textbox', { name: 'Текст сообщения' }).fill('Ссылка для пересылки')
  await dialog.getByRole('button', { name: 'Получить в Telegram', exact: true }).click()
  await expect(dialog.getByRole('status')).toContainText('Сообщение отправлено в ваш чат с ботом')
  await expect(dialog.getByRole('link', { name: 'Открыть бота' })).toHaveAttribute('href', 'https://t.me/synthetic_test_bot')
})
