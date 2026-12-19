import { expect, test } from '@playwright/test'
import { openScenarioPreview } from './constructor-preview'

test('publication price and crossed-out price are available on the preview step', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.route('**/api/payments/config', route => route.fulfill({
    json: { mode: 'disabled', tariff: { amount_minor: 43210, old_amount_minor: 99900, label: 'Publication', enabled: true, revision: 1 }, available: false, validity_days: 30, addons: [] },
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
  const preview = page.locator('#recipient-preview')
  const modes = preview.getByRole('group', { name: 'Режим предпросмотра' })
  await expect(modes.getByRole('radio', { name: 'Сценарий', exact: true })).toBeChecked()
  await expect(preview.getByRole('region', { name: 'Сценарий получателя' })).toBeVisible()
  await expect(page.locator('.publication-price')).toContainText(/999,00\s*₽/)
  await expect(page.locator('.publication-price')).toContainText(/432,10\s*₽/)
  await expect(page.locator('.publication-price .price-old')).toHaveCSS('text-decoration-line', 'line-through')
  await expect(page.locator('.publication-price')).toContainText('30 дней')
  const checkout = page.getByRole('button', { name: 'Далее к оформлению', exact: true })
  await expect(checkout).toBeVisible()
  await expect(page.getByRole('button', { name: 'Пройти сценарий', exact: true })).toHaveCount(0)
  await modes.getByRole('radio', { name: 'Открытка', exact: true }).check()
  const finalPreview = page.locator('.constructor-final-preview')
  await expect(finalPreview).toBeVisible()
  await expect(page.locator('#recipient-preview .constructor-final-preview')).toBeVisible()
  await expect(page.locator('#constructor-editor .constructor-final-preview')).toHaveCount(0)
  await openScenarioPreview(page)
  // The scenario was never played, so the preview is already at the opening step;
  // the reset button is hidden while the scratch opening is active.
  await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'opening')
  await expect(page.locator('.publication-price')).toContainText(/432,10\s*₽/)
  await expect(checkout).toBeVisible()
  await page.getByRole('button', { name: 'Назад' }).click()
  await expect(page.locator('.publication-price')).toHaveCount(0)
  await page.getByLabel('Имя получателя').fill('Саша')
  await page.getByRole('button', { name: 'Далее' }).click()
  await expect(page.locator('.publication-price')).toContainText(/432,10\s*₽/)
})

test('mobile preview shows the card by default and keeps publication available', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.route('**/api/payments/config', route => route.fulfill({
    json: { mode: 'disabled', tariff: { amount_minor: 43210, label: 'Publication', enabled: true, revision: 1 }, available: false, validity_days: 30, addons: [] },
  }))
  await page.goto('/constructor?category=meeting')
  const next = page.getByRole('button', { name: 'Далее', exact: true })
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
  await next.click()
  await next.click()
  await expect(dialog).toBeVisible()
  const modes = dialog.getByRole('group', { name: 'Режим предпросмотра' })
  await expect(modes.getByRole('radio', { name: 'Сценарий', exact: true })).toBeChecked()
  await expect(dialog.getByRole('region', { name: 'Сценарий получателя' })).toBeVisible()
  await expect(dialog.locator('.recipient-stage')).toHaveAttribute('data-step', 'opening')
  await expect(dialog.locator('.publication-price')).toContainText(/432,10\s*₽/)
  await expect(dialog.locator('.publication-price .price-old')).toBeVisible()
  const checkout = dialog.getByRole('button', { name: 'К оформлению', exact: true })
  await expect(checkout).toBeVisible()
  await expect(page.getByRole('button', { name: 'Пройти сценарий', exact: true })).toHaveCount(0)
  await modes.getByRole('radio', { name: 'Открытка', exact: true }).check()
  await expect(dialog.getByRole('region', { name: 'Готовая открытка' })).toBeVisible()
  await expect(dialog.getByRole('region', { name: 'Сценарий получателя' })).toBeHidden()
  await expect(dialog.locator('.publication-price')).toContainText(/432,10\s*₽/)
  await expect(checkout).toBeVisible()
  await dialog.getByRole('button', { name: 'Вернуться к редактированию', exact: true }).click()
  await expect(dialog).toBeHidden()
  await expect(page.locator('#constructor-editor .publication-price')).toContainText(/432,10\s*₽/)
  await page.getByRole('button', { name: 'Предпросмотр', exact: true }).click()
  await expect(dialog.getByRole('region', { name: 'Готовая открытка' })).toBeVisible()
  await checkout.click()
  await expect(dialog).toBeHidden()
  await expect(page.locator('#constructor-editor .publication-price')).toContainText(/432,10\s*₽/)
  await expect(page.locator('.publication-price')).toHaveCount(1)
  await expect(page.getByRole('group', { name: 'Публикация', exact: true })).toBeFocused()
})

test('large discounted publication amounts wrap within the narrow preview', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 844 })
  await page.route('**/api/payments/config', route => route.fulfill({ json: {
    mode: 'disabled', tariff: { amount_minor: 35000000, old_amount_minor: 70000000, label: 'Публикация', enabled: true, revision: 1 },
    available: false, validity_days: 30, addons: [],
  } }))
  await page.goto('/constructor?category=meeting')
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByRole('button', { name: 'Далее', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Предпросмотр открытки' })
  await expect(dialog.locator('.publication-price')).toContainText(/700\s*000,00\s*₽/)
  await page.locator('html').evaluate(element => { element.style.fontSize = '140%' })
  await page.evaluate(() => document.fonts.ready)
  for (const price of [dialog.locator('.publication-price'), page.locator('#constructor-editor .publication-price')]) {
    await expect(price).toContainText(/700\s*000,00\s*₽/)
    await expect(price).toContainText(/350\s*000,00\s*₽/)
    expect(await price.evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBeTruthy()
    expect(await price.locator('.price-amount').evaluate(element => {
      const bounds = element.parentElement!.getBoundingClientRect()
      return [...element.children].every(child => {
        const rect = child.getBoundingClientRect()
        return rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1
      })
    })).toBeTruthy()
    if (await dialog.isVisible()) {
      await dialog.getByRole('button', { name: 'Вернуться к редактированию', exact: true }).click()
      await expect(dialog).toBeHidden()
    }
  }
})
