import { expect, test } from '@playwright/test'

const routes = ['','/accounts','/audit','/branding','/catalog','/community','/creators','/executor','/invitations','/legal','/media','/metrica','/operations','/orders','/finance','/payments','/profile','/setup','/stars','/support']

test('admin verification distinguishes network failure from expired session', async ({ page }) => {
  let status = 503
  await page.route('**/api/auth/me', route => route.fulfill({ status, json: { detail: 'Test' } }))
  await page.goto('/admin')
  await expect(page.getByText('Не удалось проверить сессию.', { exact: false })).toBeVisible()
  await expect(page).toHaveURL(/\/admin$/)
  status = 401
  await page.getByRole('button', { name: 'Повторить проверку' }).click()
  await expect(page).toHaveURL(/\/admin\/login$/)
})

for (const width of [320, 768, 1440]) {
  test('admin routes remain usable when data is unavailable at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.route('**/api/**', route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/auth/me') return route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } })
      return route.fulfill({ status: 503, json: { detail: 'Test unavailable' } })
    })
    test.setTimeout(90000)
    const headers: { x: number, y: number, width: number, font: string, weight: string, lineHeight: string, spacing: string }[] = []
    const errors: string[] = []
    page.on('pageerror', err => errors.push(err.message))
    for (const suffix of routes) {
      const path = '/admin' + suffix
      await page.goto(path)
      await expect(page.getByRole('navigation', { name: 'Разделы управления' }), path).toBeVisible()
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth), { message: path }).toBeLessThanOrEqual(width)
      const header = page.locator('.admin-page > .admin-page-header')
      await expect(header, path).toHaveCount(1)
      await expect(header.locator('h1'), path).toBeVisible()
      await expect(header.locator('p'), path).toHaveCount(['/executor', '/legal', '/setup'].includes(suffix) ? 1 : 0)
      await expect(header.locator('.admin-page-header-actions button[title^="Обновить"]'), path).toHaveCount(1)
      await expect(page.locator('.admin-main h1'), path).toHaveCount(1)
      headers.push(await header.evaluate(el => {
        const h = el.querySelector('h1')!
        const r = el.getBoundingClientRect()
        const style = getComputedStyle(h)
        return { x: r.x, y: r.y, width: r.width, font: style.fontSize, weight: style.fontWeight, lineHeight: style.lineHeight, spacing: style.letterSpacing }
      }))
    }
    const reference = headers[0]!
    for (const header of headers) {
      expect(header.x).toBeCloseTo(reference.x, 0)
      expect(header.y).toBeCloseTo(reference.y, 0)
      expect(header.width).toBeCloseTo(reference.width, 0)
      expect(header.font).toBe(reference.font)
      expect(header.weight).toBe(reference.weight)
      expect(header.lineHeight).toBe(reference.lineHeight)
      expect(header.spacing).toBe(reference.spacing)
    }
    expect(errors).toEqual([])
  })
}

test('admin lists distinguish unavailable data from empty results and can recover', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 })
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  const cases = [
    { path: 'accounts', empty: 'Аккаунтов пока нет.', data: { items: [], total: 0 } },
    { path: 'audit', empty: 'Записей пока нет.', data: { items: [], total: 0 } },
    { path: 'creators', retry: 'Найти', empty: 'Пользователей нет.', data: { items: [], total: 0 } },
    { path: 'invitations', empty: 'Открыток пока нет.', data: { items: [], total: 0 } },
    { path: 'media', empty: 'Файлов пока нет.', data: { items: [], total: 0 } },
    {
      path: 'community', retry: 'Обновить', empty: 'Нет отзывов на модерации.',
      data: { reviews: [], partners: [], review_counts: { pending: 0, approved: 0, rejected: 0 }, reviews_more: false, partners_more: false },
    },
  ]
  for (const item of cases) {
    let unavailable = true
    const pattern = '**/api/admin/' + item.path + '*'
    await page.route(pattern, route => route.fulfill(unavailable ? { status: 503, json: { detail: 'Test unavailable' } } : { json: item.data }))
    await page.goto('/admin/' + item.path)
    await expect(page.getByRole('alert').filter({ hasText: 'Не удалось' }), item.path).toBeVisible()
    await expect(page.getByText(item.empty, { exact: true }), item.path).toHaveCount(0)
    unavailable = false
    await page.getByRole('button', { name: item.retry ?? 'Повторить загрузку', exact: true }).click()
    await expect(page.getByText(item.empty, { exact: true }), item.path).toBeVisible()
    await expect(page.getByRole('alert').filter({ hasText: 'Не удалось' })).toHaveCount(0)
    await page.unroute(pattern)
  }
})

