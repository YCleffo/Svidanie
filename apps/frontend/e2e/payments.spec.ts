import { publishedMeeting } from './helpers/catalog'
import { createHmac, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import QRCode from 'qrcode'
import type { Invitation } from '../shared/types/invitations'
import type { PaymentConfig, PaymentOrder, Tariff } from '../shared/types/payments'

test('payment gate, tariff snapshots, idempotency, cancellation and verified publication', async ({ page, request, browser, baseURL }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  const login = process.env.E2E_ADMIN_LOGIN, password = process.env.E2E_ADMIN_PASSWORD
  test.skip(process.env.PAYMENT_MODE !== 'mock' || !['svidanie-identity-test', 'svidanie-ci'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token' || !login || !password, 'Isolated mock checkout only')
  if (!baseURL || !token || !login || !password) throw new Error('Missing isolated settings')
  const headers = { Origin: baseURL }
  const admin = await browser.newContext({ baseURL })
  const other = await browser.newContext({ baseURL })
  async function authenticate(uid: number, client: typeof page.request) {
    const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: uid, first_name: 'Payment test' }) })
    params.sort()
    const message = Array.from(params.entries()).map(([key, value]) => key + '=' + value).join('\n')
    params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token!).digest()).update(message).digest('hex'))
    expect((await client.post('/api/identity/miniapp', { headers, data: { init_data: params.toString() } })).status()).toBe(204)
  }
  let initialTariff: Tariff | undefined
  try {
    await authenticate(randomInt(2000000000, 3000000000), page.request)
    await authenticate(randomInt(3000000000, 4000000000), other.request)
    expect((await admin.request.post('/api/auth/login', { headers, data: { login, password } })).status()).toBe(200)
    const config = await (await request.get('/api/payments/config')).json() as PaymentConfig
    expect(config.mode).toBe('mock')
    initialTariff = config.tariff
    expect(config.tariff.amount_minor).toBeGreaterThan(0)
    expect(config.validity_days).toBe(30)
    const content = { recipient: 'Payment test', message: 'Test', theme: 'rose' }
    const created = await page.request.post('/api/invitations', { headers, data: { ...await publishedMeeting(page.request), content, media_ids: [] } })
    expect(created.status()).toBe(201)
    const draft = await created.json() as Invitation
    expect((await page.request.post('/api/invitations/' + draft.id + '/publish', { headers, data: { revision: draft.revision } })).status()).toBe(404)
    const body = { invitation_id: draft.id, revision: draft.revision, tariff_revision: config.tariff.revision }
    expect((await other.request.post('/api/payments/checkout', { headers, data: body })).status()).toBe(404)
    expect((await page.request.post('/api/payments/checkout', { headers, data: { ...body, amount_minor: 1 } })).status()).toBe(422)
    const results = await Promise.all([page.request.post('/api/payments/checkout', { headers, data: body }), page.request.post('/api/payments/checkout', { headers, data: body })])
    for (const result of results) expect(result.status()).toBe(200)
    const first = await results[0]!.json() as PaymentOrder
    const second = await results[1]!.json() as PaymentOrder
    expect(first.id).toBe(second.id)
    expect(first.amount_minor).toBe(config.tariff.amount_minor)
    expect(first.status).toBe('pending')
    expect((await other.request.post('/api/payments/orders/' + first.id + '/mock', { headers, data: { outcome: 'succeeded' } })).status()).toBe(404)
    expect((await request.post('/api/payments/webhook', { data: { event: 'payment.succeeded', object: { id: first.id, status: 'succeeded', paid: true } } })).status()).toBe(404)
    expect((await page.request.put('/api/invitations/' + draft.id, { headers, data: { revision: draft.revision, content, media_ids: [] } })).status()).toBe(409)
    expect((await page.request.delete('/api/invitations/' + draft.id, { headers, data: { revision: draft.revision } })).status()).toBe(409)
    const changed = await admin.request.put('/api/admin/payments/tariff', { headers, data: { ...config.tariff, amount_minor: config.tariff.amount_minor + 100 } })
    expect(changed.status()).toBe(200)
    const tariff = await changed.json() as Tariff
    expect((await admin.request.put('/api/admin/payments/tariff', { headers, data: config.tariff })).status()).toBe(409)
    expect(((await (await page.request.post('/api/payments/checkout', { headers, data: body })).json()) as PaymentOrder).amount_minor).toBe(first.amount_minor)
    expect((await page.request.post('/api/payments/orders/' + first.id + '/mock', { headers, data: { outcome: 'canceled' } })).status()).toBe(200)
    expect((await page.request.post('/api/payments/checkout', { headers, data: body })).status()).toBe(409)
    const retry = await page.request.post('/api/payments/checkout', { headers, data: { ...body, tariff_revision: tariff.revision } })
    expect(retry.status()).toBe(200)
    const order = await retry.json() as PaymentOrder
    expect(order.id).not.toBe(first.id)
    expect(order.amount_minor).toBe(tariff.amount_minor)
    const complete = () => page.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })
    for (const result of await Promise.all([complete(), complete()])) {
      expect(result.status()).toBe(200)
      expect(((await result.json()) as PaymentOrder).status).toBe('succeeded')
    }
    const rows = await (await page.request.get('/api/invitations')).json() as Invitation[]
    const published = rows.find(item => item.id === draft.id)!
    expect(published.status).toBe('published')
    expect(published.revision).toBe(draft.revision + 1)
    expect(published.token).toBeTruthy()
    expect((await request.get('/api/public/invitations/' + published.token)).status()).toBe(200)
    const preview = await request.get('/api/public/invitations/' + published.token + '/share-preview')
    expect(preview.status()).toBe(200)
    expect(await preview.json()).toEqual({ kind: 'date' })
    const htmlResponse = await request.get('/invite/' + published.token)
    const html = await htmlResponse.text()
    expect(htmlResponse.headers()['x-robots-tag']).toContain('noindex')
    expect(html).toContain('property="og:title"')
    expect(html).not.toContain('Payment test')
    expect(html).not.toContain('rel="canonical"')
    if (process.env.E2E_SITE_ORIGIN) {
      expect(html).toContain(process.env.E2E_SITE_ORIGIN + '/og/invite-date.png')
    }
    const ogImage = await request.get('/og/invite-date.png')
    expect(ogImage.ok()).toBeTruthy()
    const png = await ogImage.body()
    expect(png.readUInt32BE(16)).toBe(1200)
    expect(png.readUInt32BE(20)).toBe(630)
    await page.goto('/account')
    await page.getByRole('button', { name: 'Поделиться приглашением' }).click()
    const shareDialog = page.getByRole('dialog', { name: 'Поделиться приглашением' })
    await expect(shareDialog.getByRole('img', { name: 'Тебя зовут на свидание!' })).toBeVisible()
    await expect(shareDialog.getByRole('link', { name: /Тык сюда/ })).toHaveAttribute('href', baseURL + '/invite/' + published.token)
    await shareDialog.getByRole('button', { name: 'Закрыть', exact: true }).click()
    await page.getByRole('button', { name: 'QR-код открытки' }).click()
    const qr = page.getByRole('img', { name: 'QR-код ссылки на открытку' })
    await expect(qr).toBeVisible()
    const modules = QRCode.create(baseURL + '/invite/' + published.token, { errorCorrectionLevel: 'M' }).modules
    const expected = Array.from(modules.data)
    const actual = await qr.evaluate((node, size) => {
      const img = node as HTMLImageElement
      const canvas = document.createElement('canvas')
      canvas.width = img.naturalWidth; canvas.height = img.naturalHeight
      const ctx = canvas.getContext('2d')!
      ctx.drawImage(img, 0, 0)
      const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data
      const scale = canvas.width / (size + 8)
      return Array.from({ length: size * size }, (_, index) => {
        const x = Math.floor((index % size + 4.5) * scale)
        const y = Math.floor((Math.floor(index / size) + 4.5) * scale)
        return pixels[(y * canvas.width + x) * 4]! < 128 ? 1 : 0
      })
    }, modules.size)
    expect(actual).toEqual(expected)
    await expect(page.getByRole('link', { name: 'Скачать PNG' })).toHaveAttribute('download', 'lovrenta-qr.png')
    await expect(page.getByRole('link', { name: 'Скачать SVG' })).toHaveAttribute('download', 'lovrenta-qr.svg')
    await expect(page.getByRole('link', { name: 'Скачать открытку с QR' })).toHaveAttribute('download', 'lovrenta-invitation.png')
    await page.getByRole('button', { name: 'Закрыть окно' }).click()
    const history = await (await page.request.get('/api/payments/orders')).json() as PaymentOrder[]
    expect(history.map(item => item.status).sort()).toEqual(['canceled', 'succeeded'])
    const adminPage = await admin.newPage()
    await adminPage.goto('/admin/payments')
    await expect(adminPage.getByRole('heading', { name: 'Платежи' })).toBeVisible()
    await expect(adminPage.getByText('mock · ' + order.id, { exact: true })).toBeVisible()
    expect((await request.get('/api/admin/payments')).status()).toBe(401)
    await adminPage.getByLabel('Цена в копейках').fill(String(config.tariff.amount_minor))
    await adminPage.getByRole('button', { name: 'Сохранить тариф' }).click()
    await expect(adminPage.getByText('Тариф сохранён.')).toBeVisible()
  } finally {
    try {
      if (initialTariff) {
        const current = (await (await request.get('/api/payments/config')).json() as PaymentConfig).tariff
        if (current.amount_minor !== initialTariff.amount_minor) {
          const restored = await admin.request.put('/api/admin/payments/tariff', { headers, data: { ...initialTariff, revision: current.revision } })
          expect(restored.ok()).toBeTruthy()
        }
      }
    } finally { await admin.close(); await other.close() }
  }
})
