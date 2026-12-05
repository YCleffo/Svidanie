import { expect, test } from '@playwright/test'
import type { PublicCatalog } from '../shared/types/catalog'

test('admin configures and publishes ambient policy', async ({ page, request, baseURL }) => {
  const login = process.env.E2E_ADMIN_LOGIN
  const password = process.env.E2E_ADMIN_PASSWORD
  test.skip(!['svidanie-ambient-visual', 'svidanie-identity-test', 'svidanie-ci'].includes(process.env.IDENTITY_TEST_PROJECT ?? '') || !baseURL || !login || !password, 'Isolated ambient stack only')
  if (!login || !password) throw new Error('Missing isolated admin settings')
  await page.goto('/admin/login')
  await page.getByLabel('Логин').fill(login)
  await page.getByLabel('Пароль', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await page.getByRole('link', { name: 'Шаблоны и категории' }).click()
  await page.getByRole('button', { name: 'Добавить шаблон' }).click()
  const id = 'ambient-check-' + Date.now()
  await page.getByLabel('Код шаблона').fill(id)
  await page.getByRole('combobox', { name: 'Категория', exact: true }).selectOption('meeting')
  await page.getByLabel('Название шаблона').fill('Ambient acceptance')
  await page.getByLabel('Заголовок открытки').fill('Ambient acceptance')
  await page.getByLabel('Текст по умолчанию').fill('Testing ambient policy')
  await page.getByRole('switch', { name: 'Снег', exact: true }).check()
  await page.getByRole('switch', { name: 'Лепестки', exact: true }).check()
  await page.getByRole('button', { name: 'Снег', exact: true }).click()
  await page.getByLabel('Максимальная плотность').fill('2')
  await page.locator('.ambient-editor').getByRole('button', { name: 'Холодная', exact: true }).click()
  await page.getByRole('button', { name: 'Сохранить черновик' }).click()
  await expect(page.getByText('Черновик сохранён.')).toBeVisible()
  await page.getByRole('button', { name: 'Опубликовать сохранённый черновик' }).click()
  await expect(page.getByText('Версия опубликована.')).toBeVisible()
  const catalog = await (await request.get('/api/catalog')).json() as PublicCatalog
  const template = catalog.templates.find(item => item.id === id)
  expect(template?.content.background?.default.effect).toBe('snow')
  expect(template?.content.background?.default.palette).toBe('cool')
  expect(template?.content.background?.effects).toEqual(['none', 'snow', 'petals'])
  expect(template?.content.background?.max_density).toBe(2)
  await page.getByRole('button', { name: 'Снять с публикации' }).click()
  await expect(page.getByText('Шаблон снят с публикации.')).toBeVisible()
})
