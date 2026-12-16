import { publishedMeeting } from './helpers/catalog'
import { loginAdmin, loginMiniApp } from './helpers/auth'
import { randomInt } from 'node:crypto'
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
  let initialTariff: Tariff | undefined
  try {
    await loginMiniApp(page.request, headers, token, { id: randomInt(2_000_000_000, 3_000_000_000), first_name: 'Payment test' })
    await loginMiniApp(other.request, headers, token, { id: randomInt(3_000_000_000, 4_000_000_000), first_name: 'Payment test' })
    await loginAdmin(admin.request, headers, login, password)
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
    await shareDialog.getByRole('textbox', { name: 'Текст сообщения' }).fill('Моё приглашение')
    await expect(shareDialog.locator('.share-message-preview p')).toHaveText('Моё приглашение')
    await expect(shareDialog.locator('.share-message-preview a')).toHaveAttribute('href', baseURL + '/invite/' + published.token)
    await expect(shareDialog.locator('.share-message-preview a')).not.toContainText('https://')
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
    const qrDialog = page.getByRole('dialog', { name: 'Отправить QR-код' })
    await expect(qrDialog.getByRole('button', { name: 'Закрыть окно', exact: true })).toHaveCount(0)
    const geometry = await qrDialog.locator('.qr-actions').evaluate(el => {
      const group = el.getBoundingClientRect()
      const full = el.querySelector('[download="lovrenta-invitation.png"]')!.getBoundingClientRect()
      const png = el.querySelector('[download="lovrenta-qr.png"]')!.getBoundingClientRect()
      const svg = el.querySelector('[download="lovrenta-qr.svg"]')!.getBoundingClientRect()
      return { group: group.width, full: full.width, png: png.width, svg: svg.width, last: svg.right - group.right }
    })
    expect(geometry.full).toBeCloseTo(geometry.group, 0)
    expect(geometry.png).toBeCloseTo(geometry.svg, 0)
    expect(Math.abs(geometry.last)).toBeLessThanOrEqual(1)
    await qrDialog.getByRole('button', { name: 'Закрыть', exact: true }).click()
    const history = await (await page.request.get('/api/payments/orders')).json() as PaymentOrder[]
    expect(history.map(item => item.status).sort()).toEqual(['canceled', 'succeeded'])
    const adminPage = await admin.newPage()
    await adminPage.goto('/admin/orders')
    await expect(adminPage.getByRole('heading', { name: 'Заказы', exact: true })).toBeVisible()
    await expect(adminPage.getByText('Имитация оплаты · ' + order.id, { exact: true })).toBeVisible()
    expect((await request.get('/api/admin/payments')).status()).toBe(401)
    await adminPage.goto('/admin/payments')
    const publication = adminPage.locator('section').filter({ has: adminPage.getByRole('heading', { name: 'Тариф публикации', exact: true }) })
    await publication.getByLabel('Настоящая цена, копейки', { exact: true }).fill(String(config.tariff.amount_minor))
    await publication.getByLabel('Фейковая цена (зачёркнутая), копейки', { exact: true }).fill(String(config.tariff.amount_minor * 2))
    await adminPage.getByRole('button', { name: 'Сохранить тариф' }).click()
    await expect(adminPage.getByText('Тариф сохранён.')).toBeVisible()
  } finally {
    try {
      if (initialTariff) {
        const current = (await (await request.get('/api/payments/config')).json() as PaymentConfig).tariff
        if (current.amount_minor !== initialTariff.amount_minor || (current.old_amount_minor ?? null) !== (initialTariff.old_amount_minor ?? null)) {
          const restored = await admin.request.put('/api/admin/payments/tariff', { headers, data: { ...initialTariff, revision: current.revision } })
          expect(restored.ok()).toBeTruthy()
        }
      }
    } finally { await admin.close(); await other.close() }
  }
})

