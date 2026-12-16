import { openRecipientOpening } from './constructor-preview'
import { openMobilePreview } from './helpers/mobile-preview'
import { fillMeetingTime, goToPreference, finishPreferences } from './meeting-time'
import { expect, test } from '@playwright/test'

for (const width of [390, 1280]) {
  test('preview tabs preserve scenario progress and answers at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/constructor?category=meeting')
    await expect(page.locator('.constructor-grid')).toHaveAttribute('aria-busy', 'false')
    await openMobilePreview(page)
    const sidebar = page.locator('#recipient-preview')
    const preview = sidebar.getByRole('region', { name: 'Сценарий получателя', includeHidden: true })
    const card = sidebar.getByRole('radio', { name: 'Открытка', exact: true })
    const scenario = sidebar.getByRole('radio', { name: 'Сценарий', exact: true })
    const cardView = sidebar.getByRole('region', { name: 'Готовая открытка' })
    await expect(card).toBeChecked()
    await expect(cardView.locator('.invitation-card')).toBeVisible()
    await expect(preview).toBeHidden()
    const phone = sidebar.locator('.phone-mockup')
    await expect(phone).toBeVisible()
    await expect(phone).toHaveAttribute('aria-label', 'Макет экрана телефона')
    const phoneBox = (await phone.boundingBox())!
    expect(phoneBox.height).toBeGreaterThan(phoneBox.width * 1.8)
    await scenario.check()
    await expect(preview).toBeVisible()
    await openRecipientOpening(preview)
    await preview.getByRole('button', { name: 'Продолжить' }).click()
    await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
    await fillMeetingTime(preview)
    await goToPreference(preview, 'food')
    await preview.getByRole('button', { name: 'Пицца', exact: true }).click()
    for (let i = 0; i < 2; i++) {
      await card.check()
      await expect(preview).toBeHidden()
      const cardView = sidebar.getByRole('region', { name: 'Готовая открытка' })
      await expect(cardView.locator('.invitation-card')).toBeVisible()
      await expect(cardView.locator('dl')).toHaveCount(0)
      await expect(cardView.getByText('Выберет получатель', { exact: true })).toHaveCount(0)
      await scenario.check()
      await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'preferences')
      await expect(preview.getByLabel('Еда', { exact: true })).toHaveValue('Пицца')
    }
    await goToPreference(preview, 'place')
    await preview.getByLabel('Место', { exact: true }).fill('Наше место')
    await finishPreferences(preview)
    await expect(preview.getByText('Наше место', { exact: true })).toBeVisible()
    await expect(preview.getByText('18:30', { exact: true })).toBeVisible()
    await expect(preview.getByRole('heading', { name: 'До встречи!' })).toBeVisible()
    await card.check()
    await scenario.check()
    await expect(preview.getByRole('heading', { name: 'До встречи!' })).toBeVisible()
    await preview.getByRole('button', { name: 'Начать заново' }).click()
    await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'opening')
  })
}
