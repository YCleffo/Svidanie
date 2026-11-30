import { expect, test } from '@playwright/test'

test('compact constructor controls stay separated and preview wheel scrolls the page', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 })
  await page.goto('/constructor')
  await page.evaluate(() => document.fonts.ready)
  const controls = page.locator('.option-button, .theme-button, .template-style')
  await expect(controls.first()).toBeVisible()
  for (const selector of ['.option-button', '.theme-button', '.template-style']) {
    const items = page.locator(selector)
    if (await items.count() < 2) continue
    const item = items.nth(1)
    await item.scrollIntoViewIfNeeded()
    await page.mouse.move(0, 0)
    await expect(item).toHaveCSS('translate', 'none')
    const rect = (await item.boundingBox())!
    await page.mouse.move(rect.x + rect.width * .08, rect.y + rect.height * .12)
    await expect.poll(() => item.evaluate(el => Math.abs(parseFloat(getComputedStyle(el).translate) || 0))).toBeGreaterThan(.3)
    const movement = await item.evaluate(el => getComputedStyle(el).translate.split(' ').map(parseFloat))
    expect(Math.abs(movement[0]!)).toBeLessThanOrEqual(1.5)
    expect(Math.abs(movement[1]!)).toBeLessThanOrEqual(1.5)
    expect(await items.evaluateAll(els => {
      const boxes = els.map(el => el.getBoundingClientRect())
      return boxes.some((a, i) => boxes.slice(i + 1).some(b =>
        a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top))
    })).toBe(false)
  }
  await page.mouse.move(0, 0)
  await page.evaluate(() => scrollTo(0, 0))
  await page.getByRole('group', { name: 'Режим предпросмотра' }).getByRole('radio', { name: 'Открытка', exact: true }).check()
  await page.evaluate(() => scrollTo(0, 0))
  const panel = page.locator('.preview-panel')
  await expect(panel).toHaveCSS('overflow-y', 'visible')
  await expect(panel.locator('.invitation-card')).toHaveCSS('pointer-events', 'none')
  const card = (await panel.locator('.invitation-card').boundingBox())!
  await page.mouse.move(card.x + card.width / 2, Math.min(card.y + 80, 620))
  await page.mouse.wheel(0, 320)
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(50)
  expect(await panel.evaluate(el => el.scrollTop)).toBe(0)
})