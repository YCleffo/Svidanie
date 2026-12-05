import { publishedMeeting } from './helpers/catalog'
import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Invitation } from '../shared/types/invitations'
import type { PaymentConfig, PaymentOrder } from '../shared/types/payments'

test('scheduled and PIN protected invitations enforce all public routes', async ({ page, browser, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  test.skip(process.env.PAYMENT_MODE !== 'mock' || !['svidanie-identity-test', 'svidanie-ci'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token', 'Isolated mock only')
  if (!baseURL || !token) throw new Error('Missing isolated settings')
  const headers = { Origin: baseURL }
  const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: 712345699, first_name: 'Access test' }) })
  params.sort()
  const message = Array.from(params.entries()).map(([key, value]) => key + '=' + value).join('\n')
  params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token).digest()).update(message).digest('hex'))
  expect((await page.request.post('/api/identity/miniapp', { headers, data: { init_data: params.toString() } })).status()).toBe(204)
  const config = await (await page.request.get('/api/payments/config')).json() as PaymentConfig
  const content = { recipient: 'Access test', message: 'Private message', theme: 'rose' }
  async function publish(opens_at: string | null) {
    const result = await page.request.post('/api/invitations', { headers, data: { ...await publishedMeeting(page.request), content, pin: '001234', opens_at } })
    expect(result.status()).toBe(201)
    const draft = await result.json() as Invitation
    expect(draft.pin_enabled).toBe(true)
    expect(draft).not.toHaveProperty('pin_hash')
    expect(draft).not.toHaveProperty('pin')
    const checkout = await page.request.post('/api/payments/checkout', { headers, data: { invitation_id: draft.id, revision: draft.revision, tariff_revision: config.tariff.revision } })
    expect(checkout.status()).toBe(200)
    const order = await checkout.json() as PaymentOrder
    expect((await page.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })).status()).toBe(200)
    const rows = await (await page.request.get('/api/invitations')).json() as Invitation[]
    const published = rows.find(row => row.id === draft.id)!
    expect(published.token).toBeTruthy()
    return published
  }
  const recipient = await browser.newContext({ baseURL })
  try {
    const future = await publish(new Date(Date.now() + 3600000).toISOString())
    const scheduled = '/api/public/invitations/' + future.token
    expect((await (await recipient.request.get(scheduled + '/access')).json()).state).toBe('scheduled')
    for (const route of ['', '/media/00000000-0000-4000-8000-000000000001']) expect((await recipient.request.get(scheduled + route)).status()).toBe(423)
    expect((await recipient.request.post(scheduled + '/unlock', { headers, data: { pin: '001234' } })).status()).toBe(423)
    expect((await recipient.request.post(scheduled + '/open', { headers })).status()).toBe(423)
    expect((await recipient.request.post(scheduled + '/reply', { headers, data: { decision: 'declined', answers: {} } })).status()).toBe(423)
    const current = await publish(new Date(Date.now() - 60000).toISOString())
    const path = '/api/public/invitations/' + current.token
    expect((await (await recipient.request.get(path + '/access')).json()).state).toBe('pin_required')
    for (const route of ['', '/media/00000000-0000-4000-8000-000000000001']) expect((await recipient.request.get(path + route)).status()).toBe(403)
    expect((await recipient.request.post(path + '/open', { headers })).status()).toBe(403)
    expect((await recipient.request.post(path + '/reply', { headers, data: { decision: 'declined', answers: {} } })).status()).toBe(403)
    const receiver = await recipient.newPage()
    await receiver.goto('/invite/' + current.token)
    await expect(receiver.getByRole('heading', { name: 'Открытка защищена' })).toBeVisible()
    await receiver.getByLabel('PIN-код', { exact: true }).fill('999999')
    await receiver.getByRole('button', { name: 'Открыть открытку' }).click()
    await expect(receiver.getByText('Не удалось открыть. Проверьте PIN-код.')).toBeVisible()
    await receiver.getByLabel('PIN-код', { exact: true }).fill('001234')
    await receiver.getByRole('button', { name: 'Открыть открытку' }).click()
    await expect(receiver.getByRole('button', { name: 'Открыть', exact: true })).toBeVisible()
    expect((await recipient.request.get(path)).status()).toBe(200)
    expect((await recipient.request.get(scheduled)).status()).toBe(423)
    expect((await recipient.request.post(path + '/reply', { headers, data: { decision: 'declined', answers: {} } })).status()).toBe(204)
    expect((await page.request.post('/api/invitations/' + current.id + '/revoke', { headers, data: { revision: current.revision } })).status()).toBe(200)
    expect((await recipient.request.get(path)).status()).toBe(404)
  } finally { await recipient.close() }
})
