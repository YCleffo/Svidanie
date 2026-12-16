import { openRecipientOpening, openScenarioPreview } from './constructor-preview'
import { goToPreference } from './meeting-time'
import { openMobilePreview } from './helpers/mobile-preview'
import { expect, test } from '@playwright/test'
import type { Locator } from '@playwright/test'

async function geometry(preview: Locator) {
  return preview.evaluate(el => {
    const r = el.getBoundingClientRect()
    return { top: r.top, height: r.height, scroll: window.scrollY }
  })
}

for (const width of [390, 1280]) {
  test('date and time float without resizing preview; map expands inline at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.route(/https:\/\/(tile\.openstreetmap\.org|maps\.geoapify\.com)\//, route => route.fulfill({ status: 200, contentType: 'image/png', body: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aX1cAAAAASUVORK5CYII=', 'base64') }))
    await page.goto('/constructor?category=meeting')
    await openMobilePreview(page)
    await openScenarioPreview(page)
    const preview = page.getByRole('region', { name: 'Сценарий получателя' })
    await openRecipientOpening(preview)
    await preview.getByRole('button', { name: 'Продолжить' }).click()
    await preview.getByRole('button', { name: 'Да, с удовольствием' }).click()
    const sticky = page.locator('#recipient-preview')
    const growing = preview.locator('.recipient-stage')
    const finish = preview.locator('.recipient-form button[type=submit]')
    for (const [name, panelName] of [
      ['Выбрать: Дата', 'Выбор: Дата'],
      ['Выбрать: Время', 'Выбор: Время'],
      ['Открыть карту', 'Выбор карты'],
    ]) {
      if (name === 'Открыть карту') await goToPreference(preview, 'place')
      const trigger = preview.getByRole('button', { name, exact: true })
      await trigger.scrollIntoViewIfNeeded()
      await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))))
      const before = await geometry(sticky)
      const beforeContent = await geometry(growing)
      const oldFinish = (await finish.boundingBox())!.y - beforeContent.top
      await trigger.click()
      const panel = preview.getByRole('group', { name: panelName, exact: true })
      await expect(panel).toBeVisible()
      if (name === 'Открыть карту') await expect(panel.getByRole('region', { name: 'Карта выбора места' })).toBeVisible()
      await expect.poll(async () => Math.abs((await geometry(sticky)).top - before.top)).toBeLessThan(2)
      expect(await page.evaluate(() => window.scrollY)).toBe(before.scroll)
      const input = trigger.locator('..').locator('input').first()
      const inputBox = (await input.boundingBox())!
      const panelBox = (await panel.boundingBox())!
      expect(panelBox.width).toBeCloseTo(inputBox.width, 0)
      if (name === 'Открыть карту') {
        await expect.poll(async () => (await geometry(growing)).height).toBeGreaterThan(beforeContent.height + 100)
        expect((await finish.boundingBox())!.y - (await geometry(growing)).top).toBeGreaterThan(oldFinish + 100)
        expect(panelBox.y).toBeGreaterThanOrEqual(inputBox.y + inputBox.height)
      } else {
        await expect(panel).toHaveCSS('position', 'fixed')
        expect(await panel.evaluate(el => el.matches(':popover-open'))).toBe(true)
        await expect.poll(async () => Math.abs((await geometry(growing)).height - beforeContent.height)).toBeLessThan(2)
        expect(Math.abs((await finish.boundingBox())!.y - (await geometry(growing)).top - oldFinish)).toBeLessThan(2)
        expect(panelBox.y).toBeGreaterThanOrEqual(0)
        expect(panelBox.y + panelBox.height).toBeLessThanOrEqual(901)
        expect(panelBox.y >= inputBox.y + inputBox.height || panelBox.y + panelBox.height <= inputBox.y + 1).toBe(true)
      }
      await page.keyboard.press('Escape')
      await expect(panel).toHaveCount(0)
      await expect.poll(async () => Math.abs((await geometry(sticky)).top - before.top)).toBeLessThan(2)
      expect(await page.evaluate(() => window.scrollY)).toBe(before.scroll)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}
