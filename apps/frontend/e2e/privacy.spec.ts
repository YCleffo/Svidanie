import { publishedMeeting } from './helpers/catalog'
import { createHmac, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Invitation } from '../shared/types/invitations'
import type { PaymentConfig, PaymentOrder } from '../shared/types/payments'

test('account deletion removes personal content but preserves payment history', async ({ browser, page, request, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  const login = process.env.E2E_ADMIN_LOGIN, password = process.env.E2E_ADMIN_PASSWORD
  test.skip(process.env.PAYMENT_MODE !== 'mock' || !['svidanie-ci', 'svidanie-identity-test'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token' || !login || !password, 'Isolated mock only')
  if (!baseURL || !token || !login || !password) throw new Error('Missing test settings')
  const target = new URL(baseURL)
  expect(['127.0.0.1', 'localhost']).toContain(target.hostname)
  if (process.env.IDENTITY_TEST_PROJECT === 'svidanie-identity-test') expect(target.port).not.toBe('8077')
  const actualConfig = await request.get('/api/payments/config')
  expect(actualConfig.ok()).toBeTruthy()
  expect((await actualConfig.json() as PaymentConfig).mode).toBe('mock')
  const headers = { Origin: baseURL }
  const other = await browser.newContext({ baseURL })
  const creator = await browser.newContext({ baseURL })
  try {
    expect((await request.delete('/api/identity/account', { headers, data: { confirm: 'DELETE' } })).status()).toBe(401)
    const telegramId = randomInt(1000000000, 2000000000)
    async function signIn(context: typeof creator) {
      const fields = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: telegramId, first_name: 'Privacy fixture', username: 'privacy_test' }), query_id: String(randomInt(1000000000, 2000000000)) })
      fields.sort()
      const message = [...fields].map(([key, value]) => key + '=' + value).join('\n')
      fields.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token!).digest()).update(message).digest('hex'))
      expect((await context.request.post('/api/identity/miniapp', { headers, data: { init_data: fields.toString() } })).status()).toBe(204)
    }
    await signIn(creator); await signIn(other)
    const owner = await (await creator.request.get('/api/identity/me')).json()
    expect((await other.request.get('/api/identity/me')).status()).toBe(200)
    expect((await creator.request.delete('/api/identity/account', { headers: { Origin: 'https://invalid.example' }, data: { confirm: 'DELETE' } })).status()).toBe(403)
    expect((await creator.request.get('/api/identity/me')).status()).toBe(200)
    const image = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
    const upload = await creator.request.post('/api/media/image', { headers: { ...headers, 'Content-Type': 'application/octet-stream' }, data: image })
    expect(upload.status()).toBe(201)
    const asset = await upload.json()
    const config = await (await request.get('/api/payments/config')).json() as PaymentConfig
    const created = await creator.request.post('/api/invitations', { headers, data: { ...await publishedMeeting(page.request), content: { recipient: 'Privacy', message: 'Private message', theme: 'rose' }, media_ids: [asset.id] } })
    expect(created.status()).toBe(201)
    const draft = await created.json() as Invitation
    const checkout = await creator.request.post('/api/payments/checkout', { headers, data: { invitation_id: draft.id, revision: draft.revision, tariff_revision: config.tariff.revision } })
    expect(checkout.status()).toBe(200)
    const order = await checkout.json() as PaymentOrder
    const remove = () => creator.request.delete('/api/identity/account', { headers, data: { confirm: 'DELETE' } })
    expect((await remove()).status()).toBe(409)
    expect((await creator.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })).status()).toBe(200)
    const published = ((await (await creator.request.get('/api/invitations')).json()) as Invitation[]).find(row => row.id === draft.id)!
    const path = '/api/public/invitations/' + published.token
    expect((await request.get(path + '/media/' + asset.id)).status()).toBe(200)
    expect((await creator.request.delete('/api/identity/account', { headers, data: { confirm: 'no' } })).status()).toBe(422)
    const account = await creator.newPage()
    await account.goto('/account')
    await account.getByRole('button', { name: 'Удалить аккаунт', exact: true }).click()
    await expect(account.getByRole('button', { name: 'Удалить навсегда' })).toBeDisabled()
    await account.getByLabel('Введите DELETE для подтверждения').fill('DELETE')
    await account.getByRole('button', { name: 'Удалить навсегда' }).click()
    await expect(account.getByText('Аккаунт удалён. Ссылки больше не работают.')).toBeVisible()
    expect((await other.request.get('/api/identity/me')).status()).toBe(401)
    expect((await request.get(path)).status()).toBe(404)
    expect((await request.get(path + '/media/' + asset.id)).status()).toBe(404)
    expect((await page.request.post('/api/auth/login', { headers, data: { login, password } })).status()).toBe(200)
    expect((await (await page.request.get('/api/admin/creators?creator_id=' + owner.id)).json()).total).toBe(0)
    expect((await (await page.request.get('/api/admin/payments?creator_id=' + owner.id)).json()).total).toBe(1)
    expect((await (await page.request.get('/api/admin/finance/events?order_id=' + order.id)).json()).total).toBe(1)
    await signIn(other)
    const fresh = await (await other.request.get('/api/identity/me')).json()
    expect(fresh.id).not.toBe(owner.id)
    expect(await (await other.request.get('/api/invitations')).json()).toEqual([])
    expect(await (await other.request.get('/api/media')).json()).toEqual([])
  } finally { await other.close(); await creator.close() }
})

test('private pages are not cached and security headers are set', async ({ request }) => {
  for (const path of ['/account', '/admin/login', '/invite/' + 'x'.repeat(43)]) {
    const response = await request.get(path)
    expect(response.headers()['cache-control']).toContain('no-store')
    expect(response.headers()['referrer-policy']).toBe('no-referrer')
    expect(response.headers()['x-content-type-options']).toBe('nosniff')
    expect(response.headers()['content-security-policy']).toContain("object-src 'none'")
  }
})
