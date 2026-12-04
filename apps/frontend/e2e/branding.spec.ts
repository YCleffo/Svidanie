import { expect, test } from '@playwright/test'
import { neutralBranding, type BrandingView } from '../shared/types/branding'

test('public branding is neutral and administrative settings require authentication', async ({ request, baseURL }) => {
  const result = await request.get('/api/branding')
  expect(result.ok()).toBeTruthy()
  expect(await result.json()).not.toHaveProperty('updated_by')
  expect((await request.get('/api/admin/branding')).status()).toBe(401)
  expect((await request.put('/api/admin/branding', { headers: { Origin: baseURL ?? '' }, data: { revision: 1 } })).status()).toBe(401)
})

test('administrator updates branding, SSR and feature flag without rebuild', async ({ page, request, baseURL }) => {
  const login = process.env.E2E_ADMIN_LOGIN
  const password = process.env.E2E_ADMIN_PASSWORD
  test.skip(!['svidanie-ci', 'svidanie-identity-test', 'svidanie-catalog-test', 'svidanie-ambient-visual'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || !login || !password, 'Requires isolated test account and project')
  if (!login || !password || !baseURL) throw new Error('Missing isolated test settings')
  await page.goto('/admin/login')
  await page.getByLabel('Логин').fill(login)
  await page.getByLabel('Пароль').fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page).toHaveURL(/\/admin$/)
  const original = await (await page.request.get('/api/admin/branding')).json() as BrandingView
  try {
    await page.getByRole('link', { name: 'Настройки бренда' }).click()
    await page.getByLabel('Название сервиса').fill('Тестовый бренд')
    await page.getByLabel('SEO-заголовок').fill('Тестовый SEO')
    await page.getByLabel('Описание').fill('Тестовое описание')
    await page.getByLabel('Контактный email').fill('test@example.com')
    await page.getByLabel('Telegram поддержки (username)').fill('@Lovrenta_test_support')
    await page.getByLabel(/^Логотип/).fill('https://example.com/custom-logo.svg')
    await page.getByLabel(/^Favicon/).fill('https://example.com/custom-icon.svg')
    await page.getByLabel('Свидание — видео').fill('https://example.com/demo.webm')
    await page.getByLabel('День рождения — видео').fill('')
    await page.getByRole('switch', { name: 'Мультимедиа в конструкторе' }).focus()
    if (original.mediaEnabled) await page.keyboard.press('Space')
    await page.getByRole('button', { name: 'Сохранить' }).click()
    await expect(page.getByText('Настройки сохранены.')).toBeVisible()
    const actual = await (await request.get('/api/branding')).json()
    expect(actual).toMatchObject({ name: 'Тестовый бренд', seoTitle: 'Тестовый SEO', mediaEnabled: false, logoUrl: 'https://example.com/custom-logo.svg', faviconUrl: 'https://example.com/custom-icon.svg' })
    expect(actual.landingVideos).toMatchObject({ meeting: 'https://example.com/demo.webm', birthday: null })
    await page.goto('/date')
    await expect(page.locator('.occasion-demo video')).toHaveAttribute('src', 'https://example.com/demo.webm')
    await page.goto('/birthday')
    await expect(page.locator('.occasion-demo')).toHaveCount(0)
    const stale = await page.request.put('/api/admin/branding', { headers: { Origin: baseURL }, data: original })
    expect(stale.status()).toBe(409)
    const audit = await (await page.request.get('/api/admin/audit')).json()
    expect(audit.items).toEqual(expect.arrayContaining([expect.objectContaining({ action: 'branding.updated' })]))
    const foreign = await page.request.put('/api/admin/branding', { headers: { Origin: 'https://other.invalid' }, data: original })
    expect(foreign.status()).toBe(403)
    const html = await (await request.get('/')).text()
    expect(html).toContain('Тестовый SEO')
    expect(html).toContain('Тестовый бренд')
    await page.goto('/')
    await expect(page).toHaveTitle('Тестовый SEO')
    await expect(page.locator('.site-header img.brand-icon')).toHaveAttribute('src', 'https://example.com/custom-logo.svg')
    await expect(page.locator('.footer-brand img')).toHaveAttribute('src', 'https://example.com/custom-logo.svg')
    await expect(page.locator('link[rel="icon"]')).toHaveAttribute('href', 'https://example.com/custom-icon.svg')
    await expect(page.locator('.site-header .brand-name')).toHaveCount(0)
    await expect(page.locator('.site-header img.brand-icon')).toHaveAttribute('alt', 'Тестовый бренд')
    await expect(page.getByRole('link', { name: 'test@example.com' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Поддержка в Telegram' })).toHaveAttribute('href', 'https://t.me/Lovrenta_test_support')
    await page.goto('/constructor')
    await page.getByRole('button', { name: 'Далее' }).click()
    await expect(page.getByRole('button', { name: 'Выбрать файл' })).toHaveCount(0)
  } finally {
    const current = await (await page.request.get('/api/admin/branding')).json() as BrandingView
    const restored = await page.request.put('/api/admin/branding', { headers: { Origin: baseURL }, data: { ...original, revision: current.revision } })
    expect(restored.ok()).toBeTruthy()
  }
})


test('branding editor preserves existing global accent without exposing an ambiguous color field', async ({ page }) => {
  const branding: BrandingView = { ...neutralBranding(), primaryColor: '#654789', revision: 1 }
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'synthetic', login: 'test-admin', role: 'admin' } }))
  await page.route('**/api/admin/branding', async route => {
    if (route.request().method() === 'PUT') {
      const body = route.request().postDataJSON() as BrandingView
      expect(body.primaryColor).toBe(branding.primaryColor)
      expect(body.name).toBe('Тестовый бренд')
      await route.fulfill({ json: { ...body, revision: 2 } })
    } else await route.fulfill({ json: branding })
  })
  await page.goto('/admin/branding')
  await expect(page.getByLabel('Название сервиса')).toHaveValue('Lovrenta')
  await expect(page.locator('input[type="color"]')).toHaveCount(0)
  await page.getByLabel('Название сервиса').fill('Тестовый бренд')
  await page.getByRole('button', { name: 'Сохранить', exact: true }).click()
  await expect(page.getByText('Настройки сохранены.')).toBeVisible()
})
