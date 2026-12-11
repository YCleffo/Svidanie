import { expect, test } from '@playwright/test'

test('public purchase information and four published document routes load without login', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 })
  await page.goto('/purchase')
  await expect(page.getByRole('heading', { name: 'Тарифы и условия покупки' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Публикация', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Открыть конструктор' })).toHaveAttribute('href', '/constructor')
  for (const slug of ['offer', 'privacy', 'cookies', 'consent']) {
    const response = await page.goto('/' + slug)
    expect(response?.ok()).toBe(true)
    await expect(page.locator('.legal-article h1')).toBeVisible()
    await expect(page.locator('.legal-body')).not.toBeEmpty()
    await expect(page.getByRole('link', { name: 'Ссылка на эту редакцию' })).toHaveAttribute('href', /revision=/)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  }
})

test('mobile legal editor inserts a variable at the caret and previews safe formatted content', async ({ page }) => {
  const login = process.env.E2E_ADMIN_LOGIN
  const password = process.env.E2E_ADMIN_PASSWORD
  expect(login, 'isolation administrator login').toBeTruthy()
  expect(password, 'isolation administrator password').toBeTruthy()
  const base = process.env.E2E_BASE_URL ?? 'http://127.0.0.1:8077'
  const authorized = await page.request.post('/api/auth/login', {
    headers: { Origin: new URL(base).origin }, data: { login, password },
  })
  expect(authorized.ok()).toBe(true)
  await page.setViewportSize({ width: 320, height: 850 })
  await page.goto('/admin/legal')
  const editor = page.getByRole('textbox', { name: 'Текст документа', exact: true })
  await expect(editor).toBeVisible()
  await editor.fill('Начало конец')
  await editor.press('Home')
  for (let i = 0; i < 7; i++) await editor.press('ArrowRight')
  await page.getByRole('button', { name: 'Вставить переменную' }).click()
  await page.getByRole('textbox', { name: 'Поиск переменных' }).fill('Название сервиса')
  await page.getByRole('button', { name: 'Название сервиса', exact: true }).click()
  await expect(editor).toHaveText('Начало [[brand]]конец')
  await editor.press('End')
  await editor.evaluate((element) => {
    const clipboardData = new DataTransfer()
    clipboardData.setData('text/html', '<p><strong>Форматированный текст</strong></p><script>drop</script>')
    clipboardData.setData('text/plain', 'Форматированный текст')
    element.dispatchEvent(new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }))
  })
  await expect(editor.locator('strong')).toHaveText('Форматированный текст')
  await page.getByRole('button', { name: 'Предпросмотр и проверка' }).click()
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр и проверка' })
  await expect(dialog.locator('.legal-body strong')).toHaveText('Форматированный текст')
  await expect(dialog.locator('.legal-body')).not.toContainText('[[brand]]')
  await expect(dialog.locator('.legal-body script')).toHaveCount(0)
  await page.addStyleTag({ content: 'html { font-size: 140%; }' })
  expect(await dialog.evaluate(el => el.scrollWidth)).toBeLessThanOrEqual(320)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
})
