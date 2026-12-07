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
  await page.getByLabel('Пароль', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page.getByRole('heading', { name: 'Обзор' })).toBeVisible()
  await expect(page.getByText('Действующие сессии')).toBeVisible()
  const own = await (await page.request.get('/api/auth/me')).json() as AccountView
  await page.getByRole('link', { name: 'Администраторы' }).click()
  await page.getByLabel('Новый логин').fill(newLogin)
  await page.getByLabel('Новый пароль', { exact: true }).fill(newPassword)
  await page.getByRole('button', { name: 'Создать администратора' }).click()
  await expect(page.getByText('Администратор создан.')).toBeVisible()
  const list = await (await page.request.get('/api/admin/accounts')).json() as AdminPage<AdminAccount>
  const target = list.items.find(account => account.login === newLogin)
  if (!target) throw new Error('Account not created')
  expect(target).not.toHaveProperty('password_hash')
  const self = await page.request.patch('/api/admin/accounts/' + own.id, { headers: { Origin: baseURL }, data: { active: false, current_password: password } })
  expect(self.status()).toBe(409)
  const duplicate = await page.request.post('/api/admin/accounts', { headers: { Origin: baseURL }, data: { login: newLogin, password: newPassword } })
  expect(duplicate.status()).toBe(409)
  const loggedIn = await request.post('/api/auth/login', { headers: { Origin: baseURL }, data: { login: newLogin, password: newPassword } })
  expect(loggedIn.ok()).toBeTruthy()
  expect((await request.get('/api/auth/me')).ok()).toBeTruthy()
  const record = page.locator('.admin-record').filter({ hasText: newLogin })
  await record.getByRole('button', { name: 'Отключить' }).click()
  await page.getByLabel('Ваш текущий пароль', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Подтвердить' }).click()
  await expect(record.getByText('Отключён')).toBeVisible()
  expect((await request.get('/api/auth/me')).status()).toBe(401)
  await record.getByRole('button', { name: 'Включить' }).click()
  await page.getByLabel('Ваш текущий пароль', { exact: true }).fill(password)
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

test('account pagination and row actions reflect the actual record count', async ({ page }) => {
  const own = { id: 'own', login: 'admin', active: true, locked_until: null }
  const other = { id: 'other', login: 'secondary', active: true, locked_until: null }
  let accounts = [own]
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: own.id, login: own.login, role: 'admin' } }))
  await page.route('**/api/admin/accounts?*', route => {
    const query = new URL(route.request().url()).searchParams
    const offset = Number(query.get('offset'))
    const limit = Number(query.get('limit'))
    return route.fulfill({ json: { total: accounts.length, items: accounts.slice(offset, offset + limit) } })
  })
  await page.route('**/api/admin/accounts/other', async route => {
    if (route.request().method() === 'PUT') {
      expect(route.request().postDataJSON()).toEqual({ login: 'renamed', current_password: 'fixture-password' })
      other.login = 'renamed'
      await route.fulfill({ json: other })
    } else if (route.request().method() === 'DELETE') {
      accounts = accounts.filter(row => row.id !== other.id)
      await route.fulfill({ status: 204 })
    } else {
      await route.abort()
    }
  })
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/admin/accounts')
  const panel = page.locator('.account-list')
  const ownRow = panel.locator('.account-record').filter({ hasText: 'admin' })
  await expect(ownRow).toBeVisible()
  await expect(panel.locator('.base-pagination')).toHaveCount(0)
  await expect(ownRow.getByRole('button')).toHaveCount(1)
  await expect(ownRow.getByRole('button', { name: 'Редактировать' })).toBeVisible()
  const background = await ownRow.evaluate(el => getComputedStyle(el).backgroundColor)
  await ownRow.hover()
  await expect(ownRow).toHaveCSS('background-color', background)
  await expect(ownRow).toHaveCSS('padding-left', '12px')
  await expect(panel).toHaveCSS('padding-left', '10px')

  accounts = [own, other, ...Array.from({ length: 120 }, (_, i) => ({ ...other, id: 'fake-' + i, login: 'test-' + i }))]
  await page.reload()
  await expect(panel.locator('.account-record')).toHaveCount(15)
  const pager = panel.locator('.base-pagination')
  await expect(pager.getByRole('navigation')).toBeVisible()
  await expect(pager.getByText('…')).toBeVisible()
  await pager.getByRole('button', { name: 'Следующая страница' }).click()
  await expect(pager.getByRole('button', { name: 'Страница 2', exact: true })).toHaveAttribute('aria-current', 'page')
  await expect(panel.locator('.account-record').first()).toContainText('test-13')
  await pager.getByRole('combobox').selectOption('100')
  await expect(panel.locator('.account-record')).toHaveCount(100)
  const record = panel.locator('.account-record').filter({ hasText: 'secondary' })
  await record.getByRole('button', { name: 'Редактировать' }).click()
  await page.getByRole('dialog').getByLabel('Логин', { exact: true }).fill('renamed')
  await page.getByLabel('Ваш текущий пароль', { exact: true }).fill('fixture-password')
  await page.getByRole('button', { name: 'Сохранить', exact: true }).click()
  const renamed = panel.locator('.account-record').filter({ hasText: 'renamed' })
  await expect(renamed).toBeVisible()
  await renamed.getByRole('button', { name: 'Удалить' }).click()
  await page.getByLabel('Ваш текущий пароль', { exact: true }).fill('fixture-password')
  await page.getByRole('button', { name: 'Подтвердить' }).click()
  await expect(renamed).toHaveCount(0)
})

