import { openMobilePreview } from './helpers/mobile-preview'
import { expect, test } from '@playwright/test'

for (const width of [390, 1280]) {
  test('constructor preview at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/')
    await page.getByRole('link', { name: 'Попробовать конструктор' }).click()
    await page.getByRole('button', { name: 'День рождения' }).click()
    await page.getByRole('button', { name: 'Шалфей' }).click()
    await page.getByRole('button', { name: 'Далее' }).click()
    await page.getByLabel('Имя получателя').fill('Саша')
    await page.getByLabel('Послание', { exact: true }).fill('Прекрасного дня!')
    await page.getByRole('button', { name: 'Далее' }).click()
    await openMobilePreview(page)
    await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
    await expect(page.getByRole('heading', { name: 'Саша, с днём рождения!' })).toBeVisible()
    await expect(page.getByText('Прекрасного дня!')).toBeVisible()
    await expect(page.locator('.invitation-card')).toHaveAttribute('data-theme', 'sage')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
