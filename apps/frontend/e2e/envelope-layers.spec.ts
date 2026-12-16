import { openScenarioPreview } from './constructor-preview'
import { expect, test } from '@playwright/test'

test('opening envelope has a bounded rear layer, outlined front and working opening', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/constructor?category=new-year&recipient=him')
  const preview = page.getByRole('region', { name: 'Сценарий получателя' })
  const theme = page.locator('.theme-button[data-theme="midnight"]')
  await theme.click()
  const navigation = page.getByRole('group', { name: 'Навигация конструктора' })
  await navigation.getByRole('button', { name: 'Далее', exact: true }).click()
  await page.getByRole('button', { name: 'Конверт', exact: true }).click()
  await navigation.getByRole('button', { name: 'Назад', exact: true }).click()
  await openScenarioPreview(page)
  for (const name of ['midnight', 'lavender', 'cream']) {
    await page.locator('.theme-button[data-theme="' + name + '"]').click()
    await expect(preview).toHaveAttribute('data-theme', name)
    const envelope = preview.locator('.opening-envelope')
    await expect(envelope).toBeVisible()
    const progress = (await preview.locator('.recipient-progress-track').boundingBox())!
    const stage = preview.locator('.recipient-stage')
    const stageBox = (await stage.boundingBox())!
    expect(stageBox.y).toBeCloseTo(progress.y + progress.height, 0)
    await expect(stage).toHaveCSS('padding-top', '18px')
    await expect(envelope.locator('.opening-envelope-paper')).toHaveCSS('z-index', '1')
    await expect(envelope.locator('.opening-envelope-front')).toHaveCSS('z-index', '2')
    await expect(envelope.locator('.opening-envelope-seam')).toHaveCSS('stroke-width', '1.2px')
    expect(await envelope.evaluate(el => ({
      background: getComputedStyle(el).backgroundColor,
      rearBottom: getComputedStyle(el, '::before').bottom,
      rearZ: getComputedStyle(el, '::before').zIndex,
    }))).toEqual({ background: 'rgba(0, 0, 0, 0)', rearBottom: '26px', rearZ: '0' })
    const box = (await envelope.boundingBox())!
    const front = (await envelope.locator('.opening-envelope-front').boundingBox())!
    expect(front.y + front.height).toBeCloseTo(box.y + box.height, 0)
  }
  await preview.getByRole('button', { name: 'Открыть', exact: true }).click()
  await expect(preview.locator('.recipient-stage')).toHaveAttribute('data-step', 'message')
})
