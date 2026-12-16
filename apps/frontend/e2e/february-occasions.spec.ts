import { expect, test } from '@playwright/test'
import { openMobilePreview } from './helpers/mobile-preview'

for (const width of [390, 1280]) {
  test('February occasions select correct templates at ' + width, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/march-8')
    const root = page.locator('.landing-page')
    await expect(root).toHaveAttribute('data-mood', 'spring')
    await page.locator('.recipient-radio[value="him"]').check()
    await expect(root).toHaveAttribute('data-mood', 'defender')
    await expect(root.locator('.landing-category').filter({ hasText: '8 Марта' })).toHaveCount(0)
    await expect(root.locator('.landing-title')).toContainText('23 Февраля')
    await expect(root.locator('.invitation-card')).toHaveAttribute('data-theme', 'navy')
    await expect(root.locator('.landing-action')).toHaveAttribute('href', /category=february-23/)
    await root.locator('.landing-action').click()
    const constructor = page.locator('.occasion-constructor')
    await expect(constructor).toHaveAttribute('data-mood', 'defender')
    await expect(constructor).toHaveAttribute('data-audience', 'him')
    await expect(page.getByRole('button', { name: '8 Марта', exact: true })).toHaveCount(0)
    await openMobilePreview(page)
    await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
    await expect(page.locator('.invitation-card')).toHaveAttribute('data-theme', 'navy-vivid')
    await page.goto('/valentine')
    await expect(root).toHaveAttribute('data-mood', 'valentine')
    for (const audience of ['her', 'him']) {
      await page.locator('.recipient-radio[value="' + audience + '"]').check()
      await expect(root).toHaveAttribute('data-mood', 'valentine')
      await expect(root.locator('.landing-title')).toContainText('Днём святого Валентина')
      await expect(root.locator('.landing-action')).toHaveAttribute('href', /category=valentine/)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    for (const name of ['defender', 'valentine']) expect((await request.get('/og/' + name + '.png')).ok()).toBeTruthy()
  })
}
