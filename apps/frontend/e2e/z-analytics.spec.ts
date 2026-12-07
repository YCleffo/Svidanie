import { publishedMeeting } from './helpers/catalog'
import { expect, test } from '@playwright/test'
import type { AdminAnalytics, AdminPage, CreatorSummary } from '../shared/types/admin'
import type { Invitation, AdminInvitation } from '../shared/types/invitations'
import type { AdminOrder, PaymentConfig, PaymentOrder } from '../shared/types/payments'
import { loginAdmin, loginMiniApp } from './helpers/auth'
import { futureIsoDate } from './helpers/dates'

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
    await loginAdmin(page.request, headers, login, password)
    const analytics = async () => { const result = await page.request.get('/api/admin/analytics?days=7'); expect(result.status()).toBe(200); return await result.json() as AdminAnalytics }
    const before = await analytics()
    await loginMiniApp(creator.request, headers, token, { id: Date.now(), first_name: 'Analytics test', username: 'analytics_fixture' })
    const id = (await (await creator.request.get('/api/identity/me')).json()).id as string
    const config = await (await request.get('/api/payments/config')).json() as PaymentConfig
    const created = await creator.request.post('/api/invitations', { headers, data: { ...await publishedMeeting(page.request), content: { recipient: 'Analytics', message: 'Test', theme: 'rose' }, media_ids: [] } })
    expect(created.status()).toBe(201)
    const draft = await created.json() as Invitation
    const checkout = await creator.request.post('/api/payments/checkout', { headers, data: { invitation_id: draft.id, revision: draft.revision, tariff_revision: config.tariff.revision } })
    expect(checkout.status()).toBe(200)
    const order = await checkout.json() as PaymentOrder
    expect((await creator.request.post('/api/payments/orders/' + order.id + '/mock', { headers, data: { outcome: 'succeeded' } })).status()).toBe(200)
    const published = ((await (await creator.request.get('/api/invitations')).json()) as Invitation[]).find(row => row.id === draft.id)!
    const path = '/api/public/invitations/' + published.token
    expect((await request.post(path + '/reply', { headers, data: { decision: 'accepted', answers: { date: futureIsoDate(30), time: '18:30', place: 'Park' } } })).status()).toBe(204)
    const after = await analytics()
    expect(after.live_minor).toBe(before.live_minor)
    expect(after.test_minor - before.test_minor).toBe(order.amount_minor)
    expect(after.test_paid - before.test_paid).toBe(1)
    expect(after.funnel.checkout - before.funnel.checkout).toBe(1)
    expect(after.funnel.paid_test - before.funnel.paid_test).toBe(1)
    expect(after.funnel.paid).toBe(before.funnel.paid)
    expect(after.templates.reduce((sum, row) => sum + row.funnel.created, 0)).toBe(after.funnel.created)
    expect(after.templates.reduce((sum, row) => sum + row.funnel.paid_test, 0)).toBe(after.funnel.paid_test)
    expect(after.daily).toHaveLength(7)
    expect(after.daily.reduce((sum, day) => sum + day.test_minor, 0)).toBe(after.test_minor)
    for (const key of ['created', 'published', 'opened', 'accepted'] as const) expect(after.funnel[key] - before.funnel[key]).toBe(1)
    const list = await (await page.request.get('/api/admin/creators?creator_id=' + id)).json() as AdminPage<CreatorSummary>
    expect(list.total).toBe(1)
    expect(list.items[0]).toMatchObject({ id, invitations: 1, orders: 1, active_sessions: 1 })
    expect(list.items[0]).toMatchObject({ display_name: 'Analytics test', username: 'analytics_fixture' })
    expect(list.items[0]).not.toHaveProperty('telegram_id')
    const invites = await (await page.request.get('/api/admin/invitations?status=published&creator_id=' + id)).json() as AdminPage<AdminInvitation>
    expect(invites.total).toBe(1)
    expect(invites.items[0]).not.toHaveProperty('content')
    const orders = await (await page.request.get('/api/admin/payments?payment_mode=mock&status=succeeded&creator_id=' + id)).json() as AdminPage<AdminOrder>
    expect(orders.total).toBe(1)
    expect(orders.items[0]?.id).toBe(order.id)
    expect((await page.request.get('/api/admin/analytics?days=999')).status()).toBe(422)
    await page.goto('/admin')
    await expect(page.getByRole('heading', { name: 'Обзор', exact: true })).toBeVisible()
    await page.getByRole('combobox', { name: /Период/ }).selectOption('7')
    await expect(page.getByRole('button', { name: 'Скачать CSV', exact: true })).toBeEnabled()
    await page.getByRole('link', { name: 'Пользователи' }).click()
    await page.getByLabel('Поиск пользователей').fill('@analytics_fixture')
    await page.getByRole('button', { name: 'Найти' }).click()
    const row = page.locator('.admin-record').filter({ hasText: id })
    await row.getByRole('button', { name: 'Выйти со всех устройств' }).click()
    await page.getByRole('button', { name: 'Подтвердить' }).click()
    await expect(page.getByText('Вход на всех устройствах завершён.')).toBeVisible()
    expect((await creator.request.get('/api/identity/me')).status()).toBe(401)
    expect((await request.get(path)).status()).toBe(200)
    const finance = '/api/admin/finance/orders/' + order.id
    expect((await request.get('/api/admin/finance/events')).status()).toBe(401)
    expect((await request.post(finance + '/refund', { headers, data: { confirm: true } })).status()).toBe(401)
    expect((await page.request.post(finance + '/refund', { headers, data: { confirm: false } })).status()).toBe(422)
    expect((await page.request.post(finance + '/refund', { headers: { Origin: 'https://example.invalid' }, data: { confirm: true } })).status()).toBe(403)
    await page.goto('/admin/orders')
    await expect(page.getByRole('heading', { name: 'Заказы', exact: true })).toBeVisible()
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
    await page.goto('/admin/finance')
    await expect(page.getByRole('heading', { name: 'Финансовый журнал', exact: true })).toBeVisible()
    await expect(page.locator('.admin-record').filter({ hasText: order.id }).filter({ hasText: 'Возврат' })).toBeVisible()
    expect(journal.items.filter((item: { kind: string }) => item.kind === 'refund')).toHaveLength(1)
    expect((await (await page.request.post(finance + '/reconcile', { headers })).json()).refunded_minor).toBe(order.amount_minor)
    const final = await analytics()
    expect(final.live_minor).toBe(before.live_minor)
    expect(final.live_refunded_minor).toBe(before.live_refunded_minor)
    expect(final.test_minor).toBe(after.test_minor)
    expect(final.funnel.paid_test).toBe(after.funnel.paid_test)
    expect(final.test_refunded_minor - after.test_refunded_minor).toBe(order.amount_minor)
    expect((await request.get(path)).status()).toBe(404)
  } finally { await creator.close() }
})


