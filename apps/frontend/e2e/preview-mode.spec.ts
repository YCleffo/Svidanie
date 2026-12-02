import { openMobilePreview } from './helpers/mobile-preview'
import { fillMeetingTime } from './meeting-time'
import { expect, test } from '@playwright/test'

for (const width of [390, 1280]) {
  test('preview tabs preserve scenario progress and answers at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/constructor?category=meeting')
    await openMobilePreview(page)
    const sidebar = page.locator('#recipient-preview')
    const preview = sidebar.getByRole('region', { name: 'Сценарий получателя', includeHidden: true })
    const card = sidebar.getByRole('radio', { name: 'Открытка', exact: true })
    const scenario = sidebar.getByRole('radio', { name: 'Сценарий', exact: true })
    await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
    await preview.getByRole('button', { name: 'Продолжить' }).click()
    await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
    await fillMeetingTime(preview)
    await preview.getByLabel('Место', { exact: true }).fill('Наше место')
    await preview.getByLabel('Время', { exact: true }).fill('18:30')
    await preview.getByRole('button', { name: 'Варианты: Еда' }).click()
    await preview.getByRole('button', { name: 'Пицца', exact: true }).click()
    for (let i = 0; i < 2; i++) {
      await card.check()
      await expect(preview).toBeHidden()
      await expect(sidebar.locator('.invitation-card:visible')).toBeVisible()
      await scenario.check()
      await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'preferences')
      await expect(preview.getByLabel('Место', { exact: true })).toHaveValue('Наше место')
      await expect(preview.getByLabel('Время', { exact: true })).toHaveValue('18:30')
      await expect(preview.getByLabel('Еда', { exact: true })).toHaveValue('Пицца')
    }
    await preview.getByRole('button', { name: 'Готово', exact: true }).click()
    await expect(preview.getByRole('heading', { name: 'До встречи!' })).toBeVisible()
    await card.check()
    await scenario.check()
    await expect(preview.getByRole('heading', { name: 'До встречи!' })).toBeVisible()
    await preview.getByRole('button', { name: 'Начать заново' }).click()
    await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'opening')
  })
}
