import { publishedMeeting } from './helpers/catalog'
import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Invitation } from '../shared/types/invitations'
import type { PaymentConfig, PaymentOrder } from '../shared/types/payments'
import { defaultOpening } from '../shared/utils/recipient-flow'

test('new timer and PIN protect public API, survive reloads and keep legacy compatibility', async ({ page, browser, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  test.skip(process.env.PAYMENT_MODE !== 'mock' || process.env.IDENTITY_TEST_PROJECT !== 'svidanie-ci' || token !== 'synthetic-test-token', 'Isolated mock only')
  if (!baseURL || !token) throw new Error('Missing isolated settings')
  const headers = { Origin: baseURL }
  const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: 712345698, first_name: 'Opening integration' }) })
  params.sort()
  const message = Array.from(params.entries()).map(([key, value]) => key + '=' + value).join('\n')
  params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token).digest()).update(message).digest('hex'))
  expect((await page.request.post('/api/identity/miniapp', { headers, data: { init_data: params.toString() } })).status()).toBe(204)
  const config = await (await page.request.get('/api/payments/config')).json() as PaymentConfig
  async function publish(opening: ReturnType<typeof defaultOpening>, extra = {}) {
    const result = await page.request.post('/api/invitations', { headers, data: { ...await publishedMeeting(page.request), content: { recipient: '', message: 'Private test', theme: 'rose', scenario: { opening } }, ...extra } })
    expect(result.status()).toBe(201)
    const draft = await result.json() as Invitation
    const orderResponse = await page.request.post('/api/payments/checkout', { headers, data: { invitation_id: draft.id, revision: draft.revision, tariff_revision: config.tariff.revision } })
    expect(orderResponse.status()).toBe(200)
    const order = await orderResponse.json() as PaymentOrder
    expect((await page.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })).status()).toBe(200)
    const rows = await (await page.request.get('/api/invitations')).json() as Invitation[]
    return rows.find(row => row.id === draft.id)!
  }
  const receiver = await browser.newContext({ baseURL })
  try {
    const timer = await publish({ ...defaultOpening('scheduled'), timing: 'on_open', delay_seconds: 60 })
    const path = '/api/public/invitations/' + timer.token
    expect(timer.opens_at).toBeNull()
    expect((await receiver.request.get(path)).status()).toBe(423)
    const statuses = await Promise.all([receiver.request.get(path + '/access'), receiver.request.get(path + '/access')])
    const [first, second] = await Promise.all(statuses.map(response => response.json()))
    expect(first.state).toBe('scheduled')
    expect(first.opens_at).toBe(second.opens_at)
    expect(Date.parse(first.opens_at)).toBeGreaterThan(Date.now())
    expect((await receiver.request.post(path + '/open', { headers })).status()).toBe(423)
    expect((await receiver.request.post(path + '/reply', { headers, data: { decision: 'declined', answers: {} } })).status()).toBe(423)
    expect((await receiver.request.get(path + '/media/00000000-0000-4000-8000-000000000001')).status()).toBe(423)
    const protectedRow = await publish({ ...defaultOpening('pin'), effect: 'hearts', pin_digits: 3, pin_question: 'Which code?' }, { opening_pin: '007' })
    const protectedPath = '/api/public/invitations/' + protectedRow.token
    expect(protectedRow.pin_enabled).toBe(true)
    expect(protectedRow).not.toHaveProperty('opening_pin')
    expect((await receiver.request.get(protectedPath)).status()).toBe(403)
    const access = await (await receiver.request.get(protectedPath + '/access')).json()
    expect(access.pin_digits).toBe(3)
    expect(access.pin_question).toBe('Which code?')
    expect((await receiver.request.post(protectedPath + '/unlock', { headers, data: { pin: '999' } })).status()).toBe(403)
    expect((await receiver.request.post(protectedPath + '/unlock', { headers, data: { pin: '007' } })).status()).toBe(204)
    const publicResponse = await receiver.request.get(protectedPath)
    expect(publicResponse.status()).toBe(200)
    expect((await publicResponse.json()).content.scenario.opening.effect).toBe('hearts')
    expect(await publicResponse.text()).not.toContain('"opening_pin"')
    expect((await receiver.request.get(path)).status()).toBe(423)
  } finally { await receiver.close() }
})