import { expect, test } from '@playwright/test'

for (const width of [320, 390, 1280]) {
  test('original date template and reduced motion at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/constructor')
    await page.getByRole('button', { name: 'Свидание', exact: true }).click()
    await page.getByRole('button', { name: /Вечер вдвоём/ }).click()
    const card = page.locator('.invitation-card')
    await expect(card).toHaveAttribute('data-theme', 'midnight')
    await expect(card).toHaveAttribute('data-animation', 'unfold')
    expect(await card.locator('.envelope-paper').evaluate(node => getComputedStyle(node).animationName)).toBe('none')
    await page.getByRole('button', { name: 'Розовый', exact: true }).click()
    await expect(card).toHaveAttribute('data-theme', 'rose')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
test('holiday themes keep greeting flow', async ({ page }) => {
  await page.goto('/constructor')
  await page.getByRole('button', { name: 'День рождения', exact: true }).click()
  await page.getByRole('button', { name: /Праздничный сюрприз/ }).click()
  await expect(page.locator('.invitation-card')).toHaveAttribute('data-animation', 'celebrate')
  await page.getByRole('button', { name: '8 Марта', exact: true }).click()
  await page.getByRole('button', { name: /Весенние цветы/ }).click()
  await expect(page.locator('.invitation-card')).toHaveAttribute('data-animation', 'bloom')
  await page.getByRole('button', { name: 'Далее' }).click()
  await page.getByRole('button', { name: 'Далее' }).click()
  await page.getByRole('button', { name: 'Посмотреть глазами получателя' }).click()
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
  await preview.getByRole('button', { name: 'Продолжить' }).click()
  await expect(preview.getByRole('heading', { name: 'Пусть день будет прекрасным!' })).toBeVisible()
})
