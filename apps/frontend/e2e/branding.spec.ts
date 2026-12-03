import { expect, test } from '@playwright/test'
import type { BrandingView } from '../shared/types/branding'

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
    await page.getByRole('switch', { name: 'Мультимедиа в конструкторе' }).focus()
    if (original.mediaEnabled) await page.keyboard.press('Space')
    await page.getByRole('button', { name: 'Сохранить' }).click()
    await expect(page.getByText('Настройки сохранены.')).toBeVisible()
    const actual = await (await request.get('/api/branding')).json()
    expect(actual).toMatchObject({ name: 'Тестовый бренд', seoTitle: 'Тестовый SEO', mediaEnabled: false })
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
    const wordmark = page.locator('.site-header .brand-name')
    await expect(wordmark).toHaveText('Тестовый бренд')
    await expect(wordmark).toHaveCSS('font-family', /Fredoka Variable.*Nunito Variable/)
    expect(await wordmark.evaluate(async element => (await document.fonts.load('550 28px "Nunito Variable"', element.textContent ?? '')).length)).toBeGreaterThan(0)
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
