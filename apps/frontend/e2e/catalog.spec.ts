import { expect, test } from '@playwright/test'
import type { AdminCatalog, AdminTemplate, Category, PublicCatalog, TemplateVersion } from '../shared/types/catalog'

test('catalog draft, publication, version history and category visibility', async ({ page, request, baseURL }) => {
  const login = process.env.E2E_ADMIN_LOGIN
  const password = process.env.E2E_ADMIN_PASSWORD
  test.skip(!login || !password || !['svidanie-identity-test', 'svidanie-ci', 'svidanie-catalog-test'].includes(process.env.IDENTITY_TEST_PROJECT ?? ''), 'Requires isolated database')
  if (!login || !password || !baseURL) throw new Error('Missing isolated settings')
  const suffix = crypto.randomUUID().slice(0, 8)
  const categoryId = `test-anniversary-${suffix}`
  const templateId = `test-anniversary-card-${suffix}`
  const categoryLabel = `Test anniversary ${suffix}`
  await page.goto('/admin/login')
  await page.getByLabel('Логин').fill(login)
  await page.getByLabel('Пароль').fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await page.getByRole('link', { name: 'Шаблоны и категории' }).click()
  await page.getByRole('button', { name: 'Добавить категорию' }).click()
  await page.getByLabel('Код категории').fill(categoryId)
  await page.getByLabel('Название категории').fill(categoryLabel)
  await page.getByLabel('Описание категории').fill('Проверка каталога')
  await page.getByRole('button', { name: 'Сохранить категорию' }).click()
  await expect(page.getByText('Категория сохранена.')).toBeVisible()
  await page.getByRole('button', { name: 'Добавить шаблон' }).click()
  await page.getByLabel('Код шаблона').fill(templateId)
  await page.getByRole('combobox', { name: 'Категория', exact: true }).selectOption(categoryId)
  await page.getByLabel('Название шаблона').fill('Проверочный шаблон')
  await page.getByLabel('Заголовок открытки').fill('Первый заголовок')
  await page.getByLabel('Текст по умолчанию').fill('Первый текст')
  await page.getByRole('combobox', { name: 'Анимация', exact: true }).selectOption('fade')
  await page.getByRole('button', { name: 'Сохранить черновик' }).click()
  await expect(page.getByText('Черновик сохранён.')).toBeVisible()
  const read = async () => (await (await request.get('/api/catalog')).json()) as PublicCatalog
  const find = async () => (await read()).templates.find(item => item.id === templateId)
  expect(await find()).toBeUndefined()
  await page.getByRole('button', { name: 'Опубликовать сохранённый черновик' }).click()
  await expect(page.getByText('Версия опубликована.')).toBeVisible()
  expect((await find())?.version).toBe(1)
  expect((await find())?.content.title).toBe('Первый заголовок')
  const before = await (await page.request.get('/api/admin/catalog')).json() as AdminCatalog
  const original = before.templates.find(item => item.id === templateId)
  if (!original) throw new Error('Missing template')
  await page.getByLabel('Заголовок открытки').fill('Второй заголовок')
  await page.getByRole('button', { name: 'Сохранить черновик' }).click()
  await expect(page.getByText('Черновик сохранён.')).toBeVisible()
  expect((await find())?.content.title).toBe('Первый заголовок')
  const stale = await page.request.put('/api/admin/catalog/templates/' + original.id, { headers: { Origin: baseURL }, data: { revision: original.revision, content: original.content } })
  expect(stale.status()).toBe(409)
  await page.getByRole('button', { name: 'Опубликовать сохранённый черновик' }).click()
  await expect(page.getByText('Версия опубликована.')).toBeVisible()
  expect((await find())?.version).toBe(2)
  const versions = await (await page.request.get('/api/admin/catalog/templates/' + original.id + '/versions')).json() as TemplateVersion[]
  expect(versions.map(item => [item.version, item.content.title])).toEqual([[2, 'Второй заголовок'], [1, 'Первый заголовок']])
  await page.goto('/constructor')
  await page.getByRole('button', { name: categoryLabel, exact: true }).click()
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
  await expect(page.getByRole('heading', { name: 'Второй заголовок' })).toBeVisible()
  await expect(page.locator('.invitation-card')).toHaveAttribute('data-animation', 'fade')
  const category = before.categories.find(item => item.id === categoryId)
  if (!category) throw new Error('Missing category')
  const { id, ...categoryData } = category
  const hidden = await page.request.put('/api/admin/catalog/categories/' + id, { headers: { Origin: baseURL }, data: { ...categoryData, enabled: false } })
  expect(hidden.ok()).toBeTruthy()
  expect(await find()).toBeUndefined()
  const updated = await hidden.json() as Category
  const { id: updatedId, ...updatedData } = updated
  expect((await page.request.put('/api/admin/catalog/categories/' + updatedId, { headers: { Origin: baseURL }, data: { ...updatedData, enabled: true } })).ok()).toBeTruthy()
  const current = ((await (await page.request.get('/api/admin/catalog')).json()) as AdminCatalog).templates.find(item => item.id === original.id) as AdminTemplate
  expect((await page.request.post('/api/admin/catalog/templates/' + current.id + '/unpublish', { headers: { Origin: baseURL }, data: { revision: current.revision } })).ok()).toBeTruthy()
  expect(await find()).toBeUndefined()
  expect((await request.get('/api/admin/catalog')).status()).toBe(401)
})
