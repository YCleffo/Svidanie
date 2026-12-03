import { expect, test } from '@playwright/test'
import type { AccountView, AdminAccount, AdminPage, AuditEvent } from '../shared/types/admin'

test('admin dashboard manages accounts, revokes sessions and records changes', async ({ page, request, baseURL }) => {
  const login = process.env.E2E_ADMIN_LOGIN
  const password = process.env.E2E_ADMIN_PASSWORD
  test.skip(!['svidanie-ci', 'svidanie-identity-test', 'svidanie-catalog-test', 'svidanie-ambient-visual'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || !login || !password, 'Requires isolated test account and project')
  if (!login || !password || !baseURL) throw new Error('Missing isolated test settings')
  const newLogin = `secondary-admin-${crypto.randomUUID().slice(0, 8)}`
  const newPassword = password + '-secondary'
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/admin/login')
  await page.getByLabel('Логин').fill(login)
  await page.getByLabel('Пароль').fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page.getByRole('heading', { name: 'Обзор' })).toBeVisible()
  await expect(page.getByText('Действующие сессии')).toBeVisible()
  const own = await (await page.request.get('/api/auth/me')).json() as AccountView
  await page.getByRole('link', { name: 'Администраторы' }).click()
  await page.getByLabel('Новый логин').fill(newLogin)
  await page.getByLabel('Новый пароль').fill(newPassword)
  await page.getByRole('button', { name: 'Создать администратора' }).click()
  await expect(page.getByText('Администратор создан.')).toBeVisible()
  const list = await (await page.request.get('/api/admin/accounts')).json() as AdminPage<AdminAccount>
  const target = list.items.find(account => account.login === newLogin)
  if (!target) throw new Error('Account not created')
  expect(target).not.toHaveProperty('password_hash')
  const self = await page.request.patch('/api/admin/accounts/' + own.id, { headers: { Origin: baseURL }, data: { active: false } })
  expect(self.status()).toBe(409)
  const duplicate = await page.request.post('/api/admin/accounts', { headers: { Origin: baseURL }, data: { login: newLogin, password: newPassword } })
  expect(duplicate.status()).toBe(409)
  const loggedIn = await request.post('/api/auth/login', { headers: { Origin: baseURL }, data: { login: newLogin, password: newPassword } })
  expect(loggedIn.ok()).toBeTruthy()
  expect((await request.get('/api/auth/me')).ok()).toBeTruthy()
  const record = page.locator('.admin-record').filter({ hasText: newLogin })
  await record.getByRole('button', { name: 'Отключить' }).click()
  await page.getByRole('button', { name: 'Подтвердить' }).click()
  await expect(record.getByText('Отключён')).toBeVisible()
  expect((await request.get('/api/auth/me')).status()).toBe(401)
  await record.getByRole('button', { name: 'Включить' }).click()
  await page.getByRole('button', { name: 'Подтвердить' }).click()
  await expect(record.getByText('Активен')).toBeVisible()
  expect((await request.get('/api/auth/me')).status()).toBe(401)
  await page.getByRole('link', { name: 'Журнал изменений' }).click()
  await expect(page.getByRole('article').filter({ hasText: newLogin }).getByText('Доступ отключён')).toBeVisible()
  await expect(page.getByRole('article').filter({ hasText: newLogin }).getByText('Доступ включён')).toBeVisible()
  const audit = await (await page.request.get('/api/admin/audit')).json() as AdminPage<AuditEvent>
  expect(audit.items.filter(event => event.target === target.id).map(event => event.action)).toEqual(expect.arrayContaining(['account.created', 'account.disabled', 'account.enabled']))
  expect(JSON.stringify(audit)).not.toContain(newPassword)
  await page.getByRole('link', { name: 'Шаблоны и категории' }).click()
  await expect(page.getByRole('heading', { name: 'Категории', exact: true })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})