test('support, media and legal lists use unified pagination, search and clean trailing dividers', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'admin-1', login: 'test-admin', role: 'admin' } }))

  const tickets = Array.from({ length: 40 }, (_, i) => ({
    id: `00000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
    subject: `Вопрос #${i + 1}`,
    category: 'general',
    status: 'waiting_operator',
    assigned_to: null,
    created_at: '2026-01-01T10:00:00Z',
    updated_at: '2026-01-01T10:00:00Z',
    creator_id: 'creator-1',
    creator_name: `Автор ${i + 1}`,
  }))
  await page.route('**/api/admin/support/tickets?*', route => {
    const query = new URL(route.request().url()).searchParams
    const offset = Number(query.get('offset') ?? 0)
    const limit = Number(query.get('limit') ?? 15)
    const search = (query.get('search') ?? '').trim().toLowerCase()
    const filtered = search ? tickets.filter(t => t.subject.toLowerCase().includes(search)) : tickets
    return route.fulfill({ json: { items: filtered.slice(offset, offset + limit), total: filtered.length } })
  })
  await page.goto('/admin/support')
  await expect(page.locator('.support-ticket')).toHaveCount(15)
  const supportPager = page.locator('.support-list .base-pagination')
  await expect(supportPager.getByRole('navigation', { name: 'Страницы обращений' })).toBeVisible()
  await supportPager.getByRole('button', { name: 'Страница 2', exact: true }).click()
  await expect(page.locator('.support-ticket').first()).toContainText('Вопрос #16')
  await supportPager.getByRole('combobox').selectOption('25')
  await expect(page.locator('.support-ticket')).toHaveCount(25)
  await page.getByLabel('Поиск по теме').fill('Вопрос #40')
  await page.getByRole('button', { name: 'Найти', exact: true }).click()
  await expect(page.locator('.support-ticket')).toHaveCount(1)
  await expect(page.locator('.support-ticket')).toContainText('Вопрос #40')
  await expect(supportPager).toHaveCount(0)

  const mediaRows = Array.from({ length: 20 }, (_, i) => ({
    id: `10000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
    creator_id: 'creator-1',
    kind: i === 19 ? 'video' : 'image',
    mime: i === 19 ? 'video/mp4' : 'image/webp',
    size: 4096,
    expires_at: '2026-02-01T00:00:00Z',
  }))
  await page.route('**/api/admin/media?*', route => {
    const query = new URL(route.request().url()).searchParams
    const offset = Number(query.get('offset') ?? 0)
    const limit = Number(query.get('limit') ?? 15)
    const search = (query.get('search') ?? '').trim().toLowerCase()
    const kind = query.get('kind') ?? ''
    const filtered = mediaRows.filter(item => (!kind || item.kind === kind) && (!search || item.id.includes(search) || item.mime.includes(search)))
    return route.fulfill({ json: { items: filtered.slice(offset, offset + limit), total: filtered.length } })
  })
  await page.goto('/admin/media')
  await expect(page.locator('.admin-record')).toHaveCount(15)
  await expect(page.locator('.admin-record').last()).toHaveCSS('border-bottom-width', '0px')
  const mediaPager = page.locator('.base-pagination')
  await mediaPager.getByRole('button', { name: 'Страница 2', exact: true }).click()
  await expect(page.locator('.admin-record')).toHaveCount(5)
  await page.getByLabel('Поиск файла или пользователя').fill('video/mp4')
  await page.getByRole('button', { name: 'Найти', exact: true }).click()
  await expect(page.locator('.admin-record')).toHaveCount(1)
  await expect(mediaPager).toHaveCount(0)

  const legalRows = Array.from({ length: 18 }, (_, i) => ({
    id: `20000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
    slug: 'offer',
    title: `Редакция #${i + 1}`,
    notice: '',
    body: '<p>Текст</p>',
    effective_on: '2026-01-01',
    created_at: '2026-01-01T10:00:00Z',
    published_at: i === 0 ? '2026-01-01T12:00:00Z' : null,
  }))
  await page.route('**/api/admin/legal/offer?*', route => {
    const query = new URL(route.request().url()).searchParams
    const offset = Number(query.get('offset') ?? 0)
    const limit = Number(query.get('limit') ?? 15)
    return route.fulfill({ json: { items: legalRows.slice(offset, offset + limit), total: legalRows.length } })
  })
  await page.goto('/admin/legal')
  await expect(page.locator('.admin-record')).toHaveCount(15)
  await expect(page.locator('.admin-record').last()).toHaveCSS('border-bottom-width', '0px')
  const title = page.getByRole('textbox', { name: 'Заголовок', exact: true })
  await title.fill('Несохранённый заголовок')
  await page.getByRole('button', { name: 'Страница 2', exact: true }).click()
  await expect(page.locator('.admin-record')).toHaveCount(3)
  await expect(title).toHaveValue('Несохранённый заголовок')
})

