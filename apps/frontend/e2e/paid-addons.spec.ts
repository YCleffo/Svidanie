import { publishedMeeting } from './helpers/catalog'
import { createHmac, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Invitation, InvitationMedia } from '../shared/types/invitations'
import { paymentAmount, type AddonProduct, type AddonTariff, type PaymentConfig, type PaymentOrder, type Tariff } from '../shared/types/payments'

test('discounted addon buttons and checkout stay readable on narrow screens', async ({ page }) => {
  const addons: AddonTariff[] = [
    { product: 'edit', label: 'Одна правка открытки', amount_minor: 9900, old_amount_minor: 19800, extension_days: 0, edit_credits: 1, enabled: true, revision: 1 },
    { product: 'extend30', label: 'Продление на 30 дней + 1 правка', amount_minor: 39000, old_amount_minor: 78000, extension_days: 30, edit_credits: 1, enabled: true, revision: 1 },
    { product: 'extend90', label: 'Продление на 90 дней + 2 правки', amount_minor: 89000, old_amount_minor: 178000, extension_days: 90, edit_credits: 2, enabled: true, revision: 1 },
    { product: 'extend365', label: 'Продление на 365 дней + 4 правки', amount_minor: 35000000, old_amount_minor: 70000000, extension_days: 365, edit_credits: 4, enabled: true, revision: 1 },
  ]
  const config: PaymentConfig = { mode: 'mock', available: true, tariff: { label: 'Публикация', amount_minor: 39900, enabled: true, revision: 1 }, addons, validity_days: 30 }
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: 'addon-fixture', display_name: 'Тест', username: null } }))
  await page.route('**/api/identity/status', route => route.fulfill({ json: { telegram_enabled: true } }))
  await page.route('**/api/identity/notifications', route => route.fulfill({ json: { enabled: true } }))
  await page.route('**/api/invitations', route => route.fulfill({ json: [{
    id: 'card-1', template_id: 'meeting', template_version: 1, revision: 2, status: 'published', token: 'A'.repeat(43),
    snapshot: { category_id: 'meeting', category_label: 'Свидание', icon: 'heart', template: { title: 'Свидание' } },
    content: { recipient: 'Саша', message: '', theme: 'rose', mode: 'invitation' }, attachments: [], pin_enabled: false,
    opens_at: null, expires_at: '2099-01-01T00:00:00Z', response: null, pending_payment: false, edit_credits: 0,
  }] }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/orders', route => route.fulfill({ json: [] }))
  await page.route('**/api/payments/config', route => route.fulfill({ json: config }))
  await page.goto('/account')
  const card = page.locator('.invitation-record')
  const group = card.locator('.ui-action-group')
  await expect(card.getByText('Доступно правок: 0')).toBeVisible()
  await expect(group.getByRole('button')).toHaveCount(addons.length)
  await page.evaluate(() => document.fonts.ready)

  for (const width of [320, 375, 390, 430, 768, 1920]) {
    await page.setViewportSize({ width, height: 844 })
    for (const fontSize of ['100%', '140%']) {
      await page.locator('html').evaluate((element, size) => { element.style.fontSize = size }, fontSize)
      for (const addon of addons) {
        const button = group.getByRole('button', { name: addon.label, exact: true })
        await expect(button).toBeEnabled()
        const brokenWords = await button.locator('.ui-button-content').evaluate(element => {
          const node = element.firstChild!
          const text = node.textContent ?? ''
          return [...text.matchAll(/\S+/g)].filter(word => {
            const range = document.createRange()
            range.setStart(node, word.index!)
            range.setEnd(node, word.index! + word[0].length)
            return range.getClientRects().length > 1
          }).map(word => word[0])
        })
        expect(brokenWords, `${width}px, ${fontSize}, ${addon.label}`).toEqual([])
      }
      await expect(group).not.toContainText('₽')
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)

      const addon = addons[width === 390 ? 0 : 3]!
      const button = group.getByRole('button', { name: addon.label, exact: true })
      await button.press('Enter')
      const dialog = page.getByRole('dialog', { name: 'Подтвердите заказ' })
      const summary = dialog.locator('.checkout-summary')
      await expect(summary).toContainText(addon.label)
      await expect(summary.locator('s')).toHaveText(paymentAmount(addon.old_amount_minor!, config.mode))
      await expect(summary.locator('strong')).toHaveText(paymentAmount(addon.amount_minor, config.mode))
      expect(await dialog.locator('.dialog-body').evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBeTruthy()
      await expect(dialog.getByRole('button', { name: 'Перейти к оплате' })).toBeEnabled()
      await dialog.getByRole('button', { name: 'Отмена' }).click()
      await expect(dialog).toBeHidden()
      await expect(button).toBeFocused()
    }
  }
})

