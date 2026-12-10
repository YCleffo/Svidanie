import { publishedMeeting } from './helpers/catalog'
import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Invitation } from '../shared/types/invitations'
import type { PaymentConfig, PaymentOrder } from '../shared/types/payments'

test('canonical ordered attachments, ownership and paid snapshot', async ({ page, browser, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  test.skip(process.env.PAYMENT_MODE !== 'mock' || !['svidanie-identity-test', 'svidanie-ci'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token', 'Isolated mock only')
  if (!baseURL || !token) throw new Error('Missing isolated settings')
  const headers = { Origin: baseURL }
  const other = await browser.newContext({ baseURL })
  const guest = await browser.newContext({ baseURL })
  async function login(client: typeof page.request, id: number) {
    const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id, first_name: 'Canonical test' }) })
    params.sort()
    const message = [...params.entries()].map(([key, value]) => key + '=' + value).join('\n')
    params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token!).digest()).update(message).digest('hex'))
    expect((await client.post('/api/identity/miniapp', { headers, data: { init_data: params.toString() } })).status()).toBe(204)
  }
  async function upload(client: typeof page.request) {
    const data = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
    const result = await client.post('/api/media/image', { headers: { ...headers, 'Content-Type': 'application/octet-stream' }, data })
    expect(result.status()).toBe(201)
    return (await result.json() as { id: string }).id
  }
  try {
    await login(page.request, 712345696)
    await login(other.request, 712345697)
    const first = await upload(page.request), second = await upload(page.request)
    const foreign = await upload(other.request)
    const audio = Buffer.alloc(44 + 16000)
    audio.write('RIFF'); audio.writeUInt32LE(audio.length - 8, 4); audio.write('WAVEfmt ', 8)
    audio.writeUInt32LE(16, 16); audio.writeUInt16LE(1, 20); audio.writeUInt16LE(1, 22)
    audio.writeUInt32LE(8000, 24); audio.writeUInt32LE(16000, 28); audio.writeUInt16LE(2, 32); audio.writeUInt16LE(16, 34)
    audio.write('data', 36); audio.writeUInt32LE(16000, 40)
    const uploaded = await page.request.post('/api/media/audio', { headers: { ...headers, 'Content-Type': 'application/octet-stream' }, data: audio })
    expect(uploaded.status()).toBe(201)
    const track = (await uploaded.json() as { id: string }).id
    const content = { recipient: 'Test', message: 'Canonical', theme: 'rose', background: { effect: 'hearts', density: 3, speed: 1, opacity: 60, palette: 'warm' } }
    const base = { ...await publishedMeeting(page.request), content }
    for (const media of [{ media_id: first }, { media_ids: [first, first] }, { media_ids: null }, { media_ids: Array.from({ length: 6 }, () => crypto.randomUUID()) }]) {
      expect((await page.request.post('/api/invitations', { headers, data: { ...base, ...media } })).status()).toBe(422)
    }
    expect((await page.request.post('/api/invitations', { headers, data: { ...base, media_ids: [foreign] } })).status()).toBe(404)
    for (const layout of [{ [foreign]: 'above' }, { [first]: 'background', [second]: 'background' }, { [first]: 'unknown' }, { [track]: 'background' }]) {
      expect((await page.request.post('/api/invitations', { headers, data: { ...base, content: { ...content, scenario: { media_layout: layout } }, media_ids: [first, second, track] } })).status()).toBe(422)
    }
    for (const photo_id of [foreign, track]) {
      expect((await page.request.post('/api/invitations', { headers, data: { ...base, content: { ...content, scenario: { pages: [{ photo_id }] } }, media_ids: [first, second, track] } })).status()).toBe(422)
    }
    const scenario = { media_layout: { [first]: 'background', [track]: 'step' }, pages: [{ title: 'Отдельное фото', photo_id: second }] }
    const created = await page.request.post('/api/invitations', { headers, data: { ...base, content: { ...content, scenario }, media_ids: [first, second, track] } })
    expect(created.status()).toBe(201)
    const draft = await created.json() as Invitation
    expect(draft.attachments.map(item => item.id)).toEqual([first, second, track])
    expect(draft.content.scenario?.media_layout).toEqual(scenario.media_layout)
    expect(draft.content.scenario?.pages?.[0]?.photo_id).toBe(second)
    expect(draft).not.toHaveProperty('media')
    const updated = await page.request.put('/api/invitations/' + draft.id, { headers, data: { revision: draft.revision, content, media_ids: [second, first, track] } })
    expect(updated.status()).toBe(200)
    const edited = await updated.json() as Invitation
    expect(edited.attachments.map(item => item.id)).toEqual([second, first, track])
    for (const id of [first, second, track]) expect((await page.request.delete('/api/media/' + id, { headers })).status()).toBe(409)
    const config = await (await page.request.get('/api/payments/config')).json() as PaymentConfig
    const checkout = await page.request.post('/api/payments/checkout', { headers, data: { invitation_id: draft.id, revision: edited.revision, tariff_revision: config.tariff.revision } })
    expect(checkout.status()).toBe(200)
    const order = await checkout.json() as PaymentOrder
    expect((await page.request.put('/api/invitations/' + draft.id, { headers, data: { revision: edited.revision, content, media_ids: [] } })).status()).toBe(409)
    const pay = () => page.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })
    expect((await pay()).status()).toBe(200)
    async function read() { return ((await (await page.request.get('/api/invitations')).json()) as Invitation[]).find(item => item.id === draft.id)! }
    const published = await read()
    expect(published.token).toBeTruthy()
    expect((await pay()).status()).toBe(200)
    expect((await read()).expires_at).toBe(published.expires_at)
    const path = '/api/public/invitations/' + published.token
    const data = await (await guest.request.get(path)).json()
    expect(data.content.background).toEqual(content.background)
    expect(data.content.scenario.media_layout).toEqual(scenario.media_layout)
    expect(data.content.scenario.pages[0].photo_id).toBe(second)
    expect(data.attachments.map((item: { id: string }) => item.id)).toEqual([second, first, track])
    for (const id of [first, second, track]) expect((await guest.request.get(path + '/media/' + id)).status()).toBe(200)
    expect((await guest.request.get(path + '/media')).status()).toBe(404)
    expect((await guest.request.get(path + '/media/' + foreign)).status()).toBe(404)
    const receiver = await guest.newPage()
    await receiver.goto('/invite/' + published.token)
    await receiver.getByRole('button', { name: 'Открыть', exact: true }).click()
    await expect(receiver.locator('.card-media-background img')).toHaveCount(1)
    await expect(receiver.locator('.local-media-preview img')).toHaveCount(0)
    await receiver.getByRole('button', { name: 'Продолжить', exact: true }).click()
    await expect(receiver.locator('.recipient-stage')).toHaveAttribute('data-step', 'extra-page')
    await expect(receiver.locator('[data-page-photo] img')).toHaveAttribute('src', path + '/media/' + second)
    await receiver.getByRole('button', { name: 'Продолжить', exact: true }).click()
    await expect(receiver.locator('.recipient-stage')).toHaveAttribute('data-step', 'media')
    await expect(receiver.locator('[data-media-placement=step] audio')).toHaveCount(1)
    await receiver.getByRole('button', { name: 'Продолжить', exact: true }).click()
    await expect(receiver.locator('.recipient-stage')).toHaveAttribute('data-step', 'decision')
    expect((await page.request.post('/api/invitations/' + draft.id + '/revoke', { headers, data: { revision: published.revision } })).status()).toBe(200)
    expect((await guest.request.get(path + '/media/' + second)).status()).toBe(404)
    expect((await page.request.delete('/api/invitations/' + draft.id, { headers, data: { revision: (await read()).revision } })).status()).toBe(204)
    for (const id of [first, second, track]) expect((await page.request.delete('/api/media/' + id, { headers })).status()).toBe(204)
  } finally { await other.close(); await guest.close() }
})
