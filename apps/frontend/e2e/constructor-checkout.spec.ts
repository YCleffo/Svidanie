import { finishConstructorReview } from './constructor-preview'
import { expect, test, type Page } from '@playwright/test'

const tariff = { label: 'Публикация', amount_minor: 49900, old_amount_minor: 99900, enabled: true, revision: 1 }

type CheckoutFixture = {
  page: Page
  state: { confirmed: boolean, session: boolean, created: Record<string, unknown> | null, checkout_body: Record<string, unknown> | null }
  requests: { invitations: number, checkout: number }
}

async function mockCheckout(page: Page): Promise<CheckoutFixture> {
  const state: CheckoutFixture['state'] = { confirmed: false, session: false, created: null, checkout_body: null }
  const requests = { invitations: 0, checkout: 0 }
  const creator = { id: 'creator-1', display_name: 'Тест', username: null }
  await page.route('**/api/identity/me', route => route.fulfill(state.session ? { json: creator } : { status: 401, json: {} }))
  await page.route('**/api/identity/status', route => route.fulfill({ json: { telegram_enabled: true } }))
  await page.route('**/api/identity/challenge', route => route.fulfill({ json: { url: 'https://t.me/synthetic_bot?start=login_fixture', expires_in: 300 } }))
  await page.route('**/api/identity/poll', route => {
    if (state.confirmed) {
      state.session = true
      return route.fulfill({ json: { status: 'authenticated' } })
    }
    return route.fulfill({ json: { status: 'pending' } })
  })
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/config', route => route.fulfill({ json: { mode: 'yookassa_live', available: true, tariff, premium: null, premium_available: false, addons: [], validity_days: 30 } }))
  await page.route('**/api/invitations', route => {
    if (route.request().method() === 'POST') {
      requests.invitations++
      state.created = route.request().postDataJSON() as Record<string, unknown>
      return route.fulfill({
        status: 201,
        json: {
          id: 'inv-1', template_id: 'meeting', template_version: 1, revision: 1, status: 'draft', token: null,
          snapshot: { category_id: 'meeting', category_label: 'Свидание', icon: 'heart', template: { title: 'Свидание' } },
          content: state.created.content, attachments: [], pin_enabled: false, opens_at: null, opened_at: null,
          response: null, expires_at: null, edit_credits: 0, pending_payment: true,
          created_at: '2026-01-01T00:00:00Z',
        },
      })
    }
    return route.fulfill({ json: [] })
  })
  await page.route('**/api/payments/checkout', route => {
    requests.checkout++
    state.checkout_body = route.request().postDataJSON() as Record<string, unknown>
    return route.fulfill({
      json: {
        id: 'order-1', invitation_id: 'inv-1', product: 'publication', mode: 'yookassa_live', status: 'pending',
        amount_minor: 49900, label: 'Публикация', confirmation_url: 'https://pay.example/confirm/1',
        extension_days: 0, edit_credits: 0, credits_used: 0, benefits_revoked: false,
        created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z',
      },
    })
  })
  await page.route('https://pay.example/**', route => route.fulfill({ body: 'Payment provider fixture' }))
  return { page, state, requests }
}

