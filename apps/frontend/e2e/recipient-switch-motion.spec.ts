import { expect, test } from '@playwright/test'

for (const path of ['/', '/constructor']) {
  test('recipient capsule slides and floats without moving its track: ' + path, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await page.goto(path)
    const track = page.locator('.recipient-switch')
    await expect(track.locator('label svg.segmented-icon')).toHaveCount(2)
    for (const svg of await track.locator('label svg.segmented-icon').all()) {
      await expect(svg).toHaveCSS('width', '20px')
      await expect(svg).toHaveCSS('height', '20px')
    }

    const capsule = track.locator('.recipient-capsule')
    await expect(capsule).toBeVisible()
    await page.evaluate(() => document.fonts.ready)
    const original = (await track.boundingBox())!
    const start = (await capsule.boundingBox())!
    await page.mouse.move(start.x + start.width * .9, start.y + start.height * .65)
    await expect.poll(() => capsule.evaluate(el => parseFloat(getComputedStyle(el).translate) || 0)).toBeGreaterThan(.5)
    expect((await track.boundingBox())!.x).toBeCloseTo(original.x, 1)
    expect((await track.boundingBox())!.y).toBeCloseTo(original.y, 1)
    await expect(track).toHaveCSS('translate', 'none')
    await page.mouse.move(0, 0)
    await expect(capsule).toHaveCSS('translate', 'none')
    await track.locator('input[value=him]').check()
    await page.mouse.move(0, 0)
    await expect.poll(async () => (await capsule.boundingBox())!.x - start.x).toBeGreaterThan(100)
    await expect(capsule).toHaveCSS('translate', 'none')
    await expect(track.locator('input[value=him]')).toBeChecked()
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await expect(capsule).toHaveCSS('transition-duration', '0s')
    await track.locator('input[value=her]').check()
    await expect.poll(async () => Math.abs((await capsule.boundingBox())!.x - start.x)).toBeLessThan(.5)
  })
}
test('recipient switch shows a focus ring only for keyboard navigation', async ({ page }) => {
  await page.goto('/constructor')
  const track = page.locator('.recipient-switch')
  const him = track.locator('label').nth(1)
  const her = track.locator('label').first()
  await him.click()
  await expect(him.locator('input')).toBeChecked()
  await expect(him).toHaveCSS('outline-style', 'none')
  await expect(her).toHaveCSS('outline-style', 'none')
  await her.click()
  await expect(her).toHaveCSS('outline-style', 'none')
  await page.keyboard.press('ArrowRight')
  await expect(him.locator('input')).toBeChecked()
  await expect(him).toHaveCSS('outline-style', 'solid')
  await expect(her).toHaveCSS('outline-style', 'none')
})