test('installation uses one refresh action and keeps the Metrica guide collapsed after connection', async ({ page }) => {
  let connected = false
  let statusRequests = 0
  let installationRequests = 0
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/installation', route => {
    installationRequests++
    return route.fulfill({ json: { required: false, production: false, vault_available: true } })
  })
  await page.route('**/api/admin/metrica/status', route => {
    statusRequests++
    return route.fulfill({ json: { configured: connected, connected, pending: false, client_id: connected ? 'fixture' : null, counter_id: connected ? '1' : null, vault_available: true, expires_at: null } })
  })
  await page.route('**/api/admin/metrica/counters', route => route.fulfill({ json: [{ id: 1, name: 'Fixture', site: 'example.invalid', status: null }] }))
  await page.goto('/admin/setup')
  const guide = page.locator('.metrica-guide')
  const refresh = page.locator('.admin-page-header').getByRole('button', { name: 'Обновить состояние', exact: true })
  await expect(guide).toHaveAttribute('open', '')
  await expect(refresh).toBeEnabled()
  await expect(page.locator('.admin-page button[title^="Обновить"]')).toHaveCount(1)
  await guide.locator('summary').click()
  await expect(guide).not.toHaveAttribute('open', '')
  await refresh.click()
  await expect.poll(() => statusRequests).toBe(2)
  await expect.poll(() => installationRequests).toBe(2)
  await expect(refresh).toBeEnabled()
  await expect(guide).not.toHaveAttribute('open', '')
  connected = true
  await guide.locator('summary').click()
  await refresh.click()
  await expect.poll(() => statusRequests).toBe(3)
  await expect(guide).not.toHaveAttribute('open', '')
  await page.reload()
  await expect(page.getByText('Яндекс подключён', { exact: true })).toBeVisible()
  await expect(guide).not.toHaveAttribute('open', '')
})