test('administrator reset discloses a temporary credential only in its result dialog', async ({ page }) => {
  const own = { id: 'own', login: 'admin', active: true, locked_until: null }
  const other = { id: 'other', login: 'secondary', active: true, locked_until: null, telegram_linked: false, must_change_password: false }
  const temporary = crypto.randomUUID()
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: own.id, login: own.login, role: 'admin' } }))
  await page.route('**/api/admin/accounts?*', route => route.fulfill({ json: { total: 2, items: [own, other] } }))
  await page.route('**/api/admin/accounts/other/reset-password', async route => {
    expect(route.request().method()).toBe('POST')
    other.must_change_password = true
    await route.fulfill({ json: { delivery: 'screen', temporary_password: temporary, expires_at: '2099-01-01T00:00:00Z' } })
  })
  await page.goto('/admin/accounts')
  const row = page.locator('.account-record').filter({ hasText: 'secondary' })
  await row.getByRole('button', { name: 'Сбросить пароль', exact: true }).click()
  const reset = page.getByRole('dialog', { name: 'Сброс пароля' })
  await reset.getByLabel('Ваш текущий пароль', { exact: true }).fill(crypto.randomUUID())
  await reset.getByRole('button', { name: 'Подтвердить' }).click()
  const result = page.getByRole('dialog', { name: 'Временный пароль' })
  await expect(result.getByLabel('Временный пароль', { exact: true })).toHaveValue(temporary)
  await expect(result.locator('.copy-control .copy-icon svg')).toBeVisible()
  await result.getByRole('button', { name: 'Готово' }).click()
  await expect(page.locator('.copy-field')).toHaveCount(0)
  await expect(row).toContainText('требуется смена пароля')
})

test('temporary administrator login requires password change before navigation', async ({ page }) => {
  const temporary = crypto.randomUUID()
  const replacement = crypto.randomUUID()
  let session = false
  await page.route('**/api/auth/me', route => session ? route.fulfill({ json: { id: 'temp', login: 'secondary', role: 'admin', must_change_password: true } }) : route.fulfill({ status: 401, json: { detail: 'Unauthenticated' } }))
  await page.route('**/api/auth/login', route => {
    session = true
    return route.fulfill({ json: { id: 'temp', login: 'secondary', role: 'admin', must_change_password: true } })
  })
  await page.route('**/api/auth/change-password', route => {
    expect(route.request().postDataJSON()).toEqual({ current_password: temporary, new_password: replacement })
    session = false
    return route.fulfill({ json: { id: 'temp', login: 'secondary', role: 'admin', must_change_password: false } })
  })
  await page.goto('/admin/login')
  await page.getByLabel('Логин', { exact: true }).fill('secondary')
  await page.getByLabel('Пароль', { exact: true }).fill(temporary)
  await page.getByRole('button', { name: 'Войти', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Смена пароля' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Смена пароля' })).toBeVisible()
  await page.getByLabel('Временный пароль', { exact: true }).fill(temporary)
  await page.getByLabel('Новый пароль', { exact: true }).fill(replacement)
  await page.getByLabel('Повторите новый пароль', { exact: true }).fill(replacement)
  await page.getByRole('button', { name: 'Сохранить новый пароль' }).click()
  await expect(page.getByRole('heading', { name: 'Вход в управление' })).toBeVisible()
  await expect(page).toHaveURL(/\/admin\/login$/)
})
