import { expect, test } from '@playwright/test'

const key = 'loventra:constructor-draft:v1'

test('restores guest text, template, theme and wizard step after reload', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: 'Шалфей', exact: true }).click()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByLabel('Послание', { exact: true }).fill('Сохраняемый текст')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect(page.getByText('Черновик сохранён в этой вкладке.')).toBeVisible()
  await page.reload()
  await expect(page.getByText('Черновик восстановлен.', { exact: true })).toBeVisible()
  await expect(page.locator('[aria-current=step]')).toHaveText(/Предпросмотр/)
  await page.getByRole('button', { name: 'Назад', exact: true }).click()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('Саша')
  await expect(page.getByLabel('Послание', { exact: true })).toHaveValue('Сохраняемый текст')
  await page.getByRole('button', { name: 'Назад', exact: true }).click()
  await expect(page.getByRole('button', { name: 'День рождения', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('button', { name: 'Шалфей', exact: true })).toHaveAttribute('aria-pressed', 'true')
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Начать заново' }).click()
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toBeNull()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('')
})

test('never serializes PIN answer and requests it again after reload', async ({ page }) => {
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByRole('button', { name: 'Код из цифр' }).click()
  await page.getByLabel('Вопрос').fill('Какой код?')
  await page.getByLabel('Правильный ответ (только цифры)').fill('54872913')
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('Какой код?')
  expect(await page.evaluate(k => sessionStorage.getItem(k), key)).not.toContain('54872913')
  page.on('dialog', dialog => dialog.accept())
  await page.reload()
  await expect(page.getByText(/Введите PIN-код заново/)).toBeVisible()
  await expect(page.getByLabel('Правильный ответ (только цифры)')).toHaveValue('')
  await expect(page.getByLabel('Вопрос')).toHaveValue('Какой код?')
})

test('does not expose a saved draft to another creator in the same tab', async ({ page }) => {
  let creator = 'test-creator-a'
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: creator, display_name: creator, username: null } }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Личное имя')
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('Личное имя')
  creator = 'test-creator-b'
  await page.reload()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('')
  expect(await page.evaluate(k => sessionStorage.getItem(k), key)).not.toContain('Личное имя')
})

test('recovers text without silently dropping local files', async ({ page }) => {
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.locator('input[type=file]').first().setInputFiles({
    name: 'test.png',
    mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aY1sAAAAASUVORK5CYII=', 'base64'),
  })
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('"needsFiles":true')
  expect(await page.evaluate(k => sessionStorage.getItem(k), key)).not.toContain('blob:')
  page.on('dialog', dialog => dialog.accept())
  await page.reload()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('Саша')
  await expect(page.getByRole('button', { name: 'Подтвердить текущие вложения' })).toBeVisible()
  await page.getByLabel('Послание', { exact: true }).fill('Изменение после восстановления')
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('"needsFiles":true')
  await page.getByRole('button', { name: 'Подтвердить текущие вложения' }).click()
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('"needsFiles":false')
})

test('corrupt recovery data does not prevent editing and saving a new draft', async ({ page }) => {
  await page.goto('/constructor')
  await page.addInitScript(k => sessionStorage.setItem(k, '{invalid'), key)
  await page.reload()
  await expect(page.getByText(/Предыдущий черновик повреждён/)).toBeVisible()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Новый черновик')
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('Новый черновик')
})

test('clears recovery after successful server save', async ({ page }) => {
  await page.route('**/api/identity/me', route => route.fulfill({ json: { id: 'test-creator', display_name: 'Тест', username: null } }))
  await page.route('**/api/media', route => route.fulfill({ json: [] }))
  await page.route('**/api/invitations', route => route.fulfill({ status: 201, json: { id: 'test-invitation' } }))
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('Саша')
  await page.getByRole('button', { name: 'Сохранить открытку' }).click()
  await expect(page.getByText('Открытка сохранена.', { exact: true })).toBeVisible()
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toBeNull()
})

test('preserves recipient and message when the stored template version is obsolete', async ({ page }) => {
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByLabel('Послание', { exact: true }).fill('Старое послание')
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('Старое послание')
  await page.addInitScript(k => {
    const data = JSON.parse(sessionStorage.getItem(k)!)
    data.value.version = -1
    sessionStorage.setItem(k, JSON.stringify(data))
  }, key)
  await page.reload()
  await expect(page.getByText(/Шаблон изменился/)).toBeVisible()
  await expect(page.getByLabel('Имя получателя')).toHaveValue('Саша')
  await expect(page.getByLabel('Послание', { exact: true })).toHaveValue('Старое послание')
})

test('does not overwrite a saved draft when account verification fails', async ({ page }) => {
  let failed = false
  await page.route('**/api/identity/me', route => route.fulfill({ status: failed ? 503 : 401, json: {} }))
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Сохранённое имя')
  await expect.poll(() => page.evaluate(k => sessionStorage.getItem(k), key)).toContain('Сохранённое имя')
  const original = await page.evaluate(k => JSON.parse(sessionStorage.getItem(k)!).value, key)
  failed = true
  await page.reload()
  await expect(page.getByText('Автосохранение недоступно', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByLabel('Имя получателя').fill('Новое имя')
  expect(await page.evaluate(k => JSON.parse(sessionStorage.getItem(k)!).value, key)).toEqual(original)
})