test('Metrica configuration exists only in setup and reports refresh independently', async ({ page }) => {
  let connected = false
  let counter: string | null = null
  let reports = 0
  let counterRequests = 0
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/installation', route => route.fulfill({ json: { required: false, production: false, vault_available: true } }))
  await page.route('**/api/admin/metrica/status', route => route.fulfill({ json: { configured: connected, connected, pending: false, client_id: connected ? 'fixture' : null, counter_id: counter, vault_available: true, expires_at: null } }))
  await page.route('**/api/admin/metrica/counters', route => { counterRequests++; return route.fulfill({ json: [] }) })
  await page.route('**/api/admin/metrica/report/**', route => {
    reports++
    return route.fulfill({ json: { columns: ['visits'], totals: [42], rows: [], total_rows: 0, sampled: false, sample_share: null } })
  })
  await page.goto('/admin/metrica')
  await expect(page.getByText('Метрика не подключена.', { exact: true })).toBeVisible()
  await expect(page.locator('.metrica-guide')).toHaveCount(0)
  expect(reports).toBe(0)
  await page.getByRole('link', { name: 'Настроить Метрику' }).click()
  await expect(page).toHaveURL(/\/admin\/setup$/)
  await expect(page.locator('.metrica-guide')).toBeVisible()
  connected = true
  await page.goto('/admin/metrica')
  await expect(page.getByText('Выберите счётчик.', { exact: true })).toBeVisible()
  counter = '1'
  await page.getByRole('button', { name: 'Обновить', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Период отчёта' })).toBeVisible()
  await expect(page.locator('.metrica-metric strong')).toHaveText('42')
  await expect.poll(() => reports).toBe(2)
  await expect(page.locator('.metrica-guide')).toHaveCount(0)
  expect(counterRequests).toBe(0)
  await page.getByRole('button', { name: 'Обновить', exact: true }).click()
  await expect.poll(() => reports).toBe(4)
})

test('Metrica reports fit narrow screens and keep the applied dates until submission', async ({ page }) => {
  const overview = {
    columns: ['visits', 'users', 'pageviews', 'bounceRate', 'avgVisitDurationSeconds', 'pageDepth', 'newUsers', 'percentNewVisitors'],
    totals: [0, 0, 0, 0, 0, 0, 0, null],
    rows: [], total_rows: 0, sampled: false, sample_share: null,
  }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/installation', route => route.fulfill({ json: { required: false, production: false, vault_available: true } }))
  await page.route('**/api/admin/metrica/status', route => route.fulfill({ json: { connected: true, counter_id: '1' } }))
  await page.route('**/api/admin/metrica/report/**', route => {
    const path = new URL(route.request().url()).pathname
    return route.fulfill({ json: path.endsWith('/overview') ? overview : { ...overview, rows: [], total_rows: 0 } })
  })
  await page.setViewportSize({ width: 1298, height: 900 })
  await page.goto('/admin/metrica')
  const metrics = page.locator('.metrica-metric')
  await expect(page.getByText('За выбранный период посещений нет')).toBeVisible()
  await expect(metrics).toHaveCount(8)
  await expect.poll(async () => {
    const cells = await metrics.evaluateAll(items => items.map(item => Math.round(item.getBoundingClientRect().top)))
    return [...new Set(cells)].map(top => cells.filter(cell => cell === top).length)
  }).toEqual([4, 4])
  const audience = page.getByRole('button', { name: 'Аудитория', exact: true })
  await expect(audience).toBeEnabled()
  await audience.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Страны', exact: true })).toBeVisible()

  for (const width of [1920, 768]) {
    await page.setViewportSize({ width, height: 900 })
    expect(await page.locator('html').evaluate(element => element.scrollWidth)).toBeLessThanOrEqual(width)
  }
  await page.setViewportSize({ width: 320, height: 780 })
  await page.locator('html').evaluate(element => { element.style.fontSize = '140%' })
  const picker = page.getByLabel('Отчёт', { exact: true })
  await expect(picker).toBeVisible()
  await expect(picker).toHaveValue('countries')
  await expect(picker).toBeEnabled()
  await picker.focus()
  await expect(picker).toBeFocused()
  await picker.selectOption('overview')
  await expect(page.getByText('За выбранный период посещений нет')).toBeVisible()
  expect(await page.locator('html').evaluate(element => element.scrollWidth)).toBeLessThanOrEqual(320)

  const start = page.getByLabel('С', { exact: true })
  const end = page.getByLabel('По', { exact: true })
  const dateLabel = page.locator('.metrica-heading .metrica-muted')
  const previousPeriod = await dateLabel.textContent()
  const oldEnd = await end.inputValue()
  const newStart = new Date(Date.parse(oldEnd) - 2 * 86400000).toISOString().slice(0, 10)
  await start.fill(newStart)
  await expect(dateLabel).toHaveText(previousPeriod ?? '')
  const request = page.waitForRequest(url => {
    const parsed = new URL(url.url())
    return parsed.pathname.endsWith('/report/overview') && parsed.searchParams.get('start') === newStart
  })
  await page.getByRole('button', { name: 'Применить' }).click()
  await request
  await expect(dateLabel).not.toHaveText(previousPeriod ?? '')
  await expect(page.getByRole('button', { name: 'Скачать CSV' })).toBeEnabled()
})

test('Metrica key form accepts a Client ID without a secret', async ({ page }) => {
  const status = { configured: false, connected: false, pending: false, client_id: null, counter_id: null, vault_available: true, expires_at: null }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/installation', route => route.fulfill({ json: { required: false, production: false, vault_available: true } }))
  await page.route('**/api/admin/metrica/status', route => route.fulfill({ json: status }))
  await page.route('**/api/admin/metrica/oauth', route => {
    expect(route.request().postDataJSON()).toEqual({ client_id: 'fixture-id', password: 'fixture password' })
    return route.fulfill({ json: { ...status, configured: true, client_id: 'fixture-id' } })
  })
  await page.goto('/admin/setup')
  await page.getByLabel('Client ID', { exact: true }).fill(' fixture-id ')
  await expect(page.getByLabel('Client Secret (необязательно)', { exact: true })).toHaveValue('')
  await page.getByLabel('Пароль администратора', { exact: true }).fill('fixture password')
  await page.getByRole('button', { name: 'Сохранить OAuth' }).click()
  await expect(page.getByRole('button', { name: 'Подключить Яндекс', exact: true })).toBeVisible()
})
