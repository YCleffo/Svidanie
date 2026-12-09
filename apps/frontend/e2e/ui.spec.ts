import { expect, test } from '@playwright/test'

test('component controls and accessible dialog', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/ui')
  const toggle = page.getByRole('switch', { name: 'Анимация' })
  await expect(toggle).toBeChecked()
  await toggle.focus()
  await page.keyboard.press('Space')
  await expect(toggle).not.toBeChecked()
  const opener = page.getByRole('button', { name: 'Открыть окно' })
  await opener.click()
  await expect(page.getByRole('dialog', { name: 'Пример диалога' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).not.toBeVisible()
  await expect(opener).toBeFocused()
  await page.getByRole('button', { name: 'Показать уведомление' }).click()
  await expect(page.getByText('Настройки применены к примеру.')).toBeVisible()
  await page.getByRole('button', { name: 'Скрыть уведомление' }).click()
  await expect(page.getByText('Настройки применены к примеру.')).not.toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('local image preview rejects mismatched files and clears object URL', async ({ page }) => {
  // Inspect the server-rendered control before Nuxt can attach the file handler.
  const scripts = /\/_nuxt\/.*\.js(?:\?|$)/
  let resumeScripts!: () => void
  const pendingScripts = new Promise<void>(resolve => { resumeScripts = resolve })
  await page.route(scripts, async route => {
    await pendingScripts
    await route.continue()
  })
  const input = page.getByLabel('Медиафайл')
  const picker = page.locator('.media-picker')
  try {
    await page.goto('/ui', { waitUntil: 'commit' })
    await expect(input).toBeDisabled()
    await expect(picker.getByRole('button', { name: 'Выбрать файл' })).toBeDisabled()
  } finally {
    resumeScripts()
  }
  // setInputFiles bypasses disabled-state actionability.
  await expect(input).toBeEnabled()
  await input.setInputFiles({ name: 'bad.txt', mimeType: 'text/plain', buffer: Buffer.from('test') })
  await expect(picker.getByRole('alert')).toHaveText('Этот формат не поддерживается.')
  await input.setInputFiles({
    name: 'test.png', mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1sAAAAASUVORK5CYII=', 'base64'),
  })
  const image = page.getByRole('img', { name: 'Выбранное изображение' })
  await expect(image).toBeVisible()
  await expect(image).toHaveAttribute('src', /^blob:/)
  await page.getByRole('button', { name: 'Удалить медиа' }).click()
  await expect(image).not.toBeVisible()
})