for (const width of [320, 379, 483, 1280, 1920]) {
  test('overview graphs have visible bars and responsive equal cards at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
    await page.route('**/api/admin/overview', route => route.fulfill({ json: { accounts: 2, active_accounts: 2, active_sessions: 1, audit_events: 8, branding_revision: 1 } }))
    await page.route('**/api/admin/analytics?*', route => {
      const days = Number(new URL(route.request().url()).searchParams.get('days') || 30)
      const daily = Array.from({ length: days }, (_, index) => ({
        day: new Date(Date.UTC(2026, 0, index + 1)).toISOString().slice(0, 10),
        live_minor: index === 0 ? 12000 : 0, test_minor: index === 1 ? 6000 : 0,
        live_paid: index === 0 ? 2 : 0, test_paid: index === 1 ? 1 : 0,
        live_refunded_minor: 0, test_refunded_minor: 0,
        stars_xtr: 0, stars_paid: 0, stars_refunded_xtr: 0,
      }))
      return route.fulfill({ json: {
        start: daily[0]!.day, end_exclusive: new Date(Date.UTC(2026, 0, days + 1)).toISOString().slice(0, 10),
        creators: 3, live_minor: 12000, test_minor: 6000, live_paid: 2, test_paid: 1,
        live_refunded_minor: 0, test_refunded_minor: 0, stars_xtr: 0, stars_paid: 0, stars_refunded_xtr: 0,
        pending: 0, review: 0, funnel: { created: 8, checkout: 0, paid: 0, paid_test: 0, published: 6, opened: 4, accepted: 2, declined: 1, finished: 0 }, templates: [], active_creators: 0, daily,
      } satisfies AdminAnalytics })
    })
    await page.goto('/admin')
    const charts = page.locator('.analytics-figure')
    await expect(charts).toHaveCount(4)
    await expect(page.locator('.overview-toolbar .overview-period')).toHaveText('01.01 — 31.01')
    await expect(page.locator('.overview-footer')).toContainText('Когорта сохранившихся приглашений')
    await expect(page.locator('.overview-toolbar .overview-period')).toHaveAttribute('title', '2026-01-01 — 2026-01-31 (UTC, конец не включён)')
    await expect(page.locator('.overview-footer')).toContainText('Период: UTC, конечная дата не включена.')
    const refresh = page.getByRole('button', { name: 'Обновить', exact: true })
    const select = page.getByRole('combobox', { name: 'Период', exact: true })
    await expect(refresh).toHaveText('')
    await expect(refresh.locator('svg')).toHaveCount(1)
    await expect(refresh).toBeEnabled()
    await expect(select).toBeVisible()
    const refreshBox = (await refresh.boundingBox())!
    const headerBox = (await page.locator('.admin-page-header').boundingBox())!
    expect(refreshBox.width).toBeCloseTo(refreshBox.height, 0)
    expect(refreshBox.y).toBeGreaterThanOrEqual(headerBox.y - 1)
    expect(refreshBox.y + refreshBox.height).toBeLessThanOrEqual(headerBox.y + headerBox.height + 1)
    await expect(page.locator('.admin-page-header').getByRole('button', { name: 'Обновить', exact: true })).toBeVisible()
    await refresh.click()
    await expect(refresh).toBeEnabled()
    await expect(page.getByRole('button', { name: 'Скачать CSV', exact: true })).toHaveText('')
    const real = charts.filter({ has: page.getByRole('heading', { name: 'Реальные платежи', exact: true }) })
    await expect(real.locator('.chart-day')).toHaveCount(30)
    await page.getByRole('combobox', { name: /Период/ }).selectOption('90')
    await expect(real.locator('.chart-day')).toHaveCount(90)
    const bar = real.locator('.chart-day').first().locator('.chart-bar').first()
    const bounds = (await bar.boundingBox())!
    expect(bounds.height).toBeGreaterThan(100)
    expect(bounds.width).toBeGreaterThan(0)
    await expect(charts.filter({ has: page.getByRole('heading', { name: 'Динамика Telegram Stars' }) }).getByText('Нет операций за период · 0')).toBeVisible()
    const contentWidth = await page.locator('.overview-page').evaluate(el => el.clientWidth)
    const columns = contentWidth >= 960 ? 4 : contentWidth >= 560 ? 2 : 1
    if (width <= 379) expect(columns).toBe(1)
    if (width === 1920) expect(columns).toBe(4)
    if (width === 1280) expect(columns).toBeGreaterThanOrEqual(2)
    const metrics = await page.locator('.overview-page .admin-metrics').first().locator('.admin-metric').evaluateAll(elements => elements.map(el => {
      const r = el.getBoundingClientRect()
      return { x: r.x, y: r.y, width: r.width, height: r.height }
    }))
    expect(new Set(metrics.map(box => Math.round(box.x))).size).toBe(columns)
    for (const box of metrics) {
      expect(box.width).toBeCloseTo(metrics[0]!.width, 0)
      expect(box.height).toBeCloseTo(metrics[0]!.height, 0)
    }
    const boxes = await charts.evaluateAll(elements => elements.map(el => {
      const r = el.getBoundingClientRect()
      return { x: r.x, y: r.y, width: r.width, height: r.height }
    }))
    expect(new Set(boxes.map(box => Math.round(box.x))).size).toBe(contentWidth >= 960 ? 2 : 1)
    for (const box of boxes) expect(box.width).toBeCloseTo(boxes[0]!.width, 0)
    const summary = real.locator('summary')
    const icon = summary.locator('svg.ui-disclosure-icon')
    await expect(icon).toBeVisible()
    await expect(summary).toHaveCSS('list-style-type', 'none')
    await summary.focus()
    await page.keyboard.press('Enter')
    await expect(real.locator('details')).toHaveAttribute('open', '')
    await expect(icon).toHaveCSS('transform', 'matrix(0, 1, -1, 0, 0, 0)')
    await expect(real.getByRole('table').getByRole('row').nth(1)).toContainText('120')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}

test('creator list searches by username and confirms bulk logout independently of pagination', async ({ page }) => {
  let revoked = false
  let query = ''
  const row = { id: '2f6366a1-bc6b-40f0-b4c5-f9c1c5fc13a2', display_name: 'Fixture User', username: 'fixture_user', invitations: 2, orders: 1, active_sessions: 3 }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'fixture-admin', login: 'admin', role: 'admin' } }))
  await page.route('**/api/admin/creators?*', route => {
    query = new URL(route.request().url()).searchParams.get('q') || ''
    return route.fulfill({ json: { total: 1, items: [{ ...row, active_sessions: revoked ? 0 : 3 }] } })
  })
  await page.route('**/api/admin/creators/revoke-sessions', route => {
    expect(route.request().method()).toBe('POST')
    expect(route.request().postDataJSON()).toEqual({ current_password: 'fixture-password' })
    revoked = true
    return route.fulfill({ json: { revoked: 42 } })
  })
  await page.goto('/admin/creators')
  const profileLink = page.getByRole('link', { name: '@fixture_user', exact: true })
  await expect(profileLink).toBeVisible()
  await expect(profileLink).toHaveAttribute('href', 'https://t.me/fixture_user')
  await expect(profileLink).toHaveAttribute('target', '_blank')
  await page.getByLabel('Поиск пользователей').fill('@fixture_user')
  await page.getByRole('button', { name: 'Найти', exact: true }).click()
  await expect.poll(() => query).toBe('@fixture_user')
  await page.getByRole('button', { name: 'Выйти всем пользователям', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('button', { name: 'Подтвердить' })).toBeDisabled()
  await dialog.getByLabel('Ваш текущий пароль', { exact: true }).fill('fixture-password')
  await dialog.getByRole('button', { name: 'Подтвердить' }).click()
  await expect(page.getByText('Завершено входов: 42')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Выйти со всех устройств', exact: true })).toBeDisabled()
  await expect(page).toHaveURL(/\/admin\/creators$/)
})
