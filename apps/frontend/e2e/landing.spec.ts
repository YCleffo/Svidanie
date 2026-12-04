import { expect, test } from '@playwright/test'

for (const width of [320, 390, 560, 800, 1024, 1350]) {
  test('Lovrenta landing layout at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/')
    await expect(page.locator('.landing-copy')).toHaveCSS('text-align', 'center')
    await expect(page.locator('.landing-title')).toContainText('на свидание')
    await expect(page.locator('.landing-hero')).not.toContainText('400')
    await expect(page.locator('.landing-publication')).not.toContainText('Публикация')
    await expect(page.locator('.landing-publication')).not.toContainText('₽')
    await expect(page.locator('.landing-preview .invitation-card')).toBeVisible()
    await expect(page.locator('.site-header .header-links')).toHaveCount(0)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await page.getByRole('radio', { name: 'Для него' }).check()
    await expect(page.getByRole('radio', { name: 'Для него' })).toBeChecked()
    await page.getByRole('button', { name: /День рождения/ }).click()
    await expect(page.locator('.ambient-layer--page')).toHaveAttribute('data-effect', 'confetti')
    await expect(page.locator('.landing-title')).toContainText('с днём рождения')
    await expect(page.getByText('Сегодня — особенный день', { exact: true })).toHaveCount(0)
    await page.getByRole('link', { name: 'Попробовать конструктор' }).click()
    await expect(page).toHaveURL(/constructor.*recipient=him/)
    await expect(page.getByRole('radio', { name: 'Для него' })).toBeChecked()
    await expect(page.locator('.ambient-layer--page')).toHaveAttribute('data-effect', 'confetti')
  })
}