test('constructor fills the viewport and sign-in saves the draft straight into payment', async ({ page, context }) => {
  test.skip(!process.env.TELEGRAM_BOT_TOKEN, 'Requires the isolated site fixture')
  await page.setViewportSize({ width: 1440, height: 900 })
  await context.route('https://t.me/**', route => route.fulfill({ body: 'Telegram fixture' }))
  const fixture = await mockCheckout(page)
  await page.goto('/constructor?category=meeting')
  await expect(page.locator('.constructor-grid')).toHaveAttribute('aria-busy', 'false')
  const shell = await page.locator('.constructor-shell').boundingBox()
  // The constructor shell spans the full layout width, capped at the 1190px design width.
  expect(shell!.width).toBeCloseTo(1190, 0)
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByLabel('Послание', { exact: true }).fill('Послание для оплаты')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await finishConstructorReview(page)
  await page.getByRole('button', { name: 'Далее к оформлению' }).click()
  const dialog = page.getByRole('dialog', { name: 'Войти через Telegram' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('Start')
  const signIn = dialog.getByRole('button', { name: 'Войти через Telegram' })
  await expect(signIn).toBeEnabled()
  const opened = context.waitForEvent('page')
  await signIn.click()
  const popup = await opened
  await popup.waitForURL('https://t.me/synthetic_bot?start=login_fixture')
  await popup.close()
  await expect(dialog.getByRole('link', { name: 'Открыть бота' })).toHaveAttribute('href', 'https://t.me/synthetic_bot?start=login_fixture')
  await expect(dialog.getByText('Ожидаем подтверждения в Telegram…')).toBeVisible()
  fixture.state.confirmed = true
  await dialog.getByRole('button', { name: 'Проверить вход', exact: true }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByText('Авторизация прошла успешно.')).toBeVisible()
  await expect(page.getByText('Открытка сохранена.', { exact: true })).toBeVisible()
  expect(fixture.requests.invitations).toBe(1)
  expect((fixture.state.created?.content as { recipient: string, message: string }).recipient).toBe('Саша')
  expect((fixture.state.created?.content as { recipient: string, message: string }).message).toBe('Послание для оплаты')
  const pay = page.getByRole('button', { name: 'Перейти к оплате', exact: true })
  await expect(pay).toBeEnabled()
  await expect(page.locator('.checkout-summary')).toContainText('499')
  await expect(page.locator('.checkout-summary')).toContainText('999')
  await expect(pay).not.toContainText('₽')
  await page.getByLabel('Email для чека').fill('payer@example.com')
  await pay.click()
  await page.waitForURL('https://pay.example/confirm/1')
  expect(fixture.requests.checkout).toBe(1)
  expect((fixture.state.checkout_body as { customer_contact?: string }).customer_contact).toBe('payer@example.com')
})

test('Telegram return link restores the guest draft and opens payment', async ({ page, context }) => {
  test.skip(!process.env.TELEGRAM_BOT_TOKEN, 'Requires the isolated site fixture')
  await context.route('https://t.me/**', route => route.fulfill({ body: 'Telegram fixture' }))
  const first = await mockCheckout(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Возврат')
  await page.getByLabel('Послание', { exact: true }).fill('Черновик из другой вкладки')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await finishConstructorReview(page)
  await page.getByRole('button', { name: 'Далее к оформлению' }).click()
  const dialog = page.getByRole('dialog', { name: 'Войти через Telegram' })
  const signIn = dialog.getByRole('button', { name: 'Войти через Telegram' })
  await expect(signIn).toBeEnabled()
  const opened = context.waitForEvent('page')
  await signIn.click()
  const popup = await opened
  await popup.waitForURL('https://t.me/synthetic_bot?start=login_fixture')
  await popup.close()
  await expect.poll(() => page.evaluate(() => localStorage.getItem('loventra:constructor-guest-claim:v1'))).not.toBeNull()
  await page.close()

  const returning = await context.newPage()
  const second = await mockCheckout(returning)
  second.state.confirmed = true
  await returning.goto('/constructor?telegram=return&checkout=1')
  const returningDialog = returning.getByRole('dialog', { name: 'Войти через Telegram' })
  await expect(returningDialog).toBeHidden()
  await expect(returning.getByText('Авторизация прошла успешно.')).toBeVisible()
  await expect(returning.getByText('Открытка сохранена.', { exact: true })).toBeVisible()
  expect(second.state.created).not.toBeNull()
  expect((second.state.created?.content as { recipient: string, message: string }).recipient).toBe('Возврат')
  expect((second.state.created?.content as { recipient: string, message: string }).message).toBe('Черновик из другой вкладки')
  await expect(returning.getByRole('button', { name: 'Перейти к оплате', exact: true })).toBeEnabled()
  expect(first.state.created).toBeNull()
})
