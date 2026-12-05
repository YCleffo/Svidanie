import { expect, test } from '@playwright/test'

const routes = ['','/accounts','/audit','/branding','/catalog','/community','/creators','/invitations','/legal','/media','/metrica','/operations','/payments','/stars','/support']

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
      await expect(header.locator('p'), path).toBeVisible()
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
    { path: 'media', empty: 'Файлов пока нет.', data: [] },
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
