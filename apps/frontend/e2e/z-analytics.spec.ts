import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { AdminAnalytics, AdminPage, CreatorSummary } from '../shared/types/admin'
import type { Invitation, AdminInvitation } from '../shared/types/invitations'
import type { AdminOrder, PaymentConfig, PaymentOrder } from '../shared/types/payments'

test('analytics separates mock revenue, filters records and revokes creator sessions', async ({ page, browser, request, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  const login = process.env.E2E_ADMIN_LOGIN, password = process.env.E2E_ADMIN_PASSWORD
  test.skip(process.env.PAYMENT_MODE !== 'mock' || !['svidanie-identity-test', 'svidanie-ci'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token' || !login || !password, 'Isolated mock only')
  if (!baseURL || !token || !login || !password) throw new Error('Missing isolated settings')
  const headers = { Origin: baseURL }
  const creator = await browser.newContext({ baseURL })
  try {
    expect((await request.get('/api/admin/analytics')).status()).toBe(401)
    expect((await request.get('/api/admin/creators')).status()).toBe(401)
    expect((await page.request.post('/api/auth/login', { headers, data: { login, password } })).status()).toBe(200)
    const analytics = async () => { const result = await page.request.get('/api/admin/analytics?days=7'); expect(result.status()).toBe(200); return await result.json() as AdminAnalytics }
    const before = await analytics()
    const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: Date.now(), first_name: 'Analytics test' }) })
    params.sort()
    const msg = [...params.entries()].map(([key, value]) => key + '=' + value).join('\n')
    params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token).digest()).update(msg).digest('hex'))
    expect((await creator.request.post('/api/identity/miniapp', { headers, data: { init_data: params.toString() } })).status()).toBe(204)
    const id = (await (await creator.request.get('/api/identity/me')).json()).id as string
    const config = await (await request.get('/api/payments/config')).json() as PaymentConfig
    const created = await creator.request.post('/api/invitations', { headers, data: { template_id: 'meeting', template_version: 1, content: { recipient: 'Analytics', message: 'Test', theme: 'rose' }, media_ids: [] } })
    expect(created.status()).toBe(201)
    const draft = await created.json() as Invitation
    const checkout = await creator.request.post('/api/payments/checkout', { headers, data: { invitation_id: draft.id, revision: draft.revision, tariff_revision: config.tariff.revision } })
    expect(checkout.status()).toBe(200)
    const order = await checkout.json() as PaymentOrder
    expect((await creator.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })).status()).toBe(200)
    const published = ((await (await creator.request.get('/api/invitations')).json()) as Invitation[]).find(row => row.id === draft.id)!
    const path = '/api/public/invitations/' + published.token
    expect((await request.post(path + '/reply', { headers, data: { decision: 'accepted', answers: { date: '2030-12-01', time: '18:30', place: 'Park' } } })).status()).toBe(204)
    const after = await analytics()
    expect(after.live_minor).toBe(before.live_minor)
    expect(after.test_minor - before.test_minor).toBe(order.amount_minor)
    expect(after.test_paid - before.test_paid).toBe(1)
    expect(after.daily).toHaveLength(7)
    expect(after.daily.reduce((sum, day) => sum + day.test_minor, 0)).toBe(after.test_minor)
    for (const key of ['created', 'published', 'opened', 'accepted'] as const) expect(after.funnel[key] - before.funnel[key]).toBe(1)
    const list = await (await page.request.get('/api/admin/creators?creator_id=' + id)).json() as AdminPage<CreatorSummary>
    expect(list.total).toBe(1)
    expect(list.items[0]).toMatchObject({ id, invitations: 1, orders: 1, active_sessions: 1 })
    expect(list.items[0]).not.toHaveProperty('telegram_id')
    const invites = await (await page.request.get('/api/admin/invitations?status=published&creator_id=' + id)).json() as AdminPage<AdminInvitation>
    expect(invites.total).toBe(1)
    expect(invites.items[0]).not.toHaveProperty('content')
    const orders = await (await page.request.get('/api/admin/payments?payment_mode=mock&status=succeeded&creator_id=' + id)).json() as AdminPage<AdminOrder>
    expect(orders.total).toBe(1)
    expect(orders.items[0]?.id).toBe(order.id)
    expect((await page.request.get('/api/admin/analytics?days=999')).status()).toBe(422)
    await page.goto('/admin')
    await expect(page.getByRole('heading', { name: 'Аналитика продукта' })).toBeVisible()
    await page.getByLabel('Период').selectOption('7')
    await expect(page.getByRole('button', { name: 'Скачать CSV' })).toBeEnabled()
    await page.getByRole('link', { name: 'Пользователи' }).click()
    await page.getByLabel('UUID пользователя').fill(id)
    await page.getByRole('button', { name: 'Найти' }).click()
    const row = page.locator('.admin-record').filter({ hasText: id })
    await row.getByRole('button', { name: 'Завершить сессии' }).click()
    await page.getByRole('button', { name: 'Подтвердить' }).click()
    await expect(page.getByText('Сессии завершены.')).toBeVisible()
    expect((await creator.request.get('/api/identity/me')).status()).toBe(401)
    expect((await request.get(path)).status()).toBe(200)
    const finance = '/api/admin/finance/orders/' + order.id
    expect((await request.get('/api/admin/finance/events')).status()).toBe(401)
    expect((await request.post(finance + '/refund', { headers, data: { confirm: true } })).status()).toBe(401)
    expect((await page.request.post(finance + '/refund', { headers, data: { confirm: false } })).status()).toBe(422)
    expect((await page.request.post(finance + '/refund', { headers: { Origin: 'https://example.invalid' }, data: { confirm: true } })).status()).toBe(403)
    await page.goto('/admin/payments')
    await expect(page.getByRole('heading', { name: 'Финансовый журнал' })).toBeVisible()
    const orderRow = page.locator('.admin-record').filter({ hasText: order.id }).filter({ has: page.getByRole('button', { name: 'Тестовый возврат' }) })
    await orderRow.getByRole('button', { name: 'Тестовый возврат' }).click()
    await page.getByRole('button', { name: 'Подтвердить тестовый возврат' }).click()
    await expect(page.getByText('Тестовый возврат зарегистрирован.')).toBeVisible()
    const duplicates = await Promise.all(Array.from({ length: 3 }, () => page.request.post(finance + '/refund', { headers, data: { confirm: true } })))
    for (const response of duplicates) {
      expect(response.status()).toBe(200)
      expect((await response.json()).refunded_minor).toBe(order.amount_minor)
    }
    const journal = await (await page.request.get('/api/admin/finance/events?order_id=' + order.id)).json()
    expect(journal.total).toBe(2)
    expect(journal.items.filter((item: { kind: string }) => item.kind === 'refund')).toHaveLength(1)
    expect((await (await page.request.post(finance + '/reconcile', { headers })).json()).refunded_minor).toBe(order.amount_minor)
    const final = await analytics()
    expect(final.live_minor).toBe(before.live_minor)
    expect(final.live_refunded_minor).toBe(before.live_refunded_minor)
    expect(final.test_minor).toBe(after.test_minor)
    expect(final.test_refunded_minor - after.test_refunded_minor).toBe(order.amount_minor)
    expect((await request.get(path)).status()).toBe(404)
  } finally { await creator.close() }
})
