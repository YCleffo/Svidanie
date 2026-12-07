import { expect, test } from '@playwright/test'

test('anonymous admin access is denied', async ({ page, request }) => {
  expect((await request.get('/api/auth/me')).status()).toBe(401)
  await page.goto('/admin')
  await expect(page).toHaveURL(/\/admin\/login$/)
  await expect(page.getByRole('heading', { name: 'Вход в управление' })).toBeVisible()
})

test('administrator session and logout', async ({ page, request, baseURL }) => {
  const login = process.env.E2E_ADMIN_LOGIN
  const password = process.env.E2E_ADMIN_PASSWORD
  test.skip(!['svidanie-ci', 'svidanie-identity-test', 'svidanie-catalog-test', 'svidanie-ambient-visual'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || !login || !password, 'Requires isolated test account and project')
  if (!login || !password || !baseURL) throw new Error('Missing isolated test settings')

  const denied = await request.post('/api/auth/login', {
    headers: { Origin: 'https://other.invalid' }, data: { login, password },
  })
  expect(denied.status()).toBe(403)
  await page.goto('/admin/login')
  await page.getByLabel('Логин').fill(login)
  await page.getByLabel('Пароль', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('heading', { name: 'Обзор', exact: true })).toBeVisible()
  const cookies = await page.context().cookies()
  const session = cookies.find(cookie => cookie.name === 'platform_session')
  expect(session?.httpOnly).toBe(true)
  expect(session?.sameSite).toBe('Strict')
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Обзор', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Выйти' }).click()
  await expect(page).toHaveURL(/\/admin\/login$/)
  expect((await page.request.get('/api/auth/me')).status()).toBe(401)
  if (!session) throw new Error('No session cookie')
  expect((await request.get('/api/auth/me', { headers: { Cookie: 'platform_session=' + session.value } })).status()).toBe(401)
})
