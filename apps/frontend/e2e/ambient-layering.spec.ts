import { expect, test } from '@playwright/test'

test('ambient effects use natural unmasked motion behind content', async ({ page }) => {
  await page.goto('/')
  const layer = page.locator('.ambient-layer--page')
  const card = page.locator('.invitation-card > .ambient-layer')
  await expect(layer).toHaveCSS('mask-image', 'none')
  await expect(card).toHaveCSS('mask-image', 'none')
  await expect(layer).toHaveCSS('pointer-events', 'none')
  await expect(card).toHaveCSS('z-index', '-1')
  await expect(page.locator('.ambient-page > main')).toHaveCSS('z-index', '1')
  await expect(layer.locator('.ambient-particle').first()).toBeVisible()
  await page.getByRole('link', { name: 'Попробовать конструктор' }).click()
  await expect(page).toHaveURL(/constructor/)
})