test('paid addons: snapshots, concurrent credit consumption, extension, refund and ownership', async ({ page, browser, baseURL, request }) => {
  const token = process.env.TELEGRAM_BOT_TOKEN
  const login = process.env.E2E_ADMIN_LOGIN, password = process.env.E2E_ADMIN_PASSWORD
  test.skip(process.env.PAYMENT_MODE !== 'mock' || !['svidanie-ci', 'svidanie-identity-test'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || token !== 'synthetic-test-token' || !login || !password, 'Isolated mock only')
  if (!baseURL || !token || !login || !password) throw new Error('Missing isolated settings')
  const headers = { Origin: baseURL }
  const admin = await browser.newContext({ baseURL })
  const other = await browser.newContext({ baseURL })
  async function auth(client: typeof page.request) {
    const params = new URLSearchParams({ auth_date: String(Math.floor(Date.now() / 1000)), user: JSON.stringify({ id: randomInt(1000000000, 4000000000), first_name: 'Addon fixture' }) })
    params.sort()
    params.set('hash', createHmac('sha256', createHmac('sha256', 'WebAppData').update(token!).digest()).update(Array.from(params.entries()).map(([k,v]) => k + '=' + v).join('\n')).digest('hex'))
    expect((await client.post('/api/identity/miniapp', { headers, data: { init_data: params.toString() } })).status()).toBe(204)
  }
  let original: Tariff | undefined
  const config = async () => (await (await request.get('/api/payments/config')).json()) as PaymentConfig
  try {
    await auth(page.request); await auth(other.request)
    expect((await admin.request.post('/api/auth/login', { headers, data: { login, password } })).status()).toBe(200)
    const initial = await config()
    expect(initial.mode).toBe('mock')
    expect(initial.addons.map(a => [a.product, a.extension_days, a.edit_credits])).toEqual([['edit',0,1],['extend30',30,1],['extend90',90,2],['extend365',365,4]])
    const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAANUlEQVR4nO3QsQ0AMAzDsLT//9yeoCkbeYAN6LzZdZf3x0GSKEmUJEoSJYmSREmiJFGSaMoHo8QBPwYSAhsAAAAASUVORK5CYII=', 'base64')
    const upload = await page.request.post('/api/media/image', { headers: { ...headers, 'Content-Type': 'application/octet-stream' }, data: png })
    expect(upload.status()).toBe(201)
    const { id: photoId } = await upload.json() as InvitationMedia
    const content = { recipient: 'Addon test', message: 'Original text', theme: 'rose', scenario: { photos: { message: photoId } } }
    const draftResponse = await page.request.post('/api/invitations', { headers, data: { ...await publishedMeeting(page.request), content, media_ids: [photoId] } })
    expect(draftResponse.status()).toBe(201)
    const draft = await draftResponse.json() as Invitation
    const read = async () => ((await (await page.request.get('/api/invitations')).json()) as Invitation[]).find(r => r.id === draft.id)!
    const checkout = (row: Invitation, product: 'publication' | AddonProduct, revision: number) => page.request.post('/api/payments/checkout', { headers, data: { invitation_id: row.id, revision: row.revision, tariff_revision: revision, product } })
    const settle = (order: PaymentOrder, outcome = 'succeeded') => page.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome } })
    const save = (row: Invitation, message: string, theme = 'rose') => page.request.put('/api/invitations/' + row.id, { headers, data: { revision: row.revision, content: { ...content, message, theme }, media_ids: [photoId] } })
    const refund = (order: PaymentOrder) => admin.request.post('/api/admin/finance/orders/' + order.id + '/refund', { headers, data: { confirm: true } })
    const editTariff = initial.addons.find(a => a.product === 'edit')!
    original = { label: editTariff.label, amount_minor: editTariff.amount_minor, enabled: editTariff.enabled, revision: editTariff.revision }
    expect((await checkout(draft, 'edit', editTariff.revision)).status()).toBe(409)
    const publication = await (await checkout(draft, 'publication', initial.tariff.revision)).json() as PaymentOrder
    expect((await settle(publication)).status()).toBe(200)
    let row = await read()
    const tokenValue = row.token, baseExpiry = Date.parse(row.expires_at!)
    expect(row.edit_credits).toBe(0)
    expect((await save(row, 'Unpaid edit')).status()).toBe(409)
    expect((await other.request.post('/api/payments/checkout', { headers, data: { invitation_id: row.id, revision: row.revision, tariff_revision: editTariff.revision, product: 'edit' } })).status()).toBe(404)
    const beforeEdit = row
    const attempts = await Promise.all([checkout(row, 'edit', editTariff.revision), checkout(row, 'edit', editTariff.revision)])
    expect(attempts.map(r => r.status())).toEqual([200,200])
    const editOrder = await attempts[0]!.json() as PaymentOrder
    expect((await attempts[1]!.json()).id).toBe(editOrder.id)
    expect((await read()).pending_payment).toBe(true)
    expect((await save(row, 'Pending edit')).status()).toBe(409)
    expect((await checkout(row, 'extend30', initial.addons[1]!.revision)).status()).toBe(409)
    const changed = await admin.request.put('/api/admin/payments/addons/edit', { headers, data: { ...original, amount_minor: original.amount_minor + 100 } })
    expect(changed.status()).toBe(200)
    expect((await admin.request.put('/api/admin/payments/addons/edit', { headers, data: original })).status()).toBe(409)
    expect((await (await checkout(row, 'edit', editTariff.revision)).json()).amount_minor).toBe(editOrder.amount_minor)
    expect((await Promise.all([settle(editOrder), settle(editOrder)])).map(r => r.status())).toEqual([200,200])
    row = await read()
    expect(row.edit_credits).toBe(1)
    expect((await (await checkout(beforeEdit, 'edit', editTariff.revision)).json()).id).toBe(editOrder.id)
    expect((await save(row, 'Invalid', 'invalid')).status()).toBe(422)
    expect((await read()).edit_credits).toBe(1)
    const writes = await Promise.all([save(row, 'Paid edit A'),save(row, 'Paid edit B')])
    expect(writes.map(r => r.status()).sort()).toEqual([200,409])
    row = await read()
    expect(row.edit_credits).toBe(0)
    expect(row.token).toBe(tokenValue)
    expect(Date.parse(row.expires_at!)).toBe(baseExpiry)
    expect((await save(row, 'Second unpaid edit')).status()).toBe(409)
    expect((await refund(editOrder)).status()).toBe(200)
    row = await read()
    expect(row.status).toBe('published')
    const renewal = initial.addons.find(a => a.product === 'extend90')!
    const renewOrder = await (await checkout(row, renewal.product, renewal.revision)).json() as PaymentOrder
    expect((await settle(renewOrder)).status()).toBe(200)
    row = await read()
    expect(row.edit_credits).toBe(2)
    expect(row.token).toBe(tokenValue)
    expect(Date.parse(row.expires_at!)).toBe(baseExpiry + 90 * 86400000)
    // The attachment is still on the invitation, but absent from the media library response.
    await page.route('**/api/media', async route => {
      const response = await route.fetch()
      expect(response.ok()).toBeTruthy()
      const assets = await response.json() as InvitationMedia[]
      await route.fulfill({ json: assets.filter(asset => asset.id !== photoId) })
    })
    await page.goto('/account')
    const card = page.locator('.invitation-record').filter({ hasText: 'Addon test' })
    await expect(card.getByText('Доступно правок: 2')).toBeVisible()
    await card.getByRole('button', { name: 'Редактировать опубликованную открытку' }).click()
    await expect(card.getByRole('checkbox', { name: 'Фото · ' + photoId.slice(0, 8) })).toBeChecked()
    await card.getByText('Тексты и фото на экранах', { exact: true }).click()
    await expect(card.getByLabel('Послание — фото')).toHaveValue(photoId)
    await card.getByLabel('Послание', { exact: true }).fill('Edited from UI')
    await card.getByRole('button', { name: 'Сохранить изменения' }).click()
    await expect(card.getByText('Доступно правок: 1')).toBeVisible()
    const latest = await read()
    expect(latest.content.message).toBe('Edited from UI')
    expect(latest.content.scenario?.photos.message).toBe(photoId)
    const publicResponse = await request.get('/api/public/invitations/' + tokenValue)
    expect(publicResponse.ok()).toBeTruthy()
    expect((await publicResponse.json()).content.scenario.photos.message).toBe(photoId)
    expect((await refund(renewOrder)).status()).toBe(200)
    expect((await refund(renewOrder)).status()).toBe(200)
    row = await read()
    expect(row.edit_credits).toBe(0)
    expect(Date.parse(row.expires_at!)).toBe(baseExpiry)
    expect(row.token).toBe(tokenValue)
    expect(row.status).toBe('published')
    const canceled = await (await checkout(row, 'extend30', initial.addons[1]!.revision)).json() as PaymentOrder
    expect((await settle(canceled, 'canceled')).status()).toBe(200)
    expect((await read()).edit_credits).toBe(0)
    expect((await read()).expires_at).toBe(row.expires_at)
    const order365 = await (await checkout(row, 'extend365', initial.addons[3]!.revision)).json() as PaymentOrder
    expect((await settle(order365)).status()).toBe(200)
    row = await read()
    expect(row.edit_credits).toBe(4)
    expect(Date.parse(row.expires_at!)).toBe(baseExpiry + 365 * 86400000)
    expect((await refund(publication)).status()).toBe(200)
    row = await read()
    expect(row.status).toBe('revoked')
    expect(row.edit_credits).toBe(0)
    expect((await request.get('/api/public/invitations/' + tokenValue)).status()).toBe(404)
    expect((await checkout(row,'extend30',initial.addons[1]!.revision)).status()).toBe(409)
  } finally {
    try {
      if (original) {
        const current = (await config()).addons.find(a => a.product === 'edit')!
        if (current.amount_minor !== original.amount_minor) expect((await admin.request.put('/api/admin/payments/addons/edit', { headers, data: { ...original, revision: current.revision } })).ok()).toBeTruthy()
      }
    } finally { await admin.close(); await other.close() }
  }
})
