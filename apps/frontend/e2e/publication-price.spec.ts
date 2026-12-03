import { expect, test } from '@playwright/test'

test('publication price is only shown on the final constructor step', async ({ page }) => {
  await page.route('**/api/payments/config', route => route.fulfill({
    json: { mode: 'disabled', tariff: { amount_minor: 43210, label: 'Publication', enabled: true, revision: 1 }, available: false, validity_days: 30, addons: [], test_refunds_available: false },
  }))
  await page.goto('/')
  await expect(page.locator('main')).not.toContainText('₽')
  await page.getByRole('button', { name: /Сколько стоит открытка/ }).click()
  await expect(page.locator('main')).not.toContainText('₽')
  await page.locator('.landing-action').click()
  await expect(page.locator('.publication-price')).toHaveCount(0)
  await page.getByRole('button', { name: 'Далее' }).click()
  await expect(page.locator('.publication-price')).toHaveCount(0)
  await page.getByRole('button', { name: 'Далее' }).click()
  await expect(page.locator('.publication-price')).toContainText(/432,10\s*₽/)
  await expect(page.locator('.publication-price')).toContainText('30 дней')
  const finalPreview = page.locator('.constructor-final-preview')
  await expect(finalPreview).toBeVisible()
  expect(await finalPreview.evaluate(el => !!(el.compareDocumentPosition(document.querySelector('.publication-price')!) & Node.DOCUMENT_POSITION_FOLLOWING))).toBe(true)
  await page.getByRole('button', { name: 'Назад' }).click()
  await expect(page.locator('.publication-price')).toHaveCount(0)
})