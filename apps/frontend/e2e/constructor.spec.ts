import { closeMobilePreview, openMobilePreview } from './helpers/mobile-preview'
import { expect, test } from '@playwright/test'

for (const width of [390, 1280]) {
  test('constructor preview at ' + width + 'px', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/')
    await page.getByRole('link', { name: 'Попробовать конструктор' }).click()
    await expect(page).toHaveURL(/\/constructor(?:\?|$)/)
    const editor = page.locator('#constructor-editor')
    const occasion = editor.getByRole('button', { name: 'День рождения', exact: true })
    await occasion.click()
    await expect(occasion).toHaveAttribute('aria-pressed', 'true')
    await page.getByRole('button', { name: 'Шалфей' }).click()
    await page.getByRole('button', { name: 'Далее' }).click()
    await page.getByLabel('Имя получателя').fill('Саша')
    await page.getByLabel('Послание', { exact: true }).fill('Прекрасного дня!')
    await page.getByRole('button', { name: 'Далее' }).click()
    await openMobilePreview(page)
    const livePreview = page.getByRole('region', { name: 'Содержимое предпросмотра' })
    await livePreview.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
    await expect(livePreview.getByRole('heading', { name: 'Саша, с днём рождения!' })).toBeVisible()
    await expect(livePreview.getByText('Прекрасного дня!')).toBeVisible()
    await expect(livePreview.locator('.invitation-card')).toHaveAttribute('data-theme', 'sage')
    const finalPreview = livePreview.getByRole('region', { name: 'Готовая открытка' })
    await expect(finalPreview.getByRole('heading', { name: 'Саша, с днём рождения!' })).toBeVisible()
    await expect(finalPreview.getByText('Прекрасного дня!')).toBeVisible()
    await expect(finalPreview.locator('.invitation-card')).toHaveAttribute('data-theme', 'sage')
    await expect(page.locator('#constructor-editor .constructor-final-preview')).toHaveCount(0)
    await closeMobilePreview(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