test('payment tariff switches apply to new orders after saving each form', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 900 })
  const tariff = { label: 'Публикация', amount_minor: 40000, enabled: true, revision: 1 }
  const addon = { product: 'edit', label: 'Одна правка', amount_minor: 9900, extension_days: 0, edit_credits: 1, enabled: true, revision: 1 }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/payments/config', route => route.fulfill({ json: { mode: 'mock', available: tariff.enabled, tariff, addons: [addon] } }))
  await page.route('**/api/payments/stars/config', route => route.fulfill({ json: { available: false, refunds_available: false, tariffs: [] } }))
  await page.route(/\/api\/admin\/(payments|finance\/events)\?/, route => route.fulfill({ json: { items: [], total: 0 } }))
  await page.route('**/api/admin/payments/tariff', route => {
    expect(route.request().method()).toBe('PUT')
    expect(route.request().postDataJSON()).toMatchObject({ enabled: false, revision: 1 })
    tariff.enabled = false
    return route.fulfill({ json: tariff })
  })
  await page.route('**/api/admin/payments/addons/edit', route => {
    expect(route.request().method()).toBe('PUT')
    expect(route.request().postDataJSON()).toMatchObject({ enabled: false, revision: 1 })
    addon.enabled = false
    return route.fulfill({ json: addon })
  })

  await page.goto('/admin/payments')
  const publication = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Тариф публикации' }) })
  const addOns = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Дополнительные тарифы' }) })
  const publicationSwitch = publication.getByRole('switch', { name: 'Принимать новые заказы' })
  const addonSwitch = addOns.getByRole('switch', { name: 'Принимать новые заказы' })
  const description = /сохраните тариф.*Уже созданные заказы сохранятся/
  await expect(publicationSwitch).toBeChecked()
  await expect(addonSwitch).toBeChecked()
  await expect(publicationSwitch).toHaveAccessibleDescription(description)
  await expect(addonSwitch).toHaveAccessibleDescription(description)

  await publicationSwitch.press('Space')
  await expect(publicationSwitch).not.toBeChecked()
  await page.reload()
  await expect(publicationSwitch).toBeChecked()

  await publicationSwitch.press('Space')
  await publication.getByRole('button', { name: 'Сохранить тариф', exact: true }).click()
  await expect(page.getByText('Тариф сохранён.', { exact: true })).toBeVisible()
  await expect(publicationSwitch).not.toBeChecked()
  await expect(addonSwitch).toBeChecked()
  await addonSwitch.uncheck()
  await addOns.getByRole('button', { name: 'Сохранить дополнительный тариф' }).click()
  await expect(page.getByText('Дополнительный тариф сохранён.', { exact: true })).toBeVisible()
  await expect(addonSwitch).not.toBeChecked()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
})

test('payment settings, orders and finance load independently', async ({ page }) => {
  const calls = { orders: 0, journal: 0, tariff: 0 }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'fixture', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/**', route => route.fulfill({ json: { items: [], total: 0 } }))
  await page.route('**/api/admin/payments?*', route => { calls.orders++; return route.fulfill({ json: { items: [], total: 0 } }) })
  await page.route('**/api/admin/finance/events?*', route => { calls.journal++; return route.fulfill({ json: { items: [], total: 0 } }) })
  await page.route('**/api/payments/config', route => { calls.tariff++; return route.fulfill({ json: { mode: 'mock', available: true, tariff: { label: 'Fixture', amount_minor: 100, enabled: true, revision: 1 }, addons: [] } }) })
  await page.route('**/api/payments/stars/config', route => route.fulfill({ json: { available: false, refunds_available: false, tariffs: [] } }))
  await page.route('**/api/admin/payments/credentials', route => route.fulfill({ json: { editable: false, active_mode: 'mock', deployment_target: null, shops: [] } }))
  await page.goto('/admin/payments')
  await expect(page.getByRole('heading', { name: 'Тариф публикации' })).toBeVisible()
  expect(calls.orders).toBe(0)
  expect(calls.journal).toBe(0)
  await page.getByRole('link', { name: 'Заказы', exact: true }).click()
  await expect(page.getByText('Заказов пока нет.', { exact: true })).toBeVisible()
  expect(calls.orders).toBe(1)
  expect(calls.journal).toBe(0)
  await page.getByRole('combobox', { name: 'Статус' }).selectOption('succeeded')
  await expect.poll(() => calls.orders).toBe(2)
  await page.getByRole('link', { name: 'Финансовый журнал', exact: true }).click()
  await expect(page.getByText('Операций пока нет.', { exact: true })).toBeVisible()
  expect(calls.journal).toBe(1)
  expect(calls.orders).toBe(2)
  const tariffCalls = calls.tariff
  await page.locator('.admin-page-header').getByRole('button', { name: 'Обновить', exact: true }).click()
  await expect.poll(() => calls.journal).toBe(2)
  expect(calls.tariff).toBe(tariffCalls)
  expect(calls.orders).toBe(2)
})